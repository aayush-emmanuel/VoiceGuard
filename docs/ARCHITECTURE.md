# Architecture — implemented release candidate

The canonical specification remains ../plan.md. Implemented modules include canonical dataclass contracts, deterministic/reference checks, JSON TF-IDF inference, FastAPI, psycopg PostgreSQL storage, a separate worker, and a vanilla HTML/CSS/JavaScript UI.

## Boundaries

1. API validates bounded canonical calls. Authentication identifies data provenance;
   caller-provided `trusted: true` is never accepted as evidence.
2. In one PostgreSQL transaction, insert normalized call, immutable policy/context
   snapshot and job; only then return HTTP 202.
3. Workers claim using SKIP LOCKED, expiring leases and unique fencing tokens.
   Inference occurs outside claim transactions; stale completion is rejected.
4. Domain library evaluates deterministic rules independently of API/database.
   A local classifier contributes evidence-backed semantic findings or abstains.
5. Decision merge: violation first, unresolved mandatory checks second, PASS only
   with complete applicable coverage. No coverage is not certification.
6. Persist original audit separately from human review. API returns redacted evidence.

Logical identity: source, call_id, revision, policy_snapshot_hash, model_hash. Compare canonical
payload hashes on replay; conflicting duplicates are errors, not overwrites.
At-least-once computation with idempotent persistence, not exactly-once execution.

## Trust and data

Speech proves only that someone said something. Trusted financial records must bind
customer, account, action, amount, currency, validity and source. Auth, consent,
contact preferences and lifecycle are independent state dimensions. Missing facts
must cause review rather than assumptions. Monetary values use integer minor units.

## Stack and scale

Use a modular monolith + worker + PostgreSQL. Avoid Kafka/Redis/Kubernetes until
measurements justify them. 100,000/day averages ~1.157 calls/s over 24h or ~2.78/s
over a hypothetical 10h window. A 3x burst is ~8.33/s; these are estimates only.
Measure full-pipeline throughput separately from engine-only speed.

Actual stack: FastAPI/Pydantic for API bodies, standard-library domain contracts,
psycopg with an idempotent SQL migration, and scikit-learn training exported to
JSON for standard-library inference. The UI requires no Node build.

See adr/0001-offline-foundation.md for the actual initial implementation decision.

