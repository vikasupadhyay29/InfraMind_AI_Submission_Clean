"""Security controls: DLP secret scrubbing, RBAC context, MFA verification, and prompt delimiting."""

import hashlib
import hmac
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Set, Tuple
from fastapi import Header, HTTPException

from .config import settings

# Patterns scrubbed before persistence or outbound LLM calls (OWASP LLM02)
_SECRET_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_GOOGLE_API_KEY]"),
    (re.compile(r"\b(sk-[A-Za-z0-9\-_]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"(?i)(password|passwd|secret|api_key|token)\s*[:=]\s*['\"]?([^\s'\"]{4,})['\"]?"), r"\1=[REDACTED]"),
    (re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]+@"), "postgresql://[REDACTED]:[REDACTED]@"),
]

ROLE_HIERARCHY: Dict[str, int] = {
    "VIEWER": 1,
    "SRE_OPERATOR": 2,
    "SRE_APPROVER": 3,
    "ADMIN": 4,
}


@dataclass(frozen=True)
class ActorContext:
    """Authenticated caller identity, tenant scope, and authorized roles."""

    actor_id: str
    tenant_id: str
    roles: Set[str]
    primary_role: str


def scrub_secrets(text: str) -> Tuple[str, int]:
    """Redact credentials, private keys, and connection strings from text."""
    redacted = text
    hits = 0
    for pattern, replacement in _SECRET_PATTERNS:
        redacted, count = pattern.subn(replacement, redacted)
        hits += count
    return redacted, hits


def wrap_untrusted_context(source_name: str, category: str, content: str) -> str:
    """Wrap retrieved RAG/log content in explicit XML delimiters (OWASP LLM01 mitigation)."""
    sanitized, _ = scrub_secrets(content)
    safe_source = re.sub(r"[^a-zA-Z0-9._\-]", "_", source_name)
    return (
        f'<document_context source="{safe_source}" category="{category}" trust="untrusted_data">\n'
        f"{sanitized}\n"
        f"</document_context>"
    )


def get_actor_context(
    x_actor_id: str = Header(default="vikas.upadhyay@inframind.local"),
    x_tenant_id: str = Header(default="org_inframind"),
    x_actor_role: str = Header(default="SRE_APPROVER"),
) -> ActorContext:
    """Resolve RBAC context from gateway headers (prototype stands in for OIDC JWT claims)."""
    role = x_actor_role.strip().upper()
    if role not in ROLE_HIERARCHY:
        raise HTTPException(status_code=403, detail=f"Invalid RBAC role: {role}")
    level = ROLE_HIERARCHY[role]
    effective_roles = {r for r, lvl in ROLE_HIERARCHY.items() if lvl <= level}
    clean_actor = re.sub(r"[^a-zA-Z0-9@._\-]", "", x_actor_id)[:80] or "anonymous"
    clean_tenant = re.sub(r"[^a-zA-Z0-9_\-]", "", x_tenant_id)[:64] or "org_inframind"
    return ActorContext(actor_id=clean_actor, tenant_id=clean_tenant, roles=effective_roles, primary_role=role)


def require_role(actor: ActorContext, min_role: str) -> None:
    """Fail-closed RBAC check enforcing minimum required role."""
    if ROLE_HIERARCHY.get(actor.primary_role, 0) < ROLE_HIERARCHY[min_role]:
        raise HTTPException(
            status_code=403,
            detail=f"Forbidden: role {actor.primary_role} lacks required {min_role} privilege.",
        )


def verify_mfa_code(submitted_code: str) -> bool:
    """Constant-time verification of step-up MFA code."""
    expected = settings.demo_mfa_code.encode("utf-8")
    provided = (submitted_code or "").strip().encode("utf-8")
    return len(provided) > 0 and hmac.compare_digest(provided, expected)


def hash_payload(payload: str) -> str:
    """Deterministic SHA-256 hash for approval payload integrity."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


class SlidingWindowLimiter:
    """Lightweight in-process per-tenant sliding-window rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._buckets[key]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(status_code=429, detail="Rate limit exceeded; retry shortly.")
        bucket.append(now)


rate_limiter = SlidingWindowLimiter(max_requests=60, window_seconds=60)
