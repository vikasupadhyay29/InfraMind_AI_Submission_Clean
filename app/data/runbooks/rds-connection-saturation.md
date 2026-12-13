# RUNBOOK: RDS PostgreSQL Database Connection Saturation (SEV-1)
## Service: Payments & Core Auth Database (Postgres v15.4)

### Symptoms:
- Application pods throw \`FATAL: remaining connection slots are reserved for non-replication superuser connections\`.
- HTTP 500 & 502 Bad Gateway spike across payment-gateway microservices.
- RDS CloudWatch metric \`DatabaseConnections\` exceeds 95% of \`max_connections\` (threshold: 450/500).

### Root Causes:
1. Connection pool leakage in Node.js/Python microservices without active pool reclamation.
2. Long-running analytical query blocking row-level locks on transaction tables.
3. Sudden traffic surge without PgBouncer multiplexing enabled.

### Triage & Diagnostic Steps:
1. Verify active connection count:
   \`SELECT count(*), state FROM pg_stat_activity GROUP BY state;\`
2. Identify blocking or stuck queries older than 2 minutes:
   \`SELECT pid, now() - pg_stat_activity.query_start AS duration, query, state FROM pg_stat_activity WHERE (now() - pg_stat_activity.query_start) > interval '2 minutes' AND state != 'idle';\`

### Approved Remediation Playbook:
1. Terminate long-running non-critical lock transactions:
   \`SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE duration > interval '5 minutes' AND state = 'active';\`
2. Enable PgBouncer connection multiplexing on port 6432.
3. Scale up replica read traffic to reduce master node load.
4. If connection leakage persists from a misconfigured deployment, trigger immediate rolling restart of the culprit microservice pods after human approval.
