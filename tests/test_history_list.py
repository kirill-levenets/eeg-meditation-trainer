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
from app.ui.theme import S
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
    assert rows and all(v._checkbox.parent is not None and v._actions.parent is None for v in rows)
    history.set_select_mode(False)
    _frames()
    rows = list(_views(history).values())
    assert rows and all(v._checkbox.parent is None and v._actions.parent is not None for v in rows)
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
            assert view._name_label.text.endswith(f" - Session {sid}")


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
    _tap(view, dx=-view.width / 4)
    assert opened == [sid]


def test_the_action_strip_renames_and_deletes_its_row(history):
    """The pencil and the bin at the touch floor with a finger's room between them, which each takes half of."""
    asked, opened = [], []
    wire(history.session_list, on_delete=lambda ids: asked.append(ids), on_open=opened.append)
    history.load_sessions(_sessions(20))
    _frames()
    sid, view = next(iter(sorted(_views(history).items())))
    pencil_left = view.right - 2 * S.TOUCH - S.GAP

    def tap_at(x: float) -> None:
        card = _views(history)[sid]._card  # its row now, the card: an open editor under it makes the row taller
        _tap(card, dx=x - card.center_x)

    tap_at(pencil_left + dp(2))  # the pencil's edge
    assert history.session_list._renaming == sid and opened == []
    assert history.session_list._rename_row.parent is _views(history)[sid]
    tap_at(pencil_left + S.TOUCH + S.GAP / 2 - dp(1))  # the gap's half by the pencil: rename again, which closes it
    assert history.session_list._renaming is None and asked == []
    tap_at(pencil_left + S.TOUCH + S.GAP / 2 + dp(1))  # the bin's half
    assert asked == [[sid]]
    tap_at(pencil_left - dp(2))  # beside the strip: the row
    assert opened == [sid]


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


# ---- rename ----


def test_the_rename_editor_follows_its_session_while_scrolling(history):
    renamed = []
    wire(history.session_list, on_rename=lambda sid, name: renamed.append((sid, name)))
    history.load_sessions(_sessions(300))
    _frames()
    history.session_list._toggle_rename(0)
    _frames()
    assert history.session_list._rename_row.parent is _views(history)[0]
    assert history.session_list._rename_input.focus  # opening it relaid out every row: the keyboard stays
    history.session_list._rename_input.text = "Evening sit"
    _scroll(history, 0)
    assert 0 not in _views(history)
    assert history.session_list._rename_row.parent is None  # not on another session's row
    assert not history.session_list._rename_input.focus  # no keyboard typing into a row that isn't on screen
    _scroll(history, 1)
    assert history.session_list._rename_row.parent is _views(history)[0]
    assert history.session_list._rename_input.text == "Evening sit"
    history.session_list._rename_input.dispatch("on_text_validate")
    _frames()
    assert renamed == [(0, "Evening sit")]
    assert history._sessions[0]["session_name"] == "Evening sit"
    assert _views(history)[0]._name_label.text == "2026-09-28 10:00 - Evening sit"
    assert history.session_list._rename_row.parent is None and history.session_list._renaming is None
    assert _views(history)[0].height == dp(56)


def test_the_rename_editor_stays_with_its_session_when_a_row_above_is_deleted(history):
    history.load_sessions(_sessions(20))
    _frames()
    history.session_list._toggle_rename(3)
    history.session_list._rename_input.text = "Evening sit"
    _frames()
    history.remove_sessions([1])  # every row below shifts up one
    _frames()
    views = _views(history)
    assert history.session_list._rename_row.parent is views[3]
    assert history.session_list._rename_input.text == "Evening sit"
    assert [sid for sid, v in views.items() if v.height > dp(56)] == [3]


def test_a_new_list_closes_the_rename_editor_and_its_keyboard(history):
    history.load_sessions(_sessions(20))
    _frames()
    history.session_list._toggle_rename(2)
    _frames()
    assert history.session_list._rename_input.focus
    history.load_sessions(_sessions(10))  # e.g. History marked dirty and reloaded
    _frames()
    assert history.session_list._renaming is None and history.session_list._rename_row.parent is None
    assert not history.session_list._rename_input.focus


def test_the_rename_editor_fits_inside_its_row(history):
    # A Save button taller than the editor reached over the row's rename/delete strip, which took those taps.
    history.load_sessions(_sessions(5))
    _frames()
    history.session_list._toggle_rename(1)
    _frames()
    row = history.session_list._rename_row
    for w in row.walk(restrict=True):
        assert row.y - 0.5 <= w.y and w.top <= row.top + 0.5, (type(w).__name__, w.y, w.top, row.y, row.top)


def test_the_rename_save_label_is_one_line(history):
    from kivy.core.text import Label as CoreLabel

    from app.ui.widgets.styled_button import StyledButton
    history.load_sessions(_sessions(5))
    _frames()
    history.session_list._toggle_rename(1)
    _frames()
    save = next(w for w in history.session_list._rename_row.children if isinstance(w, StyledButton))
    label = save._label
    one_line = CoreLabel(text=label.text, font_size=label.font_size, bold=label.bold)
    one_line.refresh()
    # The label's texture is its text_size box, so the test is whether the text fits that width on one line.
    assert one_line.texture.size[0] <= label.width, f"'Save' needs {one_line.texture.size[0]} px, has {label.width}"


def test_a_tap_on_the_pencil_opens_the_editor_with_the_keyboard(history):
    history.load_sessions(_sessions(5))
    _frames()
    sid, view = next(iter(sorted(_views(history).items())))
    _tap(view, dx=view.width / 2 - dp(60))
    _frames()
    assert history.session_list._rename_row.parent is _views(history)[sid]
    assert history.session_list._rename_input.focus


def test_the_row_being_renamed_is_taller_and_the_others_are_not(history):
    history.load_sessions(_sessions(20))
    _frames()
    history.session_list._toggle_rename(1)
    _frames()
    heights = {sid: v.height for sid, v in _views(history).items()}
    assert heights[1] > dp(56)
    assert all(h == dp(56) for sid, h in heights.items() if sid != 1)
    history.session_list._toggle_rename(1)  # the pencil again closes it
    _frames()
    assert history.session_list._renaming is None and _views(history)[1].height == dp(56)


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
    assert history.session_list._empty_label.parent is not None and history.session_list._empty_label.text == "No sessions yet"
    history.load_sessions(_sessions(3))
    _frames()
    assert history.session_list._empty_label.parent is None and len(_views(history)) == 3


# ---- the app ----


def _flow(history_screen, **ctx_fields) -> HistoryFlow:
    return HistoryFlow(stub_context(**ctx_fields), history_screen, FormulaSlots(), MagicMock(), on_sessions_deleted=MagicMock())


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
    next(b for b in screen.chart_area._view_toggle.walk() if getattr(b, "text", None) == "14d").dispatch("on_release")
    assert screen.chart_area.view_mode == "bars"
    flow._ctx.setting_changed.assert_called_once_with("history_view_mode")  # written by the settings, held by the screen
