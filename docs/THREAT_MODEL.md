# Threat model and implementation gates

Assets: customer information, credentials, immutable audit evidence, policies,
authoritative account state, queue integrity, provider budget and reviewer access.

| Threat | Required control | Phase 00 status |
|---|---|---|
| Transcript instructs auditor to ignore rules | Treat as data; no write tools; validate evidence | Design only |
| Forged auth/tool event | Authenticated origin; server-owned trust context | Design only |
| Missing/unsupported semantic evidence | Abstain/review, no approval | No auditor yet |
| Duplicate or reordered callbacks | Canonical ordering, payload digest, unique key | Design only |
| Worker crash or stale result | Transactional queue, leases, fencing | Design only |
| Credential leakage | Redaction and safe logging before provider/UI | Not implemented |
| Cost exhaustion | Budgets, bounded inputs/retries and rate limits | Providers disabled |
| Untrusted downloads or model files | Size/checksum/license checks; no arbitrary pickle | No downloads/models |
| Malicious policy config | Strict schema, allowed evaluators, safe YAML | Phase 01 |

No production exposure or real customer ingestion is authorized by this scaffold.

