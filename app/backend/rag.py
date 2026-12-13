"""Tenant-isolated hybrid RAG: semantic vector similarity + ReDoS-safe lexical scoring."""

import math
import re
from typing import Any, Dict, List, Optional

from . import db
from .gemini_client import embed_text
from .security import ActorContext, scrub_secrets

_TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


def chunk_text(text: str, max_chars: int = 900, overlap: int = 120) -> List[str]:
    """Split document text cleanly into bounded overlapping chunks."""
    clean = text.strip()
    if len(clean) <= max_chars:
        return [clean] if clean else []
    chunks: List[str] = []
    start = 0
    while start < len(clean):
        end = min(start + max_chars, len(clean))
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _lexical_score(query_tokens: List[str], doc_text: str) -> float:
    """Safe exact/substring frequency scoring without dynamic user-controlled regex compilation."""
    if not query_tokens:
        return 0.0
    lower_doc = doc_text.lower()
    words = _TOKEN_RE.findall(lower_doc)
    word_counts: Dict[str, int] = {}
    for w in words:
        word_counts[w] = word_counts.get(w, 0) + 1

    score = 0.0
    for qt in set(query_tokens):
        if qt in word_counts:
            score += min(word_counts[qt], 5) * 1.5
        elif qt in lower_doc:
            score += 0.5
    return score


def ingest_document(
    actor: ActorContext, filename: str, category: str, raw_content: str, acl_roles: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Scrub secrets, chunk text, generate embeddings, and persist with ACL roles."""
    safe_name = re.sub(r"[^a-zA-Z0-9._\-]", "_", filename)[:120] or "untitled.md"
    clean_content, redactions = scrub_secrets(raw_content)
    roles = acl_roles or ["SRE_OPERATOR", "SRE_APPROVER", "ADMIN"]
    chunks = chunk_text(clean_content)
    embeddings = [embed_text(ch) for ch in chunks]
    doc_id = db.insert_document(
        tenant_id=actor.tenant_id,
        filename=safe_name,
        category=category,
        acl_roles=roles,
        content=clean_content,
        dlp_redactions=redactions,
        uploaded_by=actor.actor_id,
        chunks=chunks,
        embeddings=embeddings,
    )
    return {
        "id": doc_id,
        "filename": safe_name,
        "category": category,
        "acl_roles": sorted(set(roles)),
        "chunks_indexed": len(chunks),
        "dlp_redactions": redactions,
    }


def search_authorized_knowledge(actor: ActorContext, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """Pre-filter by tenant_id and actor RBAC roles, then rank by hybrid vector + lexical score."""
    chunks = db.fetch_authorized_chunks(actor.tenant_id, actor.roles)
    if not chunks:
        return []

    q_tokens = _TOKEN_RE.findall(query.lower())
    has_vectors = any(ch["embedding"] is not None for ch in chunks)
    q_vec = embed_text(query) if has_vectors else None

    scored_by_doc: Dict[str, Dict[str, Any]] = {}
    for ch in chunks:
        lex = _lexical_score(q_tokens, f"{ch['filename']} {ch['category']} {ch['content']}")
        vec = _cosine_similarity(q_vec, ch["embedding"]) * 10.0 if (q_vec and ch["embedding"]) else 0.0
        total = round(lex + vec, 3)
        if total <= 0:
            continue
        existing = scored_by_doc.get(ch["doc_id"])
        if existing is None or total > existing["score"]:
            scored_by_doc[ch["doc_id"]] = {
                "doc_id": ch["doc_id"],
                "filename": ch["filename"],
                "category": ch["category"],
                "content": ch["content"],
                "score": total,
            }

    ranked = sorted(scored_by_doc.values(), key=lambda x: x["score"], reverse=True)
    return ranked[:top_k]
