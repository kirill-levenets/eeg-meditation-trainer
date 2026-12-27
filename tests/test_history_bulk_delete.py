"""Select mode deletes the selected sessions in one confirmed step, one transaction, without a rebuild (#57)."""

import os
import sqlite3
import tempfile
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from kivy.base import EventLoop
from kivy.uix.label import Label
from kivy.uix.popup import Popup

import app.ui.history_flow as history_flow
from app.metrics.formula_slots import FormulaSlots
from app.storage.database import DatabaseManager
from app.ui.history_flow import HistoryFlow
from app.ui.history_screen import HistoryScreen
from app.ui.hooks import wire
from app.ui.shown_session import ShownSession
from app.ui.widgets.loading_overlay import LoadingOverlay
from app.ui.widgets.styled_button import StyledButton
from tests._app import KIVY_CLOCK
from tests._context import stub_context


@pytest.fixture
def db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    d = DatabaseManager(db_path=path)
    yield d
    d.close()
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(path + suffix):
            os.remove(path + suffix)


def _session(db, uid: int, ticks: int = 3) -> int:
    return db.checkpoint_session(None, {"duration": 60, "user_id": uid}, [{"timestamp": i * 0.5, "shamatha_score": 70}
                                                          for i in range(ticks)])


def _counts(db, sid: int) -> tuple:
    c = db._conn
    return (c.execute("SELECT COUNT(*) FROM sessions WHERE id = ?", (sid,)).fetchone()[0],
            c.execute("SELECT COUNT(*) FROM metrics WHERE session_id = ?", (sid,)).fetchone()[0])


# ---- the database: one transaction for the whole selection ----


def test_deleting_sessions_removes_them_and_their_data_and_nothing_else(db):
    me, other = db.create_user("me"), db.create_user("other")
    a, b, keep = _session(db, me), _session(db, me), _session(db, me)
    theirs = _session(db, other)
    assert db.delete_sessions([a, b]) == 2
    assert _counts(db, a) == _counts(db, b) == (0, 0)
    assert _counts(db, keep) == _counts(db, theirs) == (1, 3)


def test_a_failure_part_way_deletes_none_of_the_selection(db):
    me = db.create_user("me")
    a, b = _session(db, me), _session(db, me)
    db._conn.execute(f"CREATE TRIGGER refuse BEFORE DELETE ON sessions WHEN old.id = {b} "
                     "BEGIN SELECT RAISE(ABORT, 'disk I/O error'); END")
    with pytest.raises(sqlite3.Error):
        db.delete_sessions([a, b])
    assert _counts(db, a) == _counts(db, b) == (1, 3)  # rolled back: a's data is still there too


def test_one_selection_is_one_commit(db, monkeypatch):
    me = db.create_user("me")
    ids = [_session(db, me) for _ in range(5)]
    writes = []
    real = db._write
    monkeypatch.setattr(db, "_write", lambda: (writes.append(1), real())[1])
    db.delete_sessions(ids)
    assert len(writes) == 1


def test_a_large_delete_leaves_no_large_write_ahead_log(db):
    # One big transaction parks every deleted page in the WAL, which keeps its size until a clean close.
    me = db.create_user("me")
    ids = [_session(db, me, ticks=2000) for _ in range(10)]
    db.delete_sessions(ids)
    assert os.path.getsize(db._db_path + "-wal") == 0



def test_a_checkpoint_that_fails_after_the_delete_still_reports_it_deleted(db):
    # A read still open on the shared connection (another thread mid-fetch) makes the checkpoint raise "database
    # table is locked" after the delete has committed: History has to drop the rows, not report a failure.
    me = db.create_user("me")
    gone, keep = _session(db, me), _session(db, me)
    reading = db._conn.execute("SELECT * FROM metrics")
    reading.fetchone()
    assert db.delete_sessions([gone]) == 1
    reading.close()
    assert _counts(db, gone) == (0, 0) and _counts(db, keep) == (1, 3)

def test_deleting_one_session_is_a_selection_of_one(db, monkeypatch):
    calls = []
    monkeypatch.setattr(db, "delete_sessions", lambda ids: calls.append(list(ids)) or len(ids))
    db.delete_session(7)
    assert calls == [[7]]


# ---- the app: the one delete path, off the main thread ----


class _Deferred:
    """Stands in for the worker thread and the main-thread queue, so a test runs each side when it chooses."""

    def __init__(self, monkeypatch):
        self.workers, self.main = [], []
        monkeypatch.setattr(history_flow, "threading", SimpleNamespace(
            Thread=lambda target, **k: SimpleNamespace(start=lambda: self.workers.append(target))))

    def run(self):
        while self.workers or self.main:
            if self.workers:
                self.workers.pop(0)()
            if self.main:
                self.main.pop(0)()


class _Flows:
    """The History flow and the shown session it tells of a delete, built by their constructors on `db`; the worker
    and the main-thread queue are `deferred`'s, the screens stand-ins unless given."""

    def __init__(self, db, monkeypatch, *, user_id=None, history_screen=None, overlay=None) -> None:
        self.deferred = _Deferred(monkeypatch)
        self.running_id: int | None = None  # the running session's row, once a checkpoint wrote it
        self.info, self.audio = MagicMock(), MagicMock()
        self.live_screen = MagicMock(**{"end_card.session_id": None})
        self.history_screen = history_screen or MagicMock()
        self.overlay = overlay or MagicMock()
        self.done: list = []
        ctx = stub_context(db=db, user_id=lambda: user_id, on_main=self.deferred.main.append, info=self.info,
                           running_id=lambda: self.running_id)
        self.history = HistoryFlow(ctx, self.history_screen, FormulaSlots(), self.overlay,
                                   on_sessions_deleted=lambda ids: self.shown.on_sessions_deleted(ids),
                                   on_notes_saved=lambda sid, notes: self.shown.on_notes_saved(sid, notes))
        self.shown = ShownSession(ctx, self.live_screen, self.audio, self.history, MagicMock(session_id=None),
                                  on_cleared=MagicMock())

    def delete(self, ids: list[int]) -> None:
        self.history.delete_sessions(ids, self.done.append)


def test_the_app_deletes_a_selection_off_the_main_thread_in_one_call(db, monkeypatch):
    me = db.create_user("me")
    ids = [_session(db, me) for _ in range(3)]
    flows = _Flows(db, monkeypatch)
    calls = []
    real = db.delete_sessions
    monkeypatch.setattr(db, "delete_sessions", lambda s: calls.append(list(s)) or real(s))
    flows.delete(ids)
    assert calls == [] and _counts(db, ids[0]) == (1, 3)  # nothing on the main thread yet
    flows.history_screen.remove_sessions.assert_not_called()
    flows.deferred.run()
    assert calls == [ids] and flows.done == [True]
    flows.history_screen.remove_sessions.assert_called_once_with(ids)


class _Touch:
    x, y = 10, 10
    pos = (10, 10)


REVEAL_S = 0.15  # the delete overlay's delay before it paints (HistoryFlow.delete_sessions)


def test_the_screen_is_modal_while_deleting_and_a_quick_delete_never_paints_the_overlay(db, monkeypatch):
    # A tap in the first moments of a delete reached the rows and the end card being deleted (opening a session
    # that was about to go, or saving notes to it).
    me = db.create_user("me")
    sid = _session(db, me)
    overlay = LoadingOverlay()  # the app's own
    flows = _Flows(db, monkeypatch, overlay=overlay)
    with KIVY_CLOCK.held():
        flows.delete([sid])
        assert overlay.on_touch_down(_Touch()) and not overlay.is_visible  # modal at once, nothing painted yet
        flows.deferred.run()  # finishes before the overlay's delay
        KIVY_CLOCK.advance(REVEAL_S)
    assert not overlay.is_visible and not overlay.on_touch_down(_Touch())
    assert flows.done == [True]


def test_a_slow_delete_shows_the_overlay_until_it_ends(db, monkeypatch):
    me = db.create_user("me")
    sid = _session(db, me)
    overlay = LoadingOverlay()
    flows = _Flows(db, monkeypatch, overlay=overlay)
    with KIVY_CLOCK.held():
        flows.delete([sid])
        KIVY_CLOCK.advance(REVEAL_S)
    assert overlay.is_visible and overlay._status.text.startswith("Deleting 1 session")
    flows.deferred.run()
    assert not overlay.is_visible and not overlay.on_touch_down(_Touch())
    assert flows.done == [True]


@pytest.mark.parametrize(("ids", "what"), [([1], "1 session"), ([1, 2], "2 sessions")])
def test_a_failed_delete_is_reported_and_history_keeps_the_rows(db, monkeypatch, ids, what):
    reported = []
    monkeypatch.setattr(history_flow, "report_soft_error", lambda *said, **k: reported.append(said))
    flows = _Flows(db, monkeypatch)
    monkeypatch.setattr(db, "delete_sessions", lambda ids: (_ for _ in ()).throw(sqlite3.OperationalError("locked")))
    flows.delete(ids)
    flows.deferred.run()
    assert reported == [("session_delete_failed", f"Couldn't delete {what}: locked\nTry again.")]
    assert flows.done == [False]
    flows.history_screen.remove_sessions.assert_not_called()
    flows.overlay.hide.assert_called_once()


def test_the_running_session_is_not_deleted(db, monkeypatch):
    # Its row is in History after the first checkpoint; deleting it left the next checkpoints writing orphan data.
    me = db.create_user("me")
    running, finished = _session(db, me), _session(db, me)
    flows = _Flows(db, monkeypatch)
    flows.running_id = running
    flows.delete([finished, running])
    flows.deferred.run()
    assert flows.done == [False]
    assert _counts(db, running) == _counts(db, finished) == (1, 3)  # nothing deleted
    message = flows.info.call_args.args[1]
    assert "Stop the session" in message and "Nothing was deleted" in message
    flows.history_screen.remove_sessions.assert_not_called()


def test_deleting_the_end_cards_session_from_history_closes_the_card(db, monkeypatch):
    me = db.create_user("me")
    shown, other = _session(db, me), _session(db, me)
    flows = _Flows(db, monkeypatch)
    flows.live_screen.end_card.session_id = shown  # the session that just ended, its card still open
    flows.delete([shown, other])
    flows.deferred.run()
    flows.live_screen.end_card.hide.assert_called_once()
    flows.audio.stop_timer_bell.assert_called_once()


def test_a_failed_delete_leaves_the_end_card_and_its_notes(db, monkeypatch):
    monkeypatch.setattr(history_flow, "report_soft_error", lambda *a, **k: None)
    flows = _Flows(db, monkeypatch)
    flows.live_screen.end_card.session_id = 5
    monkeypatch.setattr(db, "delete_sessions", lambda ids: (_ for _ in ()).throw(sqlite3.OperationalError("locked")))
    flows.delete([5])
    flows.deferred.run()
    flows.live_screen.end_card.hide.assert_not_called()


# ---- History: Delete N in select mode, through the one confirm ----


def _sessions(n: int) -> list[dict]:
    return [
        {"id": i, "user_id": 1, "date_time": f"2026-09-{28 - i // 2:02d}T{10 + i % 2}:00:00",
         "duration": 600, "avg_shamatha": 50, "session_name": f"Session {i}"}
        for i in range(n)
    ]


def _history(n: int = 6) -> HistoryScreen:
    h = HistoryScreen()
    h.load_sessions(_sessions(n))
    return h


def _frames(n: int = 3) -> None:
    for _ in range(n):
        EventLoop.idle()


@pytest.fixture
def confirm():
    """Open History's delete confirm for real; yields (text, buttons) and closes what's left open."""
    from kivy.core.window import Window
    EventLoop.ensure_window()
    opened = []

    def _open(action):
        before = {id(w) for w in Window.children}
        action()
        _frames()
        popup = next(w for w in Window.children if isinstance(w, Popup) and id(w) not in before)
        opened.append(popup)
        text = "\n".join(w.text for w in popup.walk() if isinstance(w, Label) and not isinstance(w.parent, StyledButton))
        buttons = {w.text: w for w in popup.walk() if isinstance(w, StyledButton)}
        return text, buttons

    yield _open
    for popup in opened:
        if popup.parent is not None:
            popup.dismiss(animation=False)
    _frames()


def test_delete_n_follows_the_selection():
    h = _history()
    h.set_select_mode(True)
    assert (h._btn_delete.text, h._btn_delete.disabled) == ("Delete 0", True)
    h.session_list.toggle({1})
    h.session_list.toggle({4})
    assert (h._btn_delete.text, h._btn_delete.disabled) == ("Delete 2", False)


def test_delete_n_asks_with_the_count_and_the_days(confirm):
    h = _history()
    h.set_select_mode(True)
    for sid in (0, 3, 5):  # 2026-09-28, 2026-09-27, 2026-09-26
        h.session_list.toggle({sid})
    text, buttons = confirm(h.delete_selected)
    assert text.startswith("Delete 3 sessions?") and "2026-09-26 to 2026-09-28" in text and "can't be undone" in text
    assert list(buttons) == ["Cancel", "Delete"]  # the order every popup in the app uses


def test_cancel_deletes_nothing_and_confirm_deletes_the_selection_then_leaves_select_mode(confirm):
    h = _history()
    deleted = []
    wire(h, on_delete_sessions=lambda ids, done: (deleted.append(ids), done(True)))
    h.set_select_mode(True)
    h.session_list.toggle({2})
    h.session_list.toggle({1})
    _text, buttons = confirm(h.delete_selected)
    buttons["Cancel"].dispatch("on_release")
    _frames()
    assert deleted == [] and h.session_list._select_mode
    _text, buttons = confirm(h.delete_selected)
    buttons["Delete"].dispatch("on_release")
    assert deleted == [[1, 2]]
    assert not h.session_list._select_mode


def test_delete_tapped_during_the_fade_after_cancel_deletes_nothing(confirm):
    # Kivy still delivers taps to a popup while it fades out: the confirm decides once.
    h = _history()
    deleted = []
    wire(h, on_delete_sessions=lambda ids, done: (deleted.append(ids), done(True)))
    h.set_select_mode(True)
    h.session_list.select_all()
    _text, buttons = confirm(h.delete_selected)
    buttons["Cancel"].dispatch("on_release")
    buttons["Delete"].dispatch("on_release")
    assert deleted == []


def test_a_failed_bulk_delete_keeps_select_mode_and_the_selection(confirm):
    h = _history()
    wire(h, on_delete_sessions=lambda ids, done: done(False))
    h.set_select_mode(True)
    h.session_list.toggle({3})
    _text, buttons = confirm(h.delete_selected)
    buttons["Delete"].dispatch("on_release")
    assert h.session_list._select_mode and h.session_list.selected_ids == {3}


def test_select_all_then_delete_takes_every_session_in_the_filter(confirm):
    h = _history(n=300)
    deleted = []
    wire(h, on_delete_sessions=lambda ids, done: (deleted.append(ids), h.remove_sessions(ids), done(True)))
    h.set_select_mode(True)
    h.session_list.select_all()  # including the rows the list never built
    _text, buttons = confirm(h.delete_selected)
    buttons["Delete"].dispatch("on_release")
    assert deleted == [list(range(300))]
    assert h.session_list._rv.data == [] and h._date_label.text == "All sessions (0 sessions)"


def test_one_sessions_delete_asks_with_its_title_and_takes_the_same_path(confirm):
    h = _history()
    deleted, told = [], []
    wire(h, on_delete_sessions=lambda ids, done: (deleted.append(ids), done(True)))
    text, buttons = confirm(lambda: h.confirm_delete([2], told.append))
    assert "2026-09-27 10:00 - Session 2" in text and "can't be undone" in text
    buttons["Delete"].dispatch("on_release")
    assert deleted == [[2]] and told == [True]


# ---- History lists finished sessions only ----


def test_history_does_not_list_the_running_session_until_it_ends(db, monkeypatch):
    # Its row is in the database from the first checkpoint, with stats as of that checkpoint: not a finished session.
    me = db.create_user("me")
    finished, running = _session(db, me), _session(db, me)
    flows = _Flows(db, monkeypatch, user_id=me, history_screen=HistoryScreen())
    flows.running_id = running
    flows.history.refresh(force=True)
    assert [s["id"] for s in flows.history_screen._sessions] == [finished]
    flows.running_id = None  # the session ended (the ending marks History dirty)
    flows.history.refresh(force=True)
    assert sorted(s["id"] for s in flows.history_screen._sessions) == sorted([finished, running])
