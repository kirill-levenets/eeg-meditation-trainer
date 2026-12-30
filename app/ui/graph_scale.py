"""A graph's y axis, as pure maths: where a value sits between the plot's floor (0) and its top (1), the values its grid
lines are at, and how it writes a value."""
import math

from app.ui.formatting import format_compact

_STEP = 20.0  # the grid's step on a linear axis
_MAX_LINES = 20  # a step far below the scale gives way to a nicer one: each line has a label
LOG_FLOOR = 1000.0  # the headset's quietest band, Gamma 2, seldom goes under it
_LEAST_DECADES = 1000.0  # ... and a resting Delta often goes a thousand times higher: the axis seldom moves


class LinearAxis:
    """0 to `top`, a grid line every `step`."""

    def __init__(self, top: float, step: float = _STEP) -> None:
        self.top = top
        self._step = step if top / step <= _MAX_LINES else _nice_step(top)

    def heights(self, values: list[float]) -> list[float]:
        """Each value's height, 0 to 1, clamped: a list at a time, as a call per point costs a slow phone its redraw."""
        top = self.top
        return [min(max(v, 0.0) / top, 1.0) for v in values]

    def height(self, value: float) -> float:
        return self.heights([value])[0]

    def grid(self) -> list[float]:
        return [i * self._step for i in range(int(self.top / self._step) + 1)]

    @staticmethod
    def text(value: float) -> str:
        return f"{value:.0f}"


class CentredAxis(LinearAxis):
    """-`top` to `top`, zero in the middle."""

    def heights(self, values: list[float]) -> list[float]:
        top = self.top
        return [max(0.0, min((v / top + 1.0) * 0.5, 1.0)) for v in values]

    def grid(self) -> list[float]:
        return [self.top * k / 2 for k in range(-2, 3)]


class LogAxis(LinearAxis):
    """Powers of ten that hold every line's peak: values a hundred times apart, a Delta and a Gamma, both show. The
    floor is LOG_FLOOR, or under the quietest line's peak (the demo headset's powers are hundreds, not thousands)."""

    def __init__(self, peaks: list[float]) -> None:
        above_zero = [peak for peak in peaks if peak > 0] or [LOG_FLOOR]
        self.floor = min(LOG_FLOOR, 10.0 ** math.floor(math.log10(min(above_zero))))
        peak = max(*above_zero, self.floor * _LEAST_DECADES)
        decade = 10.0 ** math.floor(math.log10(peak))
        super().__init__(next(top for top in (decade, 3 * decade, 10 * decade) if top >= peak))

    def heights(self, values: list[float]) -> list[float]:
        floor, low, span = self.floor, math.log10(self.floor), math.log10(self.top / self.floor)
        return [min((math.log10(v) - low) / span, 1.0) if v > floor else 0.0 for v in values]

    def grid(self) -> list[float]:
        return [self.floor * 10 ** k for k in range(int(math.log10(self.top / self.floor) + 1e-9) + 1)]

    @staticmethod
    def text(value: float) -> str:
        return format_compact(value)


def _nice_step(top: float) -> float:
    """1, 2 or 5 times a power of ten, about a fifth of `top`."""
    raw_step = top / 5
    magnitude = 10 ** math.floor(math.log10(raw_step))
    normalized = raw_step / magnitude
    return magnitude * next((nice for limit, nice in ((1.5, 1), (3.5, 2), (7.5, 5)) if normalized <= limit), 10)
