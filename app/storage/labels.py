"""Session labels (#161): each profile's own list, several per session, in the sessions' database."""

from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass

from app.logger import logger

LABELS_SCHEMA = """
CREATE TABLE IF NOT EXISTS labels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session_labels (
    session_id INTEGER NOT NULL,
    label_id INTEGER NOT NULL,
    PRIMARY KEY (session_id, label_id)
);

CREATE INDEX IF NOT EXISTS idx_labels_user ON labels(user_id);
CREATE INDEX IF NOT EXISTS idx_session_labels_label ON session_labels(label_id);
"""
TAGS_IMPORTED = "labels_from_tags"  # the app setting that says the free-text tags became labels, once


@dataclass(frozen=True)
class Label:
    id: int
    name: str
    sessions: int  # how many sessions carry it


def label_names(text: str) -> list[str]:
    """The names in comma-separated free text, trimmed, each once whatever its case (the first spelling kept)."""
    names: list[str] = []
    for part in (text or "").split(","):
        name = part.strip()
        if name and not any(name.casefold() == kept.casefold() for kept in names):
            names.append(name)
    return names


class LabelStore:
    """A profile's labels and which sessions carry them. Names are compared without case in Python (SQLite's NOCASE
    folds only ASCII, and labels are often Cyrillic); every write goes through the database's one write path."""

    def __init__(self, write: Callable[[], AbstractContextManager], conn: Callable) -> None:
        self._write = write
        self._conn = conn

    def all(self, user_id: int) -> list[Label]:
        """The profile's labels by name, each with how many sessions carry it."""
        rows = self._conn().execute(
            "SELECT l.id, l.name, COUNT(sl.session_id) FROM labels l "
            "LEFT JOIN session_labels sl ON sl.label_id = l.id WHERE l.user_id = ? GROUP BY l.id", (user_id,)).fetchall()
        return sorted((Label(*row) for row in rows), key=lambda label: label.name.casefold())

    def by_session(self, user_id: int) -> dict[int, list[str]]:
        """Each of the profile's labelled sessions with its label names, by name."""
        rows = self._conn().execute(
            "SELECT sl.session_id, l.name FROM session_labels sl JOIN labels l ON l.id = sl.label_id "
            "WHERE l.user_id = ?", (user_id,)).fetchall()
        names: dict[int, list[str]] = {}
        for session_id, name in rows:
            names.setdefault(session_id, []).append(name)
        return {sid: sorted(found, key=str.casefold) for sid, found in names.items()}

    def carried(self, user_id: int) -> dict[int, set[int]]:
        """Each of the profile's labelled sessions with the ids of its labels: one query, however many are asked about."""
        rows = self._conn().execute(
            "SELECT sl.session_id, sl.label_id FROM session_labels sl JOIN labels l ON l.id = sl.label_id "
            "WHERE l.user_id = ?", (user_id,)).fetchall()
        ids: dict[int, set[int]] = {}
        for session_id, label_id in rows:
            ids.setdefault(session_id, set()).add(label_id)
        return ids

    def create(self, user_id: int, name: str) -> int | None:
        """A label of the profile called `name`: the one it has under that name in any case, else a new one; None on
        the null connection (shutting down)."""
        name = name.strip()
        with self._write() as c:
            return self._find(c, user_id, name) or c.execute(
                "INSERT INTO labels (user_id, name) VALUES (?, ?)", (user_id, name)).lastrowid

    def rename(self, label_id: int, name: str) -> bool:
        """Rename the label; False, with nothing changed, when another label of its profile has that name."""
        name = name.strip()
        with self._write() as c:
            row = c.execute("SELECT user_id FROM labels WHERE id = ?", (label_id,)).fetchone()
            if row is None or not name or self._find(c, row[0], name, besides=label_id):
                return False
            c.execute("UPDATE labels SET name = ? WHERE id = ?", (name, label_id))
        return True

    def delete(self, label_id: int) -> None:
        """Delete the label; its sessions stay."""
        with self._write() as c:
            c.execute("DELETE FROM session_labels WHERE label_id = ?", (label_id,))
            c.execute("DELETE FROM labels WHERE id = ?", (label_id,))

    def put(self, label_id: int, session_ids: Iterable[int], on: bool) -> None:
        """Put the label on every one of the sessions, or take it off them."""
        rows = [(sid, label_id) for sid in session_ids]
        sql = ("INSERT OR IGNORE INTO session_labels (session_id, label_id) VALUES (?, ?)" if on
               else "DELETE FROM session_labels WHERE session_id = ? AND label_id = ?")
        with self._write() as c:
            c.executemany(sql, rows)

    @staticmethod
    def import_tags(c) -> None:
        """A migration step on the opening connection, committed by its caller: once per database, each profile's
        session's free-text tags (comma-separated) become labels on it. Marked done, so a label deleted later doesn't
        come back from its tags. A session of no profile keeps its tags: no list shows it, and a label needs a profile."""
        if c.execute("SELECT 1 FROM app_settings WHERE key = ?", (TAGS_IMPORTED,)).fetchone():
            return
        tagged = c.execute("SELECT id, user_id, tags FROM sessions "
                           "WHERE user_id IS NOT NULL AND TRIM(COALESCE(tags, '')) != ''").fetchall()
        for session_id, user_id, tags in tagged:
            for name in label_names(tags):
                label_id = LabelStore._find(c, user_id, name) or c.execute(
                    "INSERT INTO labels (user_id, name) VALUES (?, ?)", (user_id, name)).lastrowid
                c.execute("INSERT OR IGNORE INTO session_labels (session_id, label_id) VALUES (?, ?)",
                          (session_id, label_id))
        c.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, '1')", (TAGS_IMPORTED,))
        if tagged:
            logger.info(f"Labels: {len(tagged)} session(s)' tags became labels")

    @staticmethod
    def forget_sessions(c, rows: list[tuple[int]]) -> None:
        """Inside the caller's transaction: the deleted sessions carry no label."""
        c.executemany("DELETE FROM session_labels WHERE session_id = ?", rows)

    @staticmethod
    def forget_user(c, user_id: int) -> None:
        """Inside the caller's transaction, before its sessions go: a deleted profile's labels and their links."""
        c.execute("DELETE FROM session_labels WHERE label_id IN (SELECT id FROM labels WHERE user_id = ?)", (user_id,))
        c.execute("DELETE FROM labels WHERE user_id = ?", (user_id,))

    @staticmethod
    def _find(c, user_id: int, name: str, besides: int | None = None) -> int | None:
        """The id of the profile's label called `name` in any case (other than `besides`), or None."""
        folded = name.casefold()
        for label_id, existing in c.execute("SELECT id, name FROM labels WHERE user_id = ?", (user_id,)).fetchall():
            if label_id != besides and existing.casefold() == folded:
                return label_id
        return None
