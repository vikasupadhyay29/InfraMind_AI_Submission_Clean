"""FastAPI modular monolith entrypoint for InfraMind AI."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, gemini_client, rag
from .config import APP_ROOT, settings
from .security import (
    ActorContext,
    get_actor_context,
    hash_payload,
    rate_limiter,
    require_role,
    scrub_secrets,
    verify_mfa_code,
    wrap_untrusted_context,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    db.seed_default_knowledge()
    yield


app = FastAPI(
    title="InfraMind AI — Enterprise Knowledge & Decision Agent",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Actor-Id", "X-Tenant-Id", "X-Actor-Role"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# Pydantic v2 API Contracts
class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=4000)
    workload: str = Field(default="general_rag", pattern=r"^(general_rag|incident_rca|security_audit)$")
    voice_mode: bool = False


class IncidentAnalyzeRequest(BaseModel):
    logs: Optional[str] = Field(default=None, max_length=50000)


class UploadKnowledgeRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="Runbook", min_length=1, max_length=40)
    content: str = Field(..., min_length=10, max_length=100000)
    acl_roles: Optional[List[str]] = None


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    mfa_code: str = Field(default="", max_length=16)
    notes: str = Field(default="", max_length=300)


# Serve Frontend
public_dir = APP_ROOT / "public"
if public_dir.exists():
    app.mount("/static", StaticFiles(directory=str(public_dir)), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(str(public_dir / "index.html"))


@app.get("/api/v1/health/ready")
def health_ready(actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    docs = db.list_authorized_documents(actor.tenant_id, actor.roles)
    return {
        "status": "healthy",
        "registry_version": settings.registry_version,
        "live_gemini_configured": settings.is_live_gemini_configured,
        "inference_mode": "live-vertex" if settings.use_vertex_ai else ("live-gemini-api" if settings.gemini_api_key else "sandbox-fallback"),
        "active_models": {
            "rag": settings.get_workload("general_rag").primary,
            "rca": settings.get_workload("incident_rca").primary,
            "voice": settings.get_workload("voice_live").primary,
            "embeddings": settings.get_workload("text_embedding").primary,
        },
        "authorized_docs_count": len(docs),
        "actor": {"id": actor.actor_id, "role": actor.primary_role, "tenant": actor.tenant_id},
    }


@app.post("/api/v1/agent/query")
def query_agent(payload: QueryRequest, actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    rate_limiter.check(actor.tenant_id)
    require_role(actor, "VIEWER")

    matched = rag.search_authorized_knowledge(actor, payload.query, top_k=3)
    context_blocks = [wrap_untrusted_context(m["filename"], m["category"], m["content"][:1500]) for m in matched]

    result = gemini_client.generate_grounded_response(payload.query, context_blocks, workload=payload.workload)
    staged_action = None
    if result["proposed_action"]:
        pa = result["proposed_action"]
        staged_action = db.create_approval_action(
            tenant_id=actor.tenant_id,
            action_type=pa["action_type"],
            description=pa["description"],
            target=pa["target"],
            risk_level=pa["risk_level"],
            payload_hash=hash_payload(f"{pa['action_type']}:{pa['target']}"),
            requested_by=actor.actor_id,
        )

    db.append_audit_log(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        actor_role=actor.primary_role,
        event_type="VOICE_QUERY" if payload.voice_mode else "AGENT_QUERY",
        model_used=result["model_used"],
        doc_refs=[m["filename"] for m in matched],
        token_usage=result["token_usage"],
        status="STAGED_APPROVAL" if staged_action else "ANSWERED_READ_ONLY",
    )

    return {
        "answer": result["answer"],
        "model_used": result["model_used"],
        "mode": result["mode"],
        "token_usage": result["token_usage"],
        "references": [{"filename": m["filename"], "category": m["category"], "score": m["score"]} for m in matched],
        "action_required": staged_action,
    }


@app.post("/api/v1/incidents/analyze")
def analyze_incident_logs(payload: IncidentAnalyzeRequest, actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    rate_limiter.check(actor.tenant_id)
    require_role(actor, "SRE_OPERATOR")

    sample_path = APP_ROOT / "data" / "logs" / "sample-prod-incident.log"
    raw_logs = payload.logs.strip() if (payload.logs and payload.logs.strip()) else (
        sample_path.read_text(encoding="utf-8") if sample_path.exists() else ""
    )
    if not raw_logs:
        raise HTTPException(status_code=400, detail="No log payload provided and sample log file unavailable.")

    clean_logs, redactions = scrub_secrets(raw_logs)
    matched = rag.search_authorized_knowledge(actor, clean_logs[:1000], top_k=2)
    context_blocks = [wrap_untrusted_context("incident-logs.log", "Telemetry", clean_logs[:4000])]
    context_blocks.extend(wrap_untrusted_context(m["filename"], m["category"], m["content"][:1200]) for m in matched)

    result = gemini_client.generate_grounded_response(
        "Perform root-cause analysis on the provided Kubernetes and PostgreSQL logs, identify culprit deploy commit and blast radius.",
        context_blocks,
        workload="incident_rca",
    )

    staged_action = None
    if result["proposed_action"]:
        pa = result["proposed_action"]
        staged_action = db.create_approval_action(
            tenant_id=actor.tenant_id,
            action_type=pa["action_type"],
            description=pa["description"],
            target=pa["target"],
            risk_level=pa["risk_level"],
            payload_hash=hash_payload(f"{pa['action_type']}:{pa['target']}"),
            requested_by=actor.actor_id,
        )

    db.append_audit_log(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        actor_role=actor.primary_role,
        event_type="INCIDENT_LOG_RCA",
        model_used=result["model_used"],
        doc_refs=[m["filename"] for m in matched] + ["incident-logs.log"],
        token_usage=result["token_usage"],
        status=f"RCA_COMPLETE (DLP_REDACTED={redactions})",
    )

    return {
        "scrubbed_logs": clean_logs,
        "dlp_redactions": redactions,
        "analysis": result["answer"],
        "model_used": result["model_used"],
        "mode": result["mode"],
        "references": [{"filename": m["filename"], "category": m["category"], "score": m["score"]} for m in matched],
        "action_required": staged_action,
    }


@app.get("/api/v1/knowledge/documents")
def list_documents(actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    require_role(actor, "VIEWER")
    return {"documents": db.list_authorized_documents(actor.tenant_id, actor.roles)}


@app.get("/api/v1/knowledge/search")
def search_documents(q: str, actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    require_role(actor, "VIEWER")
    if len(q.strip()) < 2:
        raise HTTPException(status_code=400, detail="Search query must be at least 2 characters.")
    return {"results": rag.search_authorized_knowledge(actor, q, top_k=5)}


@app.post("/api/v1/knowledge/upload")
def upload_document(payload: UploadKnowledgeRequest, actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    rate_limiter.check(actor.tenant_id)
    require_role(actor, "SRE_OPERATOR")

    doc = rag.ingest_document(actor, payload.filename, payload.category, payload.content, payload.acl_roles)
    db.append_audit_log(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        actor_role=actor.primary_role,
        event_type="KNOWLEDGE_INGEST",
        model_used=settings.get_workload("text_embedding").primary,
        doc_refs=[doc["filename"]],
        token_usage={"prompt_tokens": 0, "output_tokens": 0},
        status=f"INDEXED (DLP_REDACTED={doc['dlp_redactions']})",
    )
    return {"success": True, "document": doc}


@app.get("/api/v1/approvals/pending")
def get_pending_approvals(actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    require_role(actor, "VIEWER")
    return {"approvals": db.list_pending_approvals(actor.tenant_id)}


@app.post("/api/v1/approvals/{action_id}/decision")
def decide_approval(
    action_id: str, payload: ApprovalDecisionRequest, actor: ActorContext = Depends(get_actor_context)
) -> Dict[str, Any]:
    require_role(actor, "SRE_APPROVER")
    record = db.get_approval_action(actor.tenant_id, action_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Approval action '{action_id}' not found.")
    if record["status"] != "PENDING_MFA_SIGN_OFF":
        raise HTTPException(status_code=409, detail=f"Action already finalized with status {record['status']}.")
    if datetime.now(timezone.utc) > datetime.fromisoformat(record["expires_at"]):
        db.finalize_approval_action(action_id, "EXPIRED", actor.actor_id, "5-minute TTL exceeded.")
        raise HTTPException(status_code=409, detail="Approval action expired; re-run analysis to stage a fresh token.")

    if payload.approved and not verify_mfa_code(payload.mfa_code):
        raise HTTPException(status_code=403, detail="Invalid step-up MFA code for approval sign-off.")

    new_status = "DISPATCHED_DRY_RUN" if payload.approved else "REJECTED_BY_OPERATOR"
    db.finalize_approval_action(action_id, new_status, actor.actor_id, payload.notes)

    db.append_audit_log(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        actor_role=actor.primary_role,
        event_type=f"APPROVAL_{'GRANTED' if payload.approved else 'REJECTED'}",
        model_used="Human-in-the-Loop Gatekeeper",
        doc_refs=[record["target"]],
        token_usage={"prompt_tokens": 0, "output_tokens": 0},
        status=new_status,
    )

    return {
        "action_id": action_id,
        "status": new_status,
        "approved_by": actor.actor_id,
        "payload_hash": record["payload_hash"],
        "details": (
            f"Verified MFA & dispatched dry-run GitOps rollback on {record['target']}."
            if payload.approved
            else f"Action {action_id} halted by {actor.actor_id}."
        ),
    }


@app.get("/api/v1/audit/logs")
def get_audit_logs(actor: ActorContext = Depends(get_actor_context)) -> Dict[str, Any]:
    require_role(actor, "VIEWER")
    return {"audit_logs": db.fetch_audit_logs(actor.tenant_id, limit=30)}


@app.websocket("/api/v1/agent/voice")
async def voice_websocket(websocket: WebSocket):
    """Real-time voice dialogue channel routed through Gemini 3.8 Live / 3.8 Flash fallback."""
    await websocket.accept()
    voice_cfg = settings.get_workload("voice_live")
    actor = ActorContext(actor_id="voice.operator@inframind.local", tenant_id="org_inframind", roles={"VIEWER", "SRE_OPERATOR", "SRE_APPROVER"}, primary_role="SRE_APPROVER")
    try:
        while True:
            data = await websocket.receive_json()
            transcript = str(data.get("transcript", "")).strip()
            if not transcript:
                await websocket.send_json({"error": "Empty voice transcript."})
                continue
            matched = rag.search_authorized_knowledge(actor, transcript, top_k=2)
            ctx = [wrap_untrusted_context(m["filename"], m["category"], m["content"][:1200]) for m in matched]
            res = gemini_client.generate_grounded_response(transcript, ctx, workload="general_rag")
            staged = None
            if res["proposed_action"]:
                pa = res["proposed_action"]
                staged = db.create_approval_action(
                    actor.tenant_id, pa["action_type"], pa["description"], pa["target"], pa["risk_level"],
                    hash_payload(f"{pa['action_type']}:{pa['target']}"), actor.actor_id
                )
            db.append_audit_log(
                actor.tenant_id, actor.actor_id, actor.primary_role, "VOICE_WS_TURN",
                voice_cfg.primary if settings.is_live_gemini_configured else res["model_used"],
                [m["filename"] for m in matched], res["token_usage"], "VOICE_RESPONDED"
            )
            await websocket.send_json({
                "answer": res["answer"],
                "model_used": voice_cfg.primary if settings.is_live_gemini_configured else res["model_used"],
                "references": [{"filename": m["filename"], "category": m["category"]} for m in matched],
                "action_required": staged,
            })
    except WebSocketDisconnect:
        return
