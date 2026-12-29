"""A program's segment to edit, each value in a field of its own, and the words a segment's values are shown in."""
import os
from collections.abc import Callable, Sequence

from kivy.uix.boxlayout import BoxLayout

from app.config import METRICS
from app.session.session_program import segment_target, stored_minutes
from app.ui.settings_sections.common import SOURCE_LABELS, open_sound_picker, saved_formula_label
from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
)
from app.ui.widgets.popups import button_row, make_scroll_popup, pick_one_popup
from app.ui.widgets.rows import NumberRow
from app.ui.widgets.styled_button import StyledButton, cancel_button, danger_button

# The built-in metrics a segment can train on, by their metric keys (native_*, not ns_*).
PROGRAM_BUILTIN_FORMULAS: list[tuple[str, str]] = [
    ("shamatha_score", "Shamatha"),
    ("meditation_score", "Meditation"),
    ("native_attention", "NeuroSky attention"),
    ("native_meditation", "NeuroSky meditation"),
]
_BUILTIN_LABELS: dict[str, str] = dict(PROGRAM_BUILTIN_FORMULAS)
_END_CUE_OPTIONS: tuple[tuple[str, str | None], ...] = (("Chime", None), ("Warble", "warble"))
# A segment's sound: "" is the feedback sound chosen in Settings › Audio.
_SOUND_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Usual sound", ""), ("Rain", "noise"), ("Tone", "tone"), ("Custom file...", "custom"),
)
_FIELD_MIN = 3 * S.TOUCH + 2 * S.GAP  # a number between its − and +


def formula_label(formula) -> str:
    """A segment's metric: a built-in's name, or a saved formula's name (its text if unnamed)."""
    if isinstance(formula, dict):
        return str(formula.get("name") or formula.get("formula") or "Custom")
    return _BUILTIN_LABELS.get(str(formula), str(formula))


def sound_label(feedback: str | None) -> str:
    """What a segment sounds like while it runs: a source's name, or a file's."""
    if not feedback:
        return "Usual sound"
    return SOURCE_LABELS.get(feedback) or os.path.basename(feedback)


def end_cue_label(end_cue: str | None) -> str:
    return "Warble" if end_cue == "warble" else "Chime"


def segment_sounds(segment: dict, last: bool) -> str:
    """'Rain, then chime': while it runs, then as it ends, which for the last segment is the session's end."""
    ends = "the session's end sound" if last else end_cue_label(segment.get("end_sound")).lower()
    return f"{sound_label(segment.get('feedback_sound'))}, then {ends}"


def metric_options(formula, saved: Sequence[dict]) -> list[tuple[str, object]]:
    """(name, value) of each metric a segment can train on: the built-ins, the saved formulas, and the segment's own
    formula when none of them is it any more, as a segment keeps the copy it was given."""
    options: list[tuple[str, object]] = [(label, key) for key, label in PROGRAM_BUILTIN_FORMULAS]
    for i, entry in enumerate(saved):
        name = saved_formula_label(i, entry)
        options.append((name, {"name": name, "formula": entry.get("formula", "")}))
    if formula not in [value for _name, value in options]:
        name = formula_label(formula)
        options.append((f"{name} (this segment's own)" if name in [label for label, _value in options] else name, formula))
    return options


class SegmentDialog:
    """`segment` at `place` of `count` in the program, or a new one (None) that would be the last of `count`: Done hands
    on the segment and its place, Delete segment is offered while the program has another; any other close changes
    nothing."""

    def __init__(self, segment: dict, place: int | None, count: int, *,  # noqa: PLR0913 - a segment, where, what it reports
                 saved_formulas: Callable[[], Sequence[dict]], on_done: Callable[[dict, int], None],
                 on_delete: Callable[[], None]) -> None:
        self._count = count
        self._place = count - 1 if place is None else place
        self._saved_formulas, self._on_done, self._on_delete = saved_formulas, on_done, on_delete
        self.formula = segment.get("formula", "shamatha_score")
        self.end_cue: str | None = segment.get("end_sound")
        self.feedback: str = segment.get("feedback_sound") or ""
        self.minutes = NumberRow(stored_minutes(segment), 1, 1)
        self.target = NumberRow(segment_target(segment), METRICS.THRESHOLD_STEP, 0)
        self.formula_button = _picker(formula_label(self.formula), self._pick_formula)
        self.sound_button = _picker(sound_label(self.feedback), self._pick_sound)
        self.end_cue_button = _picker(end_cue_label(self.end_cue), self._pick_end_cue)
        low, high = METRICS.THRESHOLD_PRESETS[0], METRICS.THRESHOLD_PRESETS[-1]
        form = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP, padding=[0, 0, 0, S.GAP])
        fit_height_to_children(form)
        for name, widget in (("Length, minutes", self.minutes), ("Metric to train", self.formula_button),
                             (f"Target, usually {low} to {high}", self.target),
                             ("Sound while it runs", self.sound_button)):
            form.add_widget(_field(name, widget))
        self._ending = BoxLayout(orientation="vertical", size_hint_y=None)  # the cue's picker, or the last one's words
        fit_height_to_children(self._ending)
        self._cue_field = _field("Sound when it ends", self.end_cue_button)
        self._last_field = _field("Sound when it ends", _words("The session's end sound: this segment is the last"))
        form.add_widget(self._ending)
        if count > 1:
            form.add_widget(_field("Place", self._place_row()))
        self._show_place()
        if place is not None and count > 1:
            delete = danger_button("Delete segment")
            delete.bind(on_release=lambda *_a: (self.popup.dismiss(), self._on_delete()))
            form.add_widget(delete)
        done = StyledButton(text="Done", bg_color=C.GO)
        done.bind(on_release=lambda *_a: self.done())
        cancel = cancel_button()
        title = "New segment" if place is None else f"Segment {place + 1}"
        self.popup = make_scroll_popup(title, [form], footer=button_row(cancel, done))
        cancel.bind(on_release=lambda *_a: self.popup.dismiss())

    def open(self) -> None:
        self.popup.open()

    def segment(self) -> dict:
        """As a program stores it: the end cue and the sound only when they aren't the defaults."""
        segment: dict = {"minutes": self.minutes.value, "target": self.target.value, "formula": self.formula}
        if self.end_cue is not None:
            segment["end_sound"] = self.end_cue
        if self.feedback:
            segment["feedback_sound"] = self.feedback
        return segment

    def done(self) -> None:
        self.popup.dismiss()
        self._on_done(self.segment(), self._place)

    def _place_row(self) -> BoxLayout:
        """Earlier and later in the program, the place between them."""
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self.earlier = _place_button(Icons.CHEVRON_UP, "Up", lambda: self._move(-1))
        self.later = _place_button(Icons.CHEVRON_DOWN, "Down", lambda: self._move(1))
        self._place_label = ThemedLabel(font_size=F.BODY, bold=True, color=C.TEXT)
        self._place_label.bind(texture_size=lambda _w, size: setattr(
            row, "size_hint_min_x", max(_FIELD_MIN, size[0] + 2 * (S.TOUCH + S.GAP))))
        for widget in (self.earlier, self._place_label, self.later):
            row.add_widget(widget)
        return row

    def _move(self, step: int) -> None:
        self._place = min(max(self._place + step, 0), self._count - 1)
        self._show_place()

    def _show_place(self) -> None:
        last = self._place == self._count - 1
        self._ending.clear_widgets()
        self._ending.add_widget(self._last_field if last else self._cue_field)
        if self._count > 1:
            self._place_label.text = f"{self._place + 1} of {self._count}"
            self.earlier.disabled, self.later.disabled = self._place == 0, last

    def _pick_formula(self) -> None:
        """The formulas as they are when the list opens."""
        pick_one_popup("Metric to train", metric_options(self.formula, self._saved_formulas()), self.formula,
                       self._set_formula, note="Formulas can be added in Settings › Custom formulas.")

    def _set_formula(self, formula) -> None:
        self.formula = formula
        self.formula_button.text = formula_label(formula)

    def _pick_end_cue(self) -> None:
        pick_one_popup("Sound when it ends", _END_CUE_OPTIONS, self.end_cue, self._set_end_cue)

    def _set_end_cue(self, end_cue: str | None) -> None:
        self.end_cue = end_cue
        self.end_cue_button.text = end_cue_label(end_cue)

    def _pick_sound(self) -> None:
        """A custom file is kept as its path."""
        built_in = {value for _label, value in _SOUND_OPTIONS}
        open_sound_picker("Sound while it runs", _SOUND_OPTIONS,
                          self.feedback if self.feedback in built_in else "custom",
                          lambda source, path: self._set_sound(path or source))

    def _set_sound(self, feedback: str) -> None:
        self.feedback = feedback
        self.sound_button.text = sound_label(feedback)


def _picker(text: str, pick: Callable[[], None]) -> StyledButton:
    button = StyledButton(text=text, bg_color=C.BG_CARD, text_color=C.TEXT, bold=False)
    button.bind(on_release=lambda *_a: pick())
    return button


def _place_button(icon: str, text: str, on_tap: Callable[[], None]) -> StyledButton:
    """`text` stands in where the icon font is missing."""
    button = StyledButton(text="" if ICONS_AVAILABLE else text, icon=icon, bg_color=C.BG_CARD, text_color=C.TEXT,
                          size_hint_x=None, width=S.TOUCH)
    button.bind(on_release=lambda *_a: on_tap())
    return button


def _words(text: str) -> ThemedLabel:
    label = ThemedLabel(text=text, font_size=F.SMALL, color=C.TEXT, halign="left", size_hint_y=None)
    fit_height_to_text(label)
    return label


def _field(name: str, widget) -> BoxLayout:
    """A value's name, then the control that sets it or words in its place, at least as wide as a number between its −
    and +; the row grows with a text that wraps."""
    row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    label = ThemedLabel(text=name, font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_x=0.4, size_hint_y=None,
                        halign="left")
    fit_height_to_text(label)
    widget.size_hint_x, widget.size_hint_min_x = 0.6, max(widget.size_hint_min_x or 0, _FIELD_MIN)
    for part in (label, widget):
        part.pos_hint = {"center_y": 0.5}
        part.bind(height=lambda *_a: setattr(row, "height", max(S.TOUCH, label.height, widget.height)))
        row.add_widget(part)
    return row
