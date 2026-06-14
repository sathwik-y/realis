"""Calibrated confidence (novel). Isotonic regression via Pool-Adjacent-Violators (PAV) maps
raw confidence to the empirically-observed match rate, so a reported 0.8 actually means ~80%.
Cold start (no samples) is the identity map. No heavy ML dependency — PAV is ~15 lines.
"""

from __future__ import annotations


def _mean(block: list[float]) -> float:
    return block[0] / block[1]


def fit_isotonic(samples: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Fit a non-decreasing step function to (predicted, actual) pairs. Returns block
    boundaries [(x_right, y_value), ...], non-decreasing in y."""
    if not samples:
        return []
    points = sorted(samples, key=lambda p: p[0])
    blocks: list[list[float]] = []  # [sum_y, count, x_right]
    for x, y in points:
        blocks.append([float(y), 1.0, float(x)])
        while len(blocks) >= 2 and _mean(blocks[-2]) > _mean(blocks[-1]):
            sum_y, count, x_right = blocks.pop()
            blocks[-1][0] += sum_y
            blocks[-1][1] += count
            blocks[-1][2] = x_right
    return [(b[2], b[0] / b[1]) for b in blocks]


def apply_isotonic(model: list[tuple[float, float]], x: float) -> float:
    if not model:
        return x  # identity until calibrated
    for x_right, y in model:
        if x <= x_right:
            return max(0.0, min(1.0, y))
    return max(0.0, min(1.0, model[-1][1]))


def reliability_curve(samples: list[tuple[float, float]], bins: int = 10) -> list[dict]:
    """Reliability-diagram data: per predicted-confidence bin, the mean predicted vs mean actual."""
    curve = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        last = b == bins - 1
        members = [(x, y) for x, y in samples if (lo <= x < hi) or (last and x == 1.0)]
        if members:
            xs = [x for x, _ in members]
            ys = [y for _, y in members]
            curve.append({
                "bin": round((lo + hi) / 2, 3),
                "predicted_mean": round(sum(xs) / len(xs), 3),
                "actual_mean": round(sum(ys) / len(ys), 3),
                "count": len(members),
            })
    return curve
