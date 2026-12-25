import math
from collections.abc import Sequence


def classification_metrics(
    labels: Sequence[int], scores: Sequence[float], threshold: float
) -> dict:
    """Binary labeled-example metrics; undefined ratios/AUC remain None."""
    if len(labels) != len(scores) or not 0 <= threshold <= 1:
        raise ValueError(
            "Labels/scores must have matching lengths and threshold must be in [0, 1]."
        )
    if any(label not in (0, 1) for label in labels):
        raise ValueError("Labels must be 0 (real) or 1 (manipulated).")
    if any(not math.isfinite(score) or not 0 <= score <= 1 for score in scores):
        raise ValueError("Scores must be finite values in [0, 1].")
    tp = sum(label == 1 and score >= threshold for label, score in zip(labels, scores, strict=True))
    fp = sum(label == 0 and score >= threshold for label, score in zip(labels, scores, strict=True))
    fn = sum(label == 1 and score < threshold for label, score in zip(labels, scores, strict=True))
    tn = len(labels) - tp - fp - fn
    positive_rank_sum = 0.0
    ordered = sorted(zip(scores, labels, strict=True))
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        rank = (index + 1 + end) / 2  # Average rank for ties, ranks start at one.
        positive_rank_sum += rank * sum(label for _, label in ordered[index:end])
        index = end
    positives, negatives = sum(labels), len(labels) - sum(labels)
    auc = (
        (positive_rank_sum - positives * (positives + 1) / 2) / (positives * negatives)
        if positives and negatives
        else None
    )
    return {
        "threshold": threshold,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        "roc_auc": auc,
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "usable_examples": len(labels),
    }
