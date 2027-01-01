"""The Session screen's picker beside Start: its button says what Start runs, and its popup is the one place that is
chosen, a timer on one side, the profile's programs on the other."""
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout

from app.session.session_program import SessionProgram
from app.ui.formatting import format_length
from app.ui.hooks import Hook
from app.ui.settings_sections.programs import WHAT_IT_IS
from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
    fit_width_to_text,
    one_line_label,
    text_height,
    text_wraps_at_width,
)
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.popups import button_row, make_scroll_popup
from app.ui.widgets.program_graphic import ProgramGraphic, highest_target
from app.ui.widgets.rows import SliderRow
from app.ui.widgets.scroll_jump import rest_at
from app.ui.widgets.styled_button import RowButton, StyledButton, cancel_button, text_button

_PRESETS = (5, 10, 15, 20, 30, 60, 90, 120, None)  # minutes; None: no limit
_COLUMNS = 3
_LONGEST = 120  # minutes, the longest preset


@dataclass(frozen=True)
class StartChoice:
    """What Start runs: `program` ({id, name, segments}), or with none a timer of `minutes`, None for no limit.
    `last_minutes` is the length last set, which the slider starts from; `programs` are all that can be picked."""

    minutes: int | None = None
    last_minutes: int = 20
    program: dict | None = None
    programs: Sequence[dict] = ()

    def program_length(self) -> str:
        return format_length(program_minutes(self.program))

    def says(self, side: str) -> str:
        """What Start runs, and on the other side (`side`: "timer" or "program") what a pick there does to it."""
        if self.program is not None:
            now = f"Start runs {self.program['name']}, {self.program_length()}."
            return f"{now} Picking a length turns it off." if side == "timer" else now
        now = (f"Start runs a {format_length(self.minutes)} timer." if self.minutes is not None
               else "Start runs a session with no time limit.")
        return f"{now} Picking a program turns it off." if side == "program" and self.programs else now


def program_minutes(program: dict) -> int:
    return round(SessionProgram(program["segments"]).total_seconds / 60)


class StartPicker:
    """The button and its popup, on what they were last shown (`show`). A pick closes the popup and is reported; the
    toggle only changes what the popup shows, and any other close changes nothing."""

    on_timer = Hook()  # a length picked: minutes, or None for no limit
    on_program = Hook()  # a program picked: its id
    on_manage = Hook()  # the way to Settings › Programs
    on_open = Hook()  # the button tapped

    def __init__(self) -> None:
        self._choice = StartChoice()
        # On Start's colour, tinted: Start stays the bar's one strong fill.
        self.button = RowButton(bg_color=C.GO, text_color=C.GO, tonal=True, spacing=S.GAP_SM, padding=[S.BTN_PAD, 0, S.GAP_SM, 0],
                                size_hint_y=None, height=S.TOUCH)
        lines = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(36), pos_hint={"center_y": 0.5})
        self.kind = one_line_label(font_size=F.capped(F.TINY), size_hint_y=0.45)
        self.what = one_line_label(font_size=F.capped(F.SMALL), bold=True, size_hint_y=0.55)
        lines.add_widget(self.kind)
        lines.add_widget(self.what)
        opens = ThemedLabel(text=Icons.MENU_DOWN if ICONS_AVAILABLE else "v",
                            font_name="Icons" if ICONS_AVAILABLE else "Roboto", font_size=F.capped(F.H2),
                            size_hint_x=None)
        fit_width_to_text(opens)
        self.button.add_widget(lines)
        self.button.add_widget(opens)
        self.button.tint(self.kind, self.what, opens)
        self.button.bind(on_release=lambda *_a: (self.on_open(), self.open()))
        self.popup = None
        self.show(self._choice)

    def show(self, choice: StartChoice) -> None:
        self._choice = choice
        if choice.program is not None:
            self.kind.text, self.what.text = f"Program, {choice.program_length()}", choice.program["name"]
        else:
            self.kind.text, self.what.text = "Timer", format_length(choice.minutes)

    @property
    def runs_program(self) -> bool:
        """What Start runs is a program, as the button says."""
        return self._choice.program is not None

    def open(self) -> None:
        """On the side that is on. The popup is as tall as its timer side whichever is shown, so the toggle stays under
        the finger; a longer list of programs scrolls."""
        choice = self._choice
        self._timer = _TimerSide(choice, self._pick_timer)
        self._programs = _ProgramSide(choice, self._pick_program, self._manage)
        side = "timer" if choice.program is None else "program"
        toggle = ChoiceToggle([("timer", "Timer"), ("program", "Program")], side, self._show_side, button={},
                              size_hint_y=None, height=S.TOUCH)
        self._says = _Says(choice)
        self._side = BoxLayout(orientation="vertical", size_hint_y=None)
        fit_height_to_children(self._side)
        self._side.bind(width=self._timer.setter("width"))  # as wide while detached: the popup follows its height
        cancel = cancel_button()
        self._footer = button_row(cancel)
        self._set = StyledButton(text="", bg_color=C.GO)
        self._set.bind(on_release=lambda *_a: self._pick_timer(self._timer.minutes))
        self.popup = make_scroll_popup("What Start runs", [toggle, self._says, self._side], footer=self._footer,
                                       as_tall_as=[toggle, self._says, self._timer])
        cancel.bind(on_release=self.popup.dismiss)
        self._timer.row.slider.bind(value=lambda *_a: self._offer_length())
        self._show_side(side)
        self.popup.open()

    def _show_side(self, side: str) -> None:
        self._says.show(side)
        self._side.clear_widgets()
        self._side.add_widget(self._timer if side == "timer" else self._programs)
        self._scroll_to_top()
        self._offer_length()

    def _scroll_to_top(self) -> None:
        """A list of programs scrolled down leaves the toggle out of view on the other side."""
        view = self._says.parent.parent
        rest_at(view, 1)

    def _offer_length(self) -> None:
        """The slider's length on a button that sets it, only while it isn't the one in force."""
        offered = self._timer.parent is not None and self._timer.minutes != self._timer.in_force
        self._set.text = f"Set {format_length(self._timer.minutes)}"
        if offered != (self._set.parent is not None):
            if offered:
                self._footer.add_widget(self._set)
            else:
                self._footer.remove_widget(self._set)

    def _pick_timer(self, minutes: int | None) -> None:
        self.popup.dismiss()
        self.on_timer(minutes)

    def _pick_program(self, program_id: str) -> None:
        self.popup.dismiss()
        self.on_program(program_id)

    def _manage(self) -> None:
        self.popup.dismiss()
        self.on_manage()


class _Says(ThemedLabel):
    """The line under the toggle, as tall as the longer of its two sides' texts."""

    def __init__(self, choice: StartChoice) -> None:
        self._texts = {side: choice.says(side) for side in ("timer", "program")}
        super().__init__(font_size=F.BODY, color=C.TEXT, halign="center", valign="middle", size_hint_y=None)
        text_wraps_at_width(self)
        self.bind(width=self._fit, font_size=self._fit)

    def show(self, side: str) -> None:
        self.text = self._texts[side]

    def _fit(self, *_args) -> None:
        self.height = max(text_height(text, self.font_size, self.width) for text in self._texts.values()) + S.GAP


class _TimerSide(BoxLayout):
    """The presets, the one in force ringed; any other length on the slider, from the last one set."""

    def __init__(self, choice: StartChoice, pick: Callable[[int | None], None]) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self)
        timer = choice.program is None
        self.in_force = choice.minutes if timer else None  # the timer's length, None while there is none
        grid = GridLayout(cols=_COLUMNS, spacing=S.GAP, size_hint_y=None)
        fit_height_to_children(grid)
        rows = -(-len(_PRESETS) // _COLUMNS)  # its height now, for the popup's: its layout gives it a frame later
        grid.height = rows * S.TOUCH + (rows - 1) * S.GAP
        for minutes in _PRESETS:
            on = timer and minutes == choice.minutes
            button = StyledButton(text=format_length(minutes), bg_color=C.BG_CARD, text_color=C.TEXT, bold=on, chosen=on)
            button.bind(on_release=lambda *_a, minutes=minutes: pick(minutes))
            grid.add_widget(button)
        self.row = SliderRow(1, _LONGEST, min(max(choice.last_minutes, 1), _LONGEST), 1)
        line = BoxLayout(size_hint_y=None, spacing=S.GAP)
        name = ThemedLabel(text="Other length", font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_y=None, halign="left")
        fit_height_to_text(name)
        name.bind(height=line.setter("height"))
        line.height = name.height
        shown = ThemedLabel(text=format_length(self.minutes), font_size=F.BODY, bold=True, color=C.TEXT, size_hint_x=None)
        fit_width_to_text(shown)
        self.row.slider.bind(value=lambda *_a: setattr(shown, "text", format_length(self.minutes)))
        line.add_widget(name)
        line.add_widget(shown)
        for widget in (grid, line, self.row):
            self.add_widget(widget)

    @property
    def minutes(self) -> int:
        """The slider's length."""
        return self.row.value


class _ProgramSide(BoxLayout):
    """A row per program, the one Start runs ringed; with none, what a program is. Under them the way to Settings."""

    def __init__(self, choice: StartChoice, pick: Callable[[str], None], manage: Callable[[], None]) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self)
        highest = highest_target(SessionProgram(program["segments"]) for program in choice.programs)
        on = choice.program["id"] if choice.program is not None else None
        for program in choice.programs:
            row = _program_row(program, chosen=program["id"] == on, highest=highest)
            row.bind(on_release=lambda *_a, program_id=program["id"]: pick(program_id))
            self.add_widget(row)
        if not choice.programs:
            none = ThemedLabel(text=f"No programs yet. {WHAT_IT_IS}", font_size=F.BODY, color=C.TEXT_SECONDARY,
                               size_hint_y=None, halign="left", padding=[S.BTN_PAD, 0])  # the link's text under its own
            fit_height_to_text(none)
            self.add_widget(none)
        link = text_button("Manage programs in Settings ›" if choice.programs else "Create one in Settings ›",
                           text_color=C.ACTION, font_size=F.BODY, halign="left")
        link.bind(on_release=lambda *_a: manage())
        self.add_widget(link)


def _program_row(program: dict, *, chosen: bool, highest: int) -> RowButton:
    """The name and the length over the graphic."""
    row = RowButton(orientation="vertical", bg_color=C.BG_CARD, chosen=chosen, spacing=S.GAP_SM,
                    padding=[S.BTN_PAD, S.CARD_PAD, RowButton.TICK_ROOM, S.CARD_PAD])
    line = BoxLayout(size_hint_y=None, spacing=S.GAP)
    name = ThemedLabel(text=program["name"], font_size=F.BODY, bold=chosen, color=C.TEXT, size_hint_y=None, halign="left")
    fit_height_to_text(name)
    name.bind(height=line.setter("height"))
    line.height = name.height
    length = ThemedLabel(text=format_length(program_minutes(program)), font_size=F.SMALL, color=C.TEXT_SECONDARY,
                         size_hint_x=None)
    fit_width_to_text(length)
    line.add_widget(name)
    line.add_widget(length)
    graphic = ProgramGraphic()
    graphic.show(SessionProgram(program["segments"]), highest)
    row.add_widget(line)
    row.add_widget(graphic)
    return row
