"""Session sets in the database (#162): combined, merged, renamed and ungrouped; a set left with one session ungrouped,
whichever way its sessions go; created in a database from before them (an old backup restored); a set's CSV."""

import csv
import io
import sqlite3

import pytest

from app.storage.database import DatabaseManager
from app.ui.history_flow import sessions_for_view


@pytest.fixture
def db(tmp_path):
    d = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield d
    d.close()


def _sessions(db, uid: int, n: int, alpha: float = 10.0) -> list[int]:
    rows = [{"timestamp": t * 0.5, "alpha1": alpha, "beta1": 2.0, "shamatha_score": 60.0} for t in range(4)]
    return [db.checkpoint_session(None, {"duration": 2, "user_id": uid, "session_name": f"s{i}",
                                         "started_at": 1_764_600_000.0 + 3600 * i}, rows) for i in range(n)]


def _sets(db, uid: int) -> dict[int, list[int]]:
    """Each set's sessions."""
    out: dict[int, list[int]] = {}
    for sid, set_id in db.sets.membership(uid).items():
        out.setdefault(set_id, []).append(sid)
    return {k: sorted(v) for k, v in out.items()}


def test_combining_sessions_makes_a_set_each_profile_sees_only_its_own(db):
    me, other = db.create_user("me"), db.create_user("other")
    a, b, c = _sessions(db, me, 3)
    set_id = db.sets.combine(me, [a, b])
    assert _sets(db, me) == {set_id: [a, b]} and db.sets.names(me) == {set_id: ""}
    assert db.sets.membership(other) == {} and db.sets.names(other) == {}
    assert db.sets.combine(me, [c]) is None and _sets(db, me) == {set_id: [a, b]}  # one session is no set
    assert {s["id"]: s["set_id"] for s in sessions_for_view(db, me)} == {a: set_id, b: set_id, c: None}


def test_combining_with_sets_merges_them_into_the_oldest_its_name_kept(db):
    me = db.create_user("me")
    a, b, c, d, e = _sessions(db, me, 5)
    first, second = db.sets.combine(me, [a, b]), db.sets.combine(me, [c, d])
    db.sets.rename(first, "  Evening ")
    merged = db.sets.combine(me, [b, c, e])  # one session of each set: their whole sets come along
    assert merged == first and _sets(db, me) == {first: [a, b, c, d, e]}
    assert db.sets.names(me) == {first: "Evening"}  # the other set is gone


def test_ungroup_and_remove_give_the_sessions_back(db):
    me = db.create_user("me")
    a, b, c = _sessions(db, me, 3)
    set_id = db.sets.combine(me, [a, b, c])
    db.sets.remove(a)
    assert _sets(db, me) == {set_id: [b, c]}
    db.sets.remove(b)  # one left: no set
    assert _sets(db, me) == {} and db.sets.names(me) == {}
    set_id = db.sets.combine(me, [a, b])
    db.sets.ungroup(set_id)
    assert _sets(db, me) == {} and db.sets.names(me) == {} and len(db.get_all_sessions(me)) == 3


def test_a_set_whose_sessions_are_deleted_down_to_one_is_ungrouped(db):
    me = db.create_user("me")
    a, b, c, d, e = _sessions(db, me, 5)
    three, two = db.sets.combine(me, [a, b, c]), db.sets.combine(me, [d, e])
    db.delete_sessions([a, d])
    assert _sets(db, me) == {three: [b, c]} and set(db.sets.names(me)) == {three}
    db.delete_sessions([b, c])
    assert _sets(db, me) == {} and db.sets.names(me) == {} and two not in db.sets.names(me)


def test_a_deleted_profile_takes_its_sets_with_it(db):
    me, other = db.create_user("me"), db.create_user("other")
    mine, theirs = _sessions(db, me, 2), _sessions(db, other, 2)
    db.sets.combine(me, mine)
    kept = db.sets.combine(other, theirs)
    db.delete_user(me)
    assert db._conn.execute("SELECT COUNT(*) FROM set_members").fetchone()[0] == 2
    assert _sets(db, other) == {kept: sorted(theirs)}


def test_a_database_from_before_sets_gets_them_when_opened(tmp_path):
    """An old backup restored: the file has no set tables; opening it (or the reconnect after a restore) adds them."""
    path = str(tmp_path / "old.db")
    db = DatabaseManager(db_path=path)
    me = db.create_user("me")
    a, b = _sessions(db, me, 2)
    db.close()
    with sqlite3.connect(path) as conn:
        conn.executescript("DROP TABLE set_members; DROP TABLE session_sets;")
    reopened = DatabaseManager(db_path=path)
    try:
        assert {s["set_id"] for s in sessions_for_view(reopened, me)} == {None}
        assert reopened.sets.combine(me, [a, b]) is not None
        reopened._conn.close()
        reopened._conn = None  # the connection a restore closes: the next access opens the file again
        with sqlite3.connect(path) as conn:
            conn.executescript("DROP TABLE set_members; DROP TABLE session_sets;")
        assert reopened.sets.membership(me) == {}
    finally:
        reopened.close()


def test_a_sets_csv_is_its_sessions_end_to_end_each_formula_over_its_own_rows(db):
    me = db.create_user("me")
    loud, quiet = _sessions(db, me, 1, alpha=100.0) + _sessions(db, me, 1, alpha=0.0)
    rows = list(csv.DictReader(io.StringIO(db.export_csv([loud, quiet], formula="avg(alpha1, 8)"))))
    assert [int(r["session_id"]) for r in rows] == [loud] * 4 + [quiet] * 4
    assert float(rows[4]["custom_formula"]) == 0.0  # the second's average starts afresh, not over the first's rows
    assert db.export_csv([]) == ""
