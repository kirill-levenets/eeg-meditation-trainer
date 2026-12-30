"""History's charts, one period at a time: the day heatmap and the 14-day bars. A tap reports a day, a swipe pages."""
import datetime
import math

from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget

from app.ui.graph_scale import LinearAxis
from app.ui.history_sections import common
from app.ui.history_sections.common import score_colour
from app.ui.hooks import Hook
from app.ui.theme import C, F, ThemedLabel
from app.ui.touch_utils import down_together, point_in_rect

_SWIPE = dp(40)  # a sideways move this long pages the chart
_TOP = 100.0  # the bars' axis
_TAP_SLOP = dp(20)  # a fingertip's drift: a press that moves less is still a tap


class DayChart(Widget):
    """Days, one period at a time: a tap reports a day on the lift (so a swipe that starts on a day reports none) and a
    sideways swipe pages; of several fingers at once only the last to land does either. Subclasses `_draw` `window(end)`
    for the period end their owner gives, each day through `_draw_cell` and its texts through `_add_label`; a chart off
    screen doesn't draw until it is back."""

    on_day_tap = Hook()
    on_swipe = Hook()
    period_source = Hook()  # the owner's period end; today without one

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self._day_values: dict[str, float] = {}  # "YYYY-MM-DD" -> avg_shamatha
        self._cell_positions: dict[str, tuple] = {}  # each shown day's rect, in date order, as last drawn
        self._selected_date: str | None = None
        self._last_touch = None  # the last finger to land on it
        self._labels: list[ThemedLabel] = []  # its texts, kept from draw to draw: a new label renders its text anew
        self._labels_used = 0
        self.bind(size=self.redraw, pos=self.redraw)
        C.add_listener(self.redraw)
        F.add_listener(self.redraw)

    @classmethod
    def window(cls, end: datetime.date) -> tuple[datetime.date, datetime.date]:
        """(first, last) day shown for a period ending at `end`."""
        raise NotImplementedError

    @classmethod
    def step(cls, end: datetime.date, direction: int) -> datetime.date:
        """The period end one window later (1) or earlier (-1)."""
        raise NotImplementedError

    def _shown_window(self) -> tuple[datetime.date, datetime.date]:
        return self.window(self.period_source() or common.today())

    def set_data(self, day_values: dict[str, float]) -> None:
        self._day_values = day_values
        self.redraw()

    def shown_scores(self) -> list[float]:
        """The average of each day it shows that has one."""
        first, last = (day.isoformat() for day in self._shown_window())
        return [score for day, score in self._day_values.items() if first <= day <= last and score > 0]

    def select(self, day: str | None) -> None:
        """Outline this day ("YYYY-MM-DD"), or none: the day the list is filtered to."""
        self._selected_date = day
        self.redraw()

    def on_touch_down(self, touch):
        if touch.is_mouse_scrolling or not self.collide_point(*touch.pos):  # a wheel tick is no tap
            return super().on_touch_down(touch)
        if down_together(touch, self._last_touch):
            return True
        touch.grab(self)
        self._last_touch = touch
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)
        touch.ungrab(self)
        if touch is not self._last_touch:
            return True
        dx, dy = touch.x - touch.ox, touch.y - touch.oy
        if abs(dx) >= _SWIPE and abs(dx) > abs(dy):
            self.on_swipe(-1 if dx > 0 else 1)  # dragging the days right brings earlier ones in
        elif math.hypot(dx, dy) <= _TAP_SLOP:
            self._tap_day(touch.ox, touch.oy)  # where the finger came down: it aimed there
        return True

    def _tap_day(self, x: float, y: float) -> None:
        day = next((d for d, rect in self._cell_positions.items() if point_in_rect(x, y, rect)), None)
        if day is not None:
            self.on_day_tap(day)  # the owner's filter selects it

    def redraw(self, *args) -> None:
        """Draw now; a chart off screen draws when it is back."""
        if self.parent is not None:
            self._draw()
            for label in self._labels[self._labels_used:]:  # what this draw had no text for
                if label.parent is not None:
                    self.remove_widget(label)

    def _draw(self) -> None:
        raise NotImplementedError

    def _fit_height(self) -> None:
        """Before a draw, as tall as the calendar at this width (the chart row follows it): setting it draws again,
        which the draw's clear wipes, so a resize leaves one set of cells and labels."""
        new_height = CalendarHeatmap.height_for(self.width)
        if abs(self.height - new_height) > 0.5:
            self.height = new_height

    def _clear(self) -> None:
        """Before a draw: no cells, and its labels to be given their texts again."""
        self.canvas.before.clear()  # the labels draw within `canvas`, which a clear would take them out of
        self._cell_positions = {}
        self._labels_used = 0

    def _draw_cell(self, day: str, rect: tuple, colour) -> None:
        """A day's cell, outlined when it is the selected day; its rect is where a tap picks it (call in canvas.before)."""
        x, y, w, h = rect
        if day == self._selected_date:
            Color(1.0, 1.0, 1.0, 0.9)
            Rectangle(pos=(x - dp(1), y - dp(1)), size=(w + dp(2), h + dp(2)))
        Color(*colour)
        RoundedRectangle(pos=(x, y), size=(w, h), radius=[dp(2)])
        self._cell_positions[day] = rect

    def _add_label(self, text: str, colour, rect: tuple, halign: str, valign: str = "middle") -> None:
        """A small text over the chart (a canvas draws no text) in `rect` (x, y, w, h): a day's initial, a month, a
        score, an axis value."""
        x, y, w, h = rect
        if self._labels_used == len(self._labels):
            self._labels.append(ThemedLabel(font_size=F.TINY, size_hint=(None, None)))
        label = self._labels[self._labels_used]
        self._labels_used += 1
        label.text, label.color, label.halign, label.valign = text, colour, halign, valign
        label.size = label.text_size = (w, h)
        label.pos = (x, y)
        if label.parent is None:
            self.add_widget(label)


class CalendarHeatmap(DayChart):
    """GitHub-style grid of day cells, colored by value.

    Shows WEEKS_VISIBLE weeks of data. Cell size adapts to the widget's
    available width so the heatmap fills its row when the window resizes.
    """

    CELL_SIZE = dp(14)       # minimum / default cell size
    CELL_MAX = dp(28)        # cap so a wide window doesn't make the heatmap huge
    CELL_GAP = dp(2)
    LEFT_MARGIN = dp(22)     # space for day-of-week labels
    TOP_MARGIN = dp(20)      # the month names' line: whole at the largest text size
    WEEKS_VISIBLE = 18

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.height = 7 * (self.CELL_SIZE + self.CELL_GAP) + self.TOP_MARGIN

    @classmethod
    def window(cls, end: datetime.date) -> tuple[datetime.date, datetime.date]:
        """WEEKS_VISIBLE whole weeks from a Monday, the last one `end`'s, but never past today: pages meet."""
        monday = end - datetime.timedelta(days=end.weekday())
        return monday - datetime.timedelta(weeks=cls.WEEKS_VISIBLE - 1), min(monday + datetime.timedelta(days=6),
                                                                              common.today())

    @classmethod
    def step(cls, end: datetime.date, direction: int) -> datetime.date:
        return end + datetime.timedelta(weeks=cls.WEEKS_VISIBLE * direction)

    @classmethod
    def cell_size_for(cls, width: float) -> float:
        """Cell size that fills `width` with WEEKS_VISIBLE columns, clamped to [CELL_SIZE, CELL_MAX] so the heatmap
        stays a reasonable height on wide windows."""
        avail = max(width - cls.LEFT_MARGIN, dp(10))
        return max(cls.CELL_SIZE, min(avail / cls.WEEKS_VISIBLE - cls.CELL_GAP, cls.CELL_MAX))

    @classmethod
    def height_for(cls, width: float) -> float:
        """Seven rows of cells at the size `width` gives, under the month labels: the 14-day bars' height too, so a
        switch between the two charts moves nothing under them."""
        return 7 * (cls.cell_size_for(width) + cls.CELL_GAP) + cls.TOP_MARGIN

    def _compute_cell_size(self) -> float:
        return self.cell_size_for(self.width)

    def _draw(self) -> None:
        self._fit_height()
        self._clear()
        start, last = self._shown_window()
        cell = self._compute_cell_size()
        gap = self.CELL_GAP
        x0 = self.x + self.LEFT_MARGIN
        y_top = self.top - self.TOP_MARGIN

        with self.canvas.before:
            current = start
            col = 0
            while current <= last:
                dow = current.weekday()  # 0=Mon, 6=Sun
                cx = x0 + col * (cell + gap)
                cy = y_top - dow * (cell + gap) - cell
                date_str = current.isoformat()
                self._draw_cell(date_str, (cx, cy, cell, cell), score_colour(self._day_values.get(date_str, 0)))
                if dow == 6:
                    col += 1
                current += datetime.timedelta(days=1)
        self._render_labels(y_top, cell, gap)

    def _render_labels(self, y_top: float, cell: float, gap: float) -> None:
        """The day-of-week initials beside the rows, and a month's name over its first week's column."""
        for i, text in enumerate(["M", "", "W", "", "F", "", "S"]):
            if text:
                self._add_label(text, C.TEXT_MUTED, (self.x, y_top - i * (cell + gap) - cell, dp(18), cell), "center")
        prev_month = -1
        for date_str, (cx, _cy, _w, _h) in self._cell_positions.items():
            day = datetime.date.fromisoformat(date_str)
            if day.day <= 7 and day.month != prev_month and day.weekday() <= 3:
                self._add_label(day.strftime("%b"), C.TEXT_SECONDARY, (cx, y_top, F.box(30), self.TOP_MARGIN), "left")
                prev_month = day.month


class Last14DaysBars(DayChart):
    """14-day bar chart of avg shamatha — alternative to the calendar heatmap.

    Public API mirrors CalendarHeatmap so HistoryScreen can swap them.
    Renders a y-axis with the live graphs' gridlines and labels, per-bar score
    labels above non-empty bars, and a polyline trend through bar tops.
    """

    DAYS = 14
    HEIGHT = dp(132)
    MIN_BAR_HEIGHT = dp(2)
    PAD_RIGHT = dp(4)

    # Room for its labels, at the text size in use (F.box).
    @staticmethod
    def _baseline_h() -> float:
        return F.box(20)  # the day labels under the bars

    @staticmethod
    def _pad_top() -> float:
        return F.box(12)  # a score label over a full bar, and the 100 label's upper half, stay inside

    @staticmethod
    def _pad_left() -> float:
        return F.box(24)  # the y-axis labels

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.height = self.HEIGHT

    @classmethod
    def window(cls, end: datetime.date) -> tuple[datetime.date, datetime.date]:
        return end - datetime.timedelta(days=cls.DAYS - 1), end

    @classmethod
    def step(cls, end: datetime.date, direction: int) -> datetime.date:
        return end + datetime.timedelta(days=cls.DAYS * direction)

    def _draw(self) -> None:
        self._fit_height()
        self._clear()
        if self.width < 10 or self.height < 10:
            return

        start, _last = self._shown_window()
        days = [start + datetime.timedelta(days=i) for i in range(self.DAYS)]

        avail_w = max(self.width - self._pad_left() - self.PAD_RIGHT, dp(10))
        slot_w = avail_w / self.DAYS
        bar_w = max(slot_w - dp(4), dp(4))

        graph_h = self.height - self._baseline_h() - self._pad_top()
        graph_y = self.y + self._baseline_h()
        graph_x_left = self.x + self._pad_left()
        graph_x_right = self.x + self.width - self.PAD_RIGHT

        axis = self._axis()
        # Track bar-top centers so we can stitch a trend polyline below
        trend_points: list[float] = []

        with self.canvas.before:
            Color(*C.GRAPH_GRID)
            for v in axis.grid():
                gy = graph_y + axis.height(v) * graph_h
                Line(points=[graph_x_left, gy, graph_x_right, gy], width=0.5)

            for idx, day in enumerate(days):
                cx = graph_x_left + idx * slot_w + (slot_w - bar_w) / 2
                date_str = day.isoformat()
                score = self._day_values.get(date_str, 0)
                bar_h = max(axis.height(score) * graph_h, self.MIN_BAR_HEIGHT)
                self._draw_cell(date_str, (cx, graph_y, bar_w, bar_h), score_colour(score))
                if score > 0:
                    trend_points.extend([cx + bar_w / 2, graph_y + bar_h])

            # Trend polyline through bar tops (only days with data)
            if len(trend_points) >= 4:
                Color(*C.TEXT)
                Line(points=trend_points, width=1.4)

        self._render_labels(graph_y, graph_h, axis)

    def _axis(self) -> LinearAxis:
        """0 to 100 in the live graphs' steps, or to 200 with a day over 100 in view (a trained score goes past it)."""
        top = _TOP if max(self.shown_scores(), default=0) <= _TOP else 2 * _TOP
        return LinearAxis(top, step=top / 5)

    def _render_labels(self, graph_y: float, graph_h: float, axis: LinearAxis) -> None:
        """Y-axis labels, day labels under the bars and each bar's score over it, at its drawn rect."""
        for v in axis.grid():
            gy = graph_y + axis.height(v) * graph_h
            self._add_label(axis.text(v), C.TEXT_MUTED, (self.x, gy - F.box(7), self._pad_left() - dp(2), F.box(14)), "right")
        # A day's initial under its bar, its date on the first slot and on a month's first day
        dow_initials = ["M", "T", "W", "T", "F", "S", "S"]
        for idx, (date_str, (cx, _y, bar_w, bar_h)) in enumerate(self._cell_positions.items()):
            day = datetime.date.fromisoformat(date_str)
            text = dow_initials[day.weekday()] if day.day != 1 and idx > 0 else f"{day.day}"
            self._add_label(text, C.TEXT_MUTED, (cx - dp(4), self.y, bar_w + dp(8), F.box(16)), "center")
            score = self._day_values.get(date_str, 0)
            if score > 0:
                self._add_label(f"{int(round(score))}", C.TEXT, (cx - dp(6), graph_y + bar_h, bar_w + dp(12), F.box(12)),
                                "center", valign="bottom")
