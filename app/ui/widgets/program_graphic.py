"""A program at a glance: a bar per segment, as wide as its share of the time, as high as its target, in the colour the
graphs draw its metric in."""
from collections.abc import Iterable

from kivy.graphics import Rectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget

from app.session.session_program import SessionProgram, program_plan, segment_target, stored_minutes
from app.ui.graph_kinds import METRICS_COLORS
from app.ui.theme import C, ThemeColor, ThemedColor

_GAP = dp(2)
_LEAST = dp(3)  # a bar's height at a target of 0


def highest_target(programs: Iterable[SessionProgram]) -> int:
    """What a full-height bar stands for: one scale for all the programs of a list, so their bars compare."""
    return max((segment_target(segment) for program in programs for segment in program.segments), default=1)


def segment_colours(program: SessionProgram) -> list[ThemeColor]:
    """Each segment's metric colour; a program's own formulas take its three lines' in the order they come. A metric no
    graph draws, from a hand-edited record, is grey."""
    return [METRICS_COLORS.get(key, C.TEXT_MUTED) for key in program_plan(program)[2]]


class ProgramGraphic(Widget):
    """The bars of the program last shown, `highest` (highest_target) at the full height."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(22))
        super().__init__(**kwargs)
        self._bars: list[tuple[float, float, Rectangle]] = []  # (share of the time, of the height, its rectangle)
        self.bind(pos=self._place, size=self._place)

    def show(self, program: SessionProgram, highest: int) -> None:
        self.canvas.clear()
        minutes = [stored_minutes(segment) for segment in program.segments]
        total = sum(minutes) or 1
        self._bars = []
        with self.canvas:
            for segment, length, colour in zip(program.segments, minutes, segment_colours(program), strict=True):
                ThemedColor(colour)
                share_high = min(max(segment_target(segment) / max(highest, 1), 0.0), 1.0)
                self._bars.append((length / total, share_high, Rectangle()))
        self._place()

    def _place(self, *_args) -> None:
        room = max(self.width - _GAP * (len(self._bars) - 1), 0)
        x = self.x
        for wide, high, bar in self._bars:
            bar.pos, bar.size = (x, self.y), (wide * room, max(_LEAST, high * self.height))
            x += wide * room + _GAP
