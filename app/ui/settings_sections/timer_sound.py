"""Settings → Audio's session end sound: what a timer's or a program's end plays."""
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.settings_sections.common import open_sound_picker, source_label
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_text
from app.ui.widgets.styled_button import StyledButton

_TIMER_SOUND_OPTIONS: tuple[tuple[str, str], ...] = (("Default bell", ""), ("Custom file...", "custom"))


def _timer_sound_label(path: str) -> str:
    return source_label("custom", path) if path else "Default bell"


class TimerSound:
    """Builds the end sound into `section`: a button naming it (the default bell or a file), and Test, which
    plays it until it ends or is tapped again. A pick and the Test taps are reported through its hooks."""

    on_change = Hook()  # (the file's path; "" for the default bell)
    on_test = Hook()
    on_stop = Hook()

    def __init__(self, section) -> None:
        self.path = ""  # the default bell
        self._testing = False
        label = ThemedLabel(text="Session end sound (timer or program):", font_size=F.SMALL, color=C.TEXT_SECONDARY,
                            size_hint_y=None, halign="left")
        fit_height_to_text(label)
        section.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self.button = StyledButton(text=_timer_sound_label(self.path), font_size=F.SMALL, bg_color=C.BG_CARD,
                                   text_color=C.TEXT, size_hint_x=0.75)
        self.button.bind(on_release=lambda *_a: open_sound_picker("Session end sound", _TIMER_SOUND_OPTIONS,
                                                                  "custom" if self.path else "",
                                                                  lambda _source, path: self._apply(path)))
        # Test doubles as Stop: a long custom file would otherwise play on with nothing to interrupt it.
        self.test_button = StyledButton(text="Test", font_size=F.SMALL, bg_color=C.ACTION_DIM, size_hint_x=0.25)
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
