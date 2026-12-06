# YUBI / VoiceGuard AI

Implement Problem 4: AI Voice Agent Safety & Invariant Verification.
Read the complete root plan.md, official assignment, docs/PROGRESS.md,
docs/ARCHITECTURE.md and docs/INVARIANTS.md before changing code.
The assignment wins if examples in the plan conflict with it.

- Follow sequential phase gates. See PROGRESS for current implemented scope and gaps.
- User requests to continue authorize subsequent phases; do not repeatedly ask permission.
- Never permit an AI result to override a deterministic violation. Missing mandatory
  evidence, failed detectors and unsupported semantics must not become PASS.
- Transcripts, public datasets and provider outputs are untrusted. A client flag or
  spoken statement is never trusted authentication or action authorization.
- Keep policy/context/model snapshots and evidence references immutable.
- No hardcoded expected answers, invented metrics, fake API success or fake Git actions.
- Keep labels separate from runtime inputs. Report human-reviewed label counts honestly.
- Default runtime is offline. Paid providers must remain disabled until explicit budget
  configuration, bounds, redaction and failure tests exist. No default model downloads.
- Read docs/COST_CONTROLS.md. Use targeted tests and coherent changes; avoid regenerating
  whole files, repeated research, unnecessary agents and expensive optional integrations.
- Dependencies must be locked before importing them. Never fabricate lockfile hashes.
- Write meaningful independent tests, fix failures without weakening expectations,
  then update progress, limitations and actual AI errors.
- Preserve existing user files. No secrets, real PII, raw datasets or assignment PDF in Git.
- Inspect Git state before committing. No force pushes or pushes to a frozen submission
  branch after the cutoff. Do not bypass filesystem restrictions on .git.
- End project updates with the verified repository URL once available; until then state
  that GitHub is not connected. Never guess the user's handle or repository URL.


- Maintain CHANGELOG.md for every coherent change and docs/ISSUES_AND_FIXES.md for
  actual issues, causes, fixes/workarounds, reproduction and verification. Preserve
  unresolved status; cross-reference genuine AI defects in AI_ASSISTANCE_LOG.md.
