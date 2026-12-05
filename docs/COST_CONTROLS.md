# Cost controls

## Implemented now

- Offline is the only accepted mode; nonzero request/token budgets fail startup.
- No external model client, inference call, paid audio service or model download.
- Current domain engine has zero third-party runtime dependencies.
- Small samples and targeted checks keep iteration cheap.

## Required before optional providers

- Explicit request/token ceilings per run, concurrency cap, maximum input/output,
  timeout and bounded retries. Every retry counts against budget.
- Atomic reservation across workers before dispatch, persisted usage afterwards.
  Reaching a cap yields review/deferred work, never a false PASS.
- Cache only under transcript + policy + context + model + configuration hash.
- Local deterministic checks first; offline trained classifier by default.
- Paid generation only for specific identified coverage gaps, not bulk load tests.
- No external call just because a provider key exists in the environment.
- No provider pricing assumption: verify actual rates before estimating monetary cost.

Agent/chat usage is separate from application API credits. This code cannot measure
or cap ChatGPT account usage. Use sequential small phase gates, reuse source notes,
run focused checks, and avoid unnecessary parallel agents/research/regeneration.

