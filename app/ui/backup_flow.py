"""Settings → Data backup: back the database up to a file the user picks, or restore one and hand the app over to a
relaunch."""
import os
import sqlite3
import threading
from collections.abc import Callable
from datetime import datetime as _dt

from kivy.clock import Clock

from app import android_jni
from app.config import APP
from app.crash_handler import report_soft_error
from app.logger import logger
from app.storage import android_saf as _saf
from app.storage import backup as _backup
from app.storage.backup import restore_backup, validate_backup
from app.storage.file_names import free_path, typed_name
from app.storage.fileops import discard_file, user_documents
from app.ui.app_context import AppContext
from app.ui.formatting import format_count, format_path
from app.ui.settings_sections.backup import SOUND_NOTE
from app.ui.theme import C, CenteredTextInput, S
from app.ui.widgets.popups import ThemedFileChooser, ThemedPopup, decide_once, file_dialog, make_message_popup
from app.ui.widgets.styled_button import StyledButton, text_button


def restored_popup(on_close: Callable[[], None]) -> ThemedPopup:
    """Opens what a restore ends in, with one way out: the database is shut down until the app starts again."""
    close = StyledButton(text="Close the app", bg_color=C.GO)
    popup = make_message_popup("Restore complete", "The backup is in place. Close the app and open it again to see it.",
                               [close], auto_dismiss=False)
    close.bind(on_release=lambda *_a: (popup.dismiss(), on_close()))
    popup.open()
    return popup


class BackupFlow:
    """Backup and Restore: the file pickers, the copy on a worker thread, the restore's confirmation and replace.
    It reaches the app only through what it is given."""

    def __init__(self, ctx: AppContext, section, *, checkpoint: Callable[[], None],
                 on_db_replaced: Callable[[], None]) -> None:
        self._ctx = ctx
        self._section = section  # Settings › Data backup
        self._checkpoint = checkpoint
        self._on_db_replaced = on_db_replaced

    def on_backup_pressed(self) -> None:
        """Backup the live DB to a user-visible location."""
        # Flush first so a mid-session backup holds current settings, not the last pause snapshot.
        self._ctx.save_settings()
        filename = self._ctx.file_name("backup", _dt.now(), "db")

        if android_jni.on_android():
            self._run_backup_saf(filename)
        else:
            self._open_backup_save_picker(filename)

    def _run_backup_saf(self, filename: str) -> None:
        """Android: let the user pick the destination via the SAF save dialog.

        Scoped storage forbids direct /sdcard writes, so the bytes go through the
        content:// URI the picker returns.
        """
        def _on_uri(uri_str):
            if not uri_str:
                Clock.schedule_once(lambda dt: self._section.show_status(
                    "Backup cancelled"))
                return
            Clock.schedule_once(lambda dt: self._section.show_status(
                "Backing up…"))
            threading.Thread(
                target=self._backup_to_uri_worker, args=(uri_str,), daemon=True,
            ).start()

        _saf.create_document(filename, _on_uri)

    def _backup_to_uri_worker(self, uri_str: str) -> None:
        tmp_path = None
        try:
            self._checkpoint()  # a running session is in the backup as of now
            tmp_path = _backup.online_backup_to_tempfile(self._ctx.db)
            if _saf.write_file_to_uri(uri_str, tmp_path):
                name = self._document_name(uri_str)
                Clock.schedule_once(lambda dt: self._report_backup_saved(f"Backup saved: {name}" if name else "Backup saved"))
            else:
                Clock.schedule_once(lambda dt: report_soft_error(
                    "backup_failed", "The backup couldn't be written there. Try again in another folder."))
        except Exception as exc:
            logger.exception("SAF backup failed")
            Clock.schedule_once(
                lambda dt, _m=str(exc): report_soft_error(
                    "backup_failed", f"The backup wasn't saved: {_m}\nTry again in another folder."),
            )
        finally:
            if tmp_path:
                discard_file(tmp_path)

    @staticmethod
    def _document_name(uri_str: str) -> str:
        """The name the user saved it under, which only its provider knows; "" when it doesn't say."""
        try:
            return _saf.query_display_name(uri_str) or ""
        except Exception:
            logger.exception("The backup's name couldn't be read")
            return ""

    def _run_backup_async(self, target_path: str) -> None:
        self._section.show_status("Backing up…")

        def _worker():
            try:
                self._checkpoint()  # a running session is in the backup as of now
                _backup.make_backup(self._ctx.db, target_path)
            except (OSError, sqlite3.Error) as exc:
                err_msg = f"The backup to {target_path} wasn't saved: {exc}\nTry again in another folder."
                Clock.schedule_once(
                    lambda dt, _msg=err_msg: report_soft_error("backup_failed", _msg),
                )
                return
            Clock.schedule_once(lambda dt: self._report_backup_saved(f"Backup saved to {format_path(target_path)}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _report_backup_saved(self, saved: str) -> None:
        """A toast as well as the status line, which is small and may be scrolled away; the line keeps the file's name."""
        logger.info(saved)
        self._section.show_status(saved)
        self._ctx.toast(saved)

    def on_restore_pressed(self) -> None:
        """Pick a backup file and restore it."""
        # A restore closes the DB and force-relaunches: a running (or connecting) session would be silently dropped.
        if self._ctx.session.refused("restoring a backup"):
            return
        if android_jni.on_android():
            self._run_restore_saf()
        else:
            self._open_restore_picker_desktop()

    def _run_restore_saf(self) -> None:
        """Android: pick a backup via the SAF open dialog, stream it to an internal
        temp file (SQLite can't open a content:// URI), then run the normal restore."""
        def _on_uri(uri_str):
            if not uri_str:
                return
            threading.Thread(
                target=self._restore_from_uri_worker, args=(uri_str,), daemon=True,
            ).start()

        _saf.open_document(_on_uri)

    def _restore_from_uri_worker(self, uri_str: str) -> None:
        candidate = os.path.join(os.path.dirname(APP.DB_PATH), "_restore_candidate.db")
        try:
            ok = _saf.read_uri_to_file(uri_str, candidate)
        except Exception:
            logger.exception("SAF restore read failed")
            ok = False
        if not ok:
            discard_file(candidate)
            Clock.schedule_once(
                lambda dt: report_soft_error(
                    "restore_failed", "The picked file couldn't be read. Pick it again, or pick another backup.", force=True),
            )
            return
        Clock.schedule_once(lambda dt: self._confirm_restore(candidate, discard_after=True))

    def _open_restore_picker_desktop(self) -> None:
        """The user's Documents, where a backup is saved. The app's data folder, which may hold older ones and is hidden
        from a chooser, is a tap away while it does."""
        def backups(_folder: str, path: str) -> bool:
            return path.endswith(".db") and not _backup.is_live_database(path, APP.DB_PATH)

        chooser = ThemedFileChooser(path=user_documents(), filters=[backups])
        older = []
        if _backup.other_databases(APP.DB_PATH):
            show_older = text_button("Backups in the app's folder", height=S.TOUCH)
            show_older.bind(on_release=lambda *_a: setattr(chooser, "path", os.path.dirname(APP.DB_PATH)))
            older.append(show_older)
        ok = StyledButton(text="Restore", bg_color=C.GO)
        popup = file_dialog("Pick a backup", chooser, ok, *older)
        decide = decide_once(popup)

        def _do_pick(*_a):
            if not chooser.selection:
                return
            decide(lambda: self._confirm_restore(chooser.selection[0]))

        ok.bind(on_release=_do_pick)
        popup.open()

    def _confirm_restore(self, source_path: str, discard_after: bool = False) -> None:
        """Validate, then show confirm dialog → on OK, replace + restart. `discard_after`: source is our temp copy."""
        def _done():
            if discard_after:
                discard_file(source_path)

        if _backup.is_live_database(source_path, APP.DB_PATH):
            self._ctx.info("Not a backup", "This is the app's own database, the one in use now. Pick a backup of it.")
            return
        ok, msg = validate_backup(source_path)
        if not ok:
            _done()
            report_soft_error(
                "restore_invalid",
                f"This file isn't a backup of this app: {msg}.\nPick another one; a backup's name starts with eeg_backup.",
                force=True,
            )
            return

        def _restore():
            try:
                self._do_restore_and_restart(source_path)
            finally:
                _done()

        counts = self._ctx.db.get_record_counts()
        self._ctx.confirm(
            "Restore this backup?",
            f"Everything on this device ({format_count(counts['users'], 'profile')}, "
            f"{format_count(counts['sessions'], 'session')}, settings, programs and formulas) "
            f"will be replaced by the backup's.\n"
            f"{SOUND_NOTE}\n"
            f"This can't be undone.",
            "Restore",
            _restore,
            ok_color=C.DESTROY,
            on_cancel=_done,
        )

    def _do_restore_and_restart(self, source_path: str) -> None:
        # Defense for the async picker flow: a session may have started, or begun connecting, since _on_restore_pressed.
        if self._ctx.session.refused("restoring a backup"):
            return
        try:
            # No-op every DB access during the restore + relaunch window so nothing
            # reopens the connection and clobbers the freshly-imported file. Error
            # paths below reopen the same manager, so every holder (the settings
            # store, …) is live again; a replaced manager left them on the null connection.
            self._ctx.db.mark_shutting_down()
            self._ctx.db.close()
        except Exception as e:
            logger.exception("DB close before restore failed")
            report_soft_error("restore_failed", f"Nothing was restored, your data is as it was: {e}\n"
                                                "Close the app, open it and try again.")
            self._ctx.db.reopen()
            return

        try:
            restore_backup(source_path, APP.DB_PATH)
        except Exception as e:
            # restore_backup replaces the file atomically, so a failure means the live DB is untouched.
            report_soft_error("restore_failed", f"Nothing was restored, your data is as it was: {e}\n"
                                                "Try again, or pick another backup.")
            self._ctx.db.reopen()
            return

        # DB is now closed and the file replaced: the app must not flush its settings over it.
        self._on_db_replaced()

    def _open_backup_save_picker(self, default_filename: str) -> None:
        chooser = ThemedFileChooser(path=user_documents(), filters=["*.db"])
        name_input = CenteredTextInput(
            text=default_filename,
            multiline=False,
            size_hint_y=None,
            height=S.TOUCH,
        )
        ok = StyledButton(text="Save", bg_color=C.GO)
        popup = file_dialog("Save backup", chooser, ok, name_input)
        decide = decide_once(popup)

        def _do_save(*_a):
            target = free_path(os.path.join(chooser.path, typed_name(name_input.text, default_filename)))
            decide(lambda: self._run_backup_async(target))

        ok.bind(on_release=_do_save)
        popup.open()
