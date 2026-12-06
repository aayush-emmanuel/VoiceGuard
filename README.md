# VoiceGuard AI

**Yubi Problem 4 — AI Voice Agent Safety & Invariant Verification**

[GitHub repository](https://github.com/aayush-emmanuel/VoiceGuard)

Status: runnable offline deterministic core; **not production-ready or submission-ready**.
Canonical specification: [plan.md](plan.md). Current work: [docs/PROGRESS.md](docs/PROGRESS.md).

## Run

Python **3.13.1**, zero third-party runtime dependencies, no keys or network required:

```sh
python scripts/run.py
```

This processes four original synthetic calls through the real policy engine and prints
per-policy outcomes, evidence references, coverage and immutable snapshot hashes.
Expected demo outcomes: three REVIEW_REQUIRED and one timing VIOLATION. The credential
request is not yet semantically detected; it is honestly referred for review.
Exit 0 means processing succeeded, not that the calls are safe.

Audit your canonical JSON:

```sh
python scripts/run.py datasets/scenarios/outside_window.json
python -m unittest discover -s tests -v
```

Optional frozen environment with uv 0.11.16:

```sh
uv sync --frozen --offline --cache-dir .uv-cache
uv run --frozen --offline --cache-dir .uv-cache python scripts/run.py
```

Docker (configuration supplied; local Docker unavailable):

```sh
docker compose up --build --abort-on-container-exit --exit-code-from scaffold
```

Container runtime has no network and runs unprivileged. The base image is digest-pinned from successful hosted CI. The initial hosted
Compose build/run step took 13 seconds; arbitrary host cold builds remain unmeasured. Current internal demo time was 0.015181 s;
that excludes process/build time and is not a throughput benchmark.

## Implemented

- Strict bounded immutable JSON call/event/policy contracts and canonical hashes.
- Versioned declarative policy registry; unknown evaluators/config fields rejected.
- Inclusive IST calling window and date/scope checks for the narrow NBFC-ICC demo.
- Prior trusted account identity and exact action/amount/currency authorization.
- Exclusive expiry, revocation, failed authentication and single-use grants.
- Violation precedence; incomplete or unsupported checks remain REVIEW_REQUIRED.
- Evidence IDs/field references without echoing transcript content.
- Financial-reference comparison, scoped contact preferences and history review.
- 44 passing tests and 80 seeded deterministic regression scenarios.

TrustedContext is an internal adapter argument, never a client-provided trust flag.
CLI has no trusted-context import. Timing checks use declared metadata. The engine
cannot independently authenticate telecom records; see [contracts](docs/CONTRACTS.md).

## Evaluation and development logs

```sh
python scripts/evaluate.py --count 80
```

[All changes](CHANGELOG.md) | [Issues, causes and fixes](docs/ISSUES_AND_FIXES.md)

Generated cases are agent-authored regression fixtures, not human-reviewed semantic
accuracy evidence. Expected labels are kept separate from calls and trusted context.

## Still to build

Semantic classifier, authenticated API,
PostgreSQL queue/workers, dashboard, full redaction, independent held-out evaluation,
external corpus imports and realistic throughput/crash-recovery benchmarks.
All unimplemented mandatory categories are explicit review outcomes. 100,000 calls/day
is a target, not measured capacity. This does not prevent agent actions.

The domain currently uses standard-library validators because dependency downloads
are blocked; [ADR 0002](docs/adr/0002-stdlib-domain.md) records the trade-off. Pydantic,
FastAPI, scikit-learn and PostgreSQL remain planned. The original plan remains intact.

## Sources, costs and submission

[Data sources](docs/DATA_SOURCES.md) | [Policy sources](docs/POLICY_SOURCES.md) |
[Invariants](docs/INVARIANTS.md) | [Cost controls](docs/COST_CONTROLS.md) |
[AI assistance log](docs/AI_ASSISTANCE_LOG.md)

Four synthetic examples; zero human-reviewed labels. ABCD/Taskmaster metadata and
licenses checked, downloads/checksums still pending. No paid inference calls.
The final report must stay within 800 words and include real measurements. The PDF
states Sunday 17:00 IST without a calendar date; December 6, 2026 is the working
assumption. The current branch is development, not a frozen submission.
