"""A session detail's labels (#161): a chip per label the session carries and a "+ Label" chip, each opening the
label list."""
from kivy.uix.stacklayout import StackLayout

from app.ui.hooks import Hook
from app.ui.theme import C, F, S, fit_to_width, text_width
from app.ui.widgets.styled_button import StyledButton

_CHIP_H = 28  # dp its text needs at the normal text size (F.box); a chip is at least S.TOUCH


class LabelChips(StackLayout):
    """The chips, wrapping onto more lines as they need, laid out again at a text size change."""

    on_edit = Hook()  # a chip tapped: the session's labels to change

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("orientation", "lr-tb")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("spacing", S.GAP)  # a finger's room between chips (ui-design.md, rule 3)
        super().__init__(**kwargs)
        self.bind(minimum_height=self.setter("height"), width=self._render)  # a chip is never wider than the row
        self.names: list[str] = []
        F.add_listener(self._render)
        self._render()

    def show(self, names: list[str]) -> None:
        self.names = list(names)
        self._render()

    def _render(self, *_a) -> None:
        self.clear_widgets()
        for name in self.names:
            self.add_widget(self._chip(name, outline=False))
        self.add_widget(self._chip("+ Label", outline=True))

    def _chip(self, text: str, outline: bool) -> StyledButton:
        font = F.SMALL
        text = fit_to_width(text, font, max(self.width - 2 * S.BTN_PAD, 0), bold=outline)
        chip = StyledButton(text=text, font_size=font, bg_color=C.PRIMARY if outline else C.PRIMARY_DIM,
                            text_color=C.PRIMARY if outline else None, outline=outline, bold=outline,
                            size_hint=(None, None), height=max(F.box(_CHIP_H), S.TOUCH))
        chip.width = text_width(text, chip.font_size, bold=outline) + 2 * S.BTN_PAD
        chip.bind(on_release=lambda *_a: self.on_edit())
        return chip
