# AI assistance log

## Authorship disclosure

AI authored essentially all implementation, tests, and documentation. Observed human involvement: selecting scope, providing the assignment and local workspace, directing iterations, and authorizing GitHub publication. No independent human code audit, manual implementation, or human-reviewed labels is claimed (label count: 0). Exact prior backend model identifiers cannot be independently verified; the names below are historical session reports. Codex performed the present release inspection and corrections.

## Tools and models used

- **Codex (GPT-based coding assistant):** Phase 00–03 scaffold, canonical contracts, deterministic/reference engine, simulator, initial PostgreSQL/FastAPI/dashboard code, and initial `1.0.0` semantic model.
- **Gemini 4 Hydrogen (High) in Antigravity IDE (2026-12-06 IST):** Synced locked environment, acquired/normalized ABCD & Taskmaster-2 corpora, fixed semantic miscalibration and `RBI-004` false positives, expanded semantic evaluation to 6 policies, hardened API/Vapi/UI/privacy, added invariant/adversarial/API/Vapi tests, benchmarked & optimized hybrid throughput, and updated documentation/CI.

No paid external application inference calls or live LLM APIs were used inside VoiceGuard runtime.

## Genuine AI-generated application defects and fixes

### 1. Unchecked type before hash lookup (Codex, Phase 01)
Generated validators in `contracts.py` checked membership in sets/dicts before verifying `type(value) is str`, causing array-valued JSON fields (`type: []`, `severity: []`) to raise uncaught `TypeError` instead of `ContractError`. Fixed (`VG-002`) with explicit string checks before lookup; regression `test_malformed_field_types_fail_with_contract_error` passes.

### 2. Missing identity & contradictory history records (Codex, Phase 02)
`reference_checks.py` returned a per-rule `PASS` on `RBI-005` when history coverage was marked complete without a call `account_id`, and `TrustedContext` accepted conflicting records sharing one `call_id`. Fixed (`VG-003`, `VG-004`) via explicit identity binding and payload consistency checks; regressions in `tests/test_references.py` pass.

### 3. Semantic warning miscalibration & `RBI-004` false positive (Codex / Antigravity)
- Initial `models/semantic.json` (`1.0.0`) used `class_weight="balanced"` on `80` samples with hardcoded `(0.2, 0.8)` thresholds, scoring `"Never share your OTP with me or anyone on a call."` at `0.2753` (`REVIEW_REQUIRED` instead of `PASS`), failing `test_request_and_warning_distinguished` (`VG-005`).
- Adding `RBI-004` third-party privacy positives without ordinary borrower-facing `"overdue loan"` negatives caused `LogisticRegression` to flag `TIMING-001` (`"Hello, I am calling regarding your overdue loan."`) as a `VIOLATION` (`VG-006`).
Fixed by expanding family-separated `development.jsonl` (`199` rows) and `validation.jsonl` (`40` rows) with borrower-facing negatives and tuning per-policy thresholds on `validation.jsonl` only (`heldout.jsonl` untouched). All `7` tests in `tests/test_semantic.py` pass.

### 4. Redundant 6x TF-IDF scoring, fixture path collision, over-broad redaction & tie-break defects
Placing `vapi_end_of_call_fixture.json` under `datasets/samples/` broke `scripts/smoke.py` (`VG-007`); moved to `datasets/fixtures/`. Evaluating 6 semantic policies sequentially re-vectorized every utterance 6 times (`327.65 calls/s` on `10k` calls, `VG-008`); per-audit utterance score caching in `engine.py`/`semantic.py` raised `10k` hybrid throughput to `906.38 calls/s` (`2.77x`). `privacy.py` originally matched `\b\d{4,}\b`, destroying ISO dates (`2026-12-15`) and rupee amounts (`45000.50`) while missing `sk_live_` tokens (`VG-009`); fixed with targeted credential/PII patterns verified in `test_inv11_redaction_strips_sensitive_tokens`. Finally, `demo_scenarios.py` initially bound `balance_mismatch` to a 5-event `TrustedContext` on a 4-event call (`ContractError`), and `train_model.py` picked an under-fit `C=3.0` tie on `AI-002` (`VG-010`); fixed with exact `e1..e4` event binding and validation margin tie-breaking.

### 5. Missing container asset (VG-011)
The AI-generated Dockerfile omitted the existing review packet while the API read it. Local source-tree tests passed because the file existed there. Release inspection identified this packaging mismatch; the Dockerfile now copies the specific packet, and `scripts/verify_stack.py` checks the actual container endpoint plus durable ingestion and worker completion. Hosted run `47623783609` verified the real endpoint and worker path.

### 6. Readiness probe startup race (VG-012, Codex release session)
The new AI-authored container verification script retried URL errors/timeouts but not ConnectionResetError. Hosted run `47623575372` exposed the omission after the full 81-test suite and 20.659-second Docker sample had passed. Added bounded connection-reset retry and tests for recovery and hard-deadline failure; all substantive acceptance expectations remain unchanged.

Release verification: run `47623783609` passed 83 tests with zero skips, the 28.270-second cold Docker sample run, and full container acceptance. VG-012 regression tests cover both eventual startup and deadline failure.
