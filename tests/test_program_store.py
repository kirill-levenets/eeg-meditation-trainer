"""A profile's stored programs, and the one-time conversion of a profile from before programs had ids: no program,
edited copy or choice of what Start runs is lost."""
import json

import pytest

from app.storage.backup import make_backup, restore_backup
from app.storage.database import DatabaseManager
from app.storage.programs import MAX_PROGRAMS, free_name, new_program

SIT = [{"minutes": 10, "target": 50, "formula": "shamatha_score"}]
EDITED = [{"minutes": 25, "target": 65, "formula": "shamatha_score"}]
OLD_KEYS = ("timer_mode", "session_program", "session_program_name")


@pytest.fixture
def db(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield db
    db.close()


@pytest.fixture
def uid(db):
    return db.create_user("me")


def _before(db, uid, *, saved=(), copy=None, name=None, mode=None) -> None:
    """The settings a profile was left with by v1.6.0."""
    values = {"saved_programs": json.dumps([{"name": n, "segments": s} for n, s in saved]), "timer_mode": mode,
              "session_program": None if copy is None else json.dumps(copy), "session_program_name": name}
    db.set_user_settings(uid, {key: value for key, value in values.items() if value is not None})


def _kept(db, uid) -> list[tuple[str, list]]:
    return [(p["name"], p["segments"]) for p in db.programs.all(uid)]


def _starts(db, uid) -> str | None:
    """The name of the program the next Start runs."""
    chosen = db.get_user_setting(uid, "start_program")
    return next((p["name"] for p in db.programs.all(uid) if p["id"] == chosen), None)


@pytest.mark.parametrize("saved, copy, name, kept", [
    ([("Ramp", SIT)], SIT, "Ramp", [("Ramp", SIT)]),  # as saved: no second one
    ([("Ramp", SIT)], EDITED, "Ramp", [("Ramp", SIT), ("Ramp (edited)", EDITED)]),
    ([("Ramp", SIT), ("Ramp (edited)", SIT)], EDITED, "Ramp",
     [("Ramp", SIT), ("Ramp (edited)", SIT), ("Ramp (edited) 2", EDITED)]),
    ([("Ramp", SIT)], EDITED, "", [("Ramp", SIT), ("My program", EDITED)]),  # never saved under a name
    ([("My program", SIT)], EDITED, None, [("My program", SIT), ("My program 2", EDITED)]),
    ([], EDITED, "Ramp", [("Ramp", EDITED)]),  # its saved one was deleted
])
@pytest.mark.parametrize("mode", ["program", "simple"])
def test_the_copy_settings_edited_is_kept_and_start_runs_it_only_if_program_mode_was_on(db, uid, mode, saved, copy, name,
                                                                                       kept):
    _before(db, uid, saved=saved, copy=copy, name=name, mode=mode)
    db.programs.convert(uid)
    assert _kept(db, uid) == kept
    ran = next(n for n, segments in kept if segments == copy)
    assert _starts(db, uid) == (ran if mode == "program" else None)
    ids = [p["id"] for p in db.programs.all(uid)]
    assert all(ids) and len(set(ids)) == len(ids)
    assert [db.get_user_setting(uid, key) for key in OLD_KEYS] == [None] * 3


@pytest.mark.parametrize("copy", [None, []])
def test_program_mode_with_no_segments_ran_the_timer_and_still_does(db, uid, copy):
    _before(db, uid, saved=[("Ramp", SIT)], copy=copy, name="", mode="program")
    db.programs.convert(uid)
    assert _kept(db, uid) == [("Ramp", SIT)] and _starts(db, uid) is None


def test_a_full_library_keeps_its_twenty_and_the_edited_copy(db, uid):
    saved = [(f"P{i}", SIT) for i in range(MAX_PROGRAMS)]
    _before(db, uid, saved=saved, copy=EDITED, name="P3", mode="program")
    db.programs.convert(uid)
    assert _kept(db, uid) == [*saved, ("P3 (edited)", EDITED)] and _starts(db, uid) == "P3 (edited)"


def test_a_profile_is_converted_once(db, uid, monkeypatch):
    _before(db, uid, saved=[("Ramp", SIT)], copy=EDITED, name="Ramp", mode="program")
    db.programs.convert(uid)
    first = db.programs.all(uid)
    written = []
    monkeypatch.setattr(db.programs, "_write", lambda *a, **kw: written.append(a))
    db.programs.convert(uid)
    assert db.programs.all(uid) == first and written == []


def test_a_backup_made_by_the_version_before_is_converted_once_restored(db, uid, tmp_path):
    _before(db, uid, saved=[("Ramp", SIT), ("Steps", SIT)], copy=EDITED, name="Ramp", mode="program")
    backup, live = tmp_path / "backup.db", tmp_path / "live.db"
    make_backup(db, str(backup))
    DatabaseManager(db_path=str(live)).close()
    restore_backup(str(backup), str(live))
    restored = DatabaseManager(db_path=str(live))
    try:
        restored.programs.convert(uid)
        assert _kept(restored, uid) == [("Ramp", SIT), ("Steps", SIT), ("Ramp (edited)", EDITED)]
        assert _starts(restored, uid) == "Ramp (edited)"
    finally:
        restored.close()


def test_a_profile_with_no_programs_is_left_alone(db, uid, monkeypatch):
    monkeypatch.setattr(db.programs, "_write", lambda *a, **kw: pytest.fail("nothing to convert"))
    db.programs.convert(uid)
    assert db.programs.all(uid) == []


@pytest.mark.parametrize("raw", ["not json", '{"a": 1}', '[1, "x"]'])
def test_a_list_that_cant_be_read_is_none(db, uid, raw):
    db.set_user_setting(uid, "saved_programs", raw)
    assert db.programs.all(uid) == []


@pytest.mark.parametrize("raw", ["{", '{"a": 1}', "null", pytest.param("[" * 100_000, id="nested")])
@pytest.mark.parametrize("copy, kept", [(None, []), (EDITED, [("Ramp", EDITED)])])
def test_a_list_that_cant_be_read_is_moved_aside_not_written_over(db, uid, raw, copy, kept):
    _before(db, uid, copy=copy, name="Ramp" if copy else None)
    db.set_user_setting(uid, "saved_programs", raw)
    assert db.programs.convert(uid) == ["saved_programs"] and db.programs.convert(uid) == []
    db.programs.add(uid, new_program("Steps", SIT))
    assert _kept(db, uid) == [*kept, ("Steps", SIT)]
    assert db.get_user_setting(uid, "unreadable_saved_programs") == raw


def test_an_edited_copy_that_cant_be_read_is_moved_aside_too(db, uid):
    _before(db, uid, saved=[("Ramp", SIT)], name="Ramp", mode="program")
    db.set_user_setting(uid, "session_program", "{")
    assert db.programs.convert(uid) == ["session_program"] and db.programs.convert(uid) == []
    assert _kept(db, uid) == [("Ramp", SIT)] and db.get_user_setting(uid, "unreadable_session_program") == "{"
    assert db.get_user_setting(uid, "session_program") is None


def test_a_segments_sounds_are_read_as_they_were_saved(db, uid):
    segments = [{**SIT[0], "feedback_sound": "/sounds/rain.ogg", "end_sound": "warble"}, {**SIT[0], "end_sound": None}]
    db.programs.add(uid, new_program("Ramp", segments))
    assert _kept(db, uid) == [("Ramp", segments)]


def test_a_copy_like_its_saved_program_makes_no_second_one_with_a_damaged_sound_in_both(db, uid):
    segments = [{**SIT[0], "feedback_sound": 5}]
    _before(db, uid, saved=[("Ramp", segments)], copy=segments, name="Ramp", mode="program")
    db.programs.convert(uid)
    assert _kept(db, uid) == [("Ramp", SIT)]


@pytest.mark.parametrize("sound", [5, True, ["tone"], {"name": "tone"}])
def test_a_sound_that_isnt_a_name_is_none_chosen(db, uid, sound):
    segment = {**SIT[0], "feedback_sound": sound, "end_sound": sound}
    db.set_user_setting(uid, "saved_programs", json.dumps([{"id": "a", "name": "Ramp", "segments": [segment]}]))
    (program,) = db.programs.all(uid)
    assert program["segments"] == [{k: v for k, v in SIT[0].items() if k not in ("feedback_sound", "end_sound")}]


def test_entries_missing_parts_get_them(db, uid):
    db.set_user_setting(uid, "saved_programs", json.dumps([{"segments": SIT}, {"name": "Half", "segments": "x"}]))
    db.programs.convert(uid)
    assert _kept(db, uid) == [("Program 1", SIT), ("Half", [])]


@pytest.mark.parametrize("entry, name, segments", [
    ({"id": "a"}, "Program 1", []), ({"id": "a", "name": 7, "segments": {"minutes": 5}}, "Program 1", []),
    ({"id": "a", "name": " ", "segments": [*SIT, "x", None]}, "Program 1", SIT)])
def test_a_damaged_record_is_read_as_what_is_left_of_it(db, uid, entry, name, segments):
    """Its id, by which Start's choice finds it, is kept; nothing in it stops a profile's load."""
    db.set_user_setting(uid, "saved_programs", json.dumps([entry]))
    db.programs.convert(uid)
    assert db.programs.all(uid) == [{"id": "a", "name": name, "segments": segments}]


@pytest.mark.parametrize("stored_id", ["", "a", 7, ["a"]])  # none, another's, and what isn't one
def test_the_conversion_keeps_the_ids_there_are_and_gives_each_program_its_own(db, uid, stored_id):
    db.set_user_setting(uid, "saved_programs", json.dumps([{"id": "a", "name": "Ramp", "segments": SIT},
                                                           {"id": stored_id, "name": "Steps", "segments": SIT}]))
    db.programs.convert(uid)
    first, second = db.programs.all(uid)
    assert first["id"] == "a" and second["id"] not in ("", "a") and isinstance(second["id"], str)
    assert db.programs.all(uid) == [first, second]


def test_programs_are_added_changed_and_removed_by_id(db, uid):
    ramp, steps, calm = (new_program(name, SIT) for name in ("Ramp", "Steps", "Calm"))
    for program in (ramp, steps):
        db.programs.add(uid, program)
    db.programs.add(uid, calm, 1)
    assert [p["name"] for p in db.programs.all(uid)] == ["Ramp", "Calm", "Steps"]
    db.programs.change(uid, {**steps, "name": "Stairs", "segments": EDITED})
    assert _kept(db, uid) == [("Ramp", SIT), ("Calm", SIT), ("Stairs", EDITED)]
    assert db.programs.remove(uid, calm["id"]) == 1 and db.programs.remove(uid, calm["id"]) is None
    db.programs.change(uid, calm)  # an edit of one deleted meanwhile brings nothing back
    assert _kept(db, uid) == [("Ramp", SIT), ("Stairs", EDITED)]


def test_a_free_name_counts_up_from_the_one_wanted():
    programs = [{"name": "Evening sit"}, {"name": "Evening sit 2"}]
    assert [free_name(programs, stem) for stem in ("Morning", "Evening sit")] == ["Morning", "Evening sit 3"]
