"""Automated integration & security test suite for InfraMind AI."""

import os
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_ROOT))

# Isolate test SQLite DB cleanly
TEST_DB = APP_ROOT / "data" / "test_inframind.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["SQLITE_DB_PATH"] = str(TEST_DB)
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["USE_VERTEX_AI"] = "false"

from fastapi.testclient import TestClient  # noqa: E402
from backend.main import app  # noqa: E402


def test_health_and_honest_telemetry():
    with TestClient(app) as client:
        res = client.get("/api/v1/health/ready")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "healthy"
        assert body["inference_mode"] == "sandbox-fallback"
        assert body["active_models"]["rag"] == "gemini-3.8-flash"
        assert body["active_models"]["rca"] == "gemini-4-neon"
        assert body["active_models"]["voice"] == "gemini-3.8-live"
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"


def test_rbac_document_acl_isolation():
    with TestClient(app) as client:
        # VIEWER should NOT see inc-84920-redis-eviction.md (restricted to SRE_OPERATOR+)
        r_viewer = client.get("/api/v1/knowledge/documents", headers={"X-Actor-Role": "VIEWER"})
        assert r_viewer.status_code == 200
        viewer_files = {d["filename"] for d in r_viewer.json()["documents"]}
        assert "rds-connection-saturation.md" in viewer_files
        assert "inc-84920-redis-eviction.md" not in viewer_files

        # SRE_OPERATOR CAN see inc-84920-redis-eviction.md
        r_ops = client.get("/api/v1/knowledge/documents", headers={"X-Actor-Role": "SRE_OPERATOR"})
        assert "inc-84920-redis-eviction.md" in {d["filename"] for d in r_ops.json()["documents"]}


def test_redos_safe_hybrid_search():
    with TestClient(app) as client:
        # Malicious regex pattern must NOT crash or hang
        r = client.get("/api/v1/knowledge/search", params={"q": "((((a+)+)+)+) RDS connection"})
        assert r.status_code == 200
        assert len(r.json()["results"]) >= 1


def test_dlp_secret_scrubbing_on_upload_and_logs():
    with TestClient(app) as client:
        secret_doc = "Runbook test password=SuperSecret12345 url=postgresql://admin:TopSecret@10.0.0.5:5432/db"
        up = client.post(
            "/api/v1/knowledge/upload",
            json={"filename": "secret-test.md", "category": "Runbook", "content": secret_doc},
        )
        assert up.status_code == 200
        assert up.json()["document"]["dlp_redactions"] >= 2

        docs = client.get("/api/v1/knowledge/documents").json()["documents"]
        stored = next(d for d in docs if d["filename"] == "secret-test.md")
        assert "SuperSecret12345" not in stored["content"]
        assert "TopSecret" not in stored["content"]
        assert "[REDACTED]" in stored["content"]


def test_human_approval_state_machine_and_security():
    with TestClient(app) as client:
        # 1. Invalid actionId must return 404 (no fallback execution bypass!)
        bad = client.post("/api/v1/approvals/ACT_NONEXISTENT/decision", json={"approved": True, "mfa_code": "482917"})
        assert bad.status_code == 404

        # 2. Trigger incident RCA to stage a real approval action
        rca = client.post("/api/v1/incidents/analyze", json={})
        assert rca.status_code == 200
        action = rca.json()["action_required"]
        assert action is not None
        action_id = action["action_id"]

        # 3. VIEWER or SRE_OPERATOR lacks SRE_APPROVER privilege -> 403
        unauth = client.post(
            f"/api/v1/approvals/{action_id}/decision",
            headers={"X-Actor-Role": "SRE_OPERATOR"},
            json={"approved": True, "mfa_code": "482917"},
        )
        assert unauth.status_code == 403

        # 4. Wrong MFA code -> 403
        bad_mfa = client.post(
            f"/api/v1/approvals/{action_id}/decision",
            headers={"X-Actor-Role": "SRE_APPROVER"},
            json={"approved": True, "mfa_code": "000000"},
        )
        assert bad_mfa.status_code == 403

        # 5. Valid SRE_APPROVER + valid MFA -> 200 DISPATCHED_DRY_RUN
        ok = client.post(
            f"/api/v1/approvals/{action_id}/decision",
            headers={"X-Actor-Role": "SRE_APPROVER"},
            json={"approved": True, "mfa_code": "482917", "notes": "Verified git commit 4f981ab leak"},
        )
        assert ok.status_code == 200
        assert ok.json()["status"] == "DISPATCHED_DRY_RUN"

        # 6. Replay same actionId -> 409 Conflict
        replay = client.post(
            f"/api/v1/approvals/{action_id}/decision",
            headers={"X-Actor-Role": "SRE_APPROVER"},
            json={"approved": True, "mfa_code": "482917"},
        )
        assert replay.status_code == 409


def test_voice_websocket():
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/agent/voice") as ws:
            ws.send_json({"transcript": "Explain RDS connection saturation runbook"})
            resp = ws.receive_json()
            assert "rds" in resp["answer"].lower() or "connection" in resp["answer"].lower()
            assert len(resp["references"]) >= 1


def test_agent_query_and_persistent_audit():
    with TestClient(app) as client:
        res = client.post("/api/v1/agent/query", json={"query": "Explain the architecture of AWS EKS"})
        assert res.status_code == 200
        body = res.json()
        assert "aws-eks-vpc-architecture.md" in {r["filename"] for r in body["references"]}

        audit = client.get("/api/v1/audit/logs")
        assert audit.status_code == 200
        assert any(e["event_type"] == "AGENT_QUERY" for e in audit.json()["audit_logs"])
