"""The session detail's CSV export dialog (a session's, a set's): the file's name, and on desktop the folder it goes to;
on Android it goes to Documents/EEGMeditation, since the app can't browse shared storage by path."""
import os
from collections.abc import Callable

from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.ui.theme import C, CenteredTextInput, F, Icons, S, ThemedLabel, fit_height_to_text, fit_width_to_text
from app.ui.widgets.popups import ThemedFileChooser, file_dialog
from app.ui.widgets.styled_button import StyledButton


def open_export_dialog(file_name: str, on_save: Callable[[str | None, str], None]) -> None:
    """Ask where the CSV goes, under `file_name` unless another is typed; Save closes the dialog and hands on (the
    folder, None on Android; the name typed)."""
    on_android = android_jni.on_android()
    chooser = None
    if on_android:
        where = ThemedLabel(text="Will appear in:\nDocuments/EEGMeditation/", font_size=F.SMALL,
                            color=C.TEXT_SECONDARY, size_hint_y=None, halign="left", valign="middle")
        fit_height_to_text(where)
    else:
        chooser = ThemedFileChooser(path=os.path.expanduser("~"), dirselect=True, filters=["!.*"])
    name_row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    name_label = ThemedLabel(text="File name:", font_size=F.BODY, size_hint_x=None, color=C.TEXT_SECONDARY)
    fit_width_to_text(name_label)
    name_row.add_widget(name_label)
    name = CenteredTextInput(text=file_name, multiline=False, font_size=F.BODY, foreground_color=C.TEXT,
                             background_color=C.BG_INPUT)
    name_row.add_widget(name)
    save = StyledButton(text="Save", icon=Icons.CHECK, bg_color=C.ACCENT, bg_pressed=C.ACCENT_DIM, height=S.TOUCH)
    popup = file_dialog("Export CSV", chooser or where, save, name_row, size_hint=(0.9, None if on_android else 0.9))

    def saved(*_a) -> None:
        popup.dismiss()
        on_save(_chosen_folder(chooser) if chooser is not None else None, name.text)

    save.bind(on_release=saved)
    popup.open()


def _chosen_folder(chooser) -> str:
    """The folder picked, the one a picked file is in, or with nothing picked the one shown."""
    if not chooser.selection:
        return chooser.path
    picked = chooser.selection[0]
    return picked if os.path.isdir(picked) else os.path.dirname(picked)
