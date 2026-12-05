# Benchmark status

No policy accuracy, inference latency, queue durability or throughput benchmark
has been run. The scaffold timer measures file/config initialization only.
It must never be used as evidence for 100,000 calls/day.

Later store machine-readable reports with OS/CPU/RAM/runtime, data size/length,
seed, policy/model hash, worker count, warm/cold status, errors, accepted/completed
jobs, lost jobs, throughput and p50/p95/p99. Distinguish engine and full-pipeline
measurements. Report human-reviewed labels, per-policy recall and abstentions.

