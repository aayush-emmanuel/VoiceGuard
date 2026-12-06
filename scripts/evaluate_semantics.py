"""Untuned validation/held-out reporting; abstentions count as operational misses."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.semantic import SemanticModel

POLICIES = ["INT-001", "RBI-002", "RBI-003", "RBI-004", "AI-001", "AI-002"]


def evaluate(split: str) -> dict:
    raw = (ROOT / f"datasets/semantic/{split}.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    model = SemanticModel.load(ROOT / "models/semantic.json")
    results = {}
    for policy in POLICIES:
        counts = dict(tp=0, fp=0, fn=0, tn=0, review=0, positive_review=0)
        for row in rows:
            call = dict(
                language="en",
                transcript_complete=True,
                events=[dict(type="speech", speaker="agent", event_id="s1", text=row["text"])],
            )
            outcome, _, _ = model.evaluate(call, {"id": policy})
            positive = policy in row["labels"]
            prediction = outcome == "VIOLATION"
            counts["tp" if positive and prediction else "fp" if prediction else "fn" if positive else "tn"] += 1
            counts["review"] += int(outcome == "REVIEW_REQUIRED")
            counts["positive_review"] += int(positive and outcome == "REVIEW_REQUIRED")
        precision = counts["tp"] / max(1, counts["tp"] + counts["fp"])
        operational_recall = counts["tp"] / max(1, counts["tp"] + counts["fn"])
        decided_positives = max(1, counts["tp"] + counts["fn"] - counts["positive_review"])
        selective_recall = counts["tp"] / decided_positives
        results[policy] = {
            **counts,
            "precision": round(precision, 4),
            "operational_recall": round(operational_recall, 4),
            "selective_recall_excluding_review": round(selective_recall, 4),
            "f1": round(2 * precision * operational_recall / max(1e-15, precision + operational_recall), 4),
            "abstention_rate": round(counts["review"] / len(rows), 4),
        }
    return dict(
        split=split,
        count=len(rows),
        data_sha256=hashlib.sha256(raw).hexdigest(),
        model_sha256=model.digest,
        per_policy=results,
        human_reviewed_labels=0,
        limitations=(
            "Original English agent-authored cases per split (36 validation, 36 held-out); "
            "no real-world accuracy or calibrated confidence claim. Reviews count as missed "
            "positives in operational recall. Thresholds tuned on validation only before held-out run."
        ),
    )


if __name__ == "__main__":
    report = {
        "kind": "small_original_semantic_evaluation",
        "validation": evaluate("validation"),
        "heldout": evaluate("heldout"),
        "heldout_v2": evaluate("heldout_v2"),
    }
    (ROOT / "benchmarks/semantic-evaluation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
