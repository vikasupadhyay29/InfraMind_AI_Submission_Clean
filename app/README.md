# InfraMind AI — Working Prototype (`hackathon-submission/app`)

**Build with Google Gemini – Shape What's Next Hackathon (YourStory × Google Cloud × Hack2skill)**  
**Team:** Team InfraMind | **Team Leader:** Vikas Upadhyay

---

## Architecture & Security Controls Implemented
- **Unified Python 3.12 + FastAPI v0.162 Modular Monolith** (`backend/`).
- **Versioned Gemini ModelRouter (`models_registry.yaml` + `google-genai` SDK v2.28)**:
  - `gemini-3.8-flash` — Grounded RAG Q&A (`general_rag`)
  - `gemini-4-neon` — SEV-1 Incident Root-Cause Analysis (`incident_rca`)
  - `gemini-3.8-live` — Real-Time Voice Dialogue WebSocket (`/api/v1/agent/voice`)
  - `gemini-embedding-001` — Semantic vector indexing (when `GEMINI_API_KEY` or Vertex AI configured)
  - Automatic `ModelCircuitBreaker` + deterministic sandbox fallback when running offline without API keys.
- **Persistent SQLite Data Plane (`backend/db.py`)**: Stores documents, chunks/vectors, approval state machine (`PENDING_MFA_SIGN_OFF` -> `DISPATCHED_DRY_RUN`), and append-only audit logs.
- **Verified OWASP Controls (`backend/security.py`, `backend/rag.py`, `public/index.html`)**:
  - Pre-retrieval SQL RBAC/ACL isolation (`VIEWER` vs `SRE_OPERATOR` vs `SRE_APPROVER`).
  - DLP secret/credential redaction prior to storage and outbound prompts (`LLM02`).
  - `<document_context>` untrusted delimiters (`LLM01`).
  - ReDoS-safe lexical scoring + vector cosine search (`LLM08`).
  - Fail-closed 2-phase Human Gatekeeper (`404` on unknown `action_id`, `403` on missing `SRE_APPROVER` role or bad MFA, `409` on replay/expired TTL) (`LLM06`).
  - `DOMPurify` XSS sanitization + `nosniff` / `DENY` security headers.

---

## Local Setup & Run

```powershell
# 1. Configure environment (optional for live Gemini inference)
Copy-Item .env.example .env

# 2. Install dependencies (if not already present)
pip install -r requirements.txt

# 3. Start FastAPI server
uvicorn backend.main:app --host 127.0.0.1 --port 3980

# 4. Open Dashboard
# http://127.0.0.1:3980
```

## Automated Security & Integration Tests

```powershell
pytest tests/test_inframind.py -v
```

## Google Cloud Run Container Deploy

```bash
docker build -t inframind-ai .
gcloud run deploy inframind-ai --source . --region us-central1 --allow-unauthenticated
```
*(Set `USE_VERTEX_AI=true`, `GOOGLE_CLOUD_PROJECT`, and `GEMINI_API_KEY` via Cloud Secret Manager in production.)*
