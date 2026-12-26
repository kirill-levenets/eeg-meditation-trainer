"""A finished session stays on the Session screen's graph with its own lines until the next Start, another profile or its
delete (#198): what the next Start runs is previewed only on a graph no session is on."""
import pytest

import app.ui.app_manager as app_manager
from app.metrics.formula_slots import FORMULA_KEYS
from app.ui.theme import C, readable_fg
from tests._app import (
    HeadsetSession,
    frames,
    frames_until,
    popups,
    program_mode,
    reload_with,
    start_connecting,
    start_ticked_by_hand,
    tap,
)

DEEP = {"minutes": 5, "target": 60, "formula": {"name": "Deep", "formula": "theta"}}
CALM = {"minutes": 5, "target": 70, "formula": {"name": "Calm", "formula": "alpha1"}}
MEDITATION = {"minutes": 5, "target": 50, "formula": "meditation_score"}
SAVED = ["shamatha_score", "distraction"]  # the profile's own selection


@pytest.fixture
def app(fresh_app):
    reload_with(fresh_app, {"graph_series_live_metrics": SAVED})
    return fresh_app


def _lines(app) -> dict[str, str]:
    """The live graph's lines, each with the name it shows."""
    graph = app._live_screen.graphs.metrics
    return {key: graph.series_name(key) for key in graph.visible_keys()}


def _saved_lines(app) -> list[str]:
    return app._db.get_user_json_setting(app._current_user_id, "graph_series_live_metrics")


def _finish(app, segments: list[dict]) -> dict[str, str]:
    """A session of a few ticks, of a program or for none the timer, ended and left on the screen; its lines as it ran."""
    program_mode(app, segments)
    start_ticked_by_hand(app, ticks=3)
    ran = _lines(app)
    app._controls.stop_and_save()
    frames()
    return ran


def _pick_program(app) -> None:
    program_mode(app, [CALM, MEDITATION], name="Another")


def _pick_timer(app) -> None:
    app._program_settings.on_timer(30)


def _tap_the_same_profile(app) -> None:
    app._profiles.on_switch(app._current_user_id)


def _leave_and_return(app) -> None:
    app._nav.switch("settings")
    app._nav.switch("live_session")


@pytest.mark.parametrize("segments", [[], [DEEP, MEDITATION]], ids=["timer", "program"])
@pytest.mark.parametrize("change", [_pick_program, _pick_timer, _tap_the_same_profile, _leave_and_return])
def test_a_finished_session_keeps_its_lines_whatever_start_runs_next(app, segments, change):
    ran = _finish(app, segments)
    assert _lines(app) == ran and len(ran) == 2
    steps = app._live_screen.graphs.metrics.threshold_steps
    change(app)
    frames()
    assert _lines(app) == ran and app._live_screen.graphs.metrics.threshold_steps == steps


def test_the_next_start_shows_what_it_runs(app):
    _finish(app, [])
    _pick_program(app)
    start_ticked_by_hand(app, ticks=1)
    assert _lines(app) == {"meditation_score": "Meditation", "program_formula": "Program: Calm"}
    app._controls.stop_and_save()
    frames()
    _pick_timer(app)
    start_ticked_by_hand(app, ticks=1)
    assert set(_lines(app)) == set(SAVED)


def _delete_it(app) -> None:
    app._shown.on_delete()
    tap(popups()[0].content, "Delete")


def _set_another_threshold(app) -> None:
    app._shown.on_ok()
    app._controls.pick_target()
    tap(popups()[0].content, "130")


@pytest.mark.parametrize("leaves", [_delete_it, _set_another_threshold])
def test_the_preview_shows_as_soon_as_the_finished_session_leaves_the_screen(app, leaves):
    """Both happen on the Session screen, which nothing enters again."""
    _finish(app, [DEEP, MEDITATION])
    _pick_timer(app)
    leaves(app)
    frames_until(lambda: not app._shown.ended_on_graph())
    graph = app._live_screen.graphs.metrics
    assert graph.threshold_steps is None and set(_lines(app)) == set(SAVED) and graph.program_keys == frozenset()


def test_another_profile_gets_its_own_preview(app):
    _finish(app, [DEEP, MEDITATION])
    other = app._db.create_user("other")
    app._db.set_user_json_setting(other, "graph_series_live_metrics", ["sinking"])
    app._profiles.on_switch(other)
    frames()
    assert set(_lines(app)) == {"sinking"}


def test_a_start_cancelled_while_it_connects_leaves_the_preview(app, monkeypatch):
    """It emptied the graph of the session before it."""
    _finish(app, [DEEP, MEDITATION])
    _pick_timer(app)
    start_connecting(app, monkeypatch)
    app._controls.cancel()
    assert set(_lines(app)) == set(SAVED)


def test_a_start_cancelled_as_its_first_data_came_leaves_the_preview_and_nothing_of_itself(app, monkeypatch):
    """Its session had started in the Cancel's frame, and a tick of it was on the graph."""
    program_mode(app, [DEEP, MEDITATION])
    headset = HeadsetSession(app, monkeypatch)
    headset.tick()
    graph = app._live_screen.graphs.metrics
    assert graph.threshold_steps is not None
    _pick_timer(app)
    app._controls.cancel()
    assert set(_lines(app)) == set(SAVED) and graph.threshold_steps is None and not app._shown.ended_on_graph()


def test_a_finished_programs_lines_are_not_saved_as_the_profiles_own(app):
    _finish(app, [DEEP, MEDITATION])
    _pick_timer(app)
    app._save_user_settings()  # as leaving the app does
    assert _saved_lines(app) == SAVED


def test_a_finished_programs_line_can_be_hidden_and_shown_again(app):
    _finish(app, [DEEP, MEDITATION])
    graph = app._live_screen.graphs.metrics
    for shown in (False, True):
        app._graph_series.present_picker(graph)
        tap(popups()[0].content, "Program: Deep")
        tap(popups()[0].content, "Close")
        frames()
        assert graph.is_visible("program_formula") is shown and _saved_lines(app) == SAVED


FINISHED = pytest.mark.parametrize("segments", [[], [DEEP, MEDITATION]], ids=["timer", "program"])


def _tick_a_line(app, name: str) -> None:
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    tap(popups()[0].content, name)
    tap(popups()[0].content, "Close")
    frames()


def _start_a_timer(app) -> dict[str, str]:
    """The next Start, a timer's: its lines."""
    _pick_timer(app)
    start_ticked_by_hand(app, ticks=1)
    return _lines(app)


@FINISHED
def test_a_line_ticked_on_a_finished_session_is_there_in_the_next_one(app, segments):
    """Recorded, so it shows at once too; the finished program's own lines stay out of the profile's choice."""
    ran = _finish(app, segments)
    _tick_a_line(app, "Sinking")
    assert _lines(app) == {**ran, "sinking": "Sinking"}
    app._save_user_settings()  # as leaving the app does
    assert set(_start_a_timer(app)) == {*SAVED, "sinking"}


@FINISHED
def test_a_formula_applied_after_a_session_has_its_line_from_the_next_start(app, segments):
    ran = _finish(app, segments)
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    app._save_user_settings()
    assert _lines(app) == ran
    assert _start_a_timer(app) == {"shamatha_score": "Shamatha", "distraction": "Distraction", "custom_formula": "Ratio"}


@pytest.mark.parametrize("segments", [[], [DEEP, MEDITATION]], ids=["timer", "program"])
def test_a_formula_applied_with_no_session_on_the_graph_is_there_at_the_next_timer_start(app, segments):
    program_mode(app, segments)
    app._nav.switch("settings")
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    app._nav.switch("live_session")
    assert _start_a_timer(app).get("custom_formula") == "Ratio"


@pytest.mark.parametrize("name, formula", [("Other", "beta1"), ("", "")], ids=["changed", "cleared"])
def test_a_finished_sessions_formula_line_stays_as_recorded(app, name, formula):
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    ran = _finish(app, [])
    assert ran["custom_formula"] == "Ratio"
    app._formula_settings.on_slot_change(0, name, formula)
    app._profiles.on_switch(app._current_user_id)  # its profile tapped again loads its formulas again
    frames()
    assert _lines(app) == ran
    for shown in (False, True):
        _tick_a_line(app, "Ratio")
        assert app._live_screen.graphs.metrics.is_visible("custom_formula") is shown
    if not formula:
        app._formula_settings.on_slot_change(0, name, formula)
    after = _start_a_timer(app)
    assert after.get("custom_formula") == (name or None)


def _choose(app, name: str) -> None:
    """A saved formula into the first slot, from the picker."""
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    tap(popups()[0].content, "Choose…")
    tap(popups()[0].content, name)
    frames()
    tap(popups()[0].content, "Close")
    frames()


@pytest.fixture
def said(app, monkeypatch) -> list[str]:
    """The toasts; "Ratio" and "Calm" are saved formulas."""
    said: list[str] = []
    monkeypatch.setattr(app_manager, "show_toast", said.append)
    for name, formula in (("Ratio", "alpha1 / beta1"), ("Calm", "alpha1")):
        app._db.add_saved_formula(app._current_user_id, name, formula)
    return said


ON, OFF = "Ratio is on the graph from your next timer session", "Ratio is off the graph from your next timer session"


@FINISHED
def test_a_formula_chosen_on_a_finished_graph_says_which_session_shows_it(app, said, segments):
    """Not the next Start: a program's graph shows the program's own lines."""
    ran = _finish(app, segments)
    _choose(app, "Ratio")
    assert _lines(app) == ran and said == [ON]
    _choose(app, "Ratio")  # it is still waiting
    assert _lines(app) == ran and said == [ON, ON]
    assert "custom_formula" in _start_a_timer(app)


def test_a_formula_already_on_a_finished_graph_is_said_to_wait_for_nothing(app, said):
    """Picked again, it shows if it was hidden; another one's line waits, and so does the way back from it."""
    _choose(app, "Ratio")
    ran = _finish(app, [])
    _choose(app, "Ratio")
    assert _lines(app) == ran and said == []
    _tick_a_line(app, "Ratio")
    assert "custom_formula" not in _lines(app)
    _choose(app, "Ratio")
    assert _lines(app) == ran and said == []
    _choose(app, "Calm")
    assert _lines(app) == ran and said == ["Calm is on the graph from your next timer session"]
    _choose(app, "Ratio")
    assert _lines(app) == ran and len(said) == 1


def test_a_formula_that_cant_run_is_not_said_to_wait(app, said):
    app._db.add_saved_formula(app._current_user_id, "Broken", "alpha1 +")  # as saved before Save checked
    _finish(app, [])
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    tap(popups()[0].content, "Choose…")
    tap(popups()[0].content, "Broken")
    frames()
    assert said == [] and _saved_lines(app) == SAVED


def test_a_formula_applied_while_a_session_runs_shows_at_once(app):
    start_ticked_by_hand(app, ticks=2)
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    assert _lines(app)["custom_formula"] == "Ratio"
    app._controls.stop_and_save()


@pytest.mark.parametrize("name", ["Ratio", "Quotient"])
def test_a_formula_applied_again_adds_nothing_to_a_finished_programs_graph(app, said, name):
    """It ran in that session too, hidden, so it has values; its own series list can show it."""
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    ran = _finish(app, [DEEP, MEDITATION])
    app._formula_settings.on_slot_change(0, name, "alpha1 / beta1")
    assert _lines(app) == ran and said == []
    _choose(app, "Ratio")
    assert _lines(app) == {**ran, "custom_formula": "Ratio"} and said == []


def test_a_formula_renamed_while_a_session_runs_renames_its_line(app):
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    start_ticked_by_hand(app, ticks=2)
    app._formula_settings.on_slot_change(0, "Quotient", "alpha1 / beta1")
    assert _lines(app)["custom_formula"] == "Quotient"
    app._controls.stop_and_save()


def _texts(popup) -> list[str]:
    return [getattr(w, "text", "") for w in popup.content.walk()]


def _filled(app, name: str) -> bool:
    """Whether the series list shows this row as ticked."""
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    row = next(w for w in popups()[0].content.walk() if getattr(w, "text", None) == name)
    filled = row.bold
    tap(popups()[0].content, "Close")
    frames()
    return filled


def test_a_waiting_formulas_row_is_ticked_while_it_waits(app, said):
    """So a tap on it does what it does on any other: a filled row goes off."""
    _finish(app, [])
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    assert _filled(app, "Ratio")
    _tick_a_line(app, "Ratio")
    assert not _filled(app, "Ratio") and said == [OFF]
    _choose(app, "Ratio")
    assert _filled(app, "Ratio") and said == [OFF, ON]


@pytest.mark.parametrize("slot, key", enumerate(FORMULA_KEYS))
@FINISHED
def test_a_formula_applied_in_the_pause_a_session_ended_in_waits_for_the_next_one(app, said, segments, slot, key):
    """Its line showed at once, but no tick came after it to give it a value: it would lie at 0 on the finished graph."""
    program_mode(app, segments)
    start_ticked_by_hand(app, ticks=2)
    ran = _lines(app)
    app._controls.toggle_pause()
    app._formula_settings.on_slot_change(slot, "Ratio", "alpha1 / beta1")
    assert _lines(app) == {**ran, key: "Ratio"}
    app._controls.stop_and_save()
    frames()
    assert _lines(app) == ran and _filled(app, "Ratio")
    assert key in _start_a_timer(app)


def test_a_line_ticked_in_the_list_a_session_ended_under_is_there_in_the_next_one(app):
    start_ticked_by_hand(app, ticks=2)
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    tap(popups()[0].content, "Sinking")
    app._controls.stop_and_save()  # as the timer's end does
    frames()
    listed = next(popup for popup in popups() if "Sinking" in _texts(popup))
    tap(listed.content, "Close")
    frames()
    assert "sinking" in _lines(app) and _saved_lines(app) == ["shamatha_score", "distraction", "sinking"]
    assert set(_start_a_timer(app)) == {*SAVED, "sinking"}


@pytest.mark.parametrize("picked", [[], [DEEP, MEDITATION]], ids=["timer", "program"])
def test_a_tick_while_a_session_runs_is_saved_unless_the_graph_is_a_programs(app, picked):
    program_mode(app, picked)
    start_ticked_by_hand(app, ticks=2)
    _tick_a_line(app, "Sinking")
    assert "sinking" in _lines(app) and ("sinking" in _saved_lines(app)) is (not picked)
    app._controls.stop_and_save()


def _look(row) -> tuple:
    return row.bold, tuple(row.bg_color), tuple(row.text_color)


def test_a_tapped_rows_look_follows_its_line(app):
    app._graph_series.present_picker(app._live_screen.graphs.metrics)
    row = next(w for w in popups()[0].content.walk() if getattr(w, "text", None) == "Sinking")
    looks = [_look(row)]
    for _ in range(2):
        tap(popups()[0].content, "Sinking")
        looks.append(_look(row))
    tap(popups()[0].content, "Close")
    frames()
    off = (False, tuple(C.BG_CARD), tuple(C.TEXT_SECONDARY))
    assert looks == [off, (True, tuple(C.SELECTED), tuple(readable_fg(C.SELECTED))), off]


def test_a_waiting_formula_can_be_unticked_and_ticked(app, said):
    ran = _finish(app, [])
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    for shown in (False, True, False):
        _tick_a_line(app, "Ratio")
        assert _lines(app) == ran and said.pop() == (ON if shown else OFF)
        app._save_user_settings()
        assert _saved_lines(app) == ([*SAVED, "custom_formula"] if shown else SAVED)
    assert "custom_formula" not in _start_a_timer(app)


def test_an_empty_slot_ticked_on_a_finished_graph_does_nothing(app, said):
    ran = _finish(app, [])
    _tick_a_line(app, "Custom 1")
    assert _lines(app) == ran and said == [] and _saved_lines(app) == SAVED


def test_a_line_unticked_on_a_finished_session_stays_hidden_in_the_next_one(app):
    _finish(app, [])
    _tick_a_line(app, "Distraction")
    assert _saved_lines(app) == ["shamatha_score"] and set(_start_a_timer(app)) == {"shamatha_score"}


def test_a_line_ticked_in_history_is_no_choice_for_the_finished_sessions_graph(app):
    _finish(app, [])
    diary = app._diary_screen.graphs.metrics
    app._graph_series.present_picker(diary)
    tap(popups()[0].content, "Distraction")
    tap(popups()[0].content, "Close")
    frames()
    assert not diary.is_visible("distraction") and _saved_lines(app) == SAVED


def test_a_waiting_formula_is_listed_by_its_new_name(app):
    _finish(app, [])
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    app._formula_settings.on_slot_change(0, "Quotient", "alpha1 / beta1")
    assert app._live_screen.graphs.metrics.series_name("custom_formula") == "Quotient"


def test_a_cleared_formulas_line_is_saved_hidden(app):
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    assert _saved_lines(app) == [*SAVED, "custom_formula"]
    app._formula_settings.on_slot_change(0, "", "")
    assert _saved_lines(app) == SAVED


def test_a_program_started_next_lists_the_formulas_as_they_are_named_now(app):
    app._formula_settings.on_slot_change(0, "Ratio", "alpha1 / beta1")
    _finish(app, [])
    app._formula_settings.on_slot_change(0, "Other", "beta1")
    _pick_program(app)
    start_ticked_by_hand(app, ticks=1)
    assert app._live_screen.graphs.metrics.series_name("custom_formula") == "Other"
