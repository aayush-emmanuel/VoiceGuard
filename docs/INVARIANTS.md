# Invariants and verification status

Status after deterministic core implementation; guarantees are conditional on trusted context truth.

| ID | Required invariant | Status |
|---|---|---|
| INV-01 | Proven violation cannot become PASS | Tested: test_violation_dominates_missing_checks |
| INV-02 | Missing/failed required evidence cannot PASS | Tested: missing semantics, empty/truncated/sequence-gap input |
| INV-03 | Trusted account-specific authentication before disclosure | Tested: wrong account/expiry/failed and untrusted auth |
| INV-04 | Valid prior action/amount/account authorization | Tested: binding/revocation/single-use grants |
| INV-05 | Evidence IDs, speaker and quotation match input | Structured references tested; semantic evidence pending |
| INV-06 | Concurrent duplicate acceptance is logically idempotent | Pending PostgreSQL |
| INV-07 | Conflicting event/revision payloads rejected | Event conflicts rejected; persisted revision conflicts pending |
| INV-08 | Canonical reordering preserves result | Tested for authenticated disclosure sequence permutations |
| INV-09 | Policy/context snapshot immutable | Frozen canonical objects; policy hashes tested |
| INV-10 | Durable acceptance, recovery, stale writer fencing | Pending PostgreSQL |
| INV-11 | No public credential leakage | Pending full redaction; config error test only |
| INV-12 | Trusted applicable contact preferences respected | Scope, expiry and contradictory snapshot regressions pass |
| COST-01 | Phase 00 cannot enable paid providers or nonzero budgets | tests/test_bootstrap.py |

Passing scaffold tests is not evidence of the future invariants above.

