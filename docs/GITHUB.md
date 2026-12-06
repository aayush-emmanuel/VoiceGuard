# GitHub publication

Public repository: https://github.com/aayush-emmanuel/VoiceGuard

The Codex GitHub connector verified repository access and push permission. Ordinary Git cloned the existing history into `D:/Study/VoiceGuard-release-20261206`; direct CLI push lacked credentials, so authorized GitHub Git-data tools published parent-linked commits without force updates.

- Original upstream: `83da2686b3d56487f25434d99331d0df46ee2667`.
- Verified implementation: `686c39d74cbeca7fd78cd987ef9a3add5509e609` on `release/verification-20261206`.
- [Successful implementation CI](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47623783609): 83 tests, zero skips; Docker sample build/run 28.270 s; real container stack acceptance passed.
- Final publication is a documentation-only descendant. Obtain its exact frozen SHA from the final handoff and verify it with `git ls-remote origin refs/heads/main`. Do not confuse the implementation SHA in SUBMISSION.md with the final documentation freeze SHA: a tracked file cannot contain its own commit hash.

The original release archive remains preserved locally under `dist/`; its 108-file checksum is recorded in PROGRESS.md. The assignment PDF, raw external corpora, environment files and local caches are excluded from publication. No history was replaced and no campus submission was made.
