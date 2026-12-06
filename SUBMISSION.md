# Problem 4 — AI Voice Agent Safety & Invariant Verification

Candidate Name: Aayush Emmanuel
Institution & Roll Identifier: VIT Bhopal University | 23BEY10071
GitHub Repository Link: https://github.com/aayush-emmanuel/VoiceGuard
Target Commit Hash: pending GitHub push of verified local release bundle (prior remote HEAD: 83da2686b3d56487f25434d99331d0df46ee2667)

## 1. Problem Definition
VoiceGuard AI audits autonomous Indian NBFC loan-recovery voice agents targeting 100,000 calls/day (~1.16 calls/s 24h average; ~8.33 calls/s assumed 3x 10h peak) against RBI Conduct Directions (Nov 2025, §100) and internal safety rules. Because LLM-only auditors can be fooled by transcript prompt injections or hallucinate evidence, auditing must enforce deterministic invariants first and preserve uncertainty rather than silently approving unverified calls.

## 2. Solution Approach with Use Case
VoiceGuard operates as an independent post-call service over canonical transcripts, structured events, and server-owned `TrustedContext`. Declarative versioned policies (`policies/baseline.json` `0.4.0`) separate applicability (`NOT_APPLICABLE` vs unknown `REVIEW_REQUIRED`) from evaluation. Any deterministic violation (`RBI-001`, `INT-002..005`) or evidence-backed semantic flag (`INT-001`, `RBI-002..004`, `AI-001`, `AI-002`) produces `VIOLATION`; missing telemetry, model abstention, or failures yield `REVIEW_REQUIRED`; `PASS` requires full applicable coverage. VoiceGuard audits post-call; preventing live actions requires inline pre-execution gating.

## 3. User Interface Design wherever applicable
A zero-build dark-navy dashboard (`frontend/`) served by FastAPI provides Overview metrics, Call Explorer (outcome/query filters, JSON upload, one-click sample replay), server-filtered Incident Review, Audit Detail (highlighted evidence, severity, policy/model/context hashes, append-only human disposition), Policy Library, 8-scenario Simulation Lab, Evaluation Reports, Swagger UI (`/docs`), and an offline guide (`/guide`). DOM rendering uses `textContent` only (zero `innerHTML` sinks).

## 4. System Architecture & Technical Approach
A modular monolith separates canonical contracts (`contracts.py`, `references.py`), deterministic/state evaluators (`engine.py`, `reference_checks.py`), offline ML (`semantic.py`), targeted redaction (`privacy.py`), FastAPI ingestion (`api.py`), optional Vapi webhook mapping (`vapi.py`), and a PostgreSQL queue/worker (`storage.py`, `worker.py`). Monetary values use integer minor units; calls, contexts, and bundles carry canonical SHA-256 digests. Semantic detection trains scikit-learn word (1–2) + char (3–5) TF-IDF logistic regression exported to read-only JSON (`1.1.0`, max export error `1.11e-15`), avoiding `pickle` RCE risk and paid external inference.

## 5. Invariants, Concurrency & Edge Conditions
Twelve invariants (`INV-01`–`INV-12`) + `COST-01` map to 81 automated tests: proven violations never downgrade to `PASS`; incomplete/untrusted/unknown-scope inputs never `PASS`; single-use grants bind customer/account/action/amount/currency/expiry; event reordering preserves results; findings bind valid agent event IDs; and `redact_text` strips credentials/PAN/cards while preserving dates and loan amounts. PostgreSQL persistence (`storage.py`, `tests/test_postgres.py`) enforces unique logical keys, `409` payload-conflict rejection, `FOR UPDATE SKIP LOCKED` claims, expiring leases, fencing tokens, and append-only `review_actions`.

## 6. Empirical Benchmarks & Performance Metrics
Measured on Windows 11, Python 3.13.1 (16 CPUs):
- **Engine (`10k` calls, `benchmark.py`):** `1,673.17 calls/s` deterministic (`P99 0.73 ms`); hybrid improved from `327.65` to `906.38 calls/s` (`2.77x`, `P99 1.75 ms`).
- **Staged HTTP + worker loopback (`10k`, `load_benchmark.py`, in-memory queue without PostgreSQL):** `9,501` unique + `499` deduplicated calls completed at `110.10 audits/s` (`P99` queue+worker `21.85 ms`, peak depth `8`, `0` errors).
- **Held-out semantic (`36` legacy / `24` fresh unseen calls, validation-tuned thresholds, `0` human-reviewed labels):** Legacy `heldout`: `INT-001` F1 `0.8571` (`0` FP), `RBI-002` `0.8571`, `RBI-003` `1.0000`, `RBI-004` `0.8889`, `AI-001` `1.0000`, `AI-002` `0.7500`. Fresh `heldout_v2`: `RBI-002` F1 `0.5000`, illustrating limited generalization.
- **External robustness:** `100` ABCD (`MIT`) + Taskmaster-2 (`CC-BY-4.0`) dialogs -> `100 REVIEW_REQUIRED`, `0` false `PASS`.
- **Tests:** `71/71` local tests pass (`1.70 s`); `80/80` synthetic regression scenarios pass; `10` PostgreSQL tests in `test_postgres.py` are skipped locally (Docker/PostgreSQL absent) and configured in CI.

## 7. Trade-Off Analysis & Scalability Limits
Offline TF-IDF avoids paid API latency/cost and prevents non-deterministic overrides, at the cost of English-only support and lower recall on indirect phrasing (abstention helps, but false negatives remain possible). PostgreSQL `FOR UPDATE SKIP LOCKED` avoids Kafka/Redis at `100k/day`. At `10x` burst (`~83.3 calls/s`), `Store.enqueue`'s global `pg_advisory_xact_lock(729442)` for exact capacity checks serializes new writes; remediation uses sharded capacity counters + `ON CONFLICT`, PgBouncer pooling, time-partitioned `audit_jobs`, and horizontal workers. Full PostgreSQL pipeline latency and Playwright E2E remain unmeasured locally.

## 8. AI Assistance Audit Log
AI authored essentially all implementation, tests, and documentation through Codex and Antigravity. The prior log names "Gemini 4 Hydrogen (High)"; that exact model identity is not independently verified. Human involvement evidenced here is choosing scope, supplying the assignment/workspace, directing iterations, and authorizing publication; no manual coding or label review is claimed. Human-reviewed labels: 0. Genuine defects found and fixed: (1) `contracts.py` checked membership before `str` type, raising `TypeError` (`VG-002`); (2) `reference_checks.py` passed history without `account_id` and accepted conflicting records (`VG-003`, `VG-004`); (3) initial semantic `class_weight="balanced"` failed safe OTP warning (`VG-005`) and flagged `"regarding your overdue loan"` (`VG-006`) — fixed via counterexamples and validation-only tuning; (4) redundant 6x scoring slowed hybrid throughput `2.77x` (`VG-008`); (5) broad `\b\d{4,}\b` redaction broke dates/amounts while leaking `sk_live_` tokens (`VG-009`).
