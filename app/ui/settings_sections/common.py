"""Pieces more than one Settings section builds with: the sound file chooser, the sound picker with its Custom
file choice, a saved formula's name, a setting's heading and the checkbox row."""
import os
from collections.abc import Callable

from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.config import APP
from app.crash_handler import report_soft_error
from app.storage import android_saf as _saf
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_text, fit_row_to_text
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.popups import ThemedFileChooser, file_dialog, pick_one_popup
from app.ui.widgets.styled_button import StyledButton

# Feedback / reward sound sources, offered through the shared source picker.
SOURCE_LABELS: dict[str, str] = {
    "none": "Off", "noise": "Rain", "tone": "Tone", "heartbeat": "Crickets", "custom": "Custom",
}

# Some providers type ogg and flac as application/*, not audio/*.
_AUDIO_TYPES = ("audio/*", "application/ogg", "application/x-flac")


def open_audio_file_chooser(on_select: Callable[[str], None], title: str = "Choose audio file") -> None:
    """The one sound picker; on Android the system's, since an app can't browse storage by path."""
    if android_jni.on_android():
        def _on_uri(uri: str | None) -> None:
            if uri:
                _saf.import_document(uri, os.path.join(os.path.dirname(APP.DB_PATH), "sounds"), "sound",
                                     lambda path: Clock.schedule_once(lambda _dt: _sound_imported(path, on_select)))

        _saf.open_document(_on_uri, _AUDIO_TYPES)
        return
    chooser = ThemedFileChooser(
        path=os.path.expanduser("~"),
        filters=["*.wav", "*.mp3", "*.ogg", "*.flac", "*.m4a"],
    )
    btn_select = StyledButton(text="Select", bg_color=C.GO, bg_pressed=C.GO_DIM)
    popup = file_dialog(title, chooser, btn_select)

    def _on_select(*_):
        sel = chooser.selection
        if sel:
            on_select(sel[0])
        popup.dismiss()

    btn_select.bind(on_release=_on_select)
    popup.open()


def _sound_imported(path: str | None, on_select: Callable[[str], None]) -> None:
    if path:
        on_select(path)
    else:
        report_soft_error("sound_pick_failed",
                              "The picked sound file couldn't be read. Pick it again, or pick another one.", force=True)


def source_label(source: str, path: str = "") -> str:
    """Human label for a feedback/reward source id, shown on the picker button."""
    if source == "custom":
        return f"Custom: {os.path.basename(path)}" if path else "Custom file..."
    return SOURCE_LABELS.get(source or "none", "Off")


def open_sound_picker(title: str, options, current: str, on_pick: Callable[[str, str], None]) -> None:
    """The list a sound is picked from, `current` its source ("custom" for a file): Custom file... opens the file chooser
    and hands on ("custom", the file), any other choice (its value, "")."""
    def choose(value: str) -> None:
        if value == "custom":
            open_audio_file_chooser(lambda path: on_pick("custom", path), title=f"{title} file")
            return
        on_pick(value, "")

    pick_one_popup(title, options, current, choose)


def saved_formula_label(index: int, entry: dict) -> str:
    """A saved formula as its list row, a segment's metric picker and its delete confirmation name it: its name, or
    its text when it has none."""
    return entry.get("name") or entry.get("formula", "")[:30]


def setting_heading(text: str) -> ThemedLabel:
    """The name over a setting whose control holds only its choices."""
    label = ThemedLabel(text=text, font_size=F.BODY, color=C.TEXT, halign="left", size_hint_y=None)
    fit_height_to_text(label, extra=S.GAP)
    return label


def checkbox_row(text: str, **checkbox_kwargs) -> tuple[BoxLayout, ThemedCheckBox]:
    """A checkbox and its label on one row, which grows if the label wraps at a larger text size."""
    row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    checkbox = ThemedCheckBox(size_hint=(None, None), size=(S.TOUCH, S.TOUCH), **checkbox_kwargs)
    label = ThemedLabel(text=text, font_size=F.BODY, color=C.TEXT, halign="left", valign="middle")
    row.add_widget(checkbox)
    row.add_widget(label)
    fit_row_to_text(row, label, S.TOUCH)
    return row, checkbox
