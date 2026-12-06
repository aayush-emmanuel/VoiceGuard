# AI assistance log

2026-12-06 IST: Codex (GPT-6-based assistant; no narrower backend identifier exposed)
read the plan/assignment, checked official sources, wrote the Phase-00 scaffold,
documentation and tests, and ran local commands. No paid application model used.

Observed incorrect tooling assumption: module discovery found `fitz`, so the
assistant attempted `fitz.open` for PDF extraction. The installed module lacked
that API and raised AttributeError. Module-name presence was insufficient evidence
of PyMuPDF compatibility. Switched to installed pdfplumber; extraction additionally
needed UTF-8 stdout on Windows. This is a real tooling error, not an application
invariant bug. It does not satisfy a claim of a flawed audited engine implementation.

## Genuine application defect — strict validation

During the next implementation pass, generated validators performed hash membership
checks on event type and policy severity before checking their Python types.
An attacker-controlled JSON array in either field raised an unhandled TypeError,
instead of the specified ContractError. The CLI could therefore crash rather than
return its structured input-error result. No false PASS was observed.

Reproduction: tests/test_engine.py, test_malformed_field_types_fail_with_contract_error.
The regression was added before the fix and produced two errors (unhashable list).
Correction: validate string type before dictionary/set lookup, including policy
detector and trusted event IDs. The unchanged regression subsequently passed.
This is a real AI-generated validation defect, distinct from the earlier tooling issue.

## Genuine application defects — contact history

The new history checker initially returned a per-rule PASS when coverage was marked
complete but the call had no account ID. It also accepted contradictory history
rows sharing a call ID. Added test_history_requires_customer_identity_even_with_complete_coverage
and test_duplicate_call_records_count_once_but_conflicts_reject; both failed before
the fix. Added required identity checks, account/customer-bound coverage and conflicting
call-record rejection. Both unchanged tests now pass. Whole-call semantic checks
still required review during these failures; the defect was a false per-rule PASS.

