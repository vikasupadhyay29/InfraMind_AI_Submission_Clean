# InfraMind AI — 90-Second Demo Video Script (Rubric-Aligned: 20%)
**Target Length:** 85–95 seconds (1080p OBS/Loom screen capture + clear voiceover)

---

### 0:00 – 0:15 | The Hook & Real Problem
- **Screen**: Open InfraMind AI dashboard (`http://127.0.0.1:3980`). Show active SEV-1 alert banner & Runbooks.
- **Voiceover**: *"Enterprise downtime costs $5,600 a minute, and on-call engineers burn 70% of MTTR digging through scattered runbooks, git diffs, and raw logs. Meet InfraMind AI—a voice-powered infrastructure knowledge and decision agent built on Google Gemini."*

### 0:15 – 0:40 | Voice / Text Triage & Grounded Incident RCA (`gemini-4-neon`)
- **Screen**: Click **"Analyze Production Incident Logs"** (or speak into Microphone via `/api/v1/agent/voice`).
- **Voiceover**: *"We trigger triage on a simulated Kubernetes SEV-1 checkout outage. Our DLP scrubber automatically redacts secrets before Vertex AI / Gemini 4 Neon correlates the PostgreSQL pool exhaustion logs with git commit `4f981ab`, citing our exact RDS connection saturation runbook."*

### 0:40 – 0:65 | Security Deep-Dive: RBAC Isolation + DLP (`OWASP LLM01/02/08`)
- **Screen**: Switch **RBAC Role** dropdown from `SRE_APPROVER` to `VIEWER` -> show `inc-84920-redis-eviction.md` disappear immediately from Authorized Knowledge Lake. Switch back & show `secret-test` redaction.
- **Voiceover**: *"Enterprise AI fails without zero-trust guardrails. Switching roles to Viewer filters restricted post-mortems strictly inside our SQL ACL layer before any chunk ever reaches Gemini."*

### 0:65 – 0:90 | 2-Phase Cryptographic Human Gatekeeper + Audit Trail
- **Screen**: Highlight staged `ROLLBACK_DEPLOYMENT` card -> enter MFA code `482917` -> click **Approve + MFA** -> point to persistent SQLite append-only Audit Trail at bottom.
- **Voiceover**: *"InfraMind AI is read-only by default. AI never mutates production directly—sensitive rollbacks pause at our 2-phase MFA Human Gatekeeper with an immutable audit trail. Thank you!"*
