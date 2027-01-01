"""Session sets (#162): a profile's sessions combined into one, a session in at most one; the sessions stay as they are."""

from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager

SETS_SCHEMA = """
CREATE TABLE IF NOT EXISTS session_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS set_members (
    session_id INTEGER PRIMARY KEY,
    set_id INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_session_sets_user ON session_sets(user_id);
CREATE INDEX IF NOT EXISTS idx_set_members_set ON set_members(set_id);
"""


class SetStore:
    """Which sessions each set holds and its name; a set never keeps fewer than two (one left is ungrouped). Every write
    goes through the database's one write path."""

    def __init__(self, write: Callable[[], AbstractContextManager], conn: Callable) -> None:
        self._write = write
        self._conn = conn

    def membership(self, user_id: int) -> dict[int, int]:
        """Each of the profile's sessions in a set, with its set's id."""
        rows = self._conn().execute(
            "SELECT m.session_id, m.set_id FROM set_members m JOIN session_sets s ON s.id = m.set_id "
            "WHERE s.user_id = ?", (user_id,)).fetchall()
        return dict(rows)

    def names(self, user_id: int) -> dict[int, str]:
        """Each of the profile's sets with the name given to it ('' for none)."""
        return dict(self._conn().execute("SELECT id, name FROM session_sets WHERE user_id = ?", (user_id,)).fetchall())

    def combine(self, user_id: int, session_ids: Iterable[int]) -> int | None:
        """One set of the sessions and of every session of the sets they are in: the oldest of those sets, its name
        kept, else a new one. Its id; None for fewer than two sessions or on the null connection (shutting down)."""
        ids = sorted(set(session_ids))
        if len(ids) < 2:
            return None
        with self._write() as c:
            marks = ",".join("?" * len(ids))
            touched = [row[0] for row in c.execute(
                f"SELECT DISTINCT set_id FROM set_members WHERE session_id IN ({marks}) ORDER BY set_id", ids).fetchall()]
            set_id = touched[0] if touched else c.execute(
                "INSERT INTO session_sets (user_id) VALUES (?)", (user_id,)).lastrowid
            if set_id is None:
                return None
            for merged in touched[1:]:
                c.execute("UPDATE set_members SET set_id = ? WHERE set_id = ?", (set_id, merged))
                c.execute("DELETE FROM session_sets WHERE id = ?", (merged,))
            c.executemany("INSERT OR REPLACE INTO set_members (session_id, set_id) VALUES (?, ?)",
                          [(sid, set_id) for sid in ids])
        return set_id

    def rename(self, set_id: int, name: str) -> None:
        with self._write() as c:
            c.execute("UPDATE session_sets SET name = ? WHERE id = ?", (name.strip(), set_id))

    def ungroup(self, set_id: int) -> None:
        """The set goes; its sessions stay, in no set."""
        with self._write() as c:
            c.execute("DELETE FROM set_members WHERE set_id = ?", (set_id,))
            c.execute("DELETE FROM session_sets WHERE id = ?", (set_id,))

    def remove(self, session_id: int) -> None:
        """Take the session out of its set; a set left with one session is ungrouped."""
        with self._write() as c:
            SetStore.forget_sessions(c, [(session_id,)])

    @staticmethod
    def forget_sessions(c, rows: list[tuple[int]]) -> None:
        """Inside the caller's transaction: the sessions are in no set, and a set left with one is ungrouped."""
        c.executemany("DELETE FROM set_members WHERE session_id = ?", rows)
        SetStore._dissolve_small(c)

    @staticmethod
    def part_demos(c) -> int:
        """Inside the caller's transaction: the demo sessions leave the sets that hold a headset's too; how many did."""
        rows = [tuple(row) for row in c.execute(
            "SELECT m.session_id FROM set_members m JOIN sessions s ON s.id = m.session_id WHERE s.is_demo = 1 AND m.set_id IN "
            "(SELECT o.set_id FROM set_members o JOIN sessions h ON h.id = o.session_id WHERE h.is_demo = 0)").fetchall()]
        SetStore.forget_sessions(c, rows)
        return len(rows)

    @staticmethod
    def forget_user(c, user_id: int) -> None:
        """Inside the caller's transaction, before its sessions go: a deleted profile's sets."""
        c.execute("DELETE FROM set_members WHERE set_id IN (SELECT id FROM session_sets WHERE user_id = ?)", (user_id,))
        c.execute("DELETE FROM session_sets WHERE user_id = ?", (user_id,))

    @staticmethod
    def _dissolve_small(c) -> None:
        small = "SELECT s.id FROM session_sets s LEFT JOIN set_members m ON m.set_id = s.id GROUP BY s.id " \
                "HAVING COUNT(m.session_id) < 2"
        c.execute(f"DELETE FROM set_members WHERE set_id IN ({small})")
        c.execute(f"DELETE FROM session_sets WHERE id IN ({small})")
