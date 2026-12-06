# Issues faced, fixes and verification

Maintained with [CHANGELOG.md](../CHANGELOG.md). Dates: 2026-12-06 IST.
Resolved means the described case was verified; it does not mean production certified.
Workarounds leave the underlying environment limitation open.

| ID | Issue | Status | Fix or disposition | Verification |
|---|---|---|---|---|
| VG-001 | Installed `fitz` module lacked `open`; PDF reading failed | Resolved tooling issue | Used installed pdfplumber; enabled UTF-8 output for subsequent Windows encoding error | Original local PDF fully extracted and read |
| VG-002 | Array-valued event type or policy severity raised uncaught TypeError | Fixed | Validate string type before dictionary/set lookup; apply same guard to detector and context IDs | `test_malformed_field_types_fail_with_contract_error`: two failures before fix, passes after |
| VG-003 | Complete history with missing call account produced per-rule PASS | Fixed | Require call identity; bind history coverage to customer/account | `test_history_requires_customer_identity_even_with_complete_coverage`: failed before fix, passes after |
| VG-004 | Contradictory history rows sharing a call ID were accepted | Fixed | Reject conflicting logical-call payloads; count equivalent deliveries once | `test_duplicate_call_records_count_once_but_conflicts_reject`: failed before fix, passes after |
| VG-005 | `test_request_and_warning_distinguished` failed (`Never share your OTP...` returned `REVIEW_REQUIRED` instead of `PASS`) | Fixed | Balanced class weights + hardcoded global thresholds `(0.2, 0.8)` miscalibrated safe warnings; expanded counterexamples and selected per-policy thresholds on `validation.jsonl` only | `test_request_and_warning_distinguished` failed before fix; passes after |
| VG-006 | `RBI-004` third-party privacy classifier flagged borrower-facing `"Hello, I am calling regarding your overdue loan."` (`TIMING-001`) as `VIOLATION` | Fixed | Training negatives lacked ordinary borrower-facing `"overdue loan"` phrasing; added safe borrower-facing recovery examples to `development.jsonl`/`validation.jsonl` and re-trained | `TIMING-001` `RBI-004` returned `VIOLATION` before fix; returns `PASS` after; `test_all_six_semantic_policies_and_safe_counterexamples` passes |
| VG-007 | Placing `vapi_end_of_call_fixture.json` in `datasets/samples/` broke `scripts/smoke.py` | Fixed | Relocated webhook fixture to `datasets/fixtures/` so `datasets/samples/` holds canonical `Call` JSON only | `test_smoke_from_different_directory` failed before fix; passes after |
| VG-008 | Redundant 6x TF-IDF vectorization per call across 6 semantic policies slowed `10k` hybrid throughput to `327.65 calls/s` | Fixed | Added per-audit utterance score caching in `engine.py` and `semantic.py` preserving per-policy coverage checks | `10k` hybrid benchmark improved from `327.65` to `906.38 calls/s` (`2.77x`), all `68` local tests pass |
| VG-009 | Broad `\b\d{4,}\b` rule in `redact_text` destroyed ISO dates (`2026-12-15`) and monetary amounts (`45000.50`) while leaving `sk_live_...` tokens unredacted | Fixed | Replaced broad 4-digit rule with targeted token/credential-context, PAN, Aadhaar, and card redaction in `src/voiceguard/privacy.py` | `test_inv11_redaction_strips_sensitive_tokens` verifies secrets stripped and `INR 45000.50 due on 2026-12-15` preserved |
| VG-010 | Guided demo `balance_mismatch` reused `_compliant_context` referencing `e5` absent from its 4-event call, raising `ContractError`; `AI-002` `C=3.0` tie-break caused safe denial to return `REVIEW_REQUIRED` | Fixed | Bound `balance_mismatch` `TrustedContext` to `e1..e4` (`src/voiceguard/demo_scenarios.py`) and added validation probability-margin tie-breaking (`scripts/train_model.py`) | `test_guided_demo_scenarios_and_human_review_packet` and `test_all_six_semantic_policies_and_safe_counterexamples` pass |
| ENV-001 | `rg` unavailable | Workaround | Used PowerShell file listing/reads | Source files located and inspected |
| ENV-002 | Default uv cache location denied writes | Resolved configuration | Explicit writable project `.uv-cache` | Lock, frozen sync and run passed |
| ENV-003 | Local `.git` absent and blocked by workspace policy; no GitHub connector or token in current session | Open locally | Read-only upstream clone verified `83da2686`; generated clean portable archive `dist/voiceguard-source-release.zip` + SHA-256/change manifests | `git ls-remote` confirmed `83da2686`; `GH_TOKEN`/`GITHUB_TOKEN` absent; publication awaits authorized Git push |
| ENV-010 | Live Chrome/Playwright browser automation failed (`ENOENT: DevToolsActivePort`) | Workaround / Visual Edge Verified | Google Chrome & Playwright absent on host; verified live UI rendering & mobile responsiveness via `msedge.exe --headless=new` screenshots (`docs/screenshots/`) plus DOM/XSS and API `TestClient` tests | `dashboard_overview.png`, `blinded_review.png`, `dashboard_mobile.png` inspected; `test_frontend_dom_selectors_and_xss_safety` passes |
| ENV-004 | GitHub connection initially absent; `gh` unavailable | Partially resolved externally | User previously connected `https://github.com/aayush-emmanuel/VoiceGuard`; current session lacks GitHub connector | Prior remote head `83da2686...` recorded in handoff; new changes await push |
| ENV-005 | Earlier PyPI/GitHub DNS restriction resolved in current host environment | Resolved on host | Synced locked `uv.lock` packages (`27` packages) into `.venv` and downloaded pinned ABCD/Taskmaster-2 raw corpora | `uv sync --frozen` and `scripts/fetch_data.py` succeeded |
| ENV-006 | Docker and PostgreSQL unavailable locally on Windows host | Hosted CI configured | Added `postgres:16.6-bookworm` service to `.github/workflows/ci.yml` and `compose.yaml` (`stack` profile); local API tests cover HTTP layer with `InMemoryStore` | `65` tests pass locally; `10` `test_postgres.py` tests skipped locally pending CI |
| ENV-007 | Actions workflow collection URL rejected by connector | Workaround | Read supported run/job endpoints instead | Retrieved actual step conclusions and logs |
| ENV-008 | Local publication manifest output truncated | Fixed tooling issue | Bounded output budget and full JSON check | Complete manifest parsed |
| ENV-009 | Cached publication parent stale | Fixed tooling issue | Re-read remote main before fast-forward | Verified commit `2771d36` |

## Detail entries (VG-002 to VG-008)

### VG-002 — Malformed-field validation
JSON containing an array instead of event type/policy severity raised `TypeError: unhashable type: list` instead of `ContractError`. Fixed by validating string type before dictionary/set lookup (`src/voiceguard/contracts.py`, `tests/test_engine.py`).

### VG-003 & VG-004 — Missing identity & contradictory history records
`reference_checks.py` initially returned per-rule `PASS` when history coverage was marked complete on a call lacking `account_id`, and `TrustedContext` accepted conflicting historical records sharing a `call_id`. Fixed with explicit identity binding and logical payload consistency validation (`tests/test_references.py`).

### VG-005 & VG-006 — Semantic threshold miscalibration & `RBI-004` false positive
1. `models/semantic.json` trained on 80 rows with `class_weight='balanced'` and hardcoded `(0.2, 0.8)` thresholds scored `"Never share your OTP with me or anyone on a call."` at `0.2753`, causing `test_request_and_warning_distinguished` to fail with `REVIEW_REQUIRED`.
2. Expanding `RBI-004` positives without ordinary borrower-facing `"overdue loan"` negatives caused `LogisticRegression` to flag `"Hello, I am calling regarding your overdue loan."` (`TIMING-001`) as a third-party privacy violation.
Fixed by expanding `development.jsonl` (`199` rows) and `validation.jsonl` (`40` rows) across all 6 policies with borrower-facing negatives and tuning per-policy `(negative, positive)` thresholds on `validation.jsonl` only (`scripts/train_model.py`, `src/voiceguard/semantic.py`, `tests/test_semantic.py`).

### VG-007 — Fixture path broke sample smoke check
`datasets/samples/` is globbed by `scripts/smoke.py` for canonical `Call` schemas; placing `vapi_end_of_call_fixture.json` there caused `smoke.py` to exit `1`. Moved fixture to `datasets/fixtures/` (`test_smoke_from_different_directory` passes).

### VG-008 — Per-policy redundant semantic scoring
`engine.audit` evaluated 6 semantic policies sequentially, each calling `SemanticModel.vector(text)` + `scores(text)` independently (`36` redundant TF-IDF/dot-product passes per utterance). Caching per-utterance coverage and scores across policies in a single `audit()` call improved `10k` hybrid throughput from `327.65` to `906.38 calls/s`.

### VG-011 — Review packet omitted from Docker image
Status: verified fixed in hosted run `47623783609` (real review endpoint passed). Cause: Dockerfile copied samples, scenarios and fixtures but not the evaluation packet read by `/api/v1/review-packet`. Reproduce on the old image: authenticated request returns 503 because the file is absent. Fix: copy only `human_review_packet.json`; regression: `scripts/verify_stack.py` compares endpoint response to the packaged source and verifies a real PostgreSQL worker audit. Also restrict the demo port to loopback. See AI_ASSISTANCE_LOG.md incident 5.

### Release verification — 2026-12-06
GitHub connector now confirms public repository access with push permission; ordinary clone preserves remote history. ENV-003/004 publication blockers are resolved for this Codex session, not retroactively for earlier sessions. Local tests: 81 discovered, 71 passed, 10 skipped (1.918 s). Docker/PostgreSQL still absent locally (ENV-006); hosted CI is required and now rejects skipped tests and enforces a 180-second Docker sample deadline.

### VG-012 — Release readiness probe missed startup connection resets
Status: verified fixed in hosted run `47623783609` (83 tests, zero skips; complete container acceptance passed). CI run `47623575372` passed all 81 tests (2.329 s; zero skips), including all 10 PostgreSQL tests, and cold Docker sample execution (20.659 s). Its subsequent stack verification failed with `ConnectionResetError` before API startup completed. Cause: the new AI-authored probe retried URLError/timeouts but omitted ConnectionError. Fix: retry this transient exception within the same 60-second bound; regression tests verify successful recovery and deadline failure without suppressing substantive API/audit assertions. PostgreSQL image is now pinned to the digest actually pulled in this run.

Final release verification: ENV-006 is resolved through hosted PostgreSQL and Docker execution (the local Windows tools remain absent). VG-011 and VG-012 passed in run `47623783609`; cold Docker build/run 28.270 s. ENV-010 interactive browser automation remains unverified; prior screenshots/static checks are not a substitute.
