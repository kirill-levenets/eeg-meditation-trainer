"""The time a session's scored value spent in each 10-point band from 80 up (#160), from its scored ticks."""

from app.session.scoring import TICK_SECONDS

FLOOR, TOP, STEP = 80, 200, 10  # under 80, then 80–89 … 190–199, then 200 and over
_LAST = (TOP - FLOOR) // STEP + 1  # the index of "200 and over"


def band_times(values: list[float]) -> list[tuple[str, float]]:
    """(label, seconds) for under 80 and each band up to the one the highest value is in; they add up to the ticks'
    time. Empty for no ticks."""
    if not values:
        return []
    counts = [0] * (_LAST + 1)
    for value in values:
        counts[_band(value)] += 1
    return [(_label(i), counts[i] * TICK_SECONDS) for i in range(_band(max(values)) + 1)]


def _band(value: float) -> int:
    return 0 if value < FLOOR else min(int((value - FLOOR) // STEP) + 1, _LAST)


def _label(index: int) -> str:
    if index == 0:
        return f"under {FLOOR}"
    low = FLOOR + (index - 1) * STEP
    return f"{low} and over" if index == _LAST else f"{low}–{low + STEP - 1}"
