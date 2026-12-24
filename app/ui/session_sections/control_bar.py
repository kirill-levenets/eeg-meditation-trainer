"""The Session screen's controls: idle, Start with the duration picker beside it; running, Pause, Stop and Mark; paused,
Resume and Stop."""
from time import monotonic, time

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.session_sections.duration_picker import DurationPicker
from app.ui.theme import C, Icons, S
from app.ui.widgets.styled_button import StyledButton

DOUBLE_TAP_S = 0.3  # Android's own: the longest a double tap's second tap comes after the first


class ControlBar(BoxLayout):
    """The buttons in a row, only those the session's state takes: `show_idle`, `show_running` and `show_paused` put them
    in; a tap is reported through its hook."""

    on_start = Hook()
    on_pause = Hook()  # Pause and Resume
    on_stop = Hook()
    on_mark = Hook()

    def __init__(self) -> None:
        super().__init__(size_hint_y=None, height=S.TOUCH + dp(4), spacing=S.GAP, padding=[S.GAP, 0])
        self.duration = DurationPicker()
        self.start = self._button("Start", Icons.PLAY, "on_start", filled=True)
        self.pause = self._button("Pause", Icons.PAUSE, "on_pause")
        self.resume = self._button("Resume", Icons.PLAY, "on_pause")
        # Not red: it saves the session, and red is for what destroys.
        self.stop = self._button("Stop", Icons.STOP, "on_stop", filled=True)
        self.mark = self._button("Mark", Icons.MAP_MARKER, "on_mark")
        self.show_idle()
        self._changed_at = 0.0  # by monotonic(); the first buttons took no others' place

    def _button(self, text: str, icon: str, hook: str, *, filled: bool = False) -> StyledButton:
        """Filled, the state's one prominent button; else a neutral tint."""
        look = ({"bg_color": C.ACCENT, "bg_pressed": C.ACCENT_DIM} if filled
                else {"bg_color": C.TEXT, "text_color": C.TEXT, "tonal": True})
        button = StyledButton(text=text, icon=icon, **look)
        button.bind(on_release=lambda pressed: self._report(pressed, hook))
        return button

    def _report(self, button: StyledButton, hook: str) -> None:
        if button.parent is not None:  # else the session changed state under the finger, and the button left the bar
            getattr(self, hook)()

    def show_idle(self) -> None:
        self._show(self.start, self.duration.button)

    def show_running(self) -> None:
        self._show(self.pause, self.stop, self.mark)

    def show_paused(self) -> None:
        self._show(self.resume, self.stop)

    def _show(self, *buttons: StyledButton) -> None:
        """Attached or not, never disabled: a disabled widget takes the taps on whatever it overlaps."""
        if self.children[::-1] != list(buttons):
            self._changed_at = monotonic()
            self.clear_widgets()
            for button in buttons:
                self.add_widget(button)

    def on_touch_down(self, touch) -> bool:
        """A tap meant for the buttons before a change presses none that took their place: a double tap's second on Start,
        or one on Pause as the timer ends the session, which the page's ScrollView hands down only as the finger lifts."""
        began = monotonic() - (time() - touch.time_start)  # time_start is the wall clock's, which can be set back
        return began >= self._changed_at + DOUBLE_TAP_S and super().on_touch_down(touch)
