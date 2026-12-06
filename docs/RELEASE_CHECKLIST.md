# Release checklist — 2026-12-06 IST

Implementation `686c39d74cbeca7fd78cd987ef9a3add5509e609`; [actual hosted evidence](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47623783609). Final documentation freeze and remote SHA are verified separately in the release handoff.

| Assignment/release gate | Status and evidence |
|---|---|
| Required layout | VERIFIED: README, SUBMISSION, Dockerfile, src, tests present |
| Reproducible dependencies | VERIFIED: frozen uv lock check, hash-required CI/container install, Python and PostgreSQL image digests pinned |
| One command builds and evaluates samples within 3 minutes | VERIFIED on hosted Ubuntu runner: 28.270 s cold Docker build/run |
| Automated invariant and adversarial verification | VERIFIED: 83 tests passed, zero skipped; all 10 PostgreSQL cases executed |
| Real packaged API/queue/worker | VERIFIED: ingestion, replay, worker VIOLATION, review packet endpoint |
| Dynamic evaluation | 80/80 generated deterministic regression; current semantic held-out report; statistical errors and 0 human-reviewed labels disclosed |
| Quantitative scale | LIMITED: historical 10k engine/in-memory load baselines; no full PostgreSQL sustained-load claim |
| Report | Eight required sections, under 800 words; confirmed candidate identity; essentially complete AI authorship and genuine defects disclosed |
| Privacy and publication | Checked source-only manifest and credential patterns; private PDF/raw corpora/caches excluded; history preserved |
| Final SHA and campus form | Exact final SHA supplied separately after main/CI verification; user submits form |

Remaining limitations: English-only fallible classifier, no independently human-reviewed labels, no interactive browser test or live voice call, no production certification. These are not hidden by PASS labels or throughput estimates. No optional integrations are required for the default offline run.
