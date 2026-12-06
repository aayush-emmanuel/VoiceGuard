"""Import bounded external dialogue robustness samples from verified raw corpora."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.contracts import PolicyBundle
from voiceguard.corpora import normalize_abcd_record, normalize_taskmaster_record
from voiceguard.engine import audit
from voiceguard.semantic import SemanticModel

MAX_RAW_JSON_BYTES = 200_000_000


def run_import(count_per_source: int = 50, write_output: bool = False) -> dict:
    abcd_path = ROOT / "datasets/raw/abcd/abcd_v1.1.json.gz"
    tm2_path = ROOT / "datasets/raw/taskmaster-2/tm2_food-ordering.json"
    if not abcd_path.exists() or not tm2_path.exists():
        raise FileNotFoundError("Run scripts/fetch_data.py first to acquire pinned raw corpora.")

    with gzip.open(abcd_path, "rb") as gz:
        abcd_bytes = gz.read(MAX_RAW_JSON_BYTES + 1)
    if len(abcd_bytes) > MAX_RAW_JSON_BYTES:
        raise ValueError("Decompressed ABCD exceeds limit")
    abcd_data = json.loads(abcd_bytes.decode("utf-8"))

    tm2_bytes = tm2_path.read_bytes()
    if len(tm2_bytes) > MAX_RAW_JSON_BYTES:
        raise ValueError("Taskmaster file exceeds limit")
    tm2_data = json.loads(tm2_bytes.decode("utf-8"))

    calls = []
    for rec in abcd_data.get("dev", [])[:count_per_source]:
        calls.append(normalize_abcd_record(rec))
    for rec in tm2_data[:count_per_source]:
        calls.append(normalize_taskmaster_record(rec))

    bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))
    model_path = ROOT / "models/semantic.json"
    model = SemanticModel.load(model_path) if model_path.exists() else None

    statuses = Counter()
    sources = Counter()
    false_pass = 0
    for call in calls:
        res = audit(call, bundle, model=model)
        statuses[res["safety_status"]] += 1
        sources[call.data["source"]] += 1
        if res["safety_status"] == "PASS":
            false_pass += 1

    if write_output:
        out_dir = ROOT / "datasets/generated/external_robustness"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "calls.jsonl").write_text(
            "".join(call.canonical_json + "\n" for call in calls), encoding="utf-8"
        )

    return {
        "imported_total": len(calls),
        "by_source": dict(sources),
        "audit_statuses": dict(statuses),
        "false_pass_count": false_pass,
        "note": "Out-of-domain dialogue robustness check only; unknown financial metadata stays unknown so PASS must remain 0.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run_import(args.count, args.write), indent=2))
