"""Settings › Timer's program and the Session screen's duration and program picks: what each tap changes and stores
for the profile, and what it asks first."""
from unittest.mock import MagicMock

import pytest

from app.storage.database import DatabaseManager
from tests._app import popups, program_mode, tap
from tests._program_settings import make_programs

SEGMENTS = [{"minutes": 5, "target": 60, "formula": "shamatha_score"}]


@pytest.fixture
def db(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield db
    db.close()


@pytest.fixture
def uid(db):
    return db.create_user("me")


def _programs(db, uid):
    return make_programs(db, uid, timer_section=MagicMock())


def test_a_duration_tap_is_a_simple_timer_and_leaves_program_mode(db, uid):
    p = _programs(db, uid)
    p.on_mode_change("program")
    p.on_duration(20)
    assert p.mode == "simple"
    p._timer_section.show_mode.assert_called_with("simple")
    assert db.get_user_setting(uid, "timer_mode") == "simple"
    changed = p._ctx.change_setting
    assert [c.args for c in changed.call_args_list] == [("timer_minutes", 20), ("timer_enabled", True)]
    p._ctx.save_settings.assert_not_called()  # the timer's two settings persist, not every one
    changed.reset_mock()
    p.on_duration(None)  # no limit: the last length stays, for the picker's slider
    assert [c.args for c in changed.call_args_list] == [("timer_enabled", False)]


def test_the_mode_and_the_edited_segments_come_back_with_the_profile(db, uid):
    p = _programs(db, uid)
    p.on_mode_change("program")
    p.on_changed(SEGMENTS)
    again = _programs(db, uid)
    again.load(uid)
    assert (again.mode, again.segments) == ("program", SEGMENTS)
    again._timer_section.editor.show.assert_called_once_with(SEGMENTS, "")
    again._timer_section.show_mode.assert_called_once_with("program")


def test_a_program_needs_a_name_to_be_saved(db, uid):
    p = _programs(db, uid)
    p.segments = SEGMENTS
    p.on_save("   ")
    assert p._ctx.info.call_args.args[0] == "Name required" and db.get_saved_programs(uid) == []


def test_a_full_library_says_so_and_saves_nothing(db, uid):
    for i in range(db._MAX_SAVED_PROGRAMS):
        db.add_saved_program(uid, f"P{i}", SEGMENTS)
    p = _programs(db, uid)
    p.segments = SEGMENTS
    p.on_save("One more")
    assert p._ctx.info.call_args.args[0] == "Program library full"
    assert len(db.get_saved_programs(uid)) == db._MAX_SAVED_PROGRAMS and p.name == ""


def test_loading_a_program_asks_only_when_edits_would_be_lost(db, uid):
    db.add_saved_program(uid, "Morning", SEGMENTS)
    p = _programs(db, uid)
    p.on_load(0)  # nothing to lose: it loads at once
    assert (p.name, p.segments, p.mode) == ("Morning", SEGMENTS, "program")
    p._ctx.confirm.assert_not_called()
    p.on_changed([{"minutes": 9, "target": 70, "formula": "shamatha_score"}])  # an edit not saved
    p.on_load(0)
    assert p._ctx.confirm.call_args.args[0] == "Load program" and p.segments[0]["minutes"] == 9
    p._ctx.confirm.call_args.args[3]()  # Load
    assert p.segments == SEGMENTS
    p.on_load(5)  # a row gone meanwhile
    assert p._ctx.confirm.call_count == 1


def test_deleting_a_program_asks_with_its_name_then_deletes_it(db, uid):
    db.add_saved_program(uid, "Morning", SEGMENTS)
    db.add_saved_program(uid, "Evening", SEGMENTS)
    p = _programs(db, uid)
    p.on_delete(1)
    _title, message, ok_text, on_ok = p._ctx.confirm.call_args.args[:4]
    assert "'Evening'" in message and ok_text == "Delete"
    on_ok()
    assert [x["name"] for x in db.get_saved_programs(uid)] == ["Morning"]
    p.on_delete(3)  # an index the list no longer has asks nothing
    assert p._ctx.confirm.call_count == 1


def test_a_save_shows_the_name_it_saved_under_on_the_loaded_line(fresh_app):
    app, editor = fresh_app, fresh_app._settings_screen.timer.editor
    app._db.add_saved_program(app._current_user_id, "Ramp", SEGMENTS)
    app._program_settings._load(0, "Ramp")
    program_mode(app, SEGMENTS + SEGMENTS)  # edited after the load
    app._program_settings.on_save("Evening")  # a new name: added at once
    assert (editor._loaded_label.text, editor._name_input.text) == ("Loaded: Evening", "Evening")
    app._program_settings.on_save("Ramp")  # a name that exists: overwritten once confirmed
    (popup,) = popups()
    tap(popup.content, "Overwrite")
    assert (editor._loaded_label.text, editor._name_input.text) == ("Loaded: Ramp", "Ramp")
    assert app._db.get_saved_programs(app._current_user_id)[0]["segments"] == SEGMENTS + SEGMENTS
