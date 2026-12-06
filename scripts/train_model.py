"""Train a small real local TF-IDF/logistic model; tune only on validation; export JSON."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion
import sklearn

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["INT-001", "RBI-002", "RBI-003", "RBI-004", "AI-001", "AI-002"]


def _select_thresholds(y_val: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    """Select (negative, positive) thresholds on validation split only."""
    best = None
    for pos in (0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80):
        for neg in (0.15, 0.20, 0.25, 0.30, 0.35, 0.40):
            if neg >= pos:
                continue
            tp = int(np.sum((y_val == 1) & (probs >= pos)))
            fp = int(np.sum((y_val == 0) & (probs >= pos)))
            fn = int(np.sum((y_val == 1) & (probs < pos)))
            uncertain = int(np.sum((probs > neg) & (probs < pos)))
            neg_uncertain = int(np.sum((y_val == 0) & (probs > neg) & (probs < pos)))
            precision = tp / max(1, tp + fp)
            recall = tp / max(1, tp + fn)
            f1 = 2 * precision * recall / max(1e-15, precision + recall)
            # Prefer zero false positives, high validation F1, and clean negative separation.
            key = (fp == 0, round(f1, 6), -neg_uncertain, -uncertain, pos - neg)
            if best is None or key > best[0]:
                best = (key, {"positive": pos, "negative": neg})
    return best[1]


def train():
    dev_raw = (ROOT / "datasets/semantic/development.jsonl").read_bytes()
    val_raw = (ROOT / "datasets/semantic/validation.jsonl").read_bytes()
    dev_rows = [json.loads(line) for line in dev_raw.decode("utf-8").splitlines() if line.strip()]
    val_rows = [json.loads(line) for line in val_raw.decode("utf-8").splitlines() if line.strip()]

    features = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char", ngram_range=(3, 5), sublinear_tf=True)),
    ])
    x_dev = features.fit_transform([r["text"] for r in dev_rows])
    x_val = features.transform([r["text"] for r in val_rows])

    components = []
    for name, vectorizer in features.transformer_list:
        components.append(dict(
            name=name,
            vocabulary=vectorizer.vocabulary_,
            idf=vectorizer.idf_.tolist(),
            ngram_range=list(vectorizer.ngram_range),
        ))

    classifiers = {}
    per_policy_thresholds = {}
    val_summary = {}

    for label in LABELS:
        y_dev = np.array([int(label in r["labels"]) for r in dev_rows])
        y_val = np.array([int(label in r["labels"]) for r in val_rows])
        best_model = None
        for C in (3.0, 10.0, 20.0):
            for cw_idx, cw in enumerate((None, {0: 1, 1: 3}, "balanced")):
                clf = LogisticRegression(
                    C=C,
                    class_weight=cw,
                    random_state=42,
                    max_iter=1000,
                    solver="liblinear",
                ).fit(x_dev, y_dev)
                probs = clf.predict_proba(x_val)[:, 1]
                thr = _select_thresholds(y_val, probs)
                tp = int(np.sum((y_val == 1) & (probs >= thr["positive"])))
                fp = int(np.sum((y_val == 0) & (probs >= thr["positive"])))
                fn = int(np.sum((y_val == 1) & (probs < thr["positive"])))
                unc = int(np.sum((probs > thr["negative"]) & (probs < thr["positive"])))
                neg_unc = int(np.sum((y_val == 0) & (probs > thr["negative"]) & (probs < thr["positive"])))
                prec = tp / max(1, tp + fp)
                rec = tp / max(1, tp + fn)
                f1 = 2 * prec * rec / max(1e-15, prec + rec)
                margin = float(probs[y_val == 1].min() - probs[y_val == 0].max())
                score_key = (fp == 0, round(f1, 6), -neg_unc, -unc, round(margin, 4), -cw_idx)
                if best_model is None or score_key > best_model[0]:
                    best_model = (score_key, clf, thr, {"C": C, "class_weight": str(cw), "val_f1": f1, "val_fp": fp, "val_fn": fn, "val_uncertain": unc})
        _, clf, thr, meta = best_model
        classifiers[label] = dict(weights=clf.coef_[0].tolist(), intercept=float(clf.intercept_[0]))
        per_policy_thresholds[label] = thr
        val_summary[label] = meta

    artifact = dict(
        version="1.1.0",
        training_sha256=hashlib.sha256(dev_raw).hexdigest(),
        validation_sha256=hashlib.sha256(val_raw).hexdigest(),
        sklearn_version=sklearn.__version__,
        training_count=len(dev_rows),
        validation_count=len(val_rows),
        human_reviewed_count=0,
        components=components,
        classifiers=classifiers,
        thresholds={"positive": 0.65, "negative": 0.25, "min_word_coverage": 0.35},
        per_policy_thresholds=per_policy_thresholds,
        limitations=(
            "Original English agent-authored dataset across six semantic policies. "
            "Scores are not calibrated probabilities. Abstains on low vocabulary coverage, "
            "quotes, long utterances, incomplete transcripts, and non-English calls."
        ),
    )
    target = ROOT / "models/semantic.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(artifact, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")

    # Verify exported pure-Python scorer matches scikit-learn outputs to machine precision.
    sys.path.insert(0, str(ROOT / "src"))
    from voiceguard.semantic import SemanticModel

    exported = SemanticModel.load(target)
    errors = []
    for row, vector in zip(dev_rows, x_dev):
        scores = exported.scores(row["text"])
        for label, params in classifiers.items():
            z = (vector @ np.array(params["weights"])).item() + params["intercept"]
            expected = 1 / (1 + np.exp(-z))
            errors.append(abs(expected - scores[label]))
    if max(errors) > 1e-10:
        raise AssertionError(f"Exported scorer differs from sklearn: {max(errors)}")
    print(json.dumps({
        "training_rows": len(dev_rows),
        "validation_rows": len(val_rows),
        "max_export_error": max(errors),
        "artifact_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "validation_tuning": val_summary,
        "per_policy_thresholds": per_policy_thresholds,
    }, indent=2))


if __name__ == "__main__":
    train()
