"""Pieces more than one Settings section builds with: the sound file chooser, the list-select source picker and its
Custom file choice, the saved formulas/programs list with its save and delete confirmations, and the checkbox row."""
import os
from collections.abc import Callable

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.config import APP
from app.crash_handler import report_soft_error
from app.storage import android_saf as _saf
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_children, fit_height_to_text, fit_row_to_text
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.popups import ThemedFileChooser, ThemedPopup, make_scroll_popup
from app.ui.widgets.styled_button import StyledButton, cancel_button, delete_button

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
    content = BoxLayout(orientation="vertical", spacing=dp(8))
    content.add_widget(chooser)
    btn_row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=dp(8))
    btn_cancel = cancel_button(font_size=F.SMALL)
    btn_select = StyledButton(text="Select", font_size=F.SMALL, bg_color=C.ACCENT, bg_pressed=C.ACCENT_DIM)
    btn_row.add_widget(btn_cancel)
    btn_row.add_widget(btn_select)
    content.add_widget(btn_row)
    popup = ThemedPopup(title=title, content=content, size_hint=(0.9, 0.85))

    def _on_select(*_):
        sel = chooser.selection
        if sel:
            on_select(sel[0])
        popup.dismiss()

    btn_cancel.bind(on_release=popup.dismiss)
    btn_select.bind(on_release=_on_select)
    popup.open()


def _sound_imported(path: str | None, on_select: Callable[[str], None]) -> None:
    if path:
        on_select(path)
    else:
        report_soft_error("sound_pick_failed", "Could not read the selected sound file", force=True)


def source_label(source: str, path: str = "") -> str:
    """Human label for a feedback/reward source id, shown on the picker button."""
    if source == "custom":
        return f"Custom: {os.path.basename(path)}" if path else "Custom file..."
    return SOURCE_LABELS.get(source or "none", "Off")


def open_source_picker(title: str, options, on_choose: Callable) -> None:
    """Shared source picker (uses the standard list-select popup): a list of
    (label, value) rows; a 'custom' value opens the file chooser via on_choose."""
    holder: dict = {}
    rows = []
    for label, value in options:
        b = StyledButton(text=label, font_size=F.SMALL, bg_color=C.BG_CARD, text_color=C.TEXT)
        b.bind(on_release=lambda *_a, v=value: (holder["popup"].dismiss(), on_choose(v)))
        rows.append(b)
    cancel = cancel_button()
    holder["popup"] = make_scroll_popup(title, rows, footer=cancel, width_hint=0.8)
    cancel.bind(on_release=lambda *_a: holder["popup"].dismiss())
    holder["popup"].open()


def open_sound_picker(title: str, options, on_pick: Callable[[str, str], None]) -> None:
    """The source picker for a sound: Custom file... opens the file chooser and hands on ("custom", the file), any other
    choice (its value, "")."""
    def choose(value: str) -> None:
        if value == "custom":
            open_audio_file_chooser(lambda path: on_pick("custom", path), title=f"{title} file")
            return
        on_pick(value, "")

    open_source_picker(title, options, choose)


def saved_formula_label(index: int, entry: dict) -> str:
    """A saved formula as its list row, a segment's metric picker and its delete confirmation name it: its name, or
    its text when it has none."""
    return entry.get("name") or entry.get("formula", "")[:30]


def saved_program_label(index: int, entry: dict) -> str:
    """A saved program as its list row and its delete confirmation name it."""
    return entry.get("name", f"Program {index + 1}")


class SavedNames:
    """A library of saved formulas or programs, as its Save and Delete ask: a name no other entry has, overwritten only
    once confirmed, and a delete confirmed under the name its list row shows."""

    def __init__(self, kind: str, overwrite_with: str, label: Callable[[int, dict], str],
                 confirm: Callable[..., None]) -> None:
        self._kind, self._overwrite_with, self._label, self._confirm = kind, overwrite_with, label, confirm

    def save_unique(self, entries: list[dict], name: str, save: Callable[[int | None], None]) -> None:
        """A new name is added (`save(None)`), and an existing one is overwritten (`save(index)`) once the user confirms."""
        existing = next((i for i, entry in enumerate(entries) if entry.get("name") == name), None)
        if existing is None:
            save(None)
            return
        kind = self._kind
        self._confirm(f"Overwrite {kind}",
                      f"A {kind} named '{name}' already exists.\nOverwrite it with {self._overwrite_with}?",
                      "Overwrite", lambda: save(existing), ok_color=C.WARM)

    def confirm_delete(self, entries: list[dict], index: int, delete: Callable[[int], None]) -> None:
        """Ask before deleting the entry at `index`; an index the list no longer has asks nothing."""
        if 0 <= index < len(entries):
            kind = self._kind
            self._confirm(f"Delete {kind}", f"Delete saved {kind} '{self._label(index, entries[index])}'?", "Delete",
                          lambda: delete(index), ok_color=C.DANGER)


class SavedList(BoxLayout):
    """The saved formulas or programs, a finger's room between them (ui-design.md, rule 3); with none, a line saying
    what puts one here (rule 22)."""

    def __init__(self, empty: str) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self)
        self._none = ThemedLabel(text=empty, font_size=F.SMALL, color=C.TEXT_MUTED, size_hint_y=None, halign="left")
        fit_height_to_text(self._none)
        self.add_widget(self._none)

    def fill(self, entries: list[dict], label: Callable, on_load: Callable, on_delete: Callable) -> None:
        """One row per entry: its name loads it, its bin deletes it."""
        self.clear_widgets()
        if not entries:
            self.add_widget(self._none)
        for i, entry in enumerate(entries):
            row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
            load_btn = StyledButton(text=label(i, entry), font_size=F.SMALL, bg_color=C.BG_CARD, text_color=C.TEXT,
                                    size_hint_x=0.85, bold=False)
            load_btn.bind(on_release=lambda *_a, i=i: on_load(i))
            row.add_widget(load_btn)
            del_btn = delete_button()
            del_btn.bind(on_release=lambda *_a, i=i: on_delete(i))
            row.add_widget(del_btn)
            self.add_widget(row)


def checkbox_row(text: str, **checkbox_kwargs) -> tuple[BoxLayout, ThemedCheckBox]:
    """A checkbox and its label on one row, which grows if the label wraps at a larger text size."""
    row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    checkbox = ThemedCheckBox(size_hint=(None, None), size=(S.TOUCH, S.TOUCH), **checkbox_kwargs)
    label = ThemedLabel(text=text, font_size=F.BODY, color=C.TEXT, halign="left", valign="middle")
    row.add_widget(checkbox)
    row.add_widget(label)
    fit_row_to_text(row, label, S.TOUCH)
    return row, checkbox
