"""History: the list of recorded sessions and what is done with one (save its notes, rename, delete)."""
import sqlite3
import threading
import time
from collections.abc import Callable

from app.crash_handler import report_soft_error
from app.logger import logger, timed
from app.settings.registry import STR, Setting, kept
from app.ui.app_context import AppContext
from app.ui.formatting import format_count


def sessions_for_view(db, current_uid: int | None) -> list:
    """The active profile's sessions, each with its label names (`labels`) and its set's id (`set_id`, None for none);
    none while no profile is active."""
    if not current_uid:
        return []
    sessions = db.get_all_sessions(user_id=current_uid)
    labels = db.labels.by_session(current_uid)
    sets = db.sets.membership(current_uid)
    for session in sessions:
        session["labels"] = labels.get(session["id"], [])
        session["set_id"] = sets.get(session["id"])
    return sessions


def _view_mode(stored: str) -> str:
    return stored if stored in ("calendar", "bars") else "calendar"


class HistoryFlow:
    """The app's History list. A session's row is edited only here: its notes (`save_notes`, for the end card too), its
    name and its deletion (`delete_sessions`, the one delete path, which tells the app through on_sessions_deleted)."""

    def __init__(
            self, ctx: AppContext, history_screen, loading, *,
            on_sessions_deleted: Callable[[list[int]], None], on_notes_saved: Callable[[int, str], None]) -> None:
        self._ctx = ctx
        self._history_screen = history_screen
        self._loading = loading  # the app's modal overlay, painted only once a delay has passed
        self._on_sessions_deleted = on_sessions_deleted
        self._on_notes_saved = on_notes_saved
        self._history_dirty = True
        self._history_view: int | None = None  # the profile History last loaded; a day filter survives only that

    # ---- the History list ----

    def refresh(self, force: bool = False) -> None:
        if not force and not self._history_dirty:
            return
        uid = self._ctx.user_id()
        with timed("history.get_all_sessions"):
            sessions = self.finished_sessions(uid)
        self._history_screen.load_sessions(sessions, keep_filter=uid == self._history_view,
                                           set_names=self._ctx.db.sets.names(uid) if uid else {})
        self._history_view = uid
        self._history_dirty = False

    def mark_dirty(self) -> None:
        self._history_dirty = True

    def finished_sessions(self, uid: int | None) -> list:
        running = self._ctx.session.running_id()
        return [s for s in sessions_for_view(self._ctx.db, uid) if running is None or s.get("id") != running]

    def settings(self) -> list[Setting]:
        """The History view a profile keeps, its chart as a calendar or bars, held by the chart area: a value it doesn't
        know loads as the calendar, so no profile keeps another's."""
        charts = self._history_screen.chart_area
        return [kept("history_view_mode", (_view_mode, STR[1]), lambda: charts.view_mode, charts.set_view_mode)]

    def on_view_mode_change(self, _mode: str) -> None:
        """The History view picked on its screen: the profile keeps it."""
        self._ctx.setting_changed("history_view_mode")

    # ---- a session's row ----

    def save_notes(self, session_id: int, notes: str | None = None, mood: int | None = None) -> bool:
        """The one notes-save path (session-end card, diary): writes only the given fields; failures are reported."""
        try:
            saved = self._ctx.db.update_session_notes(session_id, notes=notes, mood_rating=mood)
        except sqlite3.Error as exc:
            report_soft_error("notes_save_failed", f"The notes weren't saved: {exc}\nChange them again to save them.")
            return False
        if not saved:
            report_soft_error("notes_save_failed", "The notes weren't saved: their session was deleted.")
            return False
        # In place: a reload would start the History list from the top.
        self._history_screen.update_session(session_id, notes=notes, mood_rating=mood)
        if notes is not None:
            self._on_notes_saved(session_id, notes)
        self._ctx.toast("Notes saved")
        logger.info(f"Notes saved for session {session_id}")
        return True

    def delete_sessions(self, session_ids: list[int], on_done: Callable[[bool], None] | None = None) -> None:
        """The one session-delete path (a session's or a set's detail, History's selection, the session-end card): one
        transaction on a worker thread, then History drops the rows in place and the end card closes if it shows one of
        them. on_done(True) once deleted; on_done(False) when refused or failed, with nothing deleted."""
        ids = list(session_ids)
        done = on_done or (lambda _ok: None)
        if self._ctx.session.running_id() in ids:
            # Its row is in History after the first checkpoint; its next checkpoints would write data for no session.
            self._ctx.info("Session in progress",
                           "Stop the session first: a running session can't be deleted. Nothing was deleted.")
            done(False)
            return
        # Modal at once, so a tap can't reach the rows or the end card being deleted; painted only if it takes a while.
        self._loading.show(f"Deleting {format_count(len(ids), 'session')}…", delay=0.15)
        t0 = time.monotonic()

        def _finish(error) -> None:
            self._loading.hide()
            if error is not None:
                report_soft_error("session_delete_failed",
                                  f"Couldn't delete {format_count(len(ids), 'session')}: {error}\nTry again.")
                done(False)
                return
            logger.info(f"Deleted {format_count(len(ids), 'session')} {ids} in {(time.monotonic() - t0) * 1000:.0f} ms")
            self._on_sessions_deleted(ids)
            self._history_screen.remove_sessions(ids)
            done(True)

        def _worker() -> None:
            try:
                self._ctx.db.delete_sessions(ids)
            except sqlite3.Error as e:
                logger.exception(f"Deleting sessions {ids} failed")
                self._ctx.on_main(lambda err=e: _finish(err))
                return
            self._ctx.on_main(lambda: _finish(None))

        threading.Thread(target=_worker, daemon=True, name="SessionDelete").start()

    def on_rename_session(self, session_id: int, new_name: str) -> None:
        """Rename a session, in History's list too."""
        self._ctx.db.rename_session(session_id, new_name)
        self._history_screen.update_session(session_id, session_name=new_name)
        logger.info(f"Session {session_id} renamed to '{new_name}'")
