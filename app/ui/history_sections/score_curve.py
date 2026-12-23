"""The small score line at the end of a History row: how the session went, over the target it was scored against."""
from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivy.uix.widget import Widget

from app.ui.graph_kinds import METRICS_COLORS
from app.ui.theme import C, ThemedColor

_MARGIN = dp(10)  # over and under the curve in its row


class ScoreCurve(Widget):
    """A session's score line and its target's; nothing for one with no curve (yet)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._curve: tuple = ()  # (score, its target or None) per part of the session, as shares of the height
        self._role = None
        with self.canvas:
            ThemedColor(C.THRESHOLD_LINE)
            self._target = Line(width=1)
            self._colour = Color(1, 1, 1, 1)
            self._line = Line(width=dp(0.6))
        self.bind(pos=self._draw, size=self._draw)
        C.add_listener(self._paint)

    def show(self, curve: tuple, metric_key: str) -> None:
        """`metric_key`: the scored series, whose colour on the graphs the line takes; no one series' (a program, a set
        of several metrics): a neutral one."""
        self._role = METRICS_COLORS.get(metric_key, C.TEXT_SECONDARY)
        self._paint()
        if curve is not self._curve:
            self._curve = curve
            self._draw()

    def _paint(self) -> None:
        if self._role is not None:
            self._colour.rgba = C.resolve(self._role)

    def _draw(self, *_args) -> None:
        curve = self._curve if len(self._curve) > 1 else ()  # one point is no line
        targets = [target for _score, target in curve]
        self._line.points = self._points([score for score, _target in curve])
        # As on the graphs, no target line unless every part has one: nothing is deduced for a session without it.
        self._target.points = self._points(targets) if None not in targets else []

    def _points(self, values: list[float]) -> list[float]:
        step = self.width / max(1, len(values) - 1)
        height = self.height - 2 * _MARGIN
        return [xy for i, value in enumerate(values)
                for xy in (self.x + i * step, self.y + _MARGIN + height * value)]
