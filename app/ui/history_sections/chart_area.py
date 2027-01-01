"""History's chart area: the chart (heatmap or 14-day bars) under its caption, the period it shows and its paging, and
the totals table."""
import datetime

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout

from app.ui import period_totals
from app.ui.formatting import format_duration
from app.ui.history_sections import common
from app.ui.history_sections.caption import ChartCaption
from app.ui.history_sections.charts import CalendarHeatmap, DayChart, Last14DaysBars
from app.ui.hooks import Hook, wire
from app.ui.period_totals import ALL_TIME, period_text, periods_around, session_day
from app.ui.theme import ICONS_AVAILABLE, C, F, Icons, S, ThemedLabel, fit_height_to_children, fit_height_to_text
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.styled_button import StyledButton

_VIEW_CAP = 1.15  # the most "Weeks" grows in a button S.TOUCH wide: past it, it would be drawn smaller than "Days"


def _iso_date(text: str) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


class ChartArea(BoxLayout):
    """Upright, the period row over the chart, the Weeks / Days buttons beside it and the totals table under it; sideways,
    the row and the table beside the chart. It shows the sessions and the picked day its screen gives it."""

    on_day_tap = Hook()  # a day tapped on the chart: "YYYY-MM-DD"
    on_view_mode_change = Hook()  # the user picked "calendar" or "bars"

    _PERIOD_H = S.TOUCH  # the period row: its buttons' height
    _TOTALS_ROW_GAP = dp(4)  # a row's room over its text: the table's rows were 20 dp at the Normal size
    # The period row's four buttons around "17 Aug – 16 Dec", over the table's "September 2025" and three "Best streak"
    # columns.
    _TOTALS_BESIDE_W = dp(330)
    # Beside the chart once the page fits the heatmap at its smallest cells next to the table: ~670 dp, which a
    # landscape phone of ~730 has; narrower, under the chart.
    _TOTALS_BESIDE_FROM = (2 * S.PAGE_PAD + CalendarHeatmap.LEFT_MARGIN
                           + CalendarHeatmap.WEEKS_VISIBLE * (CalendarHeatmap.CELL_SIZE + CalendarHeatmap.CELL_GAP)
                           + _TOTALS_BESIDE_W + S.GAP)

    def __init__(self) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self)
        self._sessions: list[dict] = []  # its screen's, given at every change
        self._counted: list[dict] = []  # of them, the ones on a headset
        self._picked: str | None = None  # the day the list is filtered to: the totals are around it
        self._view_mode = "calendar"
        self._period_offset = 0  # days from today to the chart's period end: 0 is today's page, a page back below it
        self._first_day: datetime.date | None = None  # the first session's: paging back stops once it is shown
        self._drawn_for: datetime.date | None = None  # the "today" the chart and the totals were last drawn for

        # The chart row: the chart (heatmap OR bars, one parented at a time) under its caption and the period row, which
        # ends in the Weeks / Days switch; its height follows the chart (_fit_graph_row).
        self._graph_row = BoxLayout(orientation="horizontal", size_hint_y=None,
                                    height=Last14DaysBars.HEIGHT + self._PERIOD_H + S.GAP, spacing=S.GAP)
        self._graph_wrap = BoxLayout(orientation="vertical", size_hint_x=1)  # the caption is the gap
        self._build_period_row()
        self._heatmap = CalendarHeatmap()
        self._bars = Last14DaysBars()  # built but NOT parented until the user toggles to the bars view
        for chart in (self._heatmap, self._bars):
            wire(chart, on_day_tap=lambda day: self.on_day_tap(day), on_swipe=self.shift_period,
                 period_source=lambda: self.period_end)
            chart.bind(height=self._on_active_widget_height)
        self._caption = ChartCaption()
        self._caption.bind(height=lambda *_a: self._fit_graph_row())
        self._graph_wrap.add_widget(self._caption)
        self._graph_wrap.add_widget(self._heatmap)
        self._graph_row.add_widget(self._graph_wrap)
        self._view_toggle = ChoiceToggle([("calendar", "Weeks"), ("bars", "Days")], "calendar", self._on_toggle_pressed,
                                        button={"font_size": F.capped(F.SMALL, _VIEW_CAP)}, size_hint_x=None,
                                         width=2 * S.TOUCH)
        self._period_row.add_widget(self._view_toggle)
        self.add_widget(self._graph_row)
        self._build_totals()
        # Sideways: the period row and the table beside the chart, the row over the table.
        self._side_col = BoxLayout(orientation="vertical", size_hint=(None, None), width=self._TOTALS_BESIDE_W,
                                   pos_hint={"top": 1})
        fit_height_to_children(self._side_col)
        self.place_for(0)  # upright until its page has a width
        self._update_period_row()
        self._update_totals()

    def _build_period_row(self) -> None:
        self._period_row = BoxLayout(size_hint_y=None, height=self._PERIOD_H, spacing=S.GAP)
        # A blue glyph: a disabled button greys it, where a grey one would look the same either way.
        self._btn_prev, self._btn_next = (
            StyledButton(text="" if ICONS_AVAILABLE else fallback, icon=icon, bg_color=C.BG_CARD,
                         text_color=C.ACTION, font_size=F.SMALL, size_hint_x=None, width=S.TOUCH)
            for icon, fallback in ((Icons.CHEVRON_LEFT, "‹"), (Icons.CHEVRON_RIGHT, "›")))
        self._period_label = StyledButton(text="", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY,
                                          font_size=F.SMALL, bold=False)
        self._btn_prev.bind(on_release=lambda *a: self.shift_period(-1))
        self._btn_next.bind(on_release=lambda *a: self.shift_period(1))
        self._period_label.bind(on_release=lambda *a: self._set_period(0))  # back to today
        for w in (self._btn_prev, self._period_label, self._btn_next):
            self._period_row.add_widget(w)

    def _build_totals(self) -> None:
        """The Day / Week / Month / All time totals table, built once: _update_totals fills its cells."""
        def cell(text: str = "", first: bool = False, muted: bool = False) -> ThemedLabel:
            # A text wider than its column wraps ("Best / streak"), its row as tall as its tallest cell.
            label = ThemedLabel(text=text, font_size=F.SMALL, color=C.TEXT_SECONDARY if muted else C.TEXT,
                                halign="left" if first else "right", size_hint=(1.5 if first else 1.0, None))
            fit_height_to_text(label, self._TOTALS_ROW_GAP)
            return label

        self._totals = GridLayout(cols=4, size_hint_y=None, spacing=(dp(6), 0), pos_hint={"top": 1})
        fit_height_to_children(self._totals)
        self._totals.bind(height=lambda *_a: self._fit_graph_row())
        self._totals_header = [cell(text, first=not text, muted=True)
                               for text in ("", "Total", "On target", "Best streak")]
        self._totals_rows = [[cell(first=True), cell(), cell(), cell()] for _ in range(4)]
        for label in self._totals_header + [label for row in self._totals_rows for label in row]:
            self._totals.add_widget(label)

    # ── What it shows ──

    def set_sessions(self, sessions: list[dict]) -> None:
        """Each day's average shamatha on both charts and the totals, of the sessions on a headset: a demo one is no
        practice (#209). Paging back stops at the first day with either, whose tap lists it."""
        self._sessions = sessions
        self._counted = [s for s in sessions if not s.get("is_demo")]
        day_scores: dict[str, list[float]] = {}
        for s in self._counted:
            day = session_day(s)
            if len(day) == 10:
                day_scores.setdefault(day, []).append(s.get("avg_shamatha", 0) or 0)
        day_avg = {day: sum(scores) / len(scores) for day, scores in day_scores.items()}
        self._first_day = min(filter(None, (_iso_date(session_day(s)) for s in sessions)), default=None)
        self._drawn_for = common.today()
        self._heatmap.set_data(day_avg)
        self._bars.set_data(day_avg)
        self._update_period_row()
        self._update_totals()

    def pick_day(self, day: str | None) -> None:
        """The day the list is filtered to ("YYYY-MM-DD"), or none: outlined on both charts, the totals around it."""
        self._picked = day
        for chart in (self._heatmap, self._bars):
            chart.select(day)
        self._update_totals()

    def follow_today(self) -> None:
        """Opened on another day than it last drew for: the chart and the totals move on with it."""
        if common.today() != self._drawn_for:
            self.set_sessions(self._sessions)

    def _update_totals(self) -> None:
        """The rows: the picked day's day, week and month (today's when no day is picked), then all time."""
        today = common.today()
        day = datetime.date.fromisoformat(self._picked) if self._picked else today
        for row, (label, start, end) in zip(self._totals_rows, [*periods_around(day, today), ALL_TIME]):
            totals = period_totals.period_totals(self._counted, start, end)
            row[0].text = label
            for cell, seconds in zip(row[1:], (totals.seconds, totals.on_target, totals.best_streak)):
                cell.text = format_duration(seconds) if totals.sessions else "–"

    def state_text(self) -> str:
        """The chart row's height and the calendar's width (0 or Kivy's 100 while the bars show), for History's log."""
        return f"chart_h={self._graph_row.height:.0f} chart_w={self._heatmap.width:.0f}"

    # ── The period ──

    @property
    def period_end(self) -> datetime.date:
        return common.today() + datetime.timedelta(days=self._period_offset)

    def _active_chart(self) -> DayChart:
        return self._heatmap if self._view_mode == "calendar" else self._bars

    def _can_page_back(self) -> bool:
        return self._first_day is not None and self._active_chart().window(self.period_end)[0] > self._first_day

    def shift_period(self, direction: int) -> None:
        """Page the chart one window earlier (-1) or later (1): back as far as the first session, on as far as today."""
        if direction < 0 and not self._can_page_back():
            return
        end = self._active_chart().step(self.period_end, direction)
        self._set_period(min((end - common.today()).days, 0))

    def to_today(self) -> None:
        """Today's page: another profile's history starts there."""
        self._set_period(0)

    def _set_period(self, offset: int) -> None:
        """Days back from today: a page stays as far back as the day moves on, still meeting today's."""
        self._period_offset = offset
        for chart in (self._heatmap, self._bars):  # the one off screen draws when it is back
            chart.redraw()
        self._update_period_row()

    def _update_period_row(self) -> None:
        """The period's dates and whether it pages on."""
        chart = self._active_chart()
        self._period_label.text = period_text(*chart.window(self.period_end), common.today())
        self._btn_prev.disabled = not self._can_page_back()
        self._btn_next.disabled = self._period_offset == 0

    # ── The view and the layout ──

    @property
    def view_mode(self) -> str:
        return self._view_mode

    def set_view_mode(self, mode: str) -> None:
        """Switch between 'calendar' and 'bars': the other chart is parented in the chart's place (a BoxLayout lays out
        again only when its children change), and the layout cascades at once, with no stale frame."""
        if mode not in ("calendar", "bars"):
            return
        self._view_mode = mode
        for chart in (self._heatmap, self._bars):  # the period row above stays
            if chart.parent is not None:
                self._graph_wrap.remove_widget(chart)
        self._update_period_row()  # the same period end, the other view's window
        chart = self._active_chart()
        chart.height = CalendarHeatmap.height_for(self._graph_wrap.width)  # where it will be, with no stale frame
        self._graph_wrap.add_widget(chart)
        self._view_toggle.show(mode)
        self._active_chart().redraw()  # it didn't draw while off screen
        self._fit_graph_row()
        self._cascade_layout()

    def show_caption(self, shown: bool) -> None:
        """The key over the chart, or its line for the list under it."""
        if shown != (self._caption.parent is not None):
            if shown:
                self._graph_wrap.add_widget(self._caption, index=1)  # right over the chart
            else:
                self._graph_wrap.remove_widget(self._caption)
            self._graph_wrap.spacing = 0 if shown else S.GAP
            self._fit_graph_row()

    def _on_toggle_pressed(self, mode: str) -> None:
        self.set_view_mode(mode)
        self.on_view_mode_change(mode)

    def place_for(self, page_width: float) -> None:
        """Upright, the period row over the chart and the table under it. Sideways, where under the chart the list had
        no room, both beside it, the row over the table. It follows the page's width, folded away too, so the area
        comes back laid out for the page it returns to."""
        beside = page_width >= self._TOTALS_BESIDE_FROM
        if self._totals.parent is (self._side_col if beside else self):
            return
        for w in (self._totals, self._period_row, self._side_col):
            if w.parent is not None:
                w.parent.remove_widget(w)
        if beside:
            self._side_col.add_widget(self._period_row)
            self._side_col.add_widget(self._totals)
            self._graph_row.add_widget(self._side_col, index=0)  # right of the chart
        else:
            self._graph_wrap.add_widget(self._period_row, index=len(self._graph_wrap.children))  # over the chart
            self.add_widget(self._totals)  # under the chart
        self._fit_graph_row()

    def _on_active_widget_height(self, chart, height) -> None:
        """The parented chart's height (the heatmap's cells follow the width) is the chart row's."""
        if chart.parent is None or height <= 0:
            return
        self._fit_graph_row()

    def _fit_graph_row(self) -> None:
        """The chart's height with its caption, plus the period row's where it sits over them; beside them, the row over
        the table where they are the taller (the bars at the touch floor's row)."""
        over = self._period_row.parent is self._graph_wrap
        captioned = self._caption.parent is not None
        chart = self._active_chart().height + (self._caption.height if captioned else S.GAP if over else 0)
        height = chart + self._PERIOD_H if over else max(chart, self._PERIOD_H + self._totals.height)
        if height != self._graph_row.height:
            self._graph_row.height = height
            self._cascade_layout()

    def _cascade_layout(self) -> None:
        """Lay out at once from the page down to the chart (a BoxLayout lays out again only when its own size,
        position or children change), so a new height shows now, not at the next window resize."""
        if self.parent is not None:
            self.parent.do_layout()
        self.do_layout()
        self._graph_row.do_layout()
        self._graph_wrap.do_layout()
        if self._side_col.parent is not None:
            self._side_col.do_layout()
