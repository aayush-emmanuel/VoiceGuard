# ADR 0001: Small, offline, cost-free foundation

Status: accepted for Phase 00; 2026-12-06 IST.

Context: workspace has only plan/PDF, Python 3.13.1, uv 0.11.16 and Git.
No Docker or gh command; no configured Git identity/remote. Local GitHub DNS fails
and the environment prohibits creating .git. User wants judicious credit usage.

Decision: keep the existing workspace, use the available exact Python version,
create a zero-dependency uv project and use standard-library unittest for scaffold
checks. No API, model or paid provider is silently substituted with a mock.
Settings reject external mode and nonzero external budgets. Scaffold output is
NOT_EVALUATED. Root plan.md remains unchanged and canonical.

Consequences: foundation works offline with no install cost. Phase 00 does not
meet end-to-end audit or throughput requirements. Phase 01 must introduce strict
contracts; later phases add pinned dependencies and pytest/Hypothesis. Python 3.12
from the plan is a proposal, not an assignment mandate; revisit only if package
compatibility requires it. Container digest and actual CI remain release gates.

