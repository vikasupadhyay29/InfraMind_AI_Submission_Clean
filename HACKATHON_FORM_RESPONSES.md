# HACKATHON ONLINE SUBMISSION RESPONSES
## Build with Google Gemini – Shape What's Next Hackathon (Hack2skill × YourStory × Google Cloud)

---

### Challenge Selected
`Voice-Powered Enterprise Knowledge & Decision Agent`

### Project Title
`InfraMind AI — Voice-Powered Enterprise Knowledge & Decision Agent`

---

### 1. What is your idea about? (Explain your solution) *
**Character Count:** Checked dynamically via script (Limit: 1024)

```text
InfraMind AI is a voice-powered enterprise infrastructure knowledge and decision agent built on Google Cloud Vertex AI and Gemini. It unifies fragmented runbooks, architecture diagrams, CI/CD logs, and incident post-mortems into a single conversational operational copilot for DevOps and SRE teams.

Using Gemini 3.8 Live for bidirectional voice dialogue and Gemini 4 Neon / 3.8 Flash for 1M-token reasoning behind a versioned Model Router, engineers diagnose root causes, explore cloud topologies, and query runbooks hands-free with verifiable citations. Semantic plus lexical hybrid search runs on Cloud SQL PostgreSQL 17 with pgvector and Row-Level Security so users only retrieve documents matching their RBAC permissions.

Crucially, InfraMind AI enforces a read-only-by-default architecture: AI outputs can recommend rollbacks or runbook steps, but sensitive remediations pause at a 2-phase human approval gatekeeper with MFA and immutable audit logging.
```

---

### 2. What problem are you trying to solve? *
**Character Count:** Checked dynamically via script (Limit: 1024)

```text
Enterprise IT downtime costs over $5,600 per minute, and on-call engineers lose up to 70% of Mean Time to Resolution (MTTR) searching fractured knowledge silos across stale wikis, scattered Git commits, architecture diagrams, and raw telemetry logs.

During high-stress SEV-1 incidents, DevOps, SRE, and IT operations teams suffer severe cognitive overload switching between monitoring dashboards, CLI terminals, and incident threads. Junior on-call engineers often lack architectural context, risking slow escalation or error-prone manual fixes.

Existing monitoring and APM platforms only display passive charts; they cannot converse naturally by voice, reason simultaneously across deployment diffs and multi-page runbooks, or enforce tenant-isolated operational guardrails. Organizations need an auditable, zero-trust voice decision agent that turns raw infrastructure knowledge into safe, grounded engineering guidance within seconds.
```

---

### 3. Technology Stack Being Used *
**Character Count:** Checked dynamically via script (Limit: 1024)

```text
- Google Gemini & Vertex AI (google-genai SDK): Gemini 3.8 Live (BiDi voice), Gemini 4 Neon (RCA & agent orchestration), Gemini 4 Argon (security audits), Gemini 4 Hydrogen (code/CI diffs), Gemini 3.8 Flash (RAG synthesis), Gemini 3.5 Flash-Lite (classification/PII tagging), gemini-embedding-001 & gemini-embedding-2 (text & diagram vectors).
- Backend & Orchestration: Python 3.12, FastAPI v0.165 modular monolith, Pydantic v2, WebSockets, circuit breakers & versioned ModelRouter (current MVP demo runs on Node.js HTTP :3980).
- Frontend & Voice UI: Next.js 16 (TypeScript), React, Tailwind CSS, DOMPurify, AudioWorklet PCM16 streaming (MVP prototype uses Tailwind + Web Speech API).
- Data & Messaging: Cloud SQL PostgreSQL 17 HA + pgvector 0.8.7 (HNSW + GIN + RLS), Memorystore Redis, Cloud Storage, Pub/Sub + Cloud Tasks.
- Security & Cloud Hosting: Google Cloud Run, Cloud Armor WAF, OIDC + RBAC + MFA, Secret Manager, Cloud KMS, Cloud Audit Logs, Terraform, OpenTelemetry.
```

---

### 4. Impact of Your Solution *
**Character Count:** Checked dynamically via script (Limit: 1024)

```text
InfraMind AI creates measurable operational, financial, and reliability value for cloud engineering and SRE organizations:

1. Faster Incident Triage (Target >=60% MTTR Reduction): Compresses root-cause discovery from ~45 minutes to under 15 minutes by correlating crash logs, deployment commits, and historical runbooks through natural voice.
2. Democratized Institutional Memory: Empowers junior on-call engineers to inspect cloud dependencies, failure blast radiuses, and verified recovery playbooks without waking senior architects at 3 AM.
3. Zero-Trust Operational Safety: Read-only cloud connectors, Cloud DLP secret scrubbing, SQL Row-Level Security, and mandatory human MFA approvals eliminate autonomous destructive AI changes.
4. Significant Cost Efficiency: Consolidating telemetry RAG into Cloud SQL pgvector and tiered Gemini 3.8/4 routing keeps Initial Production runtime lean (~$310-$490/mo est.) while protecting enterprises against multi-thousand-dollar per-minute outage losses.
```

---

### 5. Upload Your Idea Submission Deck *
- **File to Upload:** `d:\Vikas-Personal\v---personal\hackathon-submission\InfraMind_AI_Submission.pdf`
- **Format & Size:** PDF (`0.84 MB` — well under the `5 MB` limit)

### 6. Should This Attempt of Your Submission Be Taken Forward for Evaluation? *
- **Selection:** `Yes`

### Team Metadata
- **Team Name:** `Team InfraMind`
- **Team Leader Name:** `Vikas Upadhyay`
