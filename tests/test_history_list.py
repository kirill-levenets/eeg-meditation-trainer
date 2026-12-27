"""History draws only the session rows on screen (#42): the list is a RecycleView over the shown sessions' data."""

import datetime
import gc
import types
import weakref
from unittest.mock import MagicMock

import pytest
from kivy._clock import ClockEvent, CyClockBase
from kivy.base import EventLoop
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.recycleview.views import _cached_views
from kivy.weakproxy import WeakProxy as KivyWeakProxy

import app.ui.history_flow as history_flow
from app.metrics.formula_slots import FormulaSlots
from app.ui.history_flow import HistoryFlow
from app.ui.history_screen import HistoryScreen
from app.ui.history_sections.session_list import _checkbox_glyph, _SessionRow
from app.ui.hooks import wire
from tests._app import KIVY_CLOCK, Finger
from tests._context import stub_context


def _sessions(n: int) -> list[dict]:
    # Two sessions per day, newest first, like get_all_sessions returns them.
    day0 = datetime.date(2026, 9, 28)
    return [
        {"id": i, "date_time": f"{day0 - datetime.timedelta(days=i // 2)}T{10 + i % 2}:00:00", "duration": 3600,
         "avg_shamatha": 40 + i % 50, "session_name": f"Session {i}"}
        for i in range(n)
    ]


def _frames(n: int = 10) -> None:
    for _ in range(n):
        EventLoop.idle()


@pytest.fixture
def history():
    EventLoop.ensure_window()
    h = HistoryScreen()
    Window.add_widget(h)
    _frames()
    yield h
    Window.remove_widget(h)


def _views(h: HistoryScreen) -> dict:
    """sid -> the row widget showing it, for the rows currently laid out."""
    return {v.key: v for v in h.session_list._rv.layout_manager.children if isinstance(v, _SessionRow)}


def _scroll(h: HistoryScreen, scroll_y: float) -> None:
    # Through the effect, as the app does: an assigned scroll_y is overwritten by the effect's next update.
    h.session_list._rv.effect_y.reset(h.session_list._rv.effect_y.max * scroll_y)
    _frames(4)


def _tap(widget, dx: float = 0.0) -> None:
    x, y = widget.to_window(widget.center_x + dx, widget.center_y)
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    _frames(1)
    touch.touch_up()
    _frames(3)


def _offset_from_top(h: HistoryScreen) -> float:
    rv = h.session_list._rv
    return (1 - rv.scroll_y) * (rv.layout_manager.height - rv.height)


# ---- one press is one action, however many fingers it took (#198) ----


def _rest_then_put(resting_on, then_on, first_up: int = 0) -> None:
    """A finger rests on a row past the list's wait, which counts frames too, then a second lands; both lift."""
    resting, second = (Finger(x + dx, y) for (x, y), dx in ((view.to_window(*view.center), dx)
                                                            for view, dx in ((resting_on, -5), (then_on, 5))))
    resting.touch_down()
    for _ in range(4):
        KIVY_CLOCK.advance(0.1)
        _frames(1)
    second.touch_down()
    for i in (first_up, 1 - first_up):
        KIVY_CLOCK.advance(0.05)
        _frames(1)
        (resting, second)[i].touch_up()
    KIVY_CLOCK.advance(0.3)
    _frames(3)


@pytest.mark.parametrize("first_up", [0, 1])
def test_a_finger_put_beside_one_resting_on_a_row_is_part_of_its_press(history, first_up):
    """The list hands the second over only as it lifts, after the first one's press has acted."""
    acted: list = []
    history.load_sessions(_sessions(3))
    history.set_select_mode(True)
    wire(history.session_list, on_selection=acted.append)
    _frames()
    for press in (1, 2):  # and the next press acts again
        view = _views(history)[1]
        _rest_then_put(view, view, first_up)
        assert len(acted) == press


def test_a_finger_put_on_another_row_is_a_press_of_its_own(history):
    history.load_sessions(_sessions(3))
    history.set_select_mode(True)
    _frames()
    views = _views(history)
    _rest_then_put(views[1], views[0])
    assert history.session_list.selected_ids == {0, 1}


# ---- only the rows on screen exist ----


_WEAK_PROXIES = (*weakref.ProxyTypes, KivyWeakProxy)
_NOT_WALKED = (type, types.ModuleType, weakref.ref, CyClockBase)


def _strongly_reaches(starts, target, limit: int = 50_000) -> bool:
    """True if `target` is reachable from `starts` through strong references, past modules and classes."""
    seen, stack = set(), list(starts)
    while stack and len(seen) < limit:
        obj = stack.pop()
        if obj is target:
            return True
        kind = type(obj)  # not isinstance: on a dead weak proxy it raises ReferenceError
        if id(obj) in seen or issubclass(kind, _NOT_WALKED) or kind in _WEAK_PROXIES:
            continue
        seen.add(id(obj))
        if kind is dict and "__name__" in obj and "__builtins__" in obj:
            continue  # a module's globals
        if kind is ClockEvent:  # its own callback only: next/prev/clock chain every pending event in the process
            stack.extend((obj.callback, obj.weak_callback))
            continue
        stack.extend(gc.get_referents(obj))
    assert not stack, f"the walk stopped at {len(seen)} objects (limit {limit}), short of an answer"
    return False


def test_kivys_row_cache_and_clock_hold_the_history_screen_only_weakly():
    # Kivy keeps unused rows in a global cache and pending Clock functions strongly: neither may pin the screen,
    # or every dropped screen stays alive and re-renders its labels on each text size or theme change.
    EventLoop.ensure_window()
    h = HistoryScreen()
    Window.add_widget(h)
    try:
        h.load_sessions(_sessions(6))
        _frames()
        h.load_sessions(_sessions(2))  # the rows no longer shown go to Kivy's view cache
        _frames()
        cached = _cached_views[_SessionRow]
        assert any(row._owner() is h.session_list for row in cached)  # this screen's rows, not an earlier test's
        assert not _strongly_reaches(cached, h)
        assert not _strongly_reaches(Clock.get_events(), h)  # the events as stored, not their resolved callbacks
    finally:
        Window.remove_widget(h)


def test_only_the_rows_on_screen_are_widgets(history):
    history.load_sessions(_sessions(1000))
    _frames()
    fit = history.session_list._rv.height / dp(56) + 2
    assert len(history.session_list._rv.data) == 1000
    assert 0 < len(_views(history)) <= fit
    assert history._date_label.text == "All sessions (1000 sessions)"


@pytest.fixture
def created(monkeypatch):
    """How many row widgets have been built."""
    count = [0]
    init = _SessionRow.__init__

    def counting_init(self, **kwargs):
        count[0] += 1
        init(self, **kwargs)

    monkeypatch.setattr(_SessionRow, "__init__", counting_init)
    return count


def test_scrolling_reuses_the_same_row_widgets(history, created):
    history.load_sessions(_sessions(300))
    _frames()
    for y in (1, 0.8, 0.5, 0.2, 0, 0.6, 1):
        _scroll(history, y)
    # A jump fetches the new rows before it releases the old ones, so up to two screenfuls exist.
    assert created[0] <= 2 * (history.session_list._rv.height / dp(56) + 2)


def test_select_mode_and_cancel_create_no_row_widgets(history, created):
    history.load_sessions(_sessions(300))
    _frames()
    built = created[0]
    history.set_select_mode(True)
    _frames()
    rows = list(_views(history).values())
    assert rows and all(v._checkbox.parent is not None for v in rows)
    history.set_select_mode(False)
    _frames()
    rows = list(_views(history).values())
    assert rows and all(v._checkbox.parent is None for v in rows)
    assert created[0] == built


# ---- a reused row shows its own session ----


def _assert_rows_show_their_selection(h: HistoryScreen) -> None:
    for sid, view in _views(h).items():
        assert view._checkbox.text == _checkbox_glyph(sid in h.session_list.selected_ids), sid


def test_a_selection_never_shows_on_another_sessions_row(history):
    history.load_sessions(_sessions(300))
    _frames()
    history.set_select_mode(True)
    _frames()
    top = max(_views(history), key=lambda sid: _views(history)[sid].y)
    history.session_list.toggle({top})
    _frames()
    for y in (1, 0.5, 0, 0.3, 1):
        _scroll(history, y)
        _assert_rows_show_their_selection(history)
    assert history.session_list.selected_ids == {top}


def test_a_row_shows_its_sessions_name_after_reuse(history):
    history.load_sessions(_sessions(300))
    _frames()
    for y in (1, 0.4, 0):
        _scroll(history, y)
        for sid, view in _views(history).items():
            assert view._name_label.text == f"Session {sid}"


def test_select_all_selects_every_session_in_the_filter_including_rows_never_shown(history):
    history.load_sessions(_sessions(300))
    _frames()
    history.set_select_mode(True)
    history.session_list.select_all()
    assert history.session_list.selected_ids == set(range(300))
    history.set_select_mode(False)
    history._on_day_tap("2026-09-27")  # sessions 2 and 3
    _frames()
    history.set_select_mode(True)
    history.session_list.select_all()
    assert history.session_list.selected_ids == {2, 3}


def test_another_profiles_list_drops_the_selection_and_the_same_list_keeps_it(history):
    history.load_sessions(_sessions(10))
    history.set_select_mode(True)
    history.session_list.toggle({3})
    history.load_sessions(_sessions(10))  # the same profile, reloaded (a notes save marked it dirty)
    assert history.session_list.selected_ids == {3}
    other = [dict(s, id=s["id"] + 100) for s in _sessions(4)]
    history.load_sessions(other, keep_filter=False)  # another profile: its sessions only
    assert history.session_list.selected_ids == set()
    assert history._btn_export.text == "Export 0" and history._btn_export.disabled


# ---- taps ----


def test_a_tap_on_a_row_opens_its_session(history):
    opened = []
    wire(history.session_list, on_open=opened.append)
    history.load_sessions(_sessions(20))
    _frames()
    sid, view = next(iter(sorted(_views(history).items())))
    for dx in (-view.width / 4, view.width / 2 - dp(20)):  # its right end too: a row holds no other control
        _tap(view, dx=dx)
    assert opened == [sid, sid]


def test_a_tap_in_select_mode_toggles_its_row(history):
    history.load_sessions(_sessions(20))
    _frames()
    history.set_select_mode(True)
    _frames()
    sid, view = next(iter(sorted(_views(history).items())))
    _tap(view)
    assert history.session_list.selected_ids == {sid}
    assert view._checkbox.text == _checkbox_glyph(True)
    _tap(view)
    assert history.session_list.selected_ids == set()


# ---- delete keeps the user's place ----


def test_removing_a_session_below_keeps_the_rows_on_screen_where_they_are(history):
    history.load_sessions(_sessions(300))
    _frames()
    _scroll(history, 0.5)
    offset, shown = _offset_from_top(history), set(_views(history))
    history.remove_sessions([299])
    _frames()
    assert len(history.session_list._rv.data) == 299 and 299 not in {d["key"] for d in history.session_list._rv.data}
    assert abs(_offset_from_top(history) - offset) < 1
    assert set(_views(history)) == shown


def test_an_empty_list_shows_the_message_and_no_rows(history):
    history.load_sessions(_sessions(5))
    _frames()
    history.load_sessions([])
    _frames()
    assert history.session_list._rv.data == [] and _views(history) == {}
    empty = history.session_list._empty
    assert empty.parent is history.session_list and history.session_list._empty_label.text == "No sessions yet"
    started = []
    wire(history.session_list, on_start=lambda: started.append(1))
    _tap(history.session_list._start_btn)  # the way to a first one
    assert started == [1]
    history.load_sessions(_sessions(3))
    _frames()
    assert empty.parent is None and len(_views(history)) == 3


# ---- the app ----


def _flow(history_screen, **ctx_fields) -> HistoryFlow:
    return HistoryFlow(stub_context(**ctx_fields), history_screen, FormulaSlots(), MagicMock(),
                       on_sessions_deleted=MagicMock(), on_notes_saved=MagicMock())


def test_an_empty_historys_button_opens_the_session_screen(fresh_app):
    fresh_app._nav.switch("history")
    fresh_app._history_screen.session_list._start_btn.dispatch("on_release")
    assert fresh_app._sm.current == "live_session" and fresh_app._bottom_nav.active_tab == "session"


def test_history_loads_without_the_full_screen_spinner(monkeypatch):
    flow = _flow(MagicMock(), user_id=lambda: 1)
    monkeypatch.setattr(history_flow, "sessions_for_view", lambda db, uid: _sessions(3))
    flow.refresh(force=True)
    flow._loading.show.assert_not_called()
    flow._history_screen.load_sessions.assert_called_once()


def test_a_history_view_tapped_goes_to_the_profiles_settings():
    screen = HistoryScreen()
    flow = _flow(screen)
    wire(screen.chart_area, on_view_mode_change=flow.on_view_mode_change)  # as build() does
    next(b for b in screen.chart_area._view_toggle.walk() if getattr(b, "text", None) == "Days").dispatch("on_release")
    assert screen.chart_area.view_mode == "bars"
    flow._ctx.setting_changed.assert_called_once_with("history_view_mode")  # written by the settings, held by the screen
