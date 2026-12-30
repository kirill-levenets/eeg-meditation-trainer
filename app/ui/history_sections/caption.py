"""What History's chart shows, over it: the score its days are coloured by and the key of its colours."""
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.formatting import format_count
from app.ui.history_sections.common import score_colour
from app.ui.theme import C, F, S, ThemedLabel, fit_width_to_text, text_height, text_wraps_at_width

SCORE = "Average Shamatha"
_LONGEST = f"{SCORE}: 000 over 000 days"  # three digits at most: a score to 200, the days of 18 weeks
_KEY_SCORES = (10, 30, 50, 70, 90)  # a cell for each fifth of the scale


class ScoreKey(BoxLayout):
    """0, the day colours in five steps, 100+: what a day's or a row's colour says."""

    def __init__(self) -> None:
        super().__init__(size_hint_x=None, spacing=S.GAP_SM)
        self.bind(minimum_width=self.setter("width"))
        self._cells = Widget(size_hint_x=None, width=len(_KEY_SCORES) * dp(14))
        self._cells.bind(pos=self._draw, size=self._draw)
        for widget in (self._end("0"), self._cells, self._end("100+")):
            self.add_widget(widget)

    @staticmethod
    def _end(text: str) -> ThemedLabel:
        label = ThemedLabel(text=text, font_size=F.TINY, color=C.TEXT_SECONDARY, size_hint_x=None)
        fit_width_to_text(label)
        return label

    def _draw(self, *_args) -> None:
        cells, side = self._cells, dp(12)
        cells.canvas.clear()
        with cells.canvas:
            for k, score in enumerate(_KEY_SCORES):
                Color(*score_colour(score))
                RoundedRectangle(pos=(cells.x + k * dp(14), cells.center_y - side / 2), size=(side, side), radius=[dp(2)])


class ChartCaption(BoxLayout):
    """What the chart's days are coloured by with their average, and the key, with no gap, as each is taken from the
    session list. Always as tall as its longest text, two lines on a narrow screen or at a large text size: another view
    or period, with a shorter one, moves nothing under it."""

    def __init__(self) -> None:
        super().__init__(size_hint_y=None, spacing=S.GAP)
        self._name = ThemedLabel(font_size=F.SMALL, color=C.TEXT_SECONDARY, halign="left")
        text_wraps_at_width(self._name)
        self._name.bind(width=self._fit, font_size=self._fit)
        self.add_widget(self._name)
        self.add_widget(ScoreKey())
        self.show([])
        self._fit()

    def show(self, scores: list[float]) -> None:
        """`scores`: each shown day's average, of the days that have one."""
        self._name.text = SCORE + (f": {sum(scores) / len(scores):.0f} over {format_count(len(scores), 'day')}" if scores else "")

    def _fit(self, *_args) -> None:
        self.height = text_height(_LONGEST, self._name.font_size, self._name.width)
