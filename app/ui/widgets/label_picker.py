"""The label list (#161): a profile's labels in a popup, each with its rename and delete; a tap on a row marks it or
takes its mark off. Where labels are put on sessions it takes a new label's name too."""
from dataclasses import dataclass

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.theme import C, CenteredTextInput, F, Icons, S
from app.ui.widgets.popups import make_scroll_popup
from app.ui.widgets.rows import RenameRow
from app.ui.widgets.styled_button import StyledButton, cancel_button

ALL, SOME = "all", "some"  # a row's mark: every session it labels carries it (or the filter has it), or some do
MAX_NAME = 40  # arbitrary; on a 392 dp phone ~30 characters fill a row's line at Larger text, ~45 at Normal: 2 lines
_MARKS = {ALL: Icons.CHECK, SOME: Icons.MINUS}
_ROW_H = dp(40)  # a row's least height: it grows with a name that wraps, at any text size


@dataclass(frozen=True)
class PickerRow:
    key: object  # a label's id, or the caller's own key for a row that is no label (All sessions, No label)
    text: str  # as the row shows it, a count with it
    name: str = ""  # a label's name, which its rename starts from; "" for a row that is no label
    mark: str = ""  # ALL, SOME or ""


class LabelPicker:
    """The list in a popup; what a tap, a rename, a delete, a new name or its closing does is the caller's, through the
    hooks."""

    on_pick = Hook()  # (key)
    on_rename = Hook()  # (key, name)
    on_delete = Hook()  # (key)
    on_new = Hook()  # (name)
    on_close = Hook()  # the list closed, by Done or any other way

    def __init__(self, title: str, rows: list[PickerRow], *, new_entry: bool) -> None:
        self._rows = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=S.GAP_SM)  # no rows, no room
        self._rows.bind(minimum_height=self._rows.setter("height"))
        self._rename = RenameRow(on_save=self._save_rename, max_length=MAX_NAME)
        self._renaming: object = None
        self.show(rows)
        footer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP_SM)
        footer.bind(minimum_height=footer.setter("height"))
        if new_entry:
            footer.add_widget(self._new_row())
        done = cancel_button("Done")
        done.bind(on_release=lambda *_a: self.popup.dismiss())
        footer.add_widget(done)
        self.popup = make_scroll_popup(title, [self._rows], footer=footer)
        self.popup.bind(on_dismiss=lambda *_a: self.on_close())

    def open(self) -> None:
        self.popup.open()

    def dismiss(self) -> None:
        self.popup.dismiss()

    def show(self, rows: list[PickerRow]) -> None:
        """The rows as they are now. The same labels in the same order change in place (marks and texts), so a tap
        redraws its row instead of the list; any other change builds the rows anew."""
        self._renaming = None
        self._rename.close()
        lines = [w for w in reversed(self._rows.children) if hasattr(w, "picker_key")]
        if [(line.picker_key, line.picker_name) for line in lines] == [(row.key, row.name) for row in rows]:
            for line, row in zip(lines, rows, strict=True):
                line.pick.text = row.text
                line.pick.set_icon(_MARKS.get(row.mark, ""))
            return
        self._rows.clear_widgets()
        for row in rows:
            self._rows.add_widget(self._line(row))

    def _line(self, row: PickerRow) -> BoxLayout:
        """The row: its mark's room always kept and its name after it, so a mark that comes or goes moves no name."""
        line = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP_SM)
        pick = StyledButton(text=row.text, icon=_MARKS.get(row.mark, ""), icon_slot=True, halign="left", grows=True,
                            font_size=F.SMALL, bg_color=C.BG_CARD, text_color=C.TEXT, bold=False, height=_ROW_H)
        pick.bind(on_release=lambda *_a, key=row.key: self.on_pick(key), height=line.setter("height"))
        line.add_widget(pick)
        if row.name:
            for glyph, color, act in ((Icons.PENCIL, C.PRIMARY, self._start_rename), (Icons.DELETE, C.DANGER, self._delete)):
                button = StyledButton(text="", icon=glyph, bg_color=color, text_color=color, font_size=F.SMALL,
                                      size_hint_x=None, width=_ROW_H, height=_ROW_H,
                                      pos_hint={"center_y": 0.5}, bold=False, outline=True)
                button.bind(on_release=lambda *_a, key=row.key, act=act: act(key))
                line.add_widget(button)
        line.picker_key, line.picker_name, line.pick = row.key, row.name, pick
        return line

    def _delete(self, key) -> None:
        self.on_delete(key)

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
                                           write_tab=False, max_length=MAX_NAME)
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
