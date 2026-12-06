# GitHub & Release Publication Status

Verified repository: https://github.com/aayush-emmanuel/VoiceGuard
Owner authenticated as `aayush-emmanuel`.
Last verified remote `HEAD` / `refs/heads/main` (via `git ls-remote` 2026-12-06 IST):
`83da2686b3d56487f25434d99331d0df46ee2667`

## Current Session Blocker (`ENV-003`)
- Local `.git` metadata does not exist in `d:\Study\YUBI Assesment` (prohibited by prior workspace policy; preserved per `AGENTS.md`).
- Windows Credential Manager holds no GitHub credentials (`cmdkey /list`), and this Antigravity session has no GitHub connector tool.
- Therefore, workspace changes implemented after `83da2686b3d56487f25434d99331d0df46ee2667` are **NOT yet pushed to GitHub**.

## Portable Release Bundle & Recovery Procedure
A clean source-only release bundle (excluding `.venv`, `.uv-cache`, `datasets/raw`, `datasets/generated`, `*.pdf`, `__pycache__`) and exact manifests relative to `83da2686` are generated at:
- `dist/voiceguard-source-release.zip`
- `dist/RELEASE_MANIFEST.json` (SHA-256 of every packaged file)
- `dist/CHANGE_MANIFEST.json` (added/modified/deleted files vs `83da2686`)

To publish safely from an authorized Git environment:
```sh
git clone https://github.com/aayush-emmanuel/VoiceGuard.git voiceguard-publish
cd voiceguard-publish
# Extract dist/voiceguard-source-release.zip over the working tree (preserving .git)
git status
git diff
git add -A
git commit -m "feat: add 6-policy semantic model, corpora, API/Vapi/UI, benchmarks and release docs"
git push origin main
git rev-parse HEAD
```
Verify hosted GitHub Actions (`Offline core and PostgreSQL CI`) passes all `78` tests (including `test_postgres.py` against `postgres:16.6-bookworm`) and Docker Compose before recording the final frozen SHA in external submission channels.
