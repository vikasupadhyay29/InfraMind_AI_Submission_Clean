# INCIDENT POST-MORTEM: INC-84920 - Redis Cluster Cache Eviction Storm
**Severity**: SEV-2
**Impacted Services**: User Session Service, Game Matchmaking, WebSocket Gateway
**Duration**: 24 minutes (MTTR: 18 minutes)
**Date**: November 14, 2026

### Executive Summary:
At 14:22 UTC, the primary Redis cache node experienced memory exhaustion (exceeding maxmemory 8GB), triggering an aggressive volatile-lru eviction storm. 14,000 active user sessions were invalidated simultaneously, causing a 900% read surge against the primary PostgreSQL database and generating 504 Gateway Timeouts.

### Root Cause:
A misconfigured TTL of 0 (infinite lifetime) was introduced in PR #402 for temporary game lobby states, exhausting memory within 72 hours of deployment.

### Resolution:
1. Flushed orphaned game lobby keys matching \`lobby:temp:*\`.
2. Patched TTL policy to 300 seconds.
3. Rescaled Redis node type from \`cache.m6g.large\` to \`cache.m6g.xlarge\`.

### Permanent Preventive Actions:
- Enforce mandatory linting rule rejecting Redis write calls lacking explicit TTL parameters.
- Add Prometheus alert firing when Redis memory utilization exceeds 80%.
