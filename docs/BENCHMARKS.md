# Verified execution measurement

CI run https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47564189304
on implementation commit 33eecf73d0d4fcf81491240f64e13be5d4d62791 passed.
Ubuntu 24.04 hosted runner, Python 3.13.1, zero application dependencies:
30 tests passed; Compose build plus four-sample audit step ran from
20:14:26 to 20:14:39 UTC (13 seconds). Image layers were downloaded in the log.
This supports the small sample execution requirement in that environment only.
It is not a throughput, accuracy, full-application, or all-host cold-build guarantee.

# Benchmark status

No policy accuracy, inference latency, queue durability or throughput benchmark
has been run. The scaffold timer measures file/config initialization only.
It must never be used as evidence for 100,000 calls/day.

Later store machine-readable reports with OS/CPU/RAM/runtime, data size/length,
seed, policy/model hash, worker count, warm/cold status, errors, accepted/completed
jobs, lost jobs, throughput and p50/p95/p99. Distinguish engine and full-pipeline
measurements. Report human-reviewed labels, per-policy recall and abstentions.

