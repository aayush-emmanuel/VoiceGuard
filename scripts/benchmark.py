"""Reproducible local engine, semantic, and hybrid evaluation benchmarks.

Distinguishes deterministic-only vs hybrid (deterministic + TF-IDF semantic)
in-process throughput and latency from unmeasured PostgreSQL pipeline I/O.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import platform
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.contracts import Call, PolicyBundle
from voiceguard.engine import audit
from voiceguard.semantic import SemanticModel
from voiceguard.simulator import generate


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(round((p / 100.0) * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def run_throughput_benchmark(count: int, bundle: PolicyBundle, model: SemanticModel | None, label: str) -> dict:
    # Pre-generate fixtures so generator overhead is separated from audit throughput.
    cases = list(generate(20261206, min(count, 10000)))
    if count > len(cases):
        repeats = (count + len(cases) - 1) // len(cases)
        cases = (cases * repeats)[:count]

    # Warm-up pass
    for c in cases[:10]:
        audit(c.call, bundle, c.context, model=model)

    latencies_ms: list[float] = []
    outcomes: Counter[str] = Counter()
    tracemalloc.start()
    t0 = time.perf_counter()
    for c in cases:
        s = time.perf_counter()
        res = audit(c.call, bundle, c.context, model=model)
        latencies_ms.append((time.perf_counter() - s) * 1000.0)
        outcomes[res["safety_status"]] += 1
    total_s = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    latencies_ms.sort()
    throughput = count / max(total_s, 1e-9)
    return {
        "mode": label,
        "calls": count,
        "elapsed_seconds": round(total_s, 4),
        "throughput_calls_per_sec": round(throughput, 2),
        "daily_capacity_24h_single_worker": int(throughput * 86400),
        "headroom_vs_24h_avg_1_16_cps": round(throughput / 1.1574, 2),
        "headroom_vs_10h_peak_8_33_cps": round(throughput / 8.3333, 2),
        "headroom_vs_10x_burst_83_3_cps": round(throughput / 83.3333, 2),
        "latency_ms": {
            "p50": round(_percentile(latencies_ms, 50), 4),
            "p95": round(_percentile(latencies_ms, 95), 4),
            "p99": round(_percentile(latencies_ms, 99), 4),
            "max": round(latencies_ms[-1], 4),
        },
        "peak_python_heap_mib": round(peak_bytes / (1024 * 1024), 3),
        "safety_outcomes": dict(outcomes),
    }


def compare_ablation_on_heldout(bundle: PolicyBundle, model: SemanticModel) -> dict:
    raw = (ROOT / "datasets/semantic/heldout.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    semantic_policies = ["INT-001", "RBI-002", "RBI-003", "RBI-004", "AI-001", "AI-002"]
    modes = {}
    for mode_name, use_model in [("rule_only_no_model", None), ("hybrid_rule_plus_semantic", model)]:
        per_policy = {}
        for pol in semantic_policies:
            tp = fp = fn = tn = rev = 0
            for row in rows:
                call = Call.from_dict({
                    "schema_version": "1.0",
                    "source": "heldout",
                    "call_id": row["id"],
                    "revision": 1,
                    "language": "en",
                    "transcript_complete": True,
                    "jurisdiction": "IN",
                    "entity_type": "NBFC-ICC",
                    "loan_type": "non_microfinance",
                    "purpose": "overdue_loan_recovery",
                    "direction": "outbound",
                    "started_at": "2026-12-06T10:00:00+05:30",
                    "events": [{"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent", "text": row["text"]}],
                })
                res = audit(call, bundle, model=use_model)
                outcome = next(r["outcome"] for r in res["results"] if r["policy_id"] == pol)
                pos = pol in row["labels"]
                pred = outcome == "VIOLATION"
                if pos and pred:
                    tp += 1
                elif pred:
                    fp += 1
                elif pos:
                    fn += 1
                else:
                    tn += 1
                if outcome == "REVIEW_REQUIRED":
                    rev += 1
            prec = tp / max(1, tp + fp)
            rec = tp / max(1, tp + fn)
            per_policy[pol] = {
                "tp": tp, "fp": fp, "fn": fn, "tn": tn, "review": rev,
                "precision": round(prec, 4),
                "operational_recall": round(rec, 4),
                "f1": round(2 * prec * rec / max(1e-15, prec + rec), 4),
            }
        modes[mode_name] = per_policy
    return {"heldout_count": len(rows), "modes": modes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--counts", nargs="+", type=int, default=[1000, 10000])
    args = parser.parse_args()

    bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))
    model = SemanticModel.load(ROOT / "models/semantic.json")

    runs = []
    for count in args.counts:
        runs.append(run_throughput_benchmark(count, bundle, None, f"deterministic_only_{count}"))
        runs.append(run_throughput_benchmark(count, bundle, model, f"hybrid_in_process_{count}"))

    report = {
        "kind": "measured_in_process_performance_and_ablation",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
            "policy_hash": bundle.digest,
            "model_hash": model.digest,
        },
        "throughput_runs": runs,
        "ablation_heldout": compare_ablation_on_heldout(bundle, model),
        "limitations": (
            "In-process engine/model measurements only. PostgreSQL network/transaction I/O, "
            "HTTP parsing, and multi-worker contention are NOT included because PostgreSQL/Docker "
            "are unavailable on this Windows host. End-to-end DB/API tests run in hosted CI."
        ),
    }
    out = ROOT / "benchmarks/engine-performance.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
