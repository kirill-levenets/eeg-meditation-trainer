"""Settings → Timer / Program: Simple or Program mode, the program editor in Program mode, and the timer's end sound,
which either mode plays."""
from collections.abc import Callable

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.logger import logger
from app.ui.hooks import Hook
from app.ui.settings_sections.common import open_sound_picker, source_label
from app.ui.settings_sections.program_editor import ProgramEditor
from app.ui.theme import (
    C,
    F,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
    text_fills_box,
)
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.styled_button import StyledButton

_TIMER_SOUND_OPTIONS: tuple[tuple[str, str], ...] = (("Default bell", ""), ("Custom file...", "custom"))


class TimerSection:
    """Builds the mode into `section` with what it runs: Program's editor (`editor`), or where a simple session's length
    is set. A pick of the mode is reported through its hook."""

    on_mode = Hook()

    def __init__(self, section, *, saved_formulas: Callable[[], list[dict]]) -> None:
        self.editor = ProgramEditor(saved_formulas)
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        row.add_widget(ThemedLabel(text="Mode:", font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_x=0.25,
                                   halign="left", valign="middle"))
        self._mode_toggle = ChoiceToggle([("simple", "Simple"), ("program", "Program")], "simple", self._on_mode_chosen,
                                         button={"font_size": F.SMALL}, size_hint_x=0.75)
        row.add_widget(self._mode_toggle)
        section.add_widget(row)
        # Holds the mode's controls alone: the other mode's are detached, since a hidden box's children would still
        # overflow it and take taps meant for the controls around it.
        self._mode_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP_SM)
        fit_height_to_children(self._mode_box)
        section.add_widget(self._mode_box)
        self._simple = self._simple_note()
        self.show_mode("simple")

    @staticmethod
    def _simple_note() -> ThemedLabel:
        note = ThemedLabel(text="Set a simple session's length beside Start, on the Session screen.", font_size=F.SMALL,
                           color=C.TEXT_SECONDARY, size_hint_y=None, halign="left")
        fit_height_to_text(note)
        return note

    def show_mode(self, mode: str) -> None:
        """The mode on its toggle, with its controls (nothing reported)."""
        mode = "program" if mode == "program" else "simple"
        self._mode_toggle.show(mode)
        self._mode_box.clear_widgets()
        self._mode_box.add_widget(self.editor.box if mode == "program" else self._simple)

    def _on_mode_chosen(self, mode: str) -> None:
        logger.info(f"Timer mode -> {mode}")
        self.show_mode(mode)
        self.on_mode(mode)


def _timer_sound_label(path: str) -> str:
    return source_label("custom", path) if path else "Default bell"


class TimerSound:
    """Builds the timer's end sound into `section`: a button naming it (the default bell or a file), and Test, which
    plays it until it ends or is tapped again. A pick and the Test taps are reported through its hooks."""

    on_change = Hook()  # (the file's path; "" for the default bell)
    on_test = Hook()
    on_stop = Hook()

    def __init__(self, section) -> None:
        self.path = ""  # the default bell
        self._testing = False
        label = ThemedLabel(text="Timer End Sound (optional)", font_size=F.SMALL, color=C.TEXT_SECONDARY,
                            size_hint_y=None, height=dp(20), halign="left")
        text_fills_box(label)
        section.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self.button = StyledButton(text=_timer_sound_label(self.path), font_size=F.SMALL, bg_color=C.BG_CARD,
                                   text_color=C.TEXT, size_hint_x=0.75)
        self.button.bind(on_release=lambda *_a: open_sound_picker("Timer end sound", _TIMER_SOUND_OPTIONS,
                                                                  "custom" if self.path else "",
                                                                  lambda _source, path: self._apply(path)))
        # Test doubles as Stop: a long custom file would otherwise play on with nothing to interrupt it.
        self.test_button = StyledButton(text="Test", font_size=F.SMALL, bg_color=C.PRIMARY_DIM, size_hint_x=0.25)
        self.test_button.bind(on_release=self._on_test_pressed)
        row.add_widget(self.button)
        row.add_widget(self.test_button)
        section.add_widget(row)

    def show(self, path: str) -> None:
        """A loaded sound, on the button (nothing reported)."""
        self.path = path or ""
        self.button.text = _timer_sound_label(self.path)

    def _apply(self, path: str) -> None:
        """The picker's choice ("" for the default bell), shown and reported."""
        self.show(path)
        self.on_change(self.path)

    def _on_test_pressed(self, *_args) -> None:
        if self._testing:
            self.on_stop()
            self.test_ended()
        else:
            self.on_test()
            self._testing = True
            self.test_button.text = "Stop"

    def test_ended(self) -> None:
        """The test sound stopped or played to its end: the button reads Test again."""
        self._testing = False
        self.test_button.text = "Test"
