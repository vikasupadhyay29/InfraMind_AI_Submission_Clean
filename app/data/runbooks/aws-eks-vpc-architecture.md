# RUNBOOK: Enterprise AWS & Multi-Cloud Production Architecture Overview
## Environment: Production (us-east-1) & Google Cloud AI Control Plane

### 1. Edge & Ingress Tier
- **DNS & WAF**: Route 53 -> Application Load Balancer (TLS 1.3) + WAF rate limiting.
- **Ingress Controller**: Kubernetes `ingress-nginx` routing `/api/v1/payments/*` to `payment-api:3000` and `/api/v1/auth/*` to `auth-service:3001`.

### 2. Compute Tier (Amazon EKS v1.30)
- **Namespaces**: `payments` (critical), `identity` (`auth-service`), `monitoring`.
- **Scaling**: Horizontal Pod Autoscaler (HPA) scaling `payment-api` between 4 and 24 replicas at 70% CPU.
- **Deployments**: Triggered via GitOps webhooks with immutable container digests.

### 3. Stateful Data Tier
- **Primary RDBMS**: Amazon Aurora PostgreSQL v15.4 Multi-AZ (`max_connections = 500`, PgBouncer pooling on port 6432).
- **Session Cache**: ElastiCache Redis 7.x Cluster with mandatory TTL <= 300s on ephemeral lobby/session keys.

### 4. Security & Governance Boundaries
- **Read-Only Telemetry**: InfraMind AI connects via short-lived STS Workload Identity Federation (`iam:ReadOnly`) and Kubernetes Read-Only `ClusterRole`.
- **Restricted Operations**: Deployment rollbacks and SQL backend termination require explicit `SRE_APPROVER` role + MFA confirmation.
