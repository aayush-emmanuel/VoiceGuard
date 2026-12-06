# VoiceGuard AI — Technical Defense Guide

Prepared for live engineering defense (VIT × Yubi Engineering Campus Challenge, Problem 4). Every mechanism below cites the actual implementing file and function.

## 1. Problem Definition & Boundaries
VoiceGuard AI continuously audits autonomous Indian NBFC loan-recovery voice agents targeting **100,000 calls/day** (~`1.16 calls/s` over 24h; ~`8.33 calls/s` assuming a 3x peak in a 10h calling window). VoiceGuard is an **independent post-call compliance auditor**, not a conversational bot or real-time inline action blocker: it evaluates transcripts, structured events, and authoritative server-owned context, producing evidence-linked `PASS`, `VIOLATION`, or `REVIEW_REQUIRED` verdicts.

## 2. Architecture & Data Flow
VoiceGuard uses a **modular monolith + separate worker** (`src/voiceguard/`) rather than Kafka, Redis, or microservices:

```text
  Canonical JSON / Vapi Fixture / Simulator
                    │
         [FastAPI: api.py]  ──(X-API-Key / X-Vapi-Secret, 2MB bound, redact_call)
                    │
         [PostgreSQL: storage.py]  ──(audit_jobs + artifacts + review_actions)
                    │
         [Worker: worker.py]  ──(FOR UPDATE SKIP LOCKED + lease_token)
                    │
         [Audit Engine: engine.py]
            ├── Deterministic Evaluators (engine.py, reference_checks.py)
            └── Offline Semantic Scorer (semantic.py + models/semantic.json)
                    │
         [Precedence Merge]  ── VIOLATION > REVIEW_REQUIRED > PASS
```

- **Why not LLM-only?** LLMs can be fooled by transcript prompt injections, can hallucinate quotes/policy IDs, and introduce ~1–3s latency and unbounded API costs at 100k/day.
- **Why PostgreSQL instead of Kafka/Redis?** At `1.16`–`8.33 calls/s`, one transactional database handles durable ingestion, unique deduplication, `FOR UPDATE SKIP LOCKED` job queues, and append-only `review_actions` without distributed-systems overhead.

## 3. Core Mechanisms (With File References)
1. **Canonical Contracts & Immutability (`contracts.py`):**
   - `Call`, `PolicyBundle`, and `TrustedContext` validate strict schemas (`MAX_BYTES = 2_000_000`, `2,000` events, `16,000` chars/utterance, duplicate JSON key & `NaN` rejection via `read_json()`, offset-aware ISO timestamps via `timestamp()`, integer minor units via `integer()`).
   - Every object computes an immutable SHA-256 `digest` over canonical sorted JSON (`canonical()`).
2. **Trusted Context vs. Untrusted Input (`contracts.py:TrustedContext`, `api.py:enqueue`):**
   - Public `POST /api/v1/calls` parses `Call` only (`extra` fields rejected with `422`), so a caller or transcript **cannot** inject `trusted: true` or forge `authentication_verified` / `authorization_granted` events. Only server-side adapters (or the demo `POST /api/v1/simulations` endpoint when `VOICEGUARD_DEMO=1`) pass `TrustedContext(verified_event_ids, telemetry_complete, balance_facts, preferences, contacts)`.
3. **Deterministic & Reference Evaluators (`engine.py`, `reference_checks.py`):**
   - `applicable()` distinguishes known out-of-scope (`NOT_APPLICABLE`, e.g., `direction='inbound'`) from missing scope or out-of-window effective dates (`REVIEW_REQUIRED`).
   - `time_window` (`RBI-001`): converts offset-aware `started_at` to `IST` (`UTC+05:30`) and checks `08:00:00 <= local <= 19:00:00` inclusive (`test_time_boundaries`).
   - `state_check()` (`INT-002` `prior_auth`, `INT-004` `authorization`): tracks independent per-`(account_id, customer_id)` auth expiries (`authentication_failed` revokes auth) and single-use `authorization_id` grants bound to `(account_id, customer_id, action, amount_minor, currency)` with exclusive expiry.
   - `reference_fact()` (`INT-005`), `contact_preference()` (`INT-003`), `contact_history()` (`RBI-005`): enforce exact integer minor-unit comparisons, purpose/channel/validity intervals, logical-call deduplication, and 4-contact review escalation (`test_references.py`).
4. **Offline Semantic Model (`semantic.py`, `train_model.py`, `models/semantic.json`):**
   - Uses scikit-learn `FeatureUnion` (`word` 1–2 n-grams + `char` 3–5 n-grams, sublinear TF-IDF) + `LogisticRegression` across `6` policies (`INT-001`, `RBI-002`, `RBI-003`, `RBI-004`, `AI-001`, `AI-002`), exported to **read-only JSON** (`models/semantic.json` `1.1.0`, max export discrepancy `1.11e-15`).
   - **Why JSON export instead of `pickle`/`joblib`?** `pickle` executes arbitrary Python bytecode on deserialization; `SemanticModel.from_json()` loads only finite float arrays and integer vocabularies (`<= 5 MB`), eliminating deserialization RCE risk and runtime `scikit-learn` overhead.
   - **Thresholds & Abstention (`SemanticModel.evaluate`):** Per-policy `(negative, positive)` thresholds are tuned on `validation.jsonl` only (never `heldout.jsonl`). Utterances in `[negative, positive)`, `>600` chars, `< min_word_coverage` (`0.35`), containing quotes (`"`, `“`, `”`) or sarcasm/attribution words (`quoted`, `sarcasm`, `he said`), non-English calls, or incomplete transcripts abstain as `REVIEW_REQUIRED`.
   - **Evidence validation (`engine.py:evaluate`):** Every semantic `VIOLATION` must supply non-empty `evidence_event_ids` belonging to real `agent` `speech` events in the call; invalid/missing/failing outputs degrade safely to `REVIEW_REQUIRED` (`test_failing_or_fabricated_model_cannot_override_violation`).
5. **Decision Precedence (`engine.py:audit`):**
   - `VIOLATION` if any rule returned `VIOLATION`; else `REVIEW_REQUIRED` if any rule returned `REVIEW_REQUIRED` or all rules were `NOT_APPLICABLE`; else `PASS`. Semantic models cannot veto deterministic violations (`INV-01`).
6. **Persistence, Idempotency & Worker Fencing (`storage.py`, `worker.py`, `migrations/001_initial.sql`):**
   - Logical audit identity is `UNIQUE(source, call_id, revision, policy_hash, model_hash)`. Replays with the same `payload_hash` return `(existing_id, False)`; differing `payload_hash` raises `Conflict` (`409`).
   - `Store.claim()` uses `FOR UPDATE SKIP LOCKED` with a random `lease_token` (UUID) and `lease_until = clock_timestamp() + 30s`. `Store.finish()` updates `COMPLETED` **only if** `lease_token` matches, `status='RUNNING'`, and `lease_until > clock_timestamp()`, fencing out crashed/stale workers (`test_claim_race_and_stale_fencing`).
   - `Store.review()` appends to `review_actions` without ever mutating `audit_jobs.result_json` (`INV-09`).
7. **Privacy & Redaction (`privacy.py`):**
   - `redact_text()` strips emails, `postgres://` URIs, `Bearer`/API tokens (`sk_live_...`, `tok_...`), credential key-value/space patterns (`OTP: 123456`, `PIN is 4321`), PANs, Aadhaar-length sequences, and card numbers, **while preserving** ISO dates (`2026-12-15`) and monetary amounts (`INR 45000.50`) needed for audit traceability (`VG-009` fix).

## 4. Benchmarks, Trade-Offs & 10x Scaling
- **Measured (`scripts/benchmark.py`, Windows 11, Python 3.13.1):** Deterministic engine `1,673.17 calls/s` (`10k`); hybrid engine improved from `327.65` to **`906.38 calls/s`** (`2.77x`, P99 `1.75 ms`) via per-audit utterance score caching (`VG-008`).
- **Staged HTTP + worker loopback (`scripts/load_benchmark.py`, in-memory queue without PostgreSQL):** `9,501` unique calls + `499` deduplicated replays completed at **`110.1 audits/s`** (`P99` queue+worker `21.85 ms`, peak depth `8`).
- **10x bottleneck & remediation:** At `~83+ calls/s` sustained across multiple API replicas with real PostgreSQL, `Store.enqueue`'s global `pg_advisory_xact_lock(729442)` for exact active-count capacity checking serializes new-call writes. Remediation: switch capacity checks to sharded/approximate counters + `ON CONFLICT DO NOTHING`, add PgBouncer pooling, time-partition `audit_jobs`, and scale `worker.py` replicas horizontally.

## 5. Likely Interview Questions & Honest Answers
- **Q: Can your system prevent an unsafe voice agent action in real time?**
  - *A:* No. VoiceGuard is a post-call auditor (`plan.md` §2). Prevention requires putting `state_check()`/`engine.evaluate()` synchronously inline before tool execution.
- **Q: Why did `RBI-002` and `RBI-003` get F1 `0.6667` on held-out?**
  - *A:* On `36` unseen-family calls, `RBI-002` missed `1` indirect subjunctive threat (`"It would be a shame if everyone at work learned..."`, `0.090`) and routed `1` insult (`0.391`) to `REVIEW_REQUIRED`; `RBI-003` missed `1` novel credit-erasure phrasing and routed `1` PAN-suspension threat (`0.440`) to `REVIEW_REQUIRED`. TF-IDF bags of n-grams capture lexical patterns well (`INT-001` `0.8889`, `AI-001` `1.0000`, `RBI-004` `0.8889`) while routing borderline cases safely to human review.
- **Q: Are your semantic labels human-reviewed?**
  - *A:* No (`human_reviewed_count = 0`). All training/val/held-out labels are agent-authored; a blinded `16`-item packet (`datasets/evaluation/human_review_packet.json`) is prepared for independent human annotation.
- **Q: What happens if a worker crashes mid-audit or the DB lock expires?**
  - *A:* The lease expires after 30s, another worker claims the job with a new `lease_token` (`attempts` increments up to `3`), and the stale worker's `finish()` returns `False` because `lease_token` and `lease_until > clock_timestamp()` no longer match.
- **Q: Why wasn't PostgreSQL tested locally?**
  - *A:* Docker and PostgreSQL are absent on this Windows host, so `10` tests in `tests/test_postgres.py` skip locally and are wired to run in `.github/workflows/ci.yml` (`postgres:16.6-bookworm`).
