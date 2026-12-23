"""Message dialogs must show their whole text on a short (landscape) window; lines that didn't fit were dropped."""

import pytest
from kivy.base import EventLoop
from kivy.uix.label import Label
from kivy.uix.popup import Popup

from app.ui.hooks import wire
from app.ui.settings_sections.backup import SOUND_NOTE

RESTORE_TEXT = (
    "Replace the ENTIRE database with this backup?\n\n"
    "Everything on this device (3 profiles, 120 sessions, settings, programs "
    "and formulas) will be replaced by the backup's.\n"
    f"{SOUND_NOTE}\n"
    "This cannot be undone."
)
EXPORT_FAILED_TEXT = (
    "Can't write to:\n/home/someone/Documents/meditation/exports/eeg_sessions_carl_2026-09-29_17-49.zip\n\n"
    "Pick another folder."
)
PROFILE_DELETE_TEXT = (
    'Delete profile "test"?\n\n'
    "Its 12 sessions and all its settings will be permanently deleted.\n"
    "This cannot be undone."
)


def _pump(n=10):
    for _ in range(n):
        EventLoop.idle()


def _laid_out_words(label) -> list[str]:
    return [w.text for line in label._label._cached_lines for w in line.words if w.text.strip()]


def _open_profile_delete(_app, _text):
    from app.ui.settings_screen import SettingsScreen
    screen = SettingsScreen()
    wire(screen.profile, session_counter=lambda uid: 12)
    screen.profile.show_users([{"id": 5, "name": "test"}], None)
    screen.profile._confirm_delete(5)


@pytest.mark.parametrize(("open_dialog", "text"), [
    (lambda app, t: app._ctx.confirm("Restore database", t, "Restore", lambda: None), RESTORE_TEXT),
    (lambda app, t: app._info_popup("Export failed", t), EXPORT_FAILED_TEXT),
    (_open_profile_delete, PROFILE_DELETE_TEXT),
])
def test_landscape_dialog_lays_out_every_line(fresh_app, open_dialog, text):
    from kivy.core.window import Window
    app = fresh_app
    saved = tuple(Window.size)
    Window.size = (732, 360)
    _pump()
    open_dialog(app, text)
    _pump()
    popup = next(w for w in Window.children if isinstance(w, Popup))
    try:
        label = next(w for w in popup.content.walk() if isinstance(w, Label) and w.text == text)
        laid_out = "".join(" ".join(_laid_out_words(label)).split())  # a path wider than the dialog breaks anywhere
        assert laid_out == "".join(text.split()), "some lines were not laid out"
        assert label.height >= label.texture_size[1] - 1, "label is shorter than its text"
        assert popup.height <= Window.height, "dialog taller than the window"
    finally:
        popup.dismiss()
        _pump()
        Window.size = saved
        _pump()
