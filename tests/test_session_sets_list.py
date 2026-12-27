"""A set's row in History's list (#162), tapped where the user taps: it opens the set, and in select
mode a tap ticks or unticks all its sessions; a picked day lists a set any of whose sessions ran on it; the select bar takes a second row when one can't hold its buttons' names."""

import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.floatlayout import FloatLayout

from app.ui.history_screen import HistoryScreen
from app.ui.history_sections.session_list import _SessionRow
from app.ui.hooks import wire
from app.ui.theme import ICONS_AVAILABLE, TEXT_SIZES, F, Icons, S
from tests._app import KIVY_CLOCK, popups


def _frames(n: int = 6) -> None:
    for _ in range(n):
        EventLoop.idle()


def _session(sid: int, hour: int, set_id: int | None = None, day: int = 1) -> dict:
    return {"id": sid, "date_time": f"2026-12-{day:02d}T{hour:02d}:00:00", "duration": 600, "avg_shamatha": 60,
            "session_name": f"sit {sid}", "set_id": set_id}


@pytest.fixture
def history():
    """History laid out in the window, with a set of sessions 1 and 2 under session 3."""
    EventLoop.ensure_window()
    h = HistoryScreen()
    Window.add_widget(h)
    h.load_sessions([_session(3, 20), _session(2, 19, set_id=5), _session(1, 18, set_id=5)], set_names={5: ""})
    _frames()
    yield h
    for popup in popups():
        popup.dismiss()
    Window.remove_widget(h)


def _row(h: HistoryScreen, key) -> _SessionRow:
    return next(v for v in h.session_list._rv.layout_manager.children if isinstance(v, _SessionRow) and v.key == key)


def _tap(widget, x: float | None = None) -> None:
    wx, wy = widget.to_window(widget.center_x if x is None else x, widget.center_y)
    touch = UnitTestTouch(wx, wy)
    touch.touch_down()
    _frames(1)
    touch.touch_up()
    KIVY_CLOCK.advance(0.35)  # past ScrollView.scroll_timeout: its timers for the touch run here, not in a later test


def test_a_sets_row_opens_the_set_and_a_sessions_its_own(history):
    opened, sessions = [], []
    wire(history.session_list, on_open_set=opened.append, on_open=sessions.append)
    row = _row(history, ("set", 5))
    assert row._title_label.text.startswith("Tue 1 Dec") and row._title_label.text.endswith(" · 18:00")
    assert row._stats_label.text == "Set of 2 · 20m 00s" and row._name_label.parent is None  # no name given to it
    _tap(row)
    _tap(row, row.right - dp(20))
    assert opened == [5, 5] and sessions == []
    _tap(_row(history, 3))
    assert sessions == [3]


def test_in_select_mode_a_tap_on_a_sets_row_ticks_all_its_sessions(history):
    history.set_select_mode(True)
    _frames()
    _tap(_row(history, ("set", 5)))
    assert history.session_list.selected_ids == {1, 2} and history._btn_combine.disabled
    ticked = Icons.CHECKBOX_MARKED if ICONS_AVAILABLE else "[x]"
    assert _row(history, ("set", 5))._checkbox.text == ticked
    _tap(_row(history, 3))
    assert history._btn_combine.text == "Make a set" and not history._btn_combine.disabled
    _tap(_row(history, ("set", 5)))
    assert history.session_list.selected_ids == {3}


def test_a_picked_day_lists_a_set_any_of_whose_sessions_ran_on_it_at_its_first_start(history):
    """The set's sessions ran on the 1st and the 2nd; another session on the 2nd."""
    history.load_sessions([_session(3, 20, day=2), _session(2, 19, set_id=5, day=2), _session(1, 18, set_id=5)],
                          set_names={5: ""})
    _frames()
    history._on_day_tap("2026-12-01")
    _frames()
    assert [entry.ids for entry in history.session_list.shown] == [[1, 2]]
    assert history._date_label.text.endswith("(2 sessions)")  # as its row says: the sessions the rows stand for
    history._on_day_tap("2026-12-02")
    _frames()
    shown = history.session_list.shown
    assert [s.get("id") if isinstance(s, dict) else s.ids for s in shown] == [3, [1, 2]]  # the set at the 1st's start


def _bar_rows(history: HistoryScreen) -> list[list[str]]:
    return [[button.text for button in reversed(row.children)] for row in reversed(history._select_bar.children)]


def test_a_text_size_changed_before_history_is_first_shown_reaches_every_button_of_the_select_bar():
    """A pick of a profile with larger text: the bar was laid out for a screen with no size yet, then again at its own."""
    EventLoop.ensure_window()
    holder = FloatLayout(size_hint=(None, None), size=(dp(392), dp(740)))
    Window.add_widget(holder)
    h = HistoryScreen()
    larger = max(scale for scale, _name in TEXT_SIZES)
    F.set_scale(larger)
    try:
        holder.add_widget(h)
        _frames()
        h.load_sessions([_session(1, 18), _session(2, 19)])
        h.set_select_mode(True)
        _frames()
        assert {round(b.font_size / dp(1), 1) for b in h._select_buttons} == {round(12 * larger, 1)}
        assert all(b.fits_on_one_line(b.width) for b in h._select_buttons) and len(_bar_rows(h)) == 2
    finally:
        F.set_scale(1.0)
        Window.remove_widget(holder)


def test_the_select_bar_is_one_row_while_each_button_holds_its_name_on_one_line():
    EventLoop.ensure_window()
    holder = FloatLayout(size_hint=(None, None), size=(dp(700), dp(740)))
    Window.add_widget(holder)
    h = HistoryScreen()
    holder.add_widget(h)
    try:
        h.load_sessions([_session(1, 18), _session(2, 19)])
        h.set_select_mode(True)
        _frames()
        one = [["Export 0", "Label 0", "Make a set", "Delete 0", "Select all", "Cancel"]]
        assert _bar_rows(h) == one
        holder.width = dp(360)  # a phone's: "Make a set" doesn't fit a sixth of it
        _frames()
        assert _bar_rows(h) == [one[0][:4], one[0][4:]]
        assert h._select_bar.height == pytest.approx(2 * S.TOUCH + h._select_bar.spacing)
        F.set_scale(max(scale for scale, _name in TEXT_SIZES))  # "Make a set" doesn't fit a quarter of it either
        _frames()
        assert _bar_rows(h) == [one[0][:3], one[0][3:]]
        holder.width = dp(200)  # too narrow for three to a row: two, the fewest it takes
        _frames()
        assert _bar_rows(h) == [one[0][:2], one[0][2:4], one[0][4:]]
        F.set_scale(1.0)
        holder.width = dp(700)
        _frames()
        assert _bar_rows(h) == one and h._select_bar.height == pytest.approx(S.TOUCH)
    finally:
        F.set_scale(1.0)
        Window.remove_widget(holder)
