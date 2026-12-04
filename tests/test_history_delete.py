"""Deleting or renaming a session updates History in place: no rebuild, no spinner, the user's place is kept (#56)."""

from unittest.mock import MagicMock

import pytest

import app.ui.history_flow as history_flow
from app.metrics.formula_slots import FormulaSlots
from app.ui.history_flow import HistoryFlow
from app.ui.history_screen import HistoryScreen
from app.ui.hooks import wire
from tests._app import open_history, saved_session
from tests._context import stub_context


def _sessions(n: int) -> list[dict]:
    # Two sessions per day, newest first, like get_all_sessions returns them.
    return [
        {"id": i, "date_time": f"2026-09-{28 - i // 2:02d}T{10 + i % 2}:00:00", "duration": 3600,
         "avg_shamatha": 40 + i, "session_name": f"Session {i}"}
        for i in range(n)
    ]


def _listed(h: HistoryScreen) -> dict:
    """sid -> its item in the list's data."""
    return {d["sid"]: d for d in h.session_list._rv.data}


def _loaded(n: int) -> HistoryScreen:
    h = HistoryScreen()
    h.load_sessions(_sessions(n))
    return h


def test_removing_a_session_drops_only_its_item():
    h = _loaded(12)
    before = _listed(h)
    h.remove_sessions([5])
    after = _listed(h)
    assert set(after) == set(before) - {5}
    assert all(after[sid] == before[sid] for sid in after)  # every other session's item is unchanged
    assert h._date_label.text == "All sessions (11 sessions)"
    assert 5 not in [s["id"] for s in h._sessions]


def test_removing_a_session_updates_the_calendar_and_bars():
    h = _loaded(6)  # days 28, 27, 26 with two sessions each
    h.remove_sessions([4, 5])  # both sessions of 2026-09-26
    assert "2026-09-26" not in h.chart_area._heatmap._day_values
    assert "2026-09-26" not in h.chart_area._bars._day_values
    assert h.chart_area._heatmap._day_values["2026-09-28"] == (40 + 41) / 2


def test_removing_inside_a_day_filter_keeps_the_filter():
    h = _loaded(6)
    h._on_day_tap("2026-09-27")  # sessions 2 and 3
    h.remove_sessions([2])
    assert h._filtered_date == "2026-09-27"
    assert set(_listed(h)) == {3}
    assert h._date_label.text.endswith("(1 session)")
    h.remove_sessions([3])
    assert h._filtered_date == "2026-09-27"
    assert _listed(h) == {}
    assert h._date_label.text.endswith("(0 sessions)")


def test_removing_a_selected_session_drops_it_from_the_selection():
    h = _loaded(4)
    h.set_select_mode(True)
    h.session_list.toggle_selection(1)
    h.session_list.toggle_selection(2)
    h.remove_sessions([1])
    assert h.session_list.selected_ids == {2}


def _frames(n: int = 10) -> None:
    from kivy.base import EventLoop
    for _ in range(n):
        EventLoop.idle()


@pytest.mark.parametrize("start", ["flung past the bottom", "drifting after a scroll"])
def test_a_full_rebuild_starts_at_the_top(start):
    from kivy.base import EventLoop
    from kivy.core.window import Window
    EventLoop.ensure_window()
    h = HistoryScreen()
    Window.add_widget(h)
    try:
        h.load_sessions(_sessions(40))
        _frames(20)
        sv = h.session_list._rv
        if start == "flung past the bottom":
            sv.effect_y.value = sv.effect_y.min + 300  # overscrolled and still moving
            sv.effect_y.velocity = -900.0
        else:
            sv.effect_y.value = (sv.effect_y.min + sv.effect_y.max) / 2 + 0.4  # mid-list, a slow tail of momentum
            sv.effect_y.velocity = -20.0
        _frames(2)
        h.load_sessions(_sessions(39))
        _frames(20)
        # At the top: Kivy's scroll effect rounds a resting value to a whole pixel (round_value), so with a list of a
        # fractional height the top is within a pixel of it.
        assert abs(sv.effect_y.value - sv.effect_y.max) < 1
        assert (1 - sv.scroll_y) * abs(sv.effect_y.max) < 1  # scroll_y agrees with the effect
        assert abs(sv.effect_y.velocity) < 1 and sv.effect_y.overscroll == 0
    finally:
        Window.remove_widget(h)


def _bare_scroll(content_height: float):
    from kivy.uix.widget import Widget

    from app.ui.history_sections.session_list import _StableScrollView
    sv = _StableScrollView(size=(300, 400))
    content = Widget(size_hint_y=None, height=content_height)
    sv.add_widget(content)
    sv._update_effect_y_bounds()
    return sv, content


def test_an_overscroll_is_not_rescaled_when_the_list_grows():
    sv, content = _bare_scroll(1000)
    sv.scroll_y = -0.5  # an overscroll fraction, as a fling past the bottom leaves it
    content.height = 20000  # rows keep arriving
    sv._update_effect_y_bounds()
    lo, hi = sorted((sv.effect_y.min, sv.effect_y.max))
    assert 0 <= sv.scroll_y <= 1
    assert lo <= sv.effect_y.value <= hi


def test_rows_arriving_keep_the_view_where_it_is():
    sv, content = _bare_scroll(1000)  # 600 px of travel
    sv.scroll_y = 0.5
    sv._update_effect_y_bounds()
    assert sv.effect_y.value - sv.effect_y.max == 300  # 300 px below the top
    content.height = 2000
    sv._update_effect_y_bounds()
    assert sv.effect_y.value - sv.effect_y.max == 300  # still the same rows on screen


def test_an_edge_bounce_survives_a_touch_when_the_list_does_not_change():
    sv, _content = _bare_scroll(1000)
    sv.scroll_y = 1.128  # pulled past the top, springing back
    sv._update_effect_y_bounds()  # what every touch-down and release does
    assert sv.scroll_y == 1.128


def test_a_day_tap_highlights_the_day_in_both_views_and_reset_clears_both():
    h = _loaded(6)
    h._on_day_tap("2026-09-27")
    assert h.chart_area._heatmap._selected_date == h.chart_area._bars._selected_date == "2026-09-27"
    row = h._date_row.children  # right to left: Select, Label, Show All, the heading
    assert row[2] is h._btn_show_all and row[1] is h._btn_label and row[0] is h._btn_select
    h._reset_filter()
    assert h.chart_area._heatmap._selected_date is None and h.chart_area._bars._selected_date is None
    assert h._btn_show_all.parent is None  # detached, not hidden in place: it would still take the row's room and taps


def test_a_reload_for_another_profile_clears_the_day_filter():
    h = _loaded(6)
    h._on_day_tap("2026-09-27")
    h.load_sessions(_sessions(4), keep_filter=False)  # another profile
    assert h._filtered_date is None and h.chart_area._heatmap._selected_date is None and h.chart_area._bars._selected_date is None
    assert h._date_label.text == "All sessions (4 sessions)"
    assert h._btn_show_all.parent is None


def _history_flow(**ctx_fields) -> HistoryFlow:
    """A HistoryFlow on its own: its database (the context's), History screen and overlay are stand-ins."""
    return HistoryFlow(stub_context(**ctx_fields), MagicMock(), FormulaSlots(), MagicMock(), on_sessions_deleted=MagicMock())


def test_history_keeps_the_day_filter_only_for_the_same_profile():
    active = [None]
    flow = _history_flow(user_id=lambda: active[0])
    keeps = []
    for uid in (1, 1, 2, 2):
        active[0] = uid
        flow.refresh(force=True)
        keeps.append(flow._history_screen.load_sessions.call_args.kwargs["keep_filter"])
    assert keeps == [False, True, False, True]


def test_renaming_updates_the_row_and_the_model_in_place():
    h = _loaded(3)
    renamed = []
    wire(h.session_list, on_rename=lambda sid, name: renamed.append((sid, name)))
    h.session_list._toggle_rename(1)
    h.session_list._rename_input.text = "Evening sit"
    h.session_list._rename_input.dispatch("on_text_validate")
    assert renamed == [(1, "Evening sit")]
    assert next(s for s in h._sessions if s["id"] == 1)["session_name"] == "Evening sit"
    assert _listed(h)[1]["name"] == "2026-09-28 11:00 - Evening sit"


# --- the app: one delete path, no rebuild of History or the hidden diary list -------------------------------

def test_deleting_sessions_removes_their_rows_and_rebuilds_nothing(monkeypatch):
    monkeypatch.setattr(history_flow.threading, "Thread", lambda target, **k: MagicMock(start=target))  # the worker, inline
    flow = _history_flow()
    flow.delete_sessions([7, 9])
    flow._ctx.db.delete_sessions.assert_called_once_with([7, 9])  # one transaction
    flow._history_screen.remove_sessions.assert_called_once_with([7, 9])
    flow._history_screen.load_sessions.assert_not_called()  # no reload
    # No spinner: only the delayed overlay, which paints if the delete runs long, and is gone once it ends.
    assert [c.kwargs.get("delay", 0) > 0 for c in flow._loading.show.call_args_list] == [True]
    flow._loading.hide.assert_called_once()


def test_renaming_a_session_rebuilds_nothing():
    flow = _history_flow()
    flow.on_rename_session(7, "Evening sit")
    flow._ctx.db.rename_session.assert_called_once_with(7, "Evening sit")
    flow._history_screen.load_sessions.assert_not_called()


# --- review round: the model always matches the list on screen; reloads keep the user's view ------------------

def test_an_empty_list_does_not_keep_the_previous_sessions_behind_it():
    h = _loaded(5)
    h.load_sessions([])  # e.g. a profile with no sessions
    assert h.session_list._shown == []
    h.set_select_mode(True)
    assert _listed(h) == {}
    h.session_list.select_all()
    assert h.session_list.selected_ids == set()


def test_removing_from_an_empty_day_keeps_its_zero_count():
    h = _loaded(6)
    h._on_day_tap("2026-08-01")  # a calendar day with no sessions
    h.remove_sessions([3])
    assert h._date_label.text.endswith("(0 sessions)")


def test_removing_selected_sessions_updates_the_export_button():
    h = _loaded(4)
    h.set_select_mode(True)
    h.session_list.toggle_selection(1)
    h.session_list.toggle_selection(2)
    h.remove_sessions([1, 2])
    assert h._btn_export.text == "Export 0" and h._btn_export.disabled


def test_a_new_build_cancels_the_previous_builds_settled_log():
    h = _loaded(4)
    settled = h._settled_log_ev
    assert settled is not None and settled.is_triggered
    h.load_sessions(_sessions(4))
    assert not settled.is_triggered


def test_a_reload_keeps_the_active_day_filter():
    h = _loaded(6)
    h._on_day_tap("2026-09-27")
    h.load_sessions(_sessions(6))  # e.g. History marked dirty by a notes save, rebuilt on return
    assert h._filtered_date == "2026-09-27"
    assert set(_listed(h)) == {2, 3}
    assert h._date_label.text.startswith("Sun 27 Sep")  # as the totals name the day


def _another_profile(app) -> int:
    other = app._db.create_user("other")
    app._db.set_user_setting(other, "use_mock", "True")
    app._profiles.refresh()
    return other


def test_picking_a_profile_marks_history_for_a_rebuild(fresh_app):
    app = fresh_app
    other = _another_profile(app)
    open_history(app, saved_session(app))
    assert app._history._history_dirty is False
    app._activate_user(other)
    assert app._history._history_dirty is True


def test_deleting_another_profile_marks_history_for_a_rebuild(fresh_app):
    app = fresh_app
    other = _another_profile(app)
    open_history(app, saved_session(app))
    app._profiles.on_delete(other)
    assert app._db.get_user(other) is None and app._history._history_dirty is True
