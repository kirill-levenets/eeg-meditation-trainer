"""The dialog that takes sessions out of the app: the file's name, whether the notes go with it, and where to: another
app or Documents/EEGMeditation on Android, whose shared storage the app can't browse by path; a folder on a computer."""
import os
from collections.abc import Callable
from dataclasses import dataclass

from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.storage.file_names import typed_name
from app.storage.fileops import user_documents
from app.ui.settings_sections.common import checkbox_row
from app.ui.theme import C, CenteredTextInput, F, Icons, S, ThemedLabel, fit_height_to_children, fit_height_to_text
from app.ui.widgets.popups import ThemedFileChooser, button_row, decide_once, file_dialog, make_scroll_popup
from app.ui.widgets.styled_button import StyledButton, cancel_button, neutral_button

PERSONAL = "Include notes, mood and labels"


@dataclass(frozen=True)
class ShareChoice:
    """What the dialog was answered."""

    name: str
    folder: str | None = None  # on a computer; None on Android: Documents
    personal: bool = True  # the notes, mood and labels go in the file
    send: bool = False  # hand the saved file to another app


def open_share_dialog(title: str, file_name: str, on_choice: Callable[[ShareChoice], None]) -> None:
    """Ask under `title`, the file called `file_name` unless another name is typed; a button closes the dialog and hands
    the choice on, once."""
    name_row, name = _name_row(file_name)
    personal_row, personal = checkbox_row(PERSONAL, active=True)

    def choose(folder: str | None = None, send: bool = False) -> None:
        decide(lambda: on_choice(ShareChoice(typed_name(name.text, file_name), folder, personal.active, send)))

    if android_jni.on_android():
        popup = _phone_dialog(title, [name_row, personal_row], choose)
    else:
        popup = _computer_dialog(title, [name_row, personal_row], choose)
    decide = decide_once(popup)
    popup.open()


def _phone_dialog(title: str, rows: list, choose: Callable[..., None]):
    kept = ThemedLabel(text="Either way the file is kept in Documents/EEGMeditation.", font_size=F.SMALL,
                       color=C.TEXT_SECONDARY, size_hint_y=None, halign="left", valign="middle")
    fit_height_to_text(kept)
    cancel, save, send = cancel_button(), neutral_button("Save"), StyledButton(text="Send…", bg_color=C.GO)
    popup = make_scroll_popup(title, [*rows, kept], footer=button_row(cancel, save, send), width_hint=0.9)
    popup.above_keyboard = True
    cancel.bind(on_release=popup.dismiss)
    save.bind(on_release=lambda *_a: choose())
    send.bind(on_release=lambda *_a: choose(send=True))
    return popup


def _computer_dialog(title: str, rows: list, choose: Callable[..., None]):
    chooser = ThemedFileChooser(path=user_documents(), dirselect=True, filters=["!.*"])
    save = StyledButton(text="Save", icon=Icons.CHECK, bg_color=C.GO, bg_pressed=C.GO_DIM, height=S.TOUCH)
    popup = file_dialog(title, chooser, save, *rows)
    save.bind(on_release=lambda *_a: choose(_chosen_folder(chooser)))
    return popup


def _name_row(file_name: str) -> tuple[BoxLayout, CenteredTextInput]:
    """The label stands over the field: the name, which says whose file it is, gets the whole width."""
    row = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
    fit_height_to_children(row)
    label = ThemedLabel(text="File name", font_size=F.SMALL, size_hint_y=None, color=C.TEXT_SECONDARY, halign="left")
    fit_height_to_text(label)
    row.add_widget(label)
    name = CenteredTextInput(text=file_name, multiline=False, font_size=F.BODY, foreground_color=C.TEXT,
                             background_color=C.BG_INPUT, size_hint_y=None, height=S.TOUCH)
    row.add_widget(name)
    return row, name


def _chosen_folder(chooser) -> str:
    """The folder picked, the one a picked file is in, or with nothing picked the one shown."""
    if not chooser.selection:
        return chooser.path
    picked = chooser.selection[0]
    return picked if os.path.isdir(picked) else os.path.dirname(picked)
