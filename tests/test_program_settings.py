"""What the next Start runs, a timer or a program: what a pick beside Start changes and stores for the profile, and
what Settings, the picker and the idle graph show of it."""
import json

import pytest

from app.session.session_program import SessionProgram
from tests._app import calls_of, program_mode, reload_with, start_ticked_by_hand

SEGMENTS = [{"minutes": 5, "target": 60, "formula": "shamatha_score"}]
UNRUNNABLE = [{"minutes": 0, "target": 60, "formula": "shamatha_score"}]
PROGRAMS = [{"id": "a1", "name": "Morning", "segments": SEGMENTS}, {"id": "b2", "name": "Evening", "segments": SEGMENTS * 2}]


def _setting(app, key):
    return app._db.get_user_setting(app._current_user_id, key)


def _shown(app) -> tuple[str, str]:
    picker = app._live_screen.controls.picker
    return picker.kind.text, picker.what.text


def _marked(app) -> list[str]:
    """The rows of Settings' list that say Start runs them, by name."""
    rows = app._settings_screen.programs.rows.children[::-1]
    texts = [[w.text for w in row.walk(restrict=True) if getattr(w, "text", "")] for row in rows]
    return [row[0] for row in texts if "Start runs this program" in row]


@pytest.fixture
def app(fresh_app):
    reload_with(fresh_app, {"saved_programs": PROGRAMS}, timer_enabled="True", timer_minutes="20")
    return fresh_app


def test_a_program_picked_is_what_start_runs_and_a_length_picked_turns_it_off(app):
    settings = app._program_settings
    assert _shown(app) == ("Timer", "20 min") and settings.for_session() is None and _marked(app) == []
    settings.on_program("b2")
    assert _shown(app) == ("Program, 10 min", "Evening") and _marked(app) == ["Evening"]
    assert isinstance(settings.for_session(), SessionProgram) and settings.name == "Evening"
    assert _setting(app, "start_program") == "b2"
    settings.on_timer(35)
    assert _shown(app) == ("Timer", "35 min") and settings.for_session() is None and _marked(app) == []
    assert [_setting(app, key) for key in ("timer_enabled", "timer_minutes", "start_program")] == ["True", "35", ""]
    settings.on_timer(None)  # the last length stays, for the picker's slider
    assert _shown(app) == ("Timer", "No limit") and _setting(app, "timer_minutes") == "35"


def test_the_choice_comes_back_with_the_profile(app):
    app._program_settings.on_program("b2")
    other = app._db.create_user("Second")
    app._activate_user(other)
    assert _shown(app) == ("Timer", "No limit") and app._settings_screen.programs.rows.children == []
    me = next(u["id"] for u in app._db.get_all_users() if u["id"] != other)
    app._activate_user(me)
    assert _shown(app) == ("Program, 10 min", "Evening") and _marked(app) == ["Evening"]


@pytest.mark.parametrize("chosen", ["gone", "u1"])
def test_a_program_that_is_gone_or_has_nothing_to_run_leaves_the_timer(app, chosen):
    programs = [*PROGRAMS, {"id": "u1", "name": "Empty", "segments": UNRUNNABLE}]
    reload_with(app, {"saved_programs": programs}, start_program=chosen)
    assert app._program_settings.for_session() is None and _shown(app) == ("Timer", "20 min")
    offered = app._live_screen.controls.picker._choice.programs
    assert [p["name"] for p in offered] == ["Morning", "Evening"]  # one that can't run isn't offered


def test_a_v1_6_0_profile_keeps_running_the_program_it_ran(fresh_app):
    """Loaded by the app: the copy its editor held, edited since the save, is what Start still runs."""
    app = fresh_app
    edited = [{"minutes": 25, "target": 65, "formula": "shamatha_score"}]
    reload_with(app, {"saved_programs": [{"name": "Ramp", "segments": SEGMENTS}], "session_program": edited},
                timer_mode="program", session_program_name="Ramp")
    assert _shown(app) == ("Program, 25 min", "Ramp (edited)") and _marked(app) == ["Ramp (edited)"]
    app._activate_user(app._current_user_id)  # and again: nothing is added
    assert [p["name"] for p in app._program_settings.programs()] == ["Ramp", "Ramp (edited)"]


def test_a_program_deleted_meanwhile_leaves_the_running_session_its_own(app, monkeypatch):
    app._program_settings.on_program("b2")
    start_ticked_by_hand(app, ticks=2)
    app._program_editing.open("b2")
    app._program_editing.delete()
    assert app._session.program_run.active and app._program_settings.for_session() is None
    app._controls.stop_and_save()
    (session,) = app._db.get_all_sessions(app._current_user_id)
    assert json.loads(app._db.get_session(session["id"])["session_program"]) == PROGRAMS[1]["segments"]


def test_the_idle_graph_previews_the_program_picked(app, monkeypatch):
    graph = app._live_screen.graphs.metrics
    program_mode(app, [{"minutes": 1, "target": 50, "formula": "meditation_score"}])
    assert graph.program_keys == {"meditation_score"}
    marks = calls_of(monkeypatch, app._live_screen, "set_training_series")
    app._program_settings.on_timer(20)
    assert graph.program_keys == frozenset() and marks == []
    program_mode(app, [{"minutes": 1, "target": 50, "formula": "sinking"}])
    assert graph.program_keys == {"sinking"} and set(marks) == {(None,)}  # no segment runs yet
