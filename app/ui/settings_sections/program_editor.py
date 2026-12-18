"""Settings → Timer's program editor: the program's timed segments in order, their total, the loaded program's name with
its Save row, and the saved programs."""
import os
from collections.abc import Callable

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

from app.logger import logger
from app.session.session_program import segment_target, stored_minutes
from app.ui.hooks import Hook
from app.ui.settings_sections.common import (
    SOURCE_LABELS,
    SavedList,
    open_sound_picker,
    open_source_picker,
    saved_formula_label,
    saved_program_label,
)
from app.ui.theme import (
    C,
    CenteredTextInput,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
    text_fills_box,
)
from app.ui.widgets.popups import make_scroll_popup
from app.ui.widgets.styled_button import StyledButton, cancel_button, delete_button

# The built-in metrics a segment can train on, by their metric keys (native_*, not ns_*).
PROGRAM_BUILTIN_FORMULAS: list[tuple[str, str]] = [
    ("shamatha_score", "Shamatha"),
    ("meditation_score", "Meditation"),
    ("native_attention", "NS Attention"),
    ("native_meditation", "NS Meditation"),
]
_PROGRAM_BUILTIN_LABELS: dict[str, str] = dict(PROGRAM_BUILTIN_FORMULAS)
_END_CUE_OPTIONS: tuple[tuple[str, str | None], ...] = (("Chime", None), ("Warble", "warble"))
# A segment's feedback: "" inherits the global feedback sound.
_SEGMENT_FEEDBACK_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Default (use global)", ""), ("Rain", "noise"), ("Tone", "tone"), ("Custom file...", "custom"),
)
# A segment's columns, by their names and their shares of the row's width: at the largest text size each holds its
# name and the built-in values (NS Meditation, Warble, Default) on a 360 dp phone, centred with room to spare.
_COLUMNS: tuple[tuple[str, float], ...] = (
    ("Min", 0.6), ("Metric", 2.0), ("Target", 0.85), ("End cue", 1.0), ("Feedback", 1.25),
)
_INTRO = ("A program runs timed stages in order (top to bottom); tap a stage to edit it.\n"
          "Min = length in minutes   Metric = what to train   Target = goal value\n"
          "End cue = sound when the stage ends   Feedback = per-stage sound")


def formula_label(formula) -> str:
    """A segment's metric as its button names it: a built-in's name, or a saved formula's name (its text if unnamed)."""
    if isinstance(formula, dict):
        return formula.get("name") or formula.get("formula", "Custom")
    return _PROGRAM_BUILTIN_LABELS.get(formula, str(formula))


def end_cue_label(end_cue: str | None) -> str:
    return "Warble" if end_cue == "warble" else "Chime"


def feedback_label(feedback: str) -> str:
    """A segment's feedback as its narrow button names it: Default (the global one), a source's name, or a file's."""
    if not feedback:
        return "Default"
    return SOURCE_LABELS.get(feedback) or os.path.basename(feedback)


def _int_or_zero(text: str) -> int:
    try:
        return int(text or 0)
    except (ValueError, TypeError):
        return 0


class SegmentRow:
    """One segment as the table shows it: a line of its values, which opens its dialog when tapped, and its delete
    button; `segment()` gives it back as a program stores it."""

    def __init__(self, editor: "ProgramEditor", segment: dict) -> None:
        self._editor = editor
        self.minutes = stored_minutes(segment)  # read as a session reads it
        self.target = segment_target(segment)
        self.formula = segment.get("formula", "shamatha_score")
        self.end_cue: str | None = segment.get("end_sound")
        self.feedback: str = segment.get("feedback_sound") or ""
        self.open_button = StyledButton(text="", bg_color=C.BG_CARD, pos_hint={"x": 0, "y": 0})
        self.open_button.bind(on_release=lambda *_a: self.edit().open())
        self._cells = _columns(self.texts(), font_size=F.capped(F.SMALL), color=C.TEXT, pos_hint={"x": 0, "y": 0})
        line = FloatLayout()  # the values over the button: a tap anywhere on the line reaches it
        line.add_widget(self.open_button)
        line.add_widget(self._cells)
        self.delete_button = delete_button()
        self.delete_button.bind(on_release=lambda *_a: editor.remove(self))
        self.box = _table_row(S.TOUCH, line, self.delete_button)

    def texts(self) -> list[str]:
        """Its values as its columns show them."""
        return [str(self.minutes), formula_label(self.formula), str(self.target), end_cue_label(self.end_cue),
                feedback_label(self.feedback)]

    def edit(self) -> "SegmentDialog":
        return SegmentDialog(self, self._editor.rows.index(self) + 1, self._editor.saved_formulas)

    def put(self, **values) -> None:
        """Values edited in its dialog: shown in its columns, and the edit reported."""
        for name, value in values.items():
            setattr(self, name, value)
        for cell, text in zip(self._cells.children[::-1], self.texts(), strict=True):
            cell.text = text
        logger.info(f"Segment {self._editor.rows.index(self) + 1} -> {self.segment()}")
        self._editor.edited()

    def segment(self) -> dict:
        """The segment as a program stores it: at least a minute long, the end cue and feedback only when not the
        defaults."""
        seg: dict = {"minutes": max(self.minutes, 1), "target": self.target, "formula": self.formula}
        if self.end_cue is not None:
            seg["end_sound"] = self.end_cue
        if self.feedback:
            seg["feedback_sound"] = self.feedback
        return seg


class SegmentDialog:
    """A segment's values to edit, each in its own field: Done puts them in its row, any other close leaves the row as
    it was."""

    def __init__(self, row: SegmentRow, number: int, saved_formulas: Callable[[], list[dict]]) -> None:
        self._row = row
        self._saved_formulas = saved_formulas
        self.formula, self.end_cue, self.feedback = row.formula, row.end_cue, row.feedback
        self.minutes_input = self._number(row.minutes)
        self.target_input = self._number(row.target)
        self.formula_button = self._picker(formula_label(row.formula), self._pick_formula)
        self.end_cue_button = self._picker(end_cue_label(row.end_cue), self._pick_end_cue)
        self.feedback_button = self._picker(feedback_label(row.feedback), self._pick_feedback)
        fields = (("Minutes", self.minutes_input), ("Metric", self.formula_button), ("Target", self.target_input),
                  ("End cue", self.end_cue_button), ("Feedback", self.feedback_button))
        done = StyledButton(text="Done", bg_color=C.ACCENT)
        done.bind(on_release=lambda *_a: self.done())
        cancel = cancel_button()
        footer = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        footer.add_widget(done)
        footer.add_widget(cancel)
        form = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP, padding=[0, 0, 0, S.GAP])
        fit_height_to_children(form)
        for name, widget in fields:
            form.add_widget(_field(name, widget))
        self.popup = make_scroll_popup(f"Segment {number}", [form], footer=footer)
        cancel.bind(on_release=lambda *_a: self.popup.dismiss())

    def open(self) -> None:
        self.popup.open()

    @staticmethod
    def _number(value: int) -> CenteredTextInput:
        return CenteredTextInput(text=str(value), input_filter="int", multiline=False, font_size=F.BODY)

    @staticmethod
    def _picker(text: str, pick: Callable[[], None]) -> StyledButton:
        button = StyledButton(text=text, font_size=F.BODY, bg_color=C.BG_CARD, text_color=C.TEXT, bold=False)
        button.bind(on_release=lambda *_a: pick())
        return button

    def done(self) -> None:
        self._row.put(minutes=_int_or_zero(self.minutes_input.text), target=_int_or_zero(self.target_input.text),
                      formula=self.formula, end_cue=self.end_cue, feedback=self.feedback)
        self.popup.dismiss()

    def _pick_formula(self) -> None:
        """A built-in metric or any saved formula, read when the picker opens."""
        rows = []
        for key, label in PROGRAM_BUILTIN_FORMULAS:
            btn = StyledButton(text=label, font_size=F.BODY, bg_color=C.BG_CARD, text_color=C.TEXT, height=S.TOUCH)
            btn.bind(on_release=lambda *_a, k=key: choose(k))
            rows.append(btn)
        for i, entry in enumerate(self._saved_formulas()):
            name = saved_formula_label(i, entry)
            btn = StyledButton(text=name, font_size=F.BODY, bg_color=C.PRIMARY_DIM, height=S.TOUCH)
            btn.bind(on_release=lambda *_a, n=name, f=entry.get("formula", ""): choose({"name": n, "formula": f}))
            rows.append(btn)
        cancel = cancel_button(font_size=F.BODY, height=S.TOUCH)
        popup = make_scroll_popup("Choose metric / formula", rows, footer=cancel)
        cancel.bind(on_release=lambda *_a: popup.dismiss())

        def choose(formula) -> None:
            self.formula = formula
            self.formula_button.text = formula_label(formula)
            popup.dismiss()

        popup.open()

    def _pick_end_cue(self) -> None:
        open_source_picker("Segment end cue", _END_CUE_OPTIONS, self._set_end_cue)

    def _set_end_cue(self, end_cue: str | None) -> None:
        self.end_cue = end_cue
        self.end_cue_button.text = end_cue_label(end_cue)

    def _pick_feedback(self) -> None:
        """Default (the global feedback sound), Rain, Tone, or a custom file, kept as its path."""
        open_sound_picker("Segment feedback sound", _SEGMENT_FEEDBACK_OPTIONS,
                          lambda source, path: self._set_feedback(path or source))

    def _set_feedback(self, feedback: str) -> None:
        self.feedback = feedback
        self.feedback_button.text = feedback_label(feedback)


class ProgramEditor:
    """Builds the editor into `box` and reports the user's edits through its hooks; a load shown through `show` reports
    nothing. A segment's metric can be any saved formula, read from `saved_formulas` when its picker opens."""

    on_change = Hook()  # (the edited segments)
    on_save = Hook()  # (the name typed)
    on_load = Hook()  # (the saved program's index)
    on_delete = Hook()  # (the saved program's index)

    def __init__(self, saved_formulas: Callable[[], list[dict]]) -> None:
        self.saved_formulas = saved_formulas
        self.rows: list[SegmentRow] = []
        self._showing = False
        # Its height tracks rows added after the fold opened (see the accordion's height note).
        self.box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self.box)
        intro = ThemedLabel(text=_INTRO, font_size=F.SMALL, color=C.TEXT_SECONDARY, size_hint_y=None, halign="left",
                            valign="top")
        fit_height_to_text(intro)
        self.box.add_widget(intro)
        self._loaded_label = self._line("Loaded: (unsaved)", color=C.PRIMARY, bold=True)
        self._rows_area = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)  # _show_rows fills it
        fit_height_to_children(self._rows_area)
        self.box.add_widget(self._rows_area)
        self._header = _column_header()
        # Segment 1 at the top; a new one appends at the bottom, above the total.
        self._segments_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self._segments_box)
        self._total_label = self._label("Total: 0 min", color=C.TEXT, bold=True)
        self._no_rows = ThemedLabel(text="No segments yet: add one below.", font_size=F.SMALL, color=C.TEXT_MUTED,
                                    size_hint_y=None, halign="left")
        fit_height_to_text(self._no_rows)
        self._show_rows()
        add = StyledButton(text="+ Add Segment", font_size=F.SMALL, bg_color=C.PRIMARY_DIM, size_hint_y=None,
                           height=S.TOUCH)
        add.bind(on_release=lambda *_a: self.add_segment())
        self.box.add_widget(add)
        self.box.add_widget(self._save_row())
        self._line("Saved Programs:", color=C.TEXT_SECONDARY)
        self._saved_box = SavedList("None yet: name the program above and tap Save.")
        self.box.add_widget(self._saved_box)

    def _line(self, text: str, **style) -> ThemedLabel:
        label = self._label(text, **style)
        self.box.add_widget(label)
        return label

    @staticmethod
    def _label(text: str, **style) -> ThemedLabel:
        label = ThemedLabel(text=text, font_size=F.SMALL, size_hint_y=None, height=dp(22), halign="left",
                            valign="middle", **style)
        text_fills_box(label)
        return label

    def _show_rows(self) -> None:
        """The cells' names, the rows and their total while there are rows; with none, a line saying so (rule 22)."""
        parts = [self._header, self._segments_box, self._total_label] if self.rows else [self._no_rows]
        if self._rows_area.children[::-1] != parts:
            self._rows_area.clear_widgets()
            for part in parts:
                self._rows_area.add_widget(part)

    def _save_row(self) -> BoxLayout:
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self._name_input = CenteredTextInput(text="", hint_text="program name", multiline=False, font_size=F.SMALL,
                                             foreground_color=C.TEXT, background_color=C.BG_INPUT, size_hint_x=0.7)
        self._save_button = StyledButton(text="Save", font_size=F.SMALL, bg_color=C.ACCENT, size_hint_x=0.3)
        self._save_button.bind(on_release=self._on_save_pressed)
        row.add_widget(self._name_input)
        row.add_widget(self._save_button)
        return row

    def show(self, segments: list[dict], name: str) -> None:
        """A loaded program: its rows rebuilt and its name shown (nothing reported)."""
        self._showing = True
        try:
            for row in self.rows:
                self._segments_box.remove_widget(row.box)
            self.rows.clear()
            for seg in segments:
                self.add_segment(seg)
            self.edited()  # the total, for no segments too
        finally:
            self._showing = False
        self.show_name(name)

    def show_name(self, name: str) -> None:
        """The program's name, loaded or just saved, in the field and the Loaded line, so a re-save overwrites it."""
        self._name_input.text = name or ""
        self._loaded_label.text = f"Loaded: {name}" if name else "Loaded: (unsaved)"

    def add_segment(self, segment: dict | None = None) -> None:
        row = SegmentRow(self, segment or {"minutes": 10})
        self.rows.append(row)
        self._segments_box.add_widget(row.box)
        if not self._showing:
            logger.info(f"Add segment -> {len(self.rows)} total")
        self.edited()

    def remove(self, row: SegmentRow) -> None:
        if row in self.rows:
            self.rows.remove(row)
        self._segments_box.remove_widget(row.box)
        logger.info(f"Remove segment -> {len(self.rows)} remaining")
        self.edited()

    def edited(self) -> None:
        """A row added, removed or changed: the total follows, and the user's edit is reported."""
        self._total_label.text = f"Total: {sum(row.minutes for row in self.rows)} min"
        self._show_rows()
        if not self._showing:
            self.on_change(self.segments())

    def segments(self) -> list[dict]:
        return [row.segment() for row in self.rows]

    def _on_save_pressed(self, *_args) -> None:
        name = self._name_input.text.strip()
        logger.info(f"Save program pressed: name={name!r}")
        self.on_save(name)

    def confirm_saved(self) -> None:
        """A success cue on Save. Main thread only."""
        self._save_button.flash_confirm("Saved", icon=Icons.CHECK, confirm_color=C.SHAMATHA)

    def show_saved(self, programs: list[dict]) -> None:
        """The saved programs: [{name, segments}, ...]."""
        self._saved_box.fill(programs, saved_program_label, self._on_load_pressed, self._on_delete_pressed)

    def _on_load_pressed(self, index: int) -> None:
        logger.info(f"Load saved program #{index}")
        self.on_load(index)

    def _on_delete_pressed(self, index: int) -> None:
        logger.info(f"Delete saved program #{index}")
        self.on_delete(index)


def _columns(texts: list[str], pos_hint: dict | None = None, **style) -> BoxLayout:
    """A segment's values, or their names, one per column: a row and the header build theirs alike, so each name sits
    over its values."""
    line = BoxLayout(pos_hint=pos_hint or {})
    for text, (_name, share) in zip(texts, _COLUMNS, strict=True):
        cell = ThemedLabel(text=text, size_hint_x=share, halign="center", valign="middle", shorten=True, **style)
        text_fills_box(cell)
        line.add_widget(cell)
    return line


def _table_row(height: float, line, end) -> BoxLayout:
    """A line of the segments' table: its columns, then the delete button, or the header's room for one."""
    row = BoxLayout(size_hint_y=None, height=height, spacing=S.GAP)
    row.add_widget(line)
    row.add_widget(end)
    return row


def _column_header() -> BoxLayout:
    """The columns' names, one row over the segments."""
    names = _columns([name for name, _share in _COLUMNS], font_size=F.capped(F.TINY), bold=True, color=C.TEXT_MUTED)
    return _table_row(dp(20), names, Widget(size_hint_x=None, width=S.TOUCH))


def _field(name: str, widget) -> BoxLayout:
    """A segment's value in its dialog: its name, then the field or picker that sets it."""
    row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    label = ThemedLabel(text=name, font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_x=0.4, halign="left",
                        valign="middle")
    text_fills_box(label)
    widget.size_hint_x = 0.6
    row.add_widget(label)
    row.add_widget(widget)
    return row
