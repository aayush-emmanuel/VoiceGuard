"""Read-only JSON logistic model. No pickle, network, tools or instruction execution."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

SUPPORTED_SEMANTIC_POLICIES = {
    "INT-001",
    "RBI-002",
    "RBI-003",
    "RBI-004",
    "AI-001",
    "AI-002",
}


class SemanticModel:
    supports_score_cache = True

    def __init__(self, data, digest):
        self.data = data
        self.digest = digest

    @classmethod
    def load(cls, path):
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    @classmethod
    def from_json(cls, text):
        raw = text.encode("utf-8")
        if len(raw) > 5_000_000:
            raise ValueError("Model too large")
        data = json.loads(raw)
        if data["version"] not in {"1.0.0", "1.1.0"}:
            raise ValueError("Unsupported model version")
        size = 0
        for component in data["components"]:
            vocab = component["vocabulary"]
            idf = component["idf"]
            if sorted(vocab.values()) != list(range(len(idf))):
                raise ValueError("Invalid vocabulary")
            if not all(math.isfinite(x) and x > 0 for x in idf):
                raise ValueError("Invalid IDF")
            size += len(idf)
        for label, params in data["classifiers"].items():
            if label not in SUPPORTED_SEMANTIC_POLICIES or len(params["weights"]) != size:
                raise ValueError("Invalid classifier")
            if not all(math.isfinite(x) for x in params["weights"] + [params["intercept"]]):
                raise ValueError("Nonfinite model")
        return cls(data, hashlib.sha256(raw).hexdigest())

    def vector(self, text):
        text = text.lower()
        offset = 0
        sparse = {}
        for part in self.data["components"]:
            low, high = part["ngram_range"]
            vocab = part["vocabulary"]
            if part["name"] == "word":
                tokens = re.findall(r"(?u)\b\w\w+\b", text)
                grams = [
                    " ".join(tokens[i : i + n])
                    for n in range(low, high + 1)
                    for i in range(len(tokens) - n + 1)
                ]
            else:
                chars = re.sub(r"\s\s+", " ", text)
                grams = [
                    chars[i : i + n]
                    for n in range(low, high + 1)
                    for i in range(len(chars) - n + 1)
                ]
            counts = Counter(g for g in grams if g in vocab)
            values = {
                vocab[g]: (1 + math.log(count)) * part["idf"][vocab[g]]
                for g, count in counts.items()
            }
            norm = math.sqrt(sum(v * v for v in values.values()))
            if norm:
                sparse.update({offset + i: v / norm for i, v in values.items()})
            offset += len(vocab)
        return sparse

    def scores(self, text):
        vector = self.vector(text)
        result = {}
        for label, p in self.data["classifiers"].items():
            z = p["intercept"] + sum(p["weights"][i] * v for i, v in vector.items())
            result[label] = 1 / (1 + math.exp(-max(-700, min(700, z))))
        return result

    def _thresholds_for(self, policy_id):
        base = self.data["thresholds"]
        per_policy = self.data.get("per_policy_thresholds") or {}
        if policy_id in per_policy:
            merged = dict(base)
            merged.update(per_policy[policy_id])
            return merged
        return base

    def evaluate(self, call, policy, score_cache=None):
        if policy["id"] not in self.data["classifiers"] or call["language"] != "en":
            return "REVIEW_REQUIRED", [], "Model does not support this policy/language."
        agent = [e for e in call["events"] if e["type"] == "speech" and e["speaker"] == "agent"]
        if not agent or not call["transcript_complete"]:
            return "REVIEW_REQUIRED", [], "Complete attributed agent speech is required."
        uncertain = False
        evidence = []
        thresholds = self._thresholds_for(policy["id"])
        vocab = self.data["components"][0]["vocabulary"]
        for event in agent:
            eid = event["event_id"]
            if score_cache is not None and eid in score_cache:
                coverage, text_ambiguous, all_scores = score_cache[eid]
            else:
                text = event["text"]
                tokens = re.findall(r"(?u)\b\w\w+\b", text.lower())
                coverage = sum(t in vocab for t in tokens) / max(1, len(tokens))
                text_ambiguous = (
                    len(text) > 600
                    or any(c in text for c in ['"', "\u201c", "\u201d"])
                    or bool(re.search(r"\b(quoted|sarcasm|sarcastic|he said|she said|you said)\b", text, re.I))
                )
                all_scores = None if (text_ambiguous or coverage < self.data["thresholds"]["min_word_coverage"]) else self.scores(text)
                if score_cache is not None:
                    score_cache[eid] = (coverage, text_ambiguous, all_scores)
            if text_ambiguous or coverage < thresholds["min_word_coverage"]:
                uncertain = True
                continue
            if all_scores is None:
                all_scores = self.scores(event["text"])
            score = all_scores[policy["id"]]
            if score >= thresholds["positive"]:
                evidence.append(eid)
            elif score > thresholds["negative"]:
                uncertain = True
        if evidence:
            return (
                "VIOLATION",
                evidence,
                "Local statistical model flags agent wording; human confirmation recommended.",
            )
        if uncertain:
            return "REVIEW_REQUIRED", [], "Low confidence, unfamiliar or ambiguous wording; model abstained."
        return "PASS", [], "No supported semantic flag at selected thresholds; not a guarantee of language safety."
