import math
from collections.abc import Sequence

import numpy as np


def aggregate_scores(scores: Sequence[float | None], threshold: float = 0.5) -> dict:
    """Statistics across usable frame maxima, never an identity or authenticity verdict."""
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between 0 and 1.")
    usable = [score for score in scores if score is not None]
    if any(not math.isfinite(score) or not 0 <= score <= 1 for score in usable):
        raise ValueError("Scores must be finite values between 0 and 1.")
    return {
        "strategy": "maximum analyzed face score per frame; statistics over usable frames",
        "threshold": threshold,
        "sampled_frames": len(scores),
        "usable_frames": len(usable),
        "usable_frame_fraction": len(usable) / len(scores) if scores else 0,
        "median": float(np.median(usable)) if usable else None,
        "maximum": max(usable) if usable else None,
        "p90": float(np.percentile(usable, 90, method="linear")) if usable else None,
        "fraction_exceeding_threshold": sum(score >= threshold for score in usable) / len(usable)
        if usable
        else None,
    }
