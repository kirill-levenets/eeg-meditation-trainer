"""History: the list of recorded sessions and what is done with one (save its notes, rename, delete, export)."""
import os
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import datetime as _dt

from app.crash_handler import report_soft_error
from app.logger import logger, timed
from app.settings.registry import STR, Setting, kept
from app.storage.android_share import move_to_documents
from app.storage.csv_export import build_sessions_zip
from app.storage.file_names import free_path
from app.storage.fileops import write_file_atomic
from app.ui.app_context import AppContext
from app.ui.formatting import format_count, format_path
from app.ui.session_labels import started_at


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


def csv_name(name: str) -> str:
    """The export's file name, ending in .csv."""
    name = name.strip()
    return name if name.endswith(".csv") else f"{name}.csv"


def not_in_documents(path: str) -> str:
    """An export written but not where the user can open it."""
    return ("The file couldn't be copied to Documents. Try the export again; until then it is kept in the app's storage:\n"
            f"{format_path(path)}")


class HistoryFlow:
    """The app's History list. A session's row is edited only here: its notes (`save_notes`, for the end card too), its
    name and its deletion (`delete_sessions`, the one delete path, which tells the app through on_sessions_deleted)."""

    def __init__(  # noqa: PLR0913 - its collaborators and the two changes it tells the app of
            self, ctx: AppContext, history_screen, formulas, loading, *,
            on_sessions_deleted: Callable[[list[int]], None], on_notes_saved: Callable[[int, str], None]) -> None:
        self._ctx = ctx
        self._history_screen = history_screen
        self._formulas = formulas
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

    # ---- export ----

    def export_name(self, sessions: list[dict]) -> str:
        """The name offered for the CSV of a session, or of a set's sessions in start order: whose, and when it began."""
        return self._ctx.file_name("session" if len(sessions) == 1 else "set", started_at(sessions[0]) or _dt.now(), "csv")

    def on_export_csv(self, session_ids: list[int], folder: str | None, name: str) -> None:
        """Export the CSV of a session, or of a set's sessions end to end, under `name` into `folder`, or with none
        (Android, where the app can't write shared storage by path) into the app's storage and on to Documents."""
        problem = self._write_csv(session_ids, folder, csv_name(name))
        if problem:
            self._ctx.info("Export failed", problem)

    def _write_csv(self, session_ids: list[int], folder: str | None, name: str) -> str:
        """Write it, a toast naming the file; "" then, else what went wrong."""
        target = folder or os.path.join(os.path.dirname(self._ctx.db._db_path), "exports")
        try:
            csv_data = self._ctx.db.export_csv(session_ids, formula=self._formulas.evaluators[0].formula)
            if not csv_data:
                return "Nothing was recorded, so there is nothing to export."
            os.makedirs(target, exist_ok=True)
            path = free_path(os.path.join(target, name))
            write_file_atomic(path, lambda f: f.write(csv_data.encode("utf-8")))
            logger.info(f"Sessions {session_ids} exported to {path}")
            saved = path if folder else move_to_documents(path, display_name=name)
            if not saved:
                return not_in_documents(path)
            self._ctx.toast(f"Exported to {format_path(saved)}")
            return ""
        except PermissionError:
            return f"The app isn't allowed to write to this folder:\n{target}\n\nPick another one."
        except Exception as e:  # noqa: BLE001 - the export's popup says why, and the log has the trace
            logger.error(f"Export failed: {e}", exc_info=True)
            return f"The file couldn't be written:\n{e}\n\nTry again, or pick another folder."

    def on_export_sessions_csv(self, session_ids: list) -> None:
        """Bulk-export selected sessions as one ZIP of per-session CSVs (issue #7).
        Runs off the main thread behind the loading spinner; delivers via the shared
        copy_to_documents path (Documents on Android, a Documents folder on desktop)."""
        if not session_ids:
            return
        self._loading.show(f"Exporting {format_count(len(session_ids), 'session')}…")
        formula = self._formulas.evaluators[0].formula  # read here: every session in the ZIP gets the same one

        def _worker():
            try:
                csvs = []
                for sid in session_ids:
                    csv = self._ctx.db.export_csv([sid], formula=formula)
                    if csv:
                        csvs.append((self.export_name([self._ctx.db.get_session(sid) or {}]), csv))
                fname = self._ctx.file_name("sessions", _dt.now(), "zip")
                tmp_zip = free_path(os.path.join(os.path.dirname(self._ctx.db._db_path), fname))
                n = build_sessions_zip(tmp_zip, csvs)
                if n == 0:
                    self._ctx.on_main(lambda: (self._loading.hide(), report_soft_error(
                        "export_empty", "Nothing was recorded in the selected sessions, so there is nothing to export.")))
                    return
                saved = None
                try:
                    saved = move_to_documents(tmp_zip, display_name=fname)
                except Exception:  # noqa: BLE001 - the ZIP stays in app storage, and the message names where; logged
                    logger.exception("copy_to_documents failed for bulk export")
                self._ctx.on_main(lambda: self._finish_bulk_export(n, saved, tmp_zip))
            except Exception as exc:  # noqa: BLE001 - a worker's failure: the spinner goes and the message says so; logged
                logger.exception("Bulk CSV export failed")
                self._ctx.on_main(lambda why=str(exc): (self._loading.hide(), report_soft_error(
                    "export_failed", f"The sessions weren't exported: {why}\nThey are still in History: try again.")))

        threading.Thread(target=_worker, daemon=True, name="BulkCSVExport").start()

    def _finish_bulk_export(self, count: int, saved: str | None, kept: str) -> None:
        """`saved`: where the ZIP is for the user, None when it stayed in the app's storage (`kept`)."""
        self._loading.hide()
        self._history_screen.set_select_mode(False)
        if saved:
            self._ctx.toast(f"Exported {format_count(count, 'session')} to {format_path(saved)}")
        else:
            self._ctx.info("Export failed", not_in_documents(kept))
