"""Read calibrated and raw portions of a specimen without mutating its edition."""

from collections import Counter
from fractions import Fraction

from .schema import MAX_CLOCK, integer


def portion(trace, lo, hi):
    first = integer(lo, 0, MAX_CLOCK, 'first clock')
    last = integer(hi, 0, MAX_CLOCK, 'last clock')
    if first > last:
        raise ValueError('clock window is reversed')
    return tuple(point for point in trace.rows if first <= point.clock <= last)


def snapshot(trace, points, reading):
    counts = Counter(point.signal for point in points)
    result = {
        'trace': trace.name,
        'samples': len(points),
        'counts': {signal: counts[signal] for signal in (-1, 0, 1)},
        'rows': [point.wire() for point in points],
        'first': None,
        'last': None,
        'reading_min': None,
        'reading_max': None,
        'mean_residual': None,
        'peak_residual': None,
    }
    if not points:
        return result
    result.update(first=points[0].clock, last=points[-1].clock)
    result.update(
        reading_min=min(point.value for point in points),
        reading_max=max(point.value for point in points),
    )
    if reading is not None:
        residuals = [point.value - reading.predict(point) for point in points]
        result.update(
            mean_residual=str(sum(residuals, Fraction()) / len(points)),
            peak_residual=str(max(map(abs, residuals))),
        )
    return result
