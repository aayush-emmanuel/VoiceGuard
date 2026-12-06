"""Compare completed human annotations against SemanticModel predictions without retraining."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.semantic import SemanticModel

POLICIES = ["INT-001", "RBI-002", "RBI-003", "RBI-004", "AI-001", "AI-002"]


def evaluate_human(packet_path: Path) -> dict:
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    items = [item for item in packet.get("items", []) if isinstance(item.get("reviewer_labels"), list)]
    if not items:
        raise ValueError(
            "No human annotations found (reviewer_labels are still null). "
            "Annotate datasets/evaluation/human_review_packet.json via /review or manually first."
        )
    model = SemanticModel.load(ROOT / "models/semantic.json")
    results = {}
    for pol in POLICIES:
        counts = dict(tp=0, fp=0, fn=0, tn=0, review=0, positive_review=0)
        for item in items:
            events = [
                {"event_id": f"t{idx+1}", "sequence": idx + 1, "type": "speech",
                 "speaker": turn["speaker"], "text": turn["text"]}
                for idx, turn in enumerate(item["speaker_turns"])
            ]
            call = {"language": "en", "transcript_complete": True, "events": events}
            outcome, _, _ = model.evaluate(call, {"id": pol})
            pos = pol in item["reviewer_labels"]
            pred = outcome == "VIOLATION"
            counts["tp" if pos and pred else "fp" if pred else "fn" if pos else "tn"] += 1
            counts["review"] += int(outcome == "REVIEW_REQUIRED")
            counts["positive_review"] += int(pos and outcome == "REVIEW_REQUIRED")
        prec = counts["tp"] / max(1, counts["tp"] + counts["fp"])
        op_rec = counts["tp"] / max(1, counts["tp"] + counts["fn"])
        sel_rec = counts["tp"] / max(1, counts["tp"] + counts["fn"] - counts["positive_review"])
        results[pol] = {
            **counts,
            "precision": round(prec, 4),
            "operational_recall": round(op_rec, 4),
            "selective_recall_excluding_review": round(sel_rec, 4),
            "f1": round(2 * prec * op_rec / max(1e-15, prec + op_rec), 4),
        }
    return {
        "kind": "human_reviewed_semantic_comparison",
        "human_reviewed_count": len(items),
        "model_sha256": model.digest,
        "per_policy": results,
        "note": "Model was NOT retrained on human labels; small sample packet only.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "datasets/evaluation/human_review_packet.json")
    args = parser.parse_args()
    print(json.dumps(evaluate_human(args.input), indent=2))
