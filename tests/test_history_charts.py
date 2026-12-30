"""History's charts draw each day as one cell, the picked day outlined, and place their labels at the drawn cells: a
month's name over its first week, a bar's day under it and its score on top. A tap only reports the day."""
import datetime

import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

from app.ui.history_screen import HistoryScreen
from app.ui.history_sections import common
from app.ui.history_sections.caption import ScoreKey
from app.ui.history_sections.charts import CalendarHeatmap, Last14DaysBars
from app.ui.hooks import wire
from app.ui.theme import TEXT_SIZES, F, S, ThemedLabel, text_height
from tests._app import settle

TODAY = datetime.date(2026, 10, 9)  # a Friday
DATA = {"2026-10-05": 62.4, "2026-10-07": 81.0, "2026-09-30": 40.0}


@pytest.fixture
def mounted(monkeypatch):
    monkeypatch.setattr(common, "today", lambda: TODAY)
    EventLoop.ensure_window()
    charts = []

    def mount(chart_class):
        chart = chart_class(size_hint_x=None, width=dp(360), pos=(0, 0))
        Window.add_widget(chart)
        charts.append(chart)
        chart.set_data(DATA)
        return chart

    yield mount
    for chart in charts:
        Window.remove_widget(chart)


def _outlines(chart) -> list[tuple]:
    """The (x, y, w, h) of each white outline drawn: a Rectangle right after a Color(1, 1, 1, 0.9)."""
    out, colour = [], None
    for instruction in chart.canvas.before.children:
        if isinstance(instruction, Color):
            colour = tuple(instruction.rgba)
        elif isinstance(instruction, Rectangle) and not isinstance(instruction, RoundedRectangle) \
                and colour == (1.0, 1.0, 1.0, 0.9):
            out.append((*instruction.pos, *instruction.size))
    return out


def _labels(chart) -> list[ThemedLabel]:
    return [w for w in chart.children if isinstance(w, ThemedLabel)]


@pytest.mark.parametrize("chart_class", [CalendarHeatmap, Last14DaysBars])
def test_only_the_picked_day_is_outlined_around_its_cell(mounted, chart_class):
    chart = mounted(chart_class)
    assert _outlines(chart) == []
    chart.select("2026-10-07")
    x, y, w, h = chart._cell_positions["2026-10-07"]
    [outline] = _outlines(chart)
    assert outline == pytest.approx((x - dp(1), y - dp(1), w + dp(2), h + dp(2)))
    chart.select(None)
    assert _outlines(chart) == []


def test_a_month_is_named_over_its_first_weeks_column(mounted):
    chart = mounted(CalendarHeatmap)
    months = {label.text: label for label in _labels(chart) if len(label.text) == 3}
    assert set(months) == {"Jul", "Aug", "Sep", "Oct"}  # June starts before the 18 weeks shown
    for name, label in months.items():
        first = next(datetime.date.fromisoformat(day) for day in chart._cell_positions
                     if datetime.date.fromisoformat(day).strftime("%b") == name
                     and datetime.date.fromisoformat(day).day <= 7 and datetime.date.fromisoformat(day).weekday() <= 3)
        assert label.x == pytest.approx(chart._cell_positions[first.isoformat()][0]), name


def test_a_bar_has_its_day_under_it_and_its_score_on_top(mounted):
    chart = mounted(Last14DaysBars)
    labels = _labels(chart)
    for day, (x, y, w, h) in chart._cell_positions.items():
        centre = x + w / 2
        under = [lb for lb in labels if lb.y == pytest.approx(chart.y) and lb.center_x == pytest.approx(centre)]
        assert len(under) == 1, day
        on_top = [lb for lb in labels if lb.y == pytest.approx(y + h) and lb.center_x == pytest.approx(centre)]
        assert [lb.text for lb in on_top] == ([str(int(round(DATA[day])))] if day in DATA else []), day


@pytest.mark.parametrize("chart_class", [CalendarHeatmap, Last14DaysBars])
def test_a_tap_reports_its_day_and_leaves_the_outline_to_the_owner(mounted, chart_class):
    chart = mounted(chart_class)
    tapped = []
    wire(chart, on_day_tap=tapped.append)
    x, y, w, h = chart._cell_positions["2026-10-05"]
    touch = UnitTestTouch(x + w / 2, y + h / 2)
    touch.touch_down()
    touch.touch_up()
    assert tapped == ["2026-10-05"] and _outlines(chart) == []


def test_a_resize_leaves_one_set_of_cells_and_labels(mounted):
    chart = mounted(CalendarHeatmap)
    before = chart.height
    chart.width = dp(500)  # wider cells: a new height, which draws again inside the draw
    assert chart.height > before
    labels = [(lb.text, round(lb.x), round(lb.y)) for lb in _labels(chart)]
    assert len(labels) == len(set(labels)) == 4 + 4  # M, W, F, S and Jul to Oct
    cells = [i for i in chart.canvas.before.children if isinstance(i, RoundedRectangle)]
    assert len(cells) == len(chart._cell_positions) == 124  # 8 Jun to today, one cell each


@pytest.mark.parametrize("chart_class", [CalendarHeatmap, Last14DaysBars])
def test_a_move_draws_again_with_the_same_labels(mounted, chart_class):
    """A new label renders its text anew, and a chart draws again at each size, position, data, theme and text size
    change: a draw gives its labels their texts and places instead."""
    chart = mounted(chart_class)
    before = {id(lb): lb.x for lb in _labels(chart)}
    chart.x += dp(10)
    after = {id(lb): lb.x for lb in _labels(chart)}
    assert after.keys() == before.keys()
    assert all(after[k] == pytest.approx(x + dp(10)) for k, x in before.items())


def test_a_draw_with_fewer_texts_detaches_the_labels_it_no_longer_needs(mounted):
    chart = mounted(Last14DaysBars)
    before = _labels(chart)
    chart.set_data({"2026-10-07": 55.0})  # two scores fewer
    after = _labels(chart)
    assert len(after) == len(before) - 2 and {id(lb) for lb in after} <= {id(lb) for lb in before}
    scores = {lb.text for lb in after if lb.valign == "bottom"}  # over the bars; 40 is on the axis too
    assert scores == {"55"}


def _axis_values(chart) -> list[str]:
    return [lb.text for lb in _labels(chart) if lb.halign == "right"]


def test_the_bars_axis_has_the_live_graphs_steps_and_holds_a_day_over_100(mounted):
    chart = mounted(Last14DaysBars)
    assert sorted(map(int, _axis_values(chart))) == [0, 20, 40, 60, 80, 100]
    chart.set_data({**DATA, "2026-10-08": 136.0})
    assert sorted(map(int, _axis_values(chart))) == [0, 40, 80, 120, 160, 200]
    x, y, w, h = chart._cell_positions["2026-10-08"]
    assert y + h <= chart.top  # it was drawn past the chart's top
    tallest = {day: rect[3] for day, rect in chart._cell_positions.items()}
    assert tallest["2026-10-08"] / tallest["2026-10-07"] == pytest.approx(136 / 81)
    chart.set_data({**DATA, "2026-01-02": 136.0})  # a day out of view doesn't move it
    assert max(map(int, _axis_values(chart))) == 100


def _fills(widget) -> list[tuple]:
    return [tuple(i.rgba) for i in widget.canvas.children if isinstance(i, Color)]


def test_the_key_is_the_colours_the_days_are_drawn_in():
    key = ScoreKey()
    assert [w.text for w in reversed(key.children) if isinstance(w, ThemedLabel)] == ["0", "100+"]
    key.do_layout()
    key._draw()
    assert _fills(key._cells) == [pytest.approx(common.score_colour(score)) for score in (10, 30, 50, 70, 90)]
    assert common.score_colour(100) == common.score_colour(136)  # "100+"
    cells = [i for i in key._cells.canvas.children if isinstance(i, RoundedRectangle)]
    assert all(b.pos[0] >= a.pos[0] + a.size[0] for a, b in zip(cells, cells[1:]))  # side by side in their box
    assert cells[0].pos[0] == key._cells.x and cells[-1].pos[0] + cells[-1].size[0] <= key._cells.right
    assert key.width == pytest.approx(sum(w.width for w in key.children) + 2 * key.spacing)


def _day(day: str, score: float) -> dict:
    return {"date_time": f"{day} 18:00:00", "avg_shamatha": score, "duration": 60}


def test_the_caption_sums_up_the_days_the_chart_shows(monkeypatch):
    monkeypatch.setattr(common, "today", lambda: TODAY)
    area = HistoryScreen().chart_area
    assert area._caption._name.text == "Average Shamatha"
    area.set_sessions([_day("2026-10-05", 60), _day("2026-10-05", 80), _day("2026-10-07", 40), _day("2026-09-01", 100)])
    assert area._caption._name.text == "Average Shamatha: 70 over 3 days"  # a day counts once, as its cell does
    area.set_view_mode("bars")
    assert area._caption._name.text == "Average Shamatha: 55 over 2 days"
    area.shift_period(-1)
    assert area._caption._name.text == "Average Shamatha"  # two weeks with none
    area.shift_period(-1)
    assert area._caption._name.text == "Average Shamatha: 100 over 1 day"


@pytest.mark.parametrize("scale", [scale for scale, _name in TEXT_SIZES])
def test_another_view_or_period_moves_nothing_under_the_chart(phone, monkeypatch, scale):
    """The caption of days with sessions took two lines at a large text, that of days with none one."""
    monkeypatch.setattr(common, "today", lambda: TODAY)
    screen = HistoryScreen()
    phone.add_widget(screen)
    area = screen.chart_area
    F.set_scale(scale)
    try:
        area.set_view_mode("bars")
        area.set_sessions([_day(f"2026-09-{day}", 64) for day in ("08", "10", "12", "14")])  # none in the last 14 days
        places, texts = set(), set()
        for move in (lambda: None, lambda: area.set_view_mode("calendar"), lambda: area.set_view_mode("bars"),
                     lambda: area.shift_period(-1), lambda: area.shift_period(1)):
            move()
            settle()
            caption = area._caption
            assert caption._name.texture_size[1] <= caption.height
            places.add(round(area._totals.to_window(0, area._totals.top)[1], 1))
            texts.add(caption._name.text)
        assert len(texts) > 1 and len(places) == 1
        assert scale > 1 or caption.height == text_height("Ag", F.SMALL, dp(328))  # one line at the normal size
    finally:
        F.set_scale(1.0)


def test_a_day_with_no_score_isnt_counted(monkeypatch):
    """Its cell has no colour."""
    monkeypatch.setattr(common, "today", lambda: TODAY)
    area = HistoryScreen().chart_area
    area.set_sessions([_day("2026-10-05", 60), _day("2026-10-07", 0)])
    assert area._caption._name.text == "Average Shamatha: 60 over 1 day"


def test_the_chart_names_what_its_days_are_coloured_by_but_while_sessions_are_picked():
    screen = HistoryScreen()
    area = screen.chart_area
    for mode in ("calendar", "bars"):
        area.set_view_mode(mode)
        chart = area._active_chart()
        assert list(area._graph_wrap.children[:2]) == [chart, area._caption]  # right over it
        assert [type(part) for part in reversed(area._caption.children)] == [ThemedLabel, ScoreKey]
        with_key = area._graph_row.height
        screen.set_select_mode(True)
        assert area._caption.parent is None
        assert area._graph_row.height == pytest.approx(with_key - area._caption.height + S.GAP)
        assert area._graph_wrap.spacing == S.GAP  # the caption was the gap under the dates
        screen.set_select_mode(False)
        assert list(area._graph_wrap.children[:2]) == [chart, area._caption] and area._graph_row.height == with_key


def test_a_taller_caption_makes_the_row_taller_and_not_the_chart_shorter():
    """A larger text size."""
    area = HistoryScreen().chart_area
    row, caption = area._graph_row.height, area._caption.height
    area._caption.height = caption + 10
    assert area._graph_row.height == pytest.approx(row + 10)


def _drawn(chart) -> list[str]:
    """The texts on screen: Kivy draws a child within its parent's canvas, so a label left out of it shows nothing."""
    inside = set(map(id, chart.canvas.children))
    return [lb.text for lb in _labels(chart) if id(lb.canvas) in inside]


@pytest.mark.parametrize("chart_class", [CalendarHeatmap, Last14DaysBars])
def test_a_redraw_leaves_every_label_drawn(mounted, chart_class):
    chart = mounted(chart_class)
    chart.set_data(dict(DATA))  # the same days again: a redraw
    texts = [lb.text for lb in _labels(chart)]
    assert texts and _drawn(chart) == texts


def test_the_scores_over_the_bars_stay_through_a_delete_a_page_and_a_view_switch(monkeypatch):
    monkeypatch.setattr(common, "today", lambda: TODAY)
    days = ["2026-10-08", "2026-10-07", "2026-10-06", "2026-09-01"]  # the last one lets the bars page back
    history = HistoryScreen()
    history.load_sessions([{"id": i, "date_time": f"{day}T10:00:00", "duration": 600, "avg_shamatha": 50 + i,
                            "session_name": f"s{i}"} for i, day in enumerate(days)])
    area = history.chart_area
    bars = area._bars
    area.set_view_mode("bars")
    for step in (lambda: history.remove_sessions([0]), lambda: area.shift_period(-1), lambda: area.shift_period(1),
                 lambda: area.set_view_mode("calendar"), lambda: area.set_view_mode("bars")):
        step()
        assert _drawn(bars) == [lb.text for lb in _labels(bars)]
    assert {"51", "52"} <= set(_drawn(bars))
