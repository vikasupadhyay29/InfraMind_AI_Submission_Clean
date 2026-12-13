# InfraMind AI: Voice-Powered Enterprise Knowledge & Decision Agent
> **Build with Google Gemini – Shape What's Next Hackathon (YourStory × Google Cloud × Hack2skill)**  
> **Team:** Team InfraMind | **Team Leader:** Vikas Upadhyay  
> **Repository:** https://github.com/vikasupadhyay29/InfraMind_AI_Submission_Clean

---

## 🎯 Executive Overview
**InfraMind AI** unifies fragmented enterprise runbooks, architectural topologies, CI/CD logs, and incident post-mortems into a voice-enabled knowledge and decision agent powered by **Google Gemini** (`google-genai` SDK) and **Google Cloud**.

---

## ⚡ Quick Start: Running the Prototype (`app/`)

```powershell
cd app

# 1. Optional: configure GEMINI_API_KEY or Vertex AI for live inference
Copy-Item .env.example .env

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Start FastAPI server
uvicorn backend.main:app --host 127.0.0.1 --port 3980

# 4. Open Dashboard: http://127.0.0.1:3980
# 5. Run security & integration suite:
pytest tests/test_inframind.py -v
```

---

## 🏆 Implemented Prototype Capabilities
1. **Versioned Gemini ModelRouter (`models_registry.yaml`):** Routes `general_rag` -> `gemini-3.8-flash`, `incident_rca` -> `gemini-4-neon`, `voice_live` -> `gemini-3.8-live`, and `text_embedding` -> `gemini-embedding-001` with circuit breakers + sandbox fallback.
2. **Pre-Retrieval SQL RBAC & Hybrid RAG (`backend/rag.py`, `backend/db.py`):** SQLite persistence with `VIEWER` vs `SRE_OPERATOR` vs `SRE_APPROVER` document ACL enforcement and ReDoS-safe hybrid search.
3. **Zero-Trust Security Controls (`backend/security.py`):** DLP secret/credential redaction (`OWASP LLM02`), `<document_context>` untrusted delimiters (`LLM01`), `DOMPurify` XSS defense, and security headers.
4. **2-Phase MFA Human Approval Gatekeeper (`backend/main.py`):** Fail-closed state machine (`404` invalid ID, `403` insufficient role or bad MFA, `409` replay/expired) + append-only audit trail (`LLM06`).

---

## 📁 Directory Structure
- `app/`: Unified Python 3.12 FastAPI + `google-genai` backend, hardened 5-tab UI (`public/index.html`), `Dockerfile`, `.env.example`, `pytest` suite (`7 passed`).
- `InfraMind_AI_Submission.pdf`: Official 12-slide submission deck (`1.06 MB` < `5 MB`).
- `diagrams/`: 5 target architecture diagrams (`01_system_context.png` – `05_ha_dr_deployment.png`).
- `wireframes/`: 5 enterprise UI wireframe screens (`01` – `05`).
- `demo/`: Playwright + FFmpeg demo video builder scripts (`build_screen_only.py`, `build_demo_video.py`).
- `HACKATHON_FORM_RESPONSES.md`: Validated (`<=1024` chars) portal responses.
- `DEMO_VIDEO_SCRIPT.md` & `LINKEDIN_POST_TEMPLATE.md`: 90-second demo script & `#BuildwithGemini` UGC template.
- `SOLUTION_ARCHITECTURE.md`, `ARCHITECTURE_DECISIONS.md`, `PROJECT_STATUS.md`, `KNOWN_ISSUES.md`, `MODEL_HANDOFF.md`.
