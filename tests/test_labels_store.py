"""Session labels (#161) as the database keeps them: each profile's own list, several per session, names unique per
profile whatever their case, the free-text tags turned into labels once."""
import sqlite3

import pytest

from app.storage.database import DatabaseManager
from app.storage.labels import TAGS_IMPORTED, Label, label_names


@pytest.fixture
def db(tmp_path):
    d = DatabaseManager(db_path=str(tmp_path / "labels.db"))
    yield d
    d.close()


def _session(db, uid: int | None, tags: str = "") -> int:
    sid = db.checkpoint_session(None, {"duration": 60, "user_id": uid, "session_name": "Mock sit"}, [])
    if tags:  # as the detail's Tags field kept them before labels
        with db._write() as c:
            c.execute("UPDATE sessions SET tags = ? WHERE id = ?", (tags, sid))
    return sid


def test_a_profile_has_its_own_labels_each_with_how_many_sessions_carry_it(db):
    me, other = db.create_user("me"), db.create_user("other")
    a, b = _session(db, me), _session(db, me)
    morning, evening = db.labels.create(me, "Morning"), db.labels.create(me, "Evening")
    db.labels.create(other, "Morning")
    db.labels.put(morning, [a, b], on=True)
    db.labels.put(evening, [b], on=True)
    assert db.labels.all(me) == [Label(evening, "Evening", 1), Label(morning, "Morning", 2)]
    assert [label.name for label in db.labels.all(other)] == ["Morning"]
    assert db.labels.by_session(me) == {a: ["Morning"], b: ["Evening", "Morning"]}
    assert db.labels.carried(me) == {a: {morning}, b: {morning, evening}}


@pytest.mark.parametrize("again", ["morning", " MORNING ", "Morning"])
def test_a_name_the_profile_has_in_any_case_is_that_label(db, again):
    me = db.create_user("me")
    morning = db.labels.create(me, "Morning")
    assert db.labels.create(me, again) == morning and [label.name for label in db.labels.all(me)] == ["Morning"]


def test_cyrillic_names_match_without_case_too(db):
    me = db.create_user("me")
    assert db.labels.create(me, "Вечірні") == db.labels.create(me, "вечірні")


def test_a_rename_to_a_name_another_label_has_is_refused(db):
    me = db.create_user("me")
    morning, evening = db.labels.create(me, "Morning"), db.labels.create(me, "Evening")
    assert not db.labels.rename(evening, "morning")
    assert db.labels.rename(evening, "Late evening") and db.labels.rename(morning, "MORNING")  # its own name, recased
    assert [label.name for label in db.labels.all(me)] == ["Late evening", "MORNING"]


def test_taking_a_label_off_and_deleting_one_leave_the_sessions(db):
    me = db.create_user("me")
    a, b = _session(db, me), _session(db, me)
    morning, evening = db.labels.create(me, "Morning"), db.labels.create(me, "Evening")
    db.labels.put(morning, [a, b], on=True)
    db.labels.put(evening, [a], on=True)
    db.labels.put(morning, [a], on=False)
    assert db.labels.by_session(me) == {a: ["Evening"], b: ["Morning"]}
    db.labels.delete(evening)
    assert db.labels.by_session(me) == {b: ["Morning"]} and db.get_session(a) is not None


def test_deleted_sessions_and_a_deleted_profile_take_their_labels_with_them(db):
    me, other = db.create_user("me"), db.create_user("other")
    a, b = _session(db, me), _session(db, other)
    db.labels.put(db.labels.create(me, "Morning"), [a], on=True)
    db.labels.put(db.labels.create(other, "Evening"), [b], on=True)
    db.delete_sessions([a])
    assert db.labels.all(me) == [Label(db.labels.all(me)[0].id, "Morning", 0)]
    db.delete_user(other)
    rows = db._conn.execute("SELECT COUNT(*) FROM labels WHERE user_id = ?", (other,)).fetchone()[0]
    links = db._conn.execute("SELECT COUNT(*) FROM session_labels WHERE session_id = ?", (b,)).fetchone()[0]
    assert (rows, links) == (0, 0)


def test_free_text_tags_are_split_at_commas_trimmed_and_each_kept_once():
    assert label_names(" morning, calm,,Morning , after coffee ") == ["morning", "calm", "after coffee"]
    assert label_names("") == [] and label_names(None) == []


def _older_database(path: str, tags_by_session: dict[str, str], unowned: str = "") -> None:
    """A database as an app before labels left it: the sessions with their free-text tags, no labels tables; `unowned`
    the tags of a session of no profile, as sessions from before profiles are."""
    db = DatabaseManager(db_path=path)
    uid = db.create_user("me")
    for tags in tags_by_session.values():
        _session(db, uid, tags)
    if unowned:
        _session(db, None, unowned)
    db.close()
    conn = sqlite3.connect(path)
    conn.executescript(f"DROP TABLE labels; DROP TABLE session_labels; DELETE FROM app_settings WHERE key = '{TAGS_IMPORTED}';")
    conn.commit()
    conn.close()


def test_an_older_databases_tags_become_its_labels_once(tmp_path):
    path = str(tmp_path / "older.db")
    _older_database(path, {"a": "morning, calm", "b": "Morning", "c": ""})
    db = DatabaseManager(db_path=path)  # opening it adds the tables and turns the tags into labels
    uid = db.get_all_users()[0]["id"]
    assert [(label.name, label.sessions) for label in db.labels.all(uid)] == [("calm", 1), ("morning", 2)]
    calm = next(label for label in db.labels.all(uid) if label.name == "calm")
    db.labels.delete(calm.id)
    db.close()
    db = DatabaseManager(db_path=path)  # opened again: a deleted label doesn't come back from its tags
    assert [label.name for label in db.labels.all(uid)] == ["morning"]
    db.close()


def test_a_session_of_no_profile_keeps_its_tags_and_the_database_opens(tmp_path):
    path = str(tmp_path / "older.db")
    _older_database(path, {"a": "morning"}, unowned="before profiles")
    db = DatabaseManager(db_path=path)  # a label needs a profile: this session's tags would fail the open
    uid = db.get_all_users()[0]["id"]
    assert [label.name for label in db.labels.all(uid)] == ["morning"]
    assert db._conn.execute("SELECT COUNT(*) FROM labels").fetchone()[0] == 1
    assert db._conn.execute("SELECT value FROM app_settings WHERE key = ?", (TAGS_IMPORTED,)).fetchone()[0] == "1"
    db.close()


def test_a_reopen_after_a_failed_restore_finds_the_labels_as_they_were(tmp_path):
    path = str(tmp_path / "older.db")
    _older_database(path, {"a": "morning"})
    db = DatabaseManager(db_path=path)
    uid = db.get_all_users()[0]["id"]
    db.labels.create(uid, "evening")
    db.mark_shutting_down()
    db.close()
    db.reopen()  # the migration runs again on the same file: the import is not repeated, nothing doubles
    assert [(label.name, label.sessions) for label in db.labels.all(uid)] == [("evening", 0), ("morning", 1)]
    db.close()
