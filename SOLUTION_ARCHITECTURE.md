# SOLUTION ARCHITECTURE: InfraMind AI
## Target 7-Tier Enterprise Reliability & Security Topology (Audited Nov/Dec 2026)

```
+-----------------------------------------------------------------------------------+
|                        TIER 1: PRESENTATION & VOICE UI                            |
|   Next.js 16 (TypeScript) | Dashboard & Chat | AudioWorklet PCM16 | DOMPurify+CSP |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                        TIER 2: API & EDGE GATEWAY                                 |
|    Global Load Balancer (TLS 1.3) | Cloud Armor WAF | Redis Rate Limit | /api/v1  |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                      TIER 3: IDENTITY & SECURITY                                  |
|    Google Identity Platform (OIDC/OAuth2) | RBAC + MFA | Tenant Context | WIF     |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                    TIER 4: APPLICATION & AI AGENT ORCHESTRATOR                    |
|  FastAPI v0.165 Modular Monolith (Cloud Run) | ModelRouter | 2-Phase MFA Gate     |
+--------------------+--------------------+--------------------+--------------------+
                     |                    |                    |
                     v                    v                    v
+-------------------------+ +-------------------------+ +-------------------------+
| TIER 5: GEMINI & RAG    | | TIER 5b: INTEGRATIONS   | | TIER 6: DATA & ASYNC    |
| Vertex AI (`google-genai| | Read-Only Connectors:   | | Cloud SQL PG17+pgvector |
| 4-Neon, 3.8-Flash/Live  | | AWS RO, K8s RO, GitHub  | | Memorystore Redis 7.x   |
| gemini-embedding-001/-2 | | Cloud DLP Scrubbing     | | GCS (CMEK) + Pub/Sub    |
+-------------------------+ +-------------------------+ +-------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                    TIER 7: INFRASTRUCTURE & OPERATIONS                            |
|  Terraform IaC | Cloud Build + Binary Auth | OpenTelemetry | Cloud Audit + DR     |
+-----------------------------------------------------------------------------------+
```

### Implemented Prototype Mapping (`hackathon-submission/app/`)
- **Backend:** Unified FastAPI `backend/main.py` with `models_registry.yaml` (`gemini-3.8-flash`, `gemini-4-neon`, `gemini-3.8-live`, `gemini-embedding-001`) and `ModelCircuitBreaker`.
- **Data & Audit:** SQLite persistence (`backend/db.py`) with RBAC document ACL pre-filtering, 2-phase MFA gatekeeper, and append-only audit logs.
- **Full Audit & Diagrams:** See `hackathon-submission/diagrams/` and `final-architecture-review/Enterprise_Architecture_Final.pdf`.
