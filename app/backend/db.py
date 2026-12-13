"""SQLite persistence layer for Knowledge Lake, Vector Chunks, Approvals, and Audit Logs."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set

from .config import APP_ROOT, settings


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    """Yield SQLite connection with row dictionary access and WAL enabled."""
    settings.sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(settings.sqlite_db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create schema tables idempotently."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                category TEXT NOT NULL,
                acl_roles TEXT NOT NULL,
                content TEXT NOT NULL,
                dlp_redactions INTEGER NOT NULL DEFAULT 0,
                uploaded_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS document_chunks (
                id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                tenant_id TEXT NOT NULL,
                acl_roles TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding_json TEXT
            );
            CREATE TABLE IF NOT EXISTS approval_actions (
                action_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                description TEXT NOT NULL,
                target TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                requested_by TEXT NOT NULL,
                decided_by TEXT,
                decision_notes TEXT,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                decided_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                actor_role TEXT NOT NULL,
                event_type TEXT NOT NULL,
                model_used TEXT NOT NULL,
                doc_refs_json TEXT NOT NULL,
                token_usage_json TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def upsert_seed_document(
    tenant_id: str, filename: str, category: str, acl_roles: List[str], content: str, uploaded_by: str
) -> str:
    """Insert document + chunks if filename not already seeded for tenant."""
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM documents WHERE tenant_id = ? AND filename = ?", (tenant_id, filename)
        ).fetchone()
        if existing:
            return str(existing["id"])
    return insert_document(tenant_id, filename, category, acl_roles, content, 0, uploaded_by, chunks=[content])


def insert_document(
    tenant_id: str,
    filename: str,
    category: str,
    acl_roles: List[str],
    content: str,
    dlp_redactions: int,
    uploaded_by: str,
    chunks: List[str],
    embeddings: Optional[List[Optional[List[float]]]] = None,
) -> str:
    """Store document metadata and chunks transactionally."""
    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    acl_json = json.dumps(sorted(set(acl_roles)))
    now = _utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO documents (id, tenant_id, filename, category, acl_roles, content, dlp_redactions, uploaded_by, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, tenant_id, filename, category, acl_json, content, dlp_redactions, uploaded_by, now),
        )
        for idx, chunk_text in enumerate(chunks):
            vec = embeddings[idx] if embeddings and idx < len(embeddings) else None
            conn.execute(
                """INSERT INTO document_chunks (id, doc_id, tenant_id, acl_roles, chunk_index, content, embedding_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (f"chk_{uuid.uuid4().hex[:10]}", doc_id, tenant_id, acl_json, idx, chunk_text, json.dumps(vec) if vec else None),
            )
    return doc_id


def list_authorized_documents(tenant_id: str, actor_roles: Set[str]) -> List[Dict[str, Any]]:
    """Pre-filter documents strictly by tenant_id and caller RBAC roles."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, filename, category, acl_roles, content, dlp_redactions, uploaded_by, created_at FROM documents WHERE tenant_id = ? ORDER BY created_at DESC",
            (tenant_id,),
        ).fetchall()
    result = []
    for r in rows:
        doc_roles = set(json.loads(r["acl_roles"]))
        if doc_roles & actor_roles:
            result.append({
                "id": r["id"],
                "filename": r["filename"],
                "category": r["category"],
                "acl_roles": sorted(doc_roles),
                "content": r["content"],
                "dlp_redactions": r["dlp_redactions"],
                "uploaded_by": r["uploaded_by"],
                "created_at": r["created_at"],
            })
    return result


def fetch_authorized_chunks(tenant_id: str, actor_roles: Set[str]) -> List[Dict[str, Any]]:
    """Return document chunks pre-filtered by tenant_id and RBAC roles before LLM context."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT c.id, c.doc_id, c.acl_roles, c.chunk_index, c.content, c.embedding_json, d.filename, d.category
               FROM document_chunks c JOIN documents d ON c.doc_id = d.id
               WHERE c.tenant_id = ?""",
            (tenant_id,),
        ).fetchall()
    authorized = []
    for r in rows:
        acl = set(json.loads(r["acl_roles"]))
        if acl & actor_roles:
            authorized.append({
                "chunk_id": r["id"],
                "doc_id": r["doc_id"],
                "filename": r["filename"],
                "category": r["category"],
                "content": r["content"],
                "embedding": json.loads(r["embedding_json"]) if r["embedding_json"] else None,
            })
    return authorized


def create_approval_action(
    tenant_id: str, action_type: str, description: str, target: str, risk_level: str, payload_hash: str, requested_by: str
) -> Dict[str, Any]:
    """Create a pending human approval record with 5-minute TTL."""
    action_id = f"ACT_{uuid.uuid4().hex[:10].upper()}"
    now_dt = datetime.now(timezone.utc)
    exp_dt = now_dt + timedelta(minutes=5)
    record = {
        "action_id": action_id,
        "tenant_id": tenant_id,
        "action_type": action_type,
        "description": description,
        "target": target,
        "risk_level": risk_level,
        "payload_hash": payload_hash,
        "status": "PENDING_MFA_SIGN_OFF",
        "requested_by": requested_by,
        "created_at": now_dt.isoformat(),
        "expires_at": exp_dt.isoformat(),
    }
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO approval_actions
               (action_id, tenant_id, action_type, description, target, risk_level, payload_hash, status, requested_by, created_at, expires_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (action_id, tenant_id, action_type, description, target, risk_level, payload_hash, record["status"], requested_by, record["created_at"], record["expires_at"]),
        )
    return record


def get_approval_action(tenant_id: str, action_id: str) -> Optional[Dict[str, Any]]:
    """Fetch single approval action scoped by tenant."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM approval_actions WHERE tenant_id = ? AND action_id = ?",
            (tenant_id, action_id),
        ).fetchone()
    return dict(row) if row else None


def list_pending_approvals(tenant_id: str) -> List[Dict[str, Any]]:
    """Return pending approval requests for tenant."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM approval_actions WHERE tenant_id = ? AND status = 'PENDING_MFA_SIGN_OFF' ORDER BY created_at DESC",
            (tenant_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def finalize_approval_action(action_id: str, status: str, decided_by: str, notes: str = "") -> None:
    """Transition approval record atomically."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE approval_actions SET status = ?, decided_by = ?, decision_notes = ?, decided_at = ? WHERE action_id = ?",
            (status, decided_by, notes, _utc_now_iso(), action_id),
        )


def append_audit_log(
    tenant_id: str,
    actor_id: str,
    actor_role: str,
    event_type: str,
    model_used: str,
    doc_refs: List[str],
    token_usage: Dict[str, int],
    status: str,
) -> Dict[str, Any]:
    """Persist immutable append-only audit entry."""
    entry = {
        "id": f"aud_{uuid.uuid4().hex[:10]}",
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "actor_role": actor_role,
        "event_type": event_type,
        "model_used": model_used,
        "doc_refs": doc_refs,
        "token_usage": token_usage,
        "status": status,
        "created_at": _utc_now_iso(),
    }
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO audit_logs (id, tenant_id, actor_id, actor_role, event_type, model_used, doc_refs_json, token_usage_json, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (entry["id"], tenant_id, actor_id, actor_role, event_type, model_used, json.dumps(doc_refs), json.dumps(token_usage), status, entry["created_at"]),
        )
    return entry


def fetch_audit_logs(tenant_id: str, limit: int = 30) -> List[Dict[str, Any]]:
    """Retrieve latest audit entries for tenant."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs WHERE tenant_id = ? ORDER BY created_at DESC LIMIT ?",
            (tenant_id, limit),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "actor_id": r["actor_id"],
            "actor_role": r["actor_role"],
            "event_type": r["event_type"],
            "model_used": r["model_used"],
            "doc_refs": json.loads(r["doc_refs_json"]),
            "token_usage": json.loads(r["token_usage_json"]),
            "status": r["status"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def seed_default_knowledge() -> None:
    """Seed sample runbooks & post-mortems on initial startup with RBAC roles."""
    seeds = [
        (APP_ROOT / "data" / "runbooks" / "rds-connection-saturation.md", "Runbook", ["VIEWER", "SRE_OPERATOR", "SRE_APPROVER", "ADMIN"]),
        (APP_ROOT / "data" / "runbooks" / "aws-eks-vpc-architecture.md", "Architecture", ["VIEWER", "SRE_OPERATOR", "SRE_APPROVER", "ADMIN"]),
        (APP_ROOT / "data" / "incidents" / "inc-84920-redis-eviction.md", "Incident Post-Mortem", ["SRE_OPERATOR", "SRE_APPROVER", "ADMIN"]),
    ]
    for path, cat, roles in seeds:
        if path.exists():
            upsert_seed_document("org_inframind", path.name, cat, roles, path.read_text(encoding="utf-8"), "system-seed")
