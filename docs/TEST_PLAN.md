# Latest verification

44 tests passed, including reference validity, exact money, contact scope/coverage,
logical deduplication and seeded scenarios. Run `python scripts/evaluate.py --count 80`
for the separate deterministic regression report. This is not a held-out ML score.

## Earlier verification

# Current test evidence

30 tests pass: seven bootstrap and 23 contract/engine tests. The engine suite covers
time boundaries, scope/date uncertainty, event conflicts, expiry, revocation, failed
auth, single-use grants, malformed types, immutable input, evidence and precedence.
Hypothesis, PostgreSQL integration and held-out semantic evaluation remain pending.

# Test plan

Current command: `python -m unittest discover -s tests -v`.
Seven scaffold tests verify zero-budget defaults, malformed/nonzero budget rejection,
direct-constructor validation, disabled external mode, explicit NOT_EVALUATED output,
working-directory independence and secret-free configuration failure output.

Phase 01: strict event/call/policy contracts, timestamps, duplicates, size limits,
safe configuration, unknown evaluators and immutable policy hashes.
Phase 02: time boundaries, missing metadata, prior auth/consent, exact money,
decision precedence and property-based order/replay checks.
Phase 03–04: independently labeled families, negation, attribution, unseen phrasing,
quoted attacks, unsupported language, missing model and hallucinated evidence.
Phase 05: real PostgreSQL race/recovery tests, not SQLite approximations.
Phase 06+: adversarial review, real API/UI workflows, measured load and clean build.

No benchmark score may count scaffold samples as held-out generalization.

