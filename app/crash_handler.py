"""Global crash handler — installs sys/Kivy/thread exception hooks, pops dialog.

Also exposes `report_soft_error(label, detail)` for handled-but-significant
errors that aren't fatal but that we still want the user to be able to copy
into a bug report. These reuse the same dialog with a non-fatal banner and
without exiting the app on dismiss.
"""

from __future__ import annotations

import datetime as _dt
import platform as _platform
import sys as _sys
import threading as _threading
import time as _time
import traceback as _traceback
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app import android_jni
from app.config import APP, APP_VERSION
from app.logger import logger

# Per-label cooldown for soft errors so one flaky subsystem can't spam dialogs.
_SOFT_ERROR_COOLDOWN_S: float = 60.0
_SOFT_ERROR_LAST: dict[str, float] = {}


def _kivy_version() -> str:
    try:
        import kivy  # noqa: PLC0415 - keeps app/session Kivy-free
        return kivy.__version__
    except Exception:  # noqa: BLE001
        return "unknown"


def _platform_string() -> str:
    if android_jni.on_android():
        return f"Android ({_platform.release()})"
    try:
        return _platform.platform()
    except Exception:  # noqa: BLE001
        return _platform.system() or "unknown"


def _device_name(app) -> str:
    """Best-effort device display name from app state."""
    try:
        if getattr(APP, "USE_MOCK_DEVICE", False):
            return "Mock EEG"
        real_stream = getattr(app, "_real_stream", None)
        if real_stream is not None:
            name = getattr(real_stream, "_device_name", None)
            if name:
                return str(name)
            return "Real EEG"
    except Exception as e:  # noqa: BLE001 - the report goes out with "unknown" rather than not at all
        logger.debug(f"Device name for the report not read: {e}")
    return "unknown"


def _session_state(app) -> str:
    """Best-effort session state string from app state."""
    try:
        mgr = getattr(getattr(app, "_session", None), "manager", None)
        if mgr is None:
            return "unknown"
        state = getattr(mgr, "state", None)
        if state is None:
            return "unknown"
        # Handle enums cleanly
        name = getattr(state, "name", None)
        if name:
            return str(name)
        return str(state)
    except Exception:  # noqa: BLE001
        return "unknown"


def _format_report(exc_type, exc_value, tb, source: str, app) -> str:
    session_state = _session_state(app)
    device_name = _device_name(app)
    timestamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tb_lines = "".join(_traceback.format_exception(exc_type, exc_value, tb))

    return (
        f"### EEG Meditation Trainer crash report\n\n"
        f"- **App:** {APP_VERSION}\n"
        f"- **Platform:** {_platform_string()}\n"
        f"- **Python:** {_platform.python_version()}\n"
        f"- **Kivy:** {_kivy_version()}\n"
        f"- **Device:** {device_name}\n"
        f"- **Session:** {session_state}\n"
        f"- **Source:** {source}\n"
        f"- **Timestamp:** {timestamp}\n\n"
        f"<details><summary>Traceback</summary>\n\n"
        f"```\n{tb_lines}```\n\n"
        f"</details>\n"
    )


_STATE = {"in_dialog": False, "app": None}


def _schedule_dialog(report: str, fatal: bool = True, title: str = "") -> None:
    """Show the CrashDialog on the Kivy main thread. Overridden in tests."""
    try:
        from kivy.clock import Clock  # noqa: PLC0415 - keeps app/session Kivy-free

        Clock.schedule_once(
            lambda dt: CrashDialog.show(
                report, _STATE["app"], fatal=fatal, title=title,
            ),
            0,
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to schedule crash dialog; falling back to stderr.")
        _sys.stderr.write(report)


def _handle_exception(exc_type, exc_value, tb, source: str, app) -> None:
    # Log first: a crash with no running event loop (e.g. in build()) can't show the dialog.
    logger.error(
        "Unhandled %s exception:\n%s",
        source, "".join(_traceback.format_exception(exc_type, exc_value, tb)),
    )
    if _STATE["in_dialog"]:
        _sys.stderr.write("Re-entrant exception during crash dialog:\n")
        _traceback.print_exception(exc_type, exc_value, tb)
        return
    _STATE["in_dialog"] = True
    try:
        report = _format_report(exc_type, exc_value, tb, source=source, app=app)
        _schedule_dialog(report)
    except Exception:  # noqa: BLE001
        logger.exception("Crash handler itself failed.")
        _traceback.print_exception(exc_type, exc_value, tb)


def _format_soft_report(label: str, detail: str, app) -> str:
    """Same report shape as a crash, minus the traceback section."""
    timestamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = (
        f"### EEG Meditation Trainer diagnostic report\n\n"
        f"- **App:** {APP_VERSION}\n"
        f"- **Platform:** {_platform_string()}\n"
        f"- **Python:** {_platform.python_version()}\n"
        f"- **Kivy:** {_kivy_version()}\n"
        f"- **Device:** {_device_name(app)}\n"
        f"- **Session:** {_session_state(app)}\n"
        f"- **Source:** soft:{label}\n"
        f"- **Timestamp:** {timestamp}\n"
    )
    if detail:
        body += f"\n<details><summary>Detail</summary>\n\n```\n{detail}\n```\n\n</details>\n"
    return body


def report_soft_error(
    label: str, detail: str = "", *, app=None, force: bool = False,
) -> bool:
    """Surface a non-fatal diagnostic report to the user.

    `label` is a stable category name (e.g. "bt_connect_failed"). The same
    label fires at most once per `_SOFT_ERROR_COOLDOWN_S` so a flaky subsystem
    can't spam dialogs. Returns True if the dialog was scheduled, False if
    suppressed by cooldown or re-entrance.

    Pass `force=True` to bypass the cooldown: for a user-initiated action
    (the "Copy diagnostics" button), or a failure the user must hear of every
    time (a session's final save).
    """
    if _STATE["in_dialog"]:
        return False
    now = _time.monotonic()
    if not force:
        last = _SOFT_ERROR_LAST.get(label, 0.0)
        if now - last < _SOFT_ERROR_COOLDOWN_S:
            logger.debug(f"soft-error '{label}' suppressed (cooldown)")
            return False
    _SOFT_ERROR_LAST[label] = now

    target_app = app if app is not None else _STATE["app"]
    try:
        report = _format_soft_report(label, detail, target_app)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to build soft-error report")
        return False

    _STATE["in_dialog"] = True
    try:
        _schedule_dialog(report, fatal=False)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to schedule soft-error dialog")
        _STATE["in_dialog"] = False
        return False
    return True


@dataclass(frozen=True)
class _Makers:
    """What a dialog's widgets are made from: the app's themed ones, or stock Kivy's when those are what failed."""

    label: Callable[..., Any]
    input: Callable[..., Any]
    action: Callable[[str], Any]  # Copy
    danger: Callable[[str], Any]  # Dismiss & Exit
    dismiss: Callable[[str], Any]  # Close
    popup: Callable[..., Any]


class CrashDialog:
    """Modal popup that auto-copies the crash report to the clipboard.

    `fatal=True` (default): the title says the app hit an unexpected error and
    Dismiss exits the app — used for true crashes from sys/thread/Kivy hooks.
    `fatal=False`: used for soft errors and on-demand diagnostics; banner is
    informational and Dismiss simply closes the popup without stopping the app.
    """

    # The open dialog: its buttons hold its methods weakly (Kivy), so this keeps it alive while it shows.
    _shown: CrashDialog | None = None

    def __init__(self, report: str, app, fatal: bool, title: str, make: _Makers) -> None:
        self._report = report
        self._app = app
        self._fatal = fatal
        self._make = make
        self._copy_button = make.action("Copied")
        self.popup = make.popup(title=title or ("Unexpected error" if fatal else "Diagnostic report"),
                                content=self._content(), size_hint=(0.92, 0.92), auto_dismiss=False)

    @classmethod
    def show(cls, report: str, app, fatal: bool = True, title: str = "") -> None:
        from kivy.core.clipboard import Clipboard  # noqa: PLC0415 - keeps app/session Kivy-free

        try:
            Clipboard.copy(report)
        except Exception:  # noqa: BLE001
            logger.exception("Clipboard copy failed during crash dialog.")
        try:
            cls._open(cls(report, app, fatal, title, _themed_makers()))
        except Exception:  # noqa: BLE001 - the crash may be in the theme layer itself
            logger.exception("Themed diagnostic dialog failed; showing the plain one.")
            try:
                cls._open(cls(report, app, fatal, title, _plain_makers()))
            except Exception:  # noqa: BLE001
                logger.exception("Diagnostic dialog failed; the report is in the log.")
                _STATE["in_dialog"] = False  # else every later report would be dropped as re-entrant

    @classmethod
    def _open(cls, dialog: CrashDialog) -> None:
        cls._shown = dialog
        dialog.popup.open()

    def _content(self):
        """The banner over the report, over Copy and Dismiss."""
        from kivy.metrics import dp  # noqa: PLC0415 - keeps app/session Kivy-free
        from kivy.uix.boxlayout import BoxLayout  # noqa: PLC0415 - keeps app/session Kivy-free

        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        root.add_widget(self._banner())
        root.add_widget(self._report_view())
        root.add_widget(self._buttons())
        return root

    def _banner(self):
        """Where the report is (the clipboard) and what to do with it."""
        from app.ui.theme import fit_height_to_text  # noqa: PLC0415 - keeps app/session Kivy-free

        if self._fatal:
            text = ("Paste the report below, already copied to your clipboard, into a "
                    "new GitHub issue at github.com/kirill-levenets/eeg-meditation-trainer/issues "
                    "before you close this window.")
        else:
            text = ("Diagnostic report — already copied to your clipboard. Paste it "
                    "into Telegram / email / GitHub if you'd like help with this issue. "
                    "You can keep using the app.")
        banner = self._make.label(text=text, size_hint_y=None, halign="left", valign="top")
        fit_height_to_text(banner)
        return banner

    def _report_view(self):
        """The whole report, read-only, scrolled from its top."""
        from kivy.uix.scrollview import ScrollView  # noqa: PLC0415 - keeps app/session Kivy-free

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        # As tall as the report, so all of it renders; the ScrollView scrolls what overflows.
        text = self._make.input(text=self._report, readonly=True, font_name="Roboto", size_hint_y=None)
        text.bind(minimum_height=text.setter("height"))
        scroll.add_widget(text)
        text.cursor = (0, 0)  # show the top of the report, not the end
        return scroll

    def _buttons(self):
        from kivy.metrics import dp  # noqa: PLC0415 - keeps app/session Kivy-free
        from kivy.uix.boxlayout import BoxLayout  # noqa: PLC0415 - keeps app/session Kivy-free

        dismiss = self._make.danger("Dismiss & Exit") if self._fatal else self._make.dismiss("Close")
        self._copy_button.bind(on_release=self._on_copy)
        dismiss.bind(on_release=self._on_dismiss)
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48), spacing=dp(8))
        row.add_widget(self._copy_button)
        row.add_widget(dismiss)
        return row

    def _on_copy(self, _button) -> None:
        from kivy.core.clipboard import Clipboard  # noqa: PLC0415 - keeps app/session Kivy-free

        try:
            Clipboard.copy(self._report)
            self._copy_button.text = "Copied"
        except Exception:  # noqa: BLE001
            self._copy_button.text = "Copy failed"

    def _on_dismiss(self, _button) -> None:
        """Close the dialog; a fatal one stops the app too."""
        try:
            self.popup.dismiss()
        except Exception as e:  # noqa: BLE001 - the dialog's state is reset below either way
            logger.debug(f"Crash dialog not dismissed: {e}")
        _STATE["in_dialog"] = False
        if CrashDialog._shown is self:
            CrashDialog._shown = None
        if not self._fatal:
            return
        try:
            if self._app is not None:
                self._app.stop()
        except Exception:  # noqa: BLE001
            logger.exception("app.stop() failed during crash dismiss.")


def _themed_makers() -> _Makers:
    """The dialog in the app's modal style."""
    from app.ui.theme import C, ThemedLabel, ThemedTextInput  # noqa: PLC0415 - keeps app/session Kivy-free
    from app.ui.widgets.popups import ThemedPopup  # noqa: PLC0415 - keeps app/session Kivy-free
    from app.ui.widgets.styled_button import StyledButton, cancel_button  # noqa: PLC0415 - keeps app/session Kivy-free

    return _Makers(label=lambda **kw: ThemedLabel(color=C.TEXT, **kw), input=ThemedTextInput,
                   action=lambda text: StyledButton(text=text, bg_color=C.PRIMARY),
                   danger=lambda text: StyledButton(text=text, bg_color=C.DANGER), dismiss=cancel_button,
                   popup=ThemedPopup)


def _plain_makers() -> _Makers:
    """Stock Kivy widgets, for when the app's own widgets are what failed."""
    from kivy.uix.button import Button  # noqa: PLC0415 - keeps app/session Kivy-free
    from kivy.uix.label import Label  # noqa: PLC0415 - keeps app/session Kivy-free
    from kivy.uix.popup import Popup  # noqa: PLC0415 - keeps app/session Kivy-free  # plain-ok: theme fallback
    from kivy.uix.textinput import TextInput  # noqa: PLC0415 - keeps app/session Kivy-free

    return _Makers(label=Label, input=TextInput, action=lambda text: Button(text=text),
                   danger=lambda text: Button(text=text), dismiss=lambda text: Button(text=text), popup=Popup)


def _sys_hook(exc_type, exc_value, tb) -> None:
    _handle_exception(exc_type, exc_value, tb, source="main", app=_STATE["app"])


def _thread_hook(args) -> None:
    _handle_exception(
        args.exc_type, args.exc_value, args.exc_traceback,
        source=f"thread:{getattr(args.thread, 'name', 'unknown')}",
        app=_STATE["app"],
    )


_KivyExceptionHandler = None  # type: ignore[assignment]


def install_crash_handler(app) -> None:
    """Install sys, Kivy, and thread exception hooks."""
    _STATE["app"] = app

    _sys.excepthook = _sys_hook
    _threading.excepthook = _thread_hook

    try:
        from kivy.base import ExceptionHandler, ExceptionManager  # noqa: PLC0415 - keeps app/session Kivy-free

        class _Handler(ExceptionHandler):
            def handle_exception(self, inst):
                exc_type, exc_value, tb = _sys.exc_info()
                _handle_exception(
                    exc_type, exc_value, tb, source="kivy-loop", app=_STATE["app"]
                )
                return ExceptionManager.PASS

        # Make the class type discoverable for tests
        global _KivyExceptionHandler
        _KivyExceptionHandler = _Handler

        ExceptionManager.add_handler(_Handler())
    except Exception:  # noqa: BLE001
        logger.exception("Failed to register Kivy ExceptionManager handler.")


# Errors that occur before the Kivy app is up (e.g. config.py migrations)
# accumulate here and are replayed once on_start() fires.
_PRE_APP_ERRORS: list[tuple[str, str]] = []


def queue_pre_app_error(label: str, detail: str) -> None:
    """Queue a diagnostic to be surfaced once the app's UI is alive.

    Use from code that runs at import-time (config.py migrations etc.) where
    report_soft_error can't fire yet.
    """
    _PRE_APP_ERRORS.append((label, detail))


def flush_pre_app_errors() -> None:
    """Replay queued pre-app errors via report_soft_error.

    Call from EEGMeditationApp.on_start() after the main UI is built.
    The 60s per-label cooldown in report_soft_error still applies.
    """
    pending = list(_PRE_APP_ERRORS)
    _PRE_APP_ERRORS.clear()
    for label, detail in pending:
        report_soft_error(label, detail)
