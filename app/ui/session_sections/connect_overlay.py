"""The Session screen's connection overlay: the headset's connect or scan status over Cancel; once it failed, Retry, and a
demo session where no headset was found."""
from app.ui.theme import C, S
from app.ui.widgets.loading_overlay import LoadingOverlay
from app.ui.widgets.styled_button import StyledButton, cancel_button, neutral_button


class ConnectOverlay(LoadingOverlay):
    """The loading overlay with Cancel; a failure stops the dots, adds Retry and makes Cancel a Close."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.cancel_btn = cancel_button(size_hint=(0.4, None), pos_hint={"center_x": 0.5})
        self._panel.add_widget(self.cancel_btn)
        # These two are attached only on failure (show_retry): a hidden one left a blank slot in the card.
        self.demo_btn = neutral_button("Try a demo session", size_hint=(0.8, None), height=S.TOUCH,
                                       pos_hint={"center_x": 0.5})
        self.retry_btn = StyledButton(text="Retry", size_hint=(0.4, None), height=S.TOUCH,
                                      pos_hint={"center_x": 0.5}, bg_color=C.GO, bg_pressed=C.GO_DIM)

    def show(self, text: str = "Connecting...") -> None:
        """At once: a delayed one would take taps on its unpainted Cancel."""
        self._attach()
        self.cancel_btn.text = "Cancel"
        super().show(text)

    def show_retry(self, text: str, demo: bool = False) -> None:
        """The failure's message, with Retry and Close, and with `demo` a demo session to run instead."""
        self._status.text = text
        self._attach(*([self.demo_btn] if demo else []), self.retry_btn)
        self.cancel_btn.text = "Close"
        self._cancel_events()
        self._dots.text = ""

    def _attach(self, *buttons) -> None:
        """Just these of Retry and the demo in the card, in this order."""
        for button in (self.demo_btn, self.retry_btn):
            if button.parent is not None:
                self._panel.remove_widget(button)
        for button in buttons:
            self._panel.add_widget(button)
