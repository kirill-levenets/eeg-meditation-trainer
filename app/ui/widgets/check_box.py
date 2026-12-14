"""An option's on/off control, drawn from the theme: a switch on its own, a radio button in a group."""

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.checkbox import CheckBox

from app.ui.theme import C, ThemedColor, TouchTarget, readable_fg

TRACK_W, TRACK_H = 36, 20  # dp: a switch's track
RING = 20  # dp: a radio button's ring
STROKE = 2  # dp
DISABLED_ALPHA = 0.4


class ThemedCheckBox(TouchTarget, CheckBox):
    """Kivy's CheckBox, its behaviour kept (active, group), drawn in the palette's roles instead of Kivy's images, which
    vanish on a light card. An option on its own is a switch, Android's control: an outlined track with its knob at
    the left when off, a PRIMARY track with its knob at the right when on. In a group it is a radio button: a ring,
    PRIMARY with a dot when chosen."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, active=self._redraw, disabled=self._redraw, group=self._redraw)
        C.add_listener(self._redraw)
        self._redraw()

    def _redraw(self, *_args) -> None:
        self.canvas.clear()  # Kivy's images too, which its style rule drew
        with self.canvas:
            if self.group:
                self._draw_radio()
            else:
                self._draw_switch()

    def _alpha(self) -> float | None:
        return DISABLED_ALPHA if self.disabled else None

    def _draw_switch(self) -> None:
        w, h = dp(TRACK_W), dp(TRACK_H)
        x, y = self.center_x - w / 2, self.center_y - h / 2
        knob = h - 2 * dp(STROKE) - (0 if self.active else dp(4))
        if self.active:
            ThemedColor(C.PRIMARY, alpha=self._alpha())
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[h / 2])
            Color(*readable_fg(C.PRIMARY)[:3], self._alpha() or 1.0)
            Ellipse(pos=(x + w - h / 2 - knob / 2, self.center_y - knob / 2), size=(knob, knob))
        else:
            ThemedColor(C.TEXT_SECONDARY, alpha=self._alpha())
            Line(rounded_rectangle=(x, y, w, h, h / 2), width=dp(STROKE) / 2)
            Ellipse(pos=(x + h / 2 - knob / 2, self.center_y - knob / 2), size=(knob, knob))

    def _draw_radio(self) -> None:
        ring = dp(RING)
        ThemedColor(C.PRIMARY if self.active else C.TEXT_SECONDARY, alpha=self._alpha())
        Line(circle=(self.center_x, self.center_y, ring / 2 - dp(STROKE) / 2), width=dp(STROKE) / 2)
        if self.active:
            dot = ring / 2
            Ellipse(pos=(self.center_x - dot / 2, self.center_y - dot / 2), size=(dot, dot))
