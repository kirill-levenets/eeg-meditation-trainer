"""The label list (#161): a profile's labels in a popup, each with its rename and delete; a tap on one picks it. Where
labels are put on sessions it marks the ones they carry and takes a new label's name."""
from dataclasses import dataclass

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.theme import C, CenteredTextInput, F, Icons, S
from app.ui.widgets.popups import make_scroll_popup
from app.ui.widgets.rows import RenameRow
from app.ui.widgets.styled_button import StyledButton, cancel_button

ALL, SOME = "all", "some"  # a row's mark: every session it labels carries it, or some do
_ROW_H = dp(40)
_ICON_W = dp(40)


@dataclass(frozen=True)
class PickerRow:
    key: object  # a label's id, or the caller's own key for a row that is no label (All sessions, No label)
    text: str  # as the row shows it, a count with it
    name: str = ""  # a label's name, which its rename starts from; "" for a row that is no label
    mark: str = ""  # ALL, SOME or ""


class LabelPicker:
    """The list in a popup; what a tap, a rename, a delete or a new name does is the caller's, through the hooks."""

    on_pick = Hook()  # (key)
    on_rename = Hook()  # (key, name)
    on_delete = Hook()  # (key)
    on_new = Hook()  # (name)

    def __init__(self, title: str, rows: list[PickerRow], *, new_entry: bool) -> None:
        self._rows = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP_SM)
        self._rows.bind(minimum_height=self._rows.setter("height"))
        self._rename = RenameRow(on_save=self._save_rename)
        self._renaming: object = None
        self.show(rows)
        footer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP_SM)
        footer.bind(minimum_height=footer.setter("height"))
        if new_entry:
            footer.add_widget(self._new_row())
        close = cancel_button("Done" if new_entry else "Close")
        close.bind(on_release=lambda *_a: self.popup.dismiss())
        footer.add_widget(close)
        self.popup = make_scroll_popup(title, [self._rows], footer=footer)

    def open(self) -> None:
        self.popup.open()

    def dismiss(self) -> None:
        self.popup.dismiss()

    def show(self, rows: list[PickerRow]) -> None:
        """The rows again, after a change: their marks, names and counts as they are now."""
        self._renaming = None
        self._rename.close()
        self._rows.clear_widgets()
        for row in rows:
            self._rows.add_widget(self._line(row))

    def _line(self, row: PickerRow) -> BoxLayout:
        line = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP_SM)
        icon = Icons.CHECK if row.mark == ALL else Icons.MINUS if row.mark == SOME else ""
        pick = StyledButton(text=row.text, icon=icon, font_size=F.SMALL, bg_color=C.BG_CARD, text_color=C.TEXT,
                            bold=row.mark == ALL, height=_ROW_H)
        pick.bind(on_release=lambda *_a, key=row.key: self.on_pick(key))
        line.add_widget(pick)
        if row.name:
            for glyph, color, act in ((Icons.PENCIL, C.PRIMARY, self._start_rename), (Icons.DELETE, C.DANGER, self.on_delete)):
                button = StyledButton(text="", icon=glyph, bg_color=color, text_color=color, font_size=F.SMALL,
                                      size_hint_x=None, width=_ICON_W, height=_ROW_H, bold=False, outline=True)
                button.bind(on_release=lambda *_a, key=row.key, act=act: act(key))
                line.add_widget(button)
        line.picker_key, line.picker_name = row.key, row.name
        return line

    def _start_rename(self, key) -> None:
        """The inline editor under the label's row, its name in it."""
        line = next((w for w in self._rows.children if getattr(w, "picker_key", None) == key), None)
        if line is None:
            return
        self._rename.close()
        self._renaming = key
        self._rename.input.text = line.picker_name
        self._rows.add_widget(self._rename, index=self._rows.children.index(line))
        self._rename.focus_soon()

    def _save_rename(self) -> None:
        if self._renaming is not None:
            self.on_rename(self._renaming, self._rename.input.text)

    def _new_row(self) -> BoxLayout:
        row = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP_SM)
        self.new_input = CenteredTextInput(hint_text="New label…", font_size=F.BODY, foreground_color=C.TEXT,
                                           background_color=C.BG_INPUT, cursor_color=C.PRIMARY, multiline=False,
                                           write_tab=False)
        add = StyledButton(text="Add", bg_color=C.ACCENT, font_size=F.SMALL, size_hint_x=None, width=dp(72),
                           height=_ROW_H)
        add.bind(on_release=lambda *_a: self._add())
        self.new_input.bind(on_text_validate=lambda *_a: self._add())
        row.add_widget(self.new_input)
        row.add_widget(add)
        return row

    def _add(self) -> None:
        name = self.new_input.text.strip()
        if name:
            self.new_input.text = ""
            self.on_new(name)
