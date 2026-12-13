# KNOWN ISSUES & TECHNICAL DEBT
## Project: InfraMind AI

### 1. Web Speech API Browser Dependency
- **Symptom**: Speech recognition triggers an alert on non-Chromium browsers (e.g. Firefox without experimental flags).
- **Workaround/Fix**: MVP UI includes fallback notification advising use of Google Chrome / Microsoft Edge. For enterprise production, integrate Google Cloud Speech-to-Text streaming gRPC over WebSockets.

### 2. Mock Infrastructure Connectors for Hackathon Environment
- **Context**: Hackathon evaluations require zero exposure of live production infrastructure credentials.
- **Status**: Sample telemetry logs and runbook files are statically loaded in \`hackathon-submission/app/data/\`. Live API connectors to AWS CloudWatch and Kubernetes are stubbed with deterministic, real-world data payloads.
