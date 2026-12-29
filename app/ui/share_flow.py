"""Sessions taken out of the app as files (#201): one session is its CSV, several are a ZIP with one each; saved where the
user can open it and, on Android, handed to another app."""
import os
import threading
from collections.abc import Callable, Iterator
from datetime import datetime
from typing import BinaryIO

from app.logger import logger
from app.metrics.formula_slots import session_formulas
from app.storage.android_share import SavedFile, move_to_documents, send_to_app
from app.storage.file_names import free_path
from app.storage.fileops import write_file_atomic
from app.storage.sessions_zip import write_sessions_zip
from app.ui.app_context import AppContext
from app.ui.formatting import format_count, format_path
from app.ui.session_file import session_file
from app.ui.session_labels import started_at
from app.ui.share_dialog import ShareChoice, open_share_dialog
from app.ui.toast import android_toast


class NothingRecorded(Exception):
    """None of the sessions has a tick, so there is no file."""


def file_kind(session_ids: list[int]) -> str:
    return "csv" if len(session_ids) == 1 else "zip"


def _began(session: dict | None) -> datetime:
    return started_at(session or {}) or datetime.now()


class ShareFlow:
    """What Share does, on a session's or a set's page and on History's selection."""

    def __init__(self, ctx: AppContext, loading) -> None:
        self._ctx = ctx
        self._loading = loading  # the app's modal overlay, painted only once a delay has passed

    def share_session(self, session_id: int) -> None:
        self._ask("Share session", self._stored_name(session_id), [session_id])

    def share_set(self, session_ids: list[int]) -> None:
        """A set's sessions, in start order: the file is named by the first one's start."""
        began = _began(self._ctx.db.get_session(session_ids[0]))
        self._ask("Share set", self._ctx.file_name("set", began, file_kind(session_ids)), session_ids)

    def share_selected(self, session_ids: list[int], done: Callable[[], None]) -> None:
        """History's selection; `done` once its file is saved."""
        if len(session_ids) == 1:
            self._ask("Share session", self._stored_name(session_ids[0]), session_ids, done)
        elif session_ids:
            self._ask(f"Share {format_count(len(session_ids), 'session')}",
                      self._ctx.file_name("sessions", datetime.now(), "zip"), session_ids, done)

    def _stored_name(self, session_id: int) -> str:
        return self._session_name(self._ctx.db.get_session(session_id))

    def _session_name(self, session: dict | None) -> str:
        return self._ctx.file_name("session", _began(session), "csv")

    def _ask(self, title: str, name: str, session_ids: list[int], done: Callable[[], None] = lambda: None) -> None:
        open_share_dialog(title, name, lambda choice: self._share(session_ids, choice, done))

    def _share(self, session_ids: list[int], choice: ShareChoice, done: Callable[[], None]) -> None:
        """Write the file off the main thread, modal meanwhile and painted only if it takes a while; then send it, or say
        where it is."""
        self._loading.show(f"Preparing {format_count(len(session_ids), 'session')}…", delay=0.15)

        def finish(saved: SavedFile | None, note: str) -> None:
            self._loading.hide()
            if saved is None:
                self._ctx.info("The file wasn't saved", note)
                return
            done()
            if choice.send:
                if note:
                    android_toast(note)  # Android's own shows over the share sheet; the app's would be under it
                send_to_app(saved, lambda sent: None if sent else self._ctx.on_main(lambda: self._not_sent(saved)))
            else:
                self._ctx.toast("\n".join(filter(None, (f"Saved to {format_path(saved.place)}", note))))

        def work() -> None:
            saved, note = self._save(session_ids, choice)
            self._ctx.on_main(lambda: finish(saved, note))

        threading.Thread(target=work, daemon=True, name="ShareSessions").start()

    def _not_sent(self, saved: SavedFile) -> None:
        self._ctx.info("The file wasn't sent", f"The phone's share menu didn't open. The file is in "
                       f"{os.path.dirname(saved.place)}: open it there and share it.")

    def _save(self, session_ids: list[int], choice: ShareChoice) -> tuple[SavedFile | None, str]:
        """The file written into the folder picked, or through the app's storage on to Documents, and what it lacks; or
        None and why it isn't written."""
        folder = choice.folder or os.path.join(os.path.dirname(self._ctx.db._db_path), "exports")
        written = 0

        def write(f: BinaryIO) -> None:
            nonlocal written
            written = self._write(f, session_ids, choice.personal)

        try:
            os.makedirs(folder, exist_ok=True)
            path = free_path(os.path.join(folder, choice.name))
            write_file_atomic(path, write)
            logger.info(f"Sessions {session_ids} written to {path}")
            empty = len(session_ids) - written
            note = f"Not in the file: {format_count(empty, 'session')} with nothing recorded." if empty else ""
            if choice.folder:
                return SavedFile(path), note
            saved = move_to_documents(path, display_name=choice.name)
            return saved, note if saved else ("It couldn't be copied to Documents. Try again; until then it is kept in the "
                                            f"app's storage:\n{format_path(path)}")
        except NothingRecorded:
            return None, "Nothing was recorded, so there is nothing to share."
        except PermissionError:
            logger.warning(f"No permission to write to {folder}")
            return None, f"The app isn't allowed to write to this folder:\n{folder}\n\nPick another one."
        except Exception as e:  # noqa: BLE001 - the popup says why, and the log has the trace
            logger.exception("Writing the sessions' file failed")
            return None, f"The file couldn't be written:\n{e}\n\nThe sessions are still in History: try again."

    def _write(self, f: BinaryIO, session_ids: list[int], personal: bool) -> int:
        """How many sessions the file holds: one with no tick has nothing to give."""
        files = self._files(session_ids, personal)
        if len(session_ids) > 1:
            written = write_sessions_zip(f, files)
        else:
            written = int(f.write(next((content for _name, content in files), b"")) > 0)
        if not written:
            raise NothingRecorded
        return written

    def _files(self, session_ids: list[int], personal: bool) -> Iterator[tuple[str, bytes]]:
        """(name, content) of each session's file, made as it is asked for; the formulas are the session's own, on
        evaluators of their own, so the running session's averages neither feed them nor take their rows."""
        db, uid = self._ctx.db, self._ctx.user_id()
        profile = (db.get_user(uid) or {}).get("name", "") if uid else ""
        labels = db.labels.by_session(uid) if uid and personal else {}
        for session_id in session_ids:
            session = db.get_session(session_id)
            if session is None:  # deleted since
                continue
            rows = db.get_session_metrics(session_id)
            evaluators, names = session_formulas(session)
            series = db.recompute_formula_series(session_id, evaluators, rows)
            yield self._session_name(session), session_file(
                {**session, "labels": labels.get(session_id, [])}, rows,
                {key: (names[key], values) for key, values in series.items()}, profile, personal=personal)
