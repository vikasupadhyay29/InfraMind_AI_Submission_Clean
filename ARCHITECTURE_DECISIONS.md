# ARCHITECTURE DECISIONS (ADR)
## Project: InfraMind AI

### ADR-001: Read-Only-by-Default Architecture with Cryptographic Human Gatekeeper
- **Status**: Accepted
- **Context**: Autonomous AI agents executing write/remediation actions directly against enterprise cloud environments present catastrophic reliability and security risks.
- **Decision**: All initial integrations with Kubernetes, AWS, and GCP operate strictly in read-only telemetry mode. Any remediative proposal (pod restart, deployment rollback, IP blocking) generates a structured \`actionRequired\` object requiring explicit out-of-band engineer sign-off before dispatch.

### ADR-002: Hybrid Semantic RAG + Multimodal Long-Context
- **Status**: Accepted
- **Context**: Infrastructure documentation consists of both unstructured text (Markdown runbooks, post-mortems) and visual representations (AWS/GCP network diagrams, topology screenshots).
- **Decision**: Ingest text into Vertex AI Search / Vector Search while leveraging Gemini's native multimodal capabilities to analyze architecture diagram images and trace multi-megabyte log files up to 1M+ tokens.

### ADR-003: Backend-Only Gemini API Gateway with Serverless Hosting
- **Status**: Accepted
- **Context**: Exposing Gemini API keys or Vertex AI access tokens to client-side browsers violates enterprise security standards.
- **Decision**: All generative reasoning, tool orchestration, and knowledge retrieval execute behind an asynchronous backend gateway (Python FastAPI / Node.js) containerized on Google Cloud Run.
