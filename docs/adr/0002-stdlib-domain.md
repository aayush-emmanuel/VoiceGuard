# ADR 0002: Offline strict JSON domain core

2026-12-06: accepted as an explicit change from the proposed Pydantic/YAML core.
uv add pydantic==2.11.3 PyYAML==6.0.2 failed because pypi.org DNS is unavailable.
It left pyproject/lock unchanged. Using globally installed packages would silently
break frozen reproduction. Instead use bounded JSON parsing, frozen dataclasses,
explicit validators, and independently authored unittest cases with zero dependencies.

Trade-off: more handwritten validation; fuzz/property testing is especially valuable.
A malformed-list regression already exposed an unchecked hash lookup and was fixed.
Future API schemas may use Pydantic after compatible dependencies are locked. Keep
the domain importable independently; do not add a second divergent source of rules.
No YAML expressions or arbitrary evaluator names are executed.
