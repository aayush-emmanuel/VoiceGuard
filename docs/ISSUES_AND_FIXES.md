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
| ENV-001 | `rg` unavailable | Workaround | Used PowerShell file listing/reads | Source files located and inspected |
| ENV-002 | Default uv cache location denied writes | Resolved configuration | Explicit writable project `.uv-cache` | Lock, frozen sync and run passed |
| ENV-003 | Creating local `.git` denied by filesystem policy | Open locally; publishing unblocked | Used authorized GitHub connector; did not bypass local restrictions | Published commits and remote heads verified |
| ENV-004 | GitHub connection initially absent; `gh` unavailable | Publishing unblocked | Connected GitHub, verified account; user created VoiceGuard and supplied URL | Repository write access and successful hosted CI confirmed |
| ENV-005 | Local GitHub/PyPI DNS resolution fails | Open | Retained zero-dependency core; used connector for remote Git operations/source metadata | `uv add` failure recorded; frozen offline environment passes |
| ENV-006 | Docker unavailable locally | Hosted verification available | Run actual Docker build/sample through GitHub Actions | Two previous hosted CI runs passed, including Docker |
| ENV-007 | Actions workflow collection URL rejected by connector | Workaround | Read supported run/job endpoints instead | Retrieved actual step conclusions and logs |
| ENV-008 | Local publication manifest output was truncated, so JSON parsing failed before upload | Fixed tooling issue | Increased the bounded command-output budget and parsed the complete manifest before any write | Complete 103,197-character manifest parsed; no partial remote write occurred |
| ENV-009 | Cached publication parent was unavailable after intervening messages; commit orchestration could not store a returned SHA | Fixed tooling issue | Re-read remote main, supplied its verified parent explicitly, and checked the resulting commit before moving the branch | Remote main verified at 2771d367bb10463beafbb0bc80a75a5b8ab7a7f6; no force update |

## VG-002 — Malformed-field validation

**Symptom:** JSON containing an array instead of event type/policy severity raised
`TypeError: unhashable type: list`, escaping the specified validation error handling.
**Cause:** Generated validators attempted hash membership before checking input type.
**Impact:** Invalid input could crash processing instead of returning a controlled
error. A false whole-call PASS was not observed.
**Fix:** Validate strings before membership; retain strict ContractError behavior.
**Files:** src/voiceguard/contracts.py; tests/test_engine.py.
**Regression:** test_malformed_field_types_fail_with_contract_error. Preserved after fix.
**Publication:** implementation commit 33eecf7.

## VG-003 — Missing identity in history evaluation

**Symptom:** A call without account_id received PASS from the frequency rule when
the supplied context claimed complete history.
**Cause:** The checker treated an empty match set as no prior contacts without first
establishing whose history was covered. Coverage also lacked an explicit identity binding.
**Impact:** False per-rule PASS. Whole-call result still required review because
unimplemented mandatory checks abstained; that did not excuse the rule defect.
**Fix:** Require customer/account, add history_account_id/history_customer_id to the
trusted context, and require coverage scope and time to match the current call.
**Files:** contracts.py, reference_checks.py, tests/test_references.py, simulator.py.
**Regression:** test_history_requires_customer_identity_even_with_complete_coverage.

## VG-004 — Conflicting historical call records

**Symptom:** Different customer/account data could be attached to the same historical
call_id without rejecting the context.
**Cause:** Record identifiers were unique, but logical-call payload consistency was
not validated before deduplicating by call_id.
**Fix:** Compare logical payloads ignoring delivery record ID; reject conflicting
payloads. Equivalent duplicate deliveries remain accepted and count once.
**Regression:** test_duplicate_call_records_count_once_but_conflicts_reject.

## Open implementation gaps (not disguised as fixed bugs)

| Gap | Consequence | Next required work |
|---|---|---|
| No semantic classifier | Threats, credential requests and prompt-injection compliance are not understood | Locked local model dependencies, reviewed family-separated data and evidence validation |
| No real trust/normalization adapter | Synthetic structured claims/context are not verified live financial evidence | Authenticated ingestion and authoritative snapshots; never trust public JSON flags |
| No API/PostgreSQL workers | No durable acceptance, idempotent ingestion or recovery guarantee | Transactional persistence, leases/fencing and actual database concurrency tests |
| No full redaction/dashboard | IDs/context are not safe for unrestricted public exposure | PII policy, access controls and tested API-backed UI |
| Public corpora not acquired | No imported dialogue robustness evaluation | Download pinned bytes, license notices, checksum and schema validation |
| No human-reviewed labels/scale benchmark | Regression counts cannot establish model accuracy or 100,000-call capacity | Independent review and measured end-to-end workloads |

## Entry format for future issues

Record ID, date, status, reproduction, actual failure, cause, impact, fix/workaround,
affected files, unchanged regression/test result and publication reference. Link
related changelog entries. Mark unresolved or partially mitigated issues explicitly.
