"""A switch whose every position reads as what it shows: one button per choice on one track, the chosen one filled."""

from collections.abc import Callable, Hashable
from typing import Any

from kivy.graphics import RoundedRectangle
from kivy.uix.boxlayout import BoxLayout

from app.ui.theme import C, S, ThemedColor, painted_inset
from app.ui.widgets.styled_button import BARE, StyledButton


class ChoiceToggle(BoxLayout):
    """One button per choice, all shown side by side on a tinted track, touching (options of one choice, ui-design.md
    rule 3): the chosen one filled and bold, the others bare and regular. A tap on another choice shows it and calls
    on_choose(key); `show` marks a choice made elsewhere (a loaded profile) without the call."""

    _TRACK_ALPHA = 0.12  # the track: the muted text's colour at this share over the surface

    def __init__(self, choices: list[tuple[Hashable, str]], chosen: Hashable, on_choose: Callable[[Any], None], *,
                 button: dict, **layout) -> None:
        super().__init__(spacing=0, **layout)
        self._on_choose = on_choose
        with self.canvas.before:
            ThemedColor(C.TEXT_SECONDARY, alpha=self._TRACK_ALPHA)
            self._track = RoundedRectangle(radius=[S.RADIUS])
        self.buttons: dict[Hashable, StyledButton] = {}
        for key, text in choices:
            btn = StyledButton(text=text, **button)
            btn.bind(on_release=lambda _btn, k=key: self._choose(k))
            self.buttons[key] = btn
            self.add_widget(btn)
        self.show(chosen)
        self.bind(pos=self._place_track, size=self._place_track)
        self._place_track()

    def _place_track(self, *_args) -> None:
        """Under the buttons' painted shapes: as tall as they are painted, as wide as the toggle."""
        inset = painted_inset(self.height)
        self._track.pos, self._track.size = (self.x, self.y + inset), (self.width, self.height - 2 * inset)

    def show(self, key: Hashable) -> None:
        self.chosen = key
        for k, btn in self.buttons.items():
            on = k == key
            btn.bg_color = C.SELECTED if on else BARE
            btn.text_color = None if on else C.TEXT  # None: the glyph colour that reads on the fill; TEXT reads on the track
            btn.bold = on

    def _choose(self, key: Hashable) -> None:
        if key == self.chosen:
            return
        self.show(key)
        self._on_choose(key)
