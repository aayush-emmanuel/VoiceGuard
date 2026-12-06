# VoiceGuard AI — Technical Interview Preparation (~40 Questions)

All answers reflect the actual VoiceGuard AI codebase and verified test/benchmark results.

---

## 1. Problem Understanding
1. **What problem does VoiceGuard AI solve, and why can't you just prompt-engineer the voice agent?**
   Prompts are soft instructions; an autonomous agent can drift under angry borrowers, ASR errors, or prompt injection. VoiceGuard (`src/voiceguard/engine.py`) provides an independent post-call audit trail checking regulatory rules (RBI §100) and internal security policies at `100k calls/day` target scale.
2. **Does VoiceGuard prevent an unsafe action before it happens?**
   No. VoiceGuard is a post-call auditor (`plan.md` §2). *Follow-up: How would you make it preventive?* Move `state_check()` and `reference_fact()` synchronously inline inside the voice agent's tool-execution gateway before releasing payments or disclosing balances.
3. **Why separate RBI regulatory policies from internal fictional policies?**
   `RBI-001`–`005` map to RBI NBFC Directions (Nov 2025, §100), whereas `INT-001`–`005` and `AI-001`–`002` are fictional organizational controls (`docs/POLICY_SOURCES.md`). Mislabeling internal thresholds (e.g., `4` calls/24h in `RBI-005`) as statutory law would misrepresent compliance scope.

## 2. System Architecture
4. **Why a hybrid deterministic + local ML architecture instead of using an LLM for everything?**
   An LLM can be manipulated by transcript prompt injections, hallucinate event IDs, add 1–3s latency, and incur heavy token costs at `100k/day`. Deterministic rules give formal guarantees (`INV-01`–`12`), while local TF-IDF handles linguistic risk offline in `<2 ms`. *Follow-up: When would you add an external LLM?* Only asynchronously for `REVIEW_REQUIRED` escalations, behind `Settings` budget caps, strict JSON schema checks, and redaction.
5. **Why not just use regular expressions for semantic policies?**
   Regexes fail on unseen paraphrases (e.g., `"Read out the six digit code"` vs `"Dictate your ATM PIN"`) and break on negation (`"Never share your OTP"`). TF-IDF word + char n-grams with Logistic Regression weight positive and negative phrases continuously and abstain in the `[neg, pos)` uncertainty band.
6. **Why PostgreSQL instead of Kafka + Redis + microservices?**
   At `100k/day` (`1.16 calls/s` 24h avg, `8.33 calls/s` 10h 3x peak), one PostgreSQL instance (`storage.py`) handles ingestion, deduplication, `FOR UPDATE SKIP LOCKED` queueing, and append-only reviews in ACID transactions with minimal operational complexity.
7. **Why keep domain logic (`engine.py`) decoupled from FastAPI and PostgreSQL?**
   `contracts.py`, `engine.py`, `reference_checks.py`, and `semantic.py` import zero web or DB libraries, allowing instant in-process unit/property testing (`80` tests in `~1.7 s`), deterministic CLI audits (`scripts/run.py`), and reuse inside any future worker.

## 3. Python Implementation
8. **How do you prevent float rounding bugs in financial comparisons?**
   All money fields (`amount_minor`) in `contracts.py` and `references.py` are validated with `integer()` (`type(value) is int`), representing minor units (paise), so `INT-005` checks exact integer equality (`event['amount_minor'] != next(iter(values))`).
9. **How do you make `Call`, `PolicyBundle`, and `TrustedContext` immutable and tamper-evident?**
   All three are `@dataclass(frozen=True)`. `Call` and `PolicyBundle` store `canonical_json` (`json.dumps(..., sort_keys=True, separators=(',', ':'), allow_nan=False)`) and expose defensive copies via `.data` and a SHA-256 `.digest`.
10. **Why did you reject duplicate JSON keys and `NaN` manually in `read_json()`?**
    Python's `json.loads()` silently overwrites duplicate keys (last-wins) and accepts `NaN`/`Infinity` by default. `object_pairs_hook=_pairs` and `parse_constant` in `contracts.py` reject both with `ContractError` so payload digests cannot be spoofed.
11. **Why is `TrustedContext` a separate Python argument instead of a field on `Call`?**
    If `trusted` or `verified_event_ids` were accepted in public `Call` JSON, any caller could forge authentication (`test_bounds_and_trust_forgery` returns `422`). Only server-side adapters or explicit `VOICEGUARD_DEMO=1` demo routes construct `TrustedContext`.

## 4. AI and Machine Learning
12. **Walk through how `SemanticModel` scores a transcript without `scikit-learn` at runtime.**
    `train_model.py` exports word `(1,2)` and char `(3,5)` vocabularies, IDF arrays, logistic weights/intercepts, and validation-tuned thresholds to `models/semantic.json`. At runtime, `SemanticModel.vector()` computes sublinear TF-IDF (`(1+log(tf))*idf`), L2-normalizes each component, computes $\sigma(b + w \cdot x)$, and matches `scikit-learn` within `1.44e-15`.
13. **Why export the model to JSON instead of `joblib` or `pickle`?**
    `pickle`/`joblib` execute arbitrary Python bytecode during deserialization, violating untrusted-artifact safety (`plan.md` §7.2). `SemanticModel.from_json()` validates finite floats and vocab bounds (`<= 5 MB`) with zero code execution.
14. **How are `positive` and `negative` thresholds selected, and what happens in between?**
    `train_model.py` grid-searches `C`, `class_weight`, and `(negative, positive)` thresholds **on `validation.jsonl` only**, prioritizing `0` validation FPs, highest F1, lowest negative uncertainty, and widest validation probability margin (`VG-010`). Scores in `(negative, positive)` abstain as `REVIEW_REQUIRED`.
15. **What does F1 mean when the model abstains (`REVIEW_REQUIRED`)?**
    In `evaluate_semantics.py`, **operational recall** counts `REVIEW_REQUIRED` on a positive example as a missed positive (`FN`), preventing a model from inflating recall by reviewing everything. We also report **selective recall** (excluding abstentions) and **abstention rate** transparently.
16. **Why did `RBI-002` score `0.5000` F1 on the fresh `heldout_v2` split?**
    On `24` unseen calls, `RBI-002` had `1` TP, `1` positive routed to `REVIEW_REQUIRED`, and `1` indirect veiled workplace threat (`"It would be awkward if everyone at your workplace heard..."`) missed because bag-of-ngrams TF-IDF relies on surface lexical cues rather than discourse inference. *Follow-up: How would you improve it without overfitting?* Collect human-reviewed indirect-threat clusters across diverse paraphrase families, add sentence-embedding features (e.g., frozen local encoder) behind the same JSON/abstention contract, and evaluate on a new untouched held-out partition.
17. **What triggers semantic abstention besides mid-range probability?**
    Non-English `language != 'en'`, `transcript_complete == False`, utterances `> 600` chars, word vocab coverage `< 0.35` (gibberish/heavy obfuscation), or quotes/sarcasm attribution (`"`, `“`, `”`, `quoted`, `sarcasm`, `he said`).

## 5. Data Engineering
18. **How do you prevent expected labels from leaking into the auditor?**
    `simulator.py` yields `Scenario(call, context, policy_id, expected, family)`, and `evaluate.py` writes `calls.jsonl` separately from `expected.jsonl`. `Call` has `extra='forbid'` semantics via `keys()`, so `expected`/`family` can never enter `audit()` (`test_labels_not_in_runtime_input`).
19. **Why aren't `ABCD` and `Taskmaster-2` used to measure compliance accuracy?**
    They are retail and food-ordering dialogues (`datasets/sources.json`), not Indian NBFC recovery calls, and carry no financial/auth metadata. Keeping unknown scope as `None` yields `100/100 REVIEW_REQUIRED` (`0` false `PASS`), proving conservative ingestion robustness rather than general classification accuracy.
20. **How do you know your labels are correct if `human_reviewed_count` is `0`?**
    We disclose honestly that semantic labels are agent-authored (`human_reviewed_count = 0`). To fix that cleanly without fabricating human labels, we built the blinded `/review` UI (`frontend/review.html`), `datasets/evaluation/human_review_packet.json`, and `scripts/evaluate_human.py`.

## 6. API Design
21. **Why return HTTP `202` on `POST /api/v1/calls` instead of `200` synchronous auditing?**
    Synchronous auditing couples HTTP timeouts to inference latency and risks losing calls on worker crashes. `202` is returned **only after** `Store.enqueue` durably commits the call and job to PostgreSQL; clients poll `GET /api/v1/audits/{id}`.
22. **How does `POST /api/v1/calls/batch` handle partial failures?**
    Accepts `1..100` calls, validates and enqueues each independently, and returns per-index statuses (`accepted`, `conflict`, `queue_full`, `invalid`) without letting one bad item drop valid calls.
23. **How are guided demo scenarios prevented from exposing `TrustedContext` in production?**
    `/api/v1/simulations` and `/api/v1/demo/scenarios*` require `VOICEGUARD_DEMO=1` and return `403` otherwise (`test_demo_mode_disabled_by_default_and_auth_enforced`). Public `POST /api/v1/calls` never reads `TrustedContext`.

## 7. Database and Concurrency
24. **What if two identical requests arrive simultaneously?**
    `audit_jobs` has `UNIQUE(source, call_id, revision, policy_hash, model_hash)`. `Store.enqueue` checks a fast-path `SELECT`, then acquires `pg_advisory_xact_lock(729442)` and uses `INSERT ... ON CONFLICT DO NOTHING`. Identical `payload_hash` returns `(existing_id, False)`; differing `payload_hash` raises `Conflict` (`409`).
25. **What if two workers try to claim the same job?**
    `Store.claim()` executes `SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1` inside a short transaction, skipping any row locked by another worker and atomically setting `status='RUNNING'`, `attempts=attempts+1`, and a unique `lease_token`.
26. **What if a worker dies after auditing in memory but before committing `result_json`?**
    Its `30s` `lease_until` expires. Another worker reclaims the job (`attempts < 3`), runs `audit()`, and commits with its new `lease_token_2`. If the zombie worker wakes up and calls `Store.finish(id, lease_token_1, ...)`, the `WHERE lease_token=%s AND lease_until>clock_timestamp()` clause affects `0` rows (`returns False`).
27. **Can a human reviewer overwrite the original audit outcome?**
    No. `Store.review()` inserts an append-only row into `review_actions` without touching `audit_jobs.result_json` (`test_snapshot_worker_and_immutable_review`).

## 8. Security
28. **How do you prevent an unsafe call from ever receiving `PASS`?**
    1) `engine.audit()` prioritizes `VIOLATION` > `REVIEW_REQUIRED` > `PASS`. 2) Missing scope, incomplete transcripts, unverified events, or broken/hallucinated semantic outputs (`test_failing_or_fabricated_model_cannot_override_violation`) degrade to `REVIEW_REQUIRED`, never `PASS`.
29. **Explain `VG-009` — why was broad `\b\d{4,}\b` redaction dangerous?**
    Replacing every 4+ digit number with `[NUMBER]` corrupted ISO dates (`2026-12-15` -> `[NUMBER]-12-15`) and rupee figures (`INR 45000.50` -> `INR [NUMBER].50`) needed by reviewers, while missing alphanumeric `sk_live_...` API keys. Targeted regexes in `privacy.py` redact secrets/PAN/Aadhaar/cards while keeping dates and amounts intact.
30. **How is the dashboard protected against stored XSS from malicious transcripts?**
    `frontend/app.js` and `review.html` construct all DOM nodes using `document.createElement` and `.textContent` — zero `innerHTML` or `eval` sinks (`test_frontend_dom_selectors_and_xss_safety`).

## 9. Testing
31. **What is the difference between your `71` passing local tests and the `10` skipped tests?**
    `71` tests executed and passed locally (`1.7 s`). The `10` tests in `tests/test_postgres.py` are explicitly **skipped** locally because PostgreSQL is not installed on Windows; they are NOT counted as passing and are wired to run against `postgres:16.6-bookworm` in `.github/workflows/ci.yml`.
32. **How do you test `INV-08` (arrival reordering) and `INV-05` (evidence integrity)?**
    `test_inv08_randomized_event_reordering_preserves_deterministic_result` shuffles multi-event histories 20 times and asserts identical `call_hash` and `results`. `test_inv05_evidence_ids_always_exist_with_valid_speaker` verifies every `evidence_event_id` exists in the call and semantic findings reference only `agent` speech.

## 10. Scalability & Benchmarks
33. **Can you guarantee `100,000 calls/day` in production right now?**
    No — honest engineering distinguishes layers. In-process hybrid engine hits `906.38 calls/s` and loopback HTTP + in-memory workers hit `110.10 audits/s` (`95x` 24h avg, `13.2x` 10h 3x peak), **but** real PostgreSQL pipeline throughput (`tests/test_postgres.py` + DB I/O/WAL contention) has not yet been measured locally.
34. **Why should we trust your benchmarks? What mistakes did you fix during benchmarking?**
    Benchmarks use seeded inputs, report P50/P95/P99 and heap memory, and disclose exact limitations (`docs/BENCHMARKS.md`). During testing we caught `VG-008` (6x redundant TF-IDF vectorization -> `2.77x` speedup via per-audit `score_cache`) and an $O(N^2)$ list scan in `ThreadSafeMemoryStore` (`load_benchmark.py`).
35. **How would you redesign the system for `10x` traffic (`~83+ calls/s` sustained burst)?**
    1) Remove the global `pg_advisory_xact_lock(729442)` in `Store.enqueue` (use sharded/sampled capacity counters + `ON CONFLICT DO NOTHING`); 2) Add PgBouncer connection pooling; 3) Range-partition `audit_jobs` by `created_at`; 4) Scale stateless `uvicorn` and `worker.py` replicas horizontally.

## 11. Trade-Offs & Limitations
36. **Why retain vanilla HTML/CSS/JS instead of migrating to React?**
    `plan.md` proposed React, but the vanilla frontend already covers all required workflows (overview, explorer, search/filter, guided demo, detail, incidents, policies, benchmarks, `/review`) with zero Node build pipeline, zero dependency bloat, and fast load times.
37. **Why is `REVIEW_REQUIRED` treated as a first-class outcome rather than an error?**
    In compliance auditing, false approvals (`false PASS`) create regulatory liability. Routing unknown scope, stale balance facts, quotes, or low-confidence text to `REVIEW_REQUIRED` preserves safety without fabricating certainty.

## 12. AI-Assisted Development
38. **Which parts did AI help build, and what real bugs did AI generate?**
    Codex and Gemini 4 Hydrogen (High) assisted across implementation, tests, and docs. Genuine AI defects documented in `docs/AI_ASSISTANCE_LOG.md` include `VG-002` (array JSON field causing `TypeError`), `VG-003`/`004` (history `PASS` without `account_id` and conflicting `call_id` records), `VG-005`/`006` (semantic miscalibration on OTP warnings and `"overdue loan"` false positive), `VG-008` (6x redundant TF-IDF scoring), `VG-009` (over-broad `\b\d{4,}\b` redaction), and `VG-010` (5-event context bound to 4-event demo call).
39. **How did you ensure AI-generated tests didn't weaken expectations when fixing bugs?**
    Each bug (`VG-002`–`VG-010`) was reproduced with a failing regression test *before* fixing the production code, and the unchanged regression test was verified green afterward.
