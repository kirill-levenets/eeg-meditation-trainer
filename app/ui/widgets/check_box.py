"""An option's on/off control, drawn from the theme: a switch on its own, a radio button in a group."""

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.checkbox import CheckBox

from app.ui.theme import C, ThemedColor, TouchTarget, outline, readable_fg, stroke
from app.ui.touch_utils import part_of_press

TRACK_W, TRACK_H = 36, 20  # dp: a switch's track
RING = 20  # dp: a radio button's ring
STROKE = 2  # dp
DISABLED_ALPHA = 0.4


class ThemedCheckBox(TouchTarget, CheckBox):
    """Kivy's CheckBox, its behaviour kept (active, group), drawn in the palette's roles instead of Kivy's images, which
    vanish on a light card. An option on its own is a switch, Android's control: an outlined track with its knob at
    the left when off, a SELECTED track with its knob at the right when on. In a group it is a radio button: a ring,
    SELECTED with a dot when chosen."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, active=self._redraw, disabled=self._redraw, group=self._redraw)
        C.add_listener(self._redraw)
        self._redraw()

    def on_touch_down(self, touch) -> bool | None:
        """It changes on the press, so a finger that lands while another is on it does nothing: it would change it back."""
        if self.collide_point(*touch.pos) and part_of_press(touch, self.last_touch):
            return True
        return super().on_touch_down(touch)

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
            ThemedColor(C.SELECTED, alpha=self._alpha())
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[h / 2])
            Color(*readable_fg(C.SELECTED)[:3], self._alpha() or 1.0)
            Ellipse(pos=(x + w - h / 2 - knob / 2, self.center_y - knob / 2), size=(knob, knob))
        else:
            ThemedColor(C.TEXT_SECONDARY, alpha=self._alpha())
            outline((x, y, w, h), h / 2, dp(STROKE))
            Ellipse(pos=(x + h / 2 - knob / 2, self.center_y - knob / 2), size=(knob, knob))

    def _draw_radio(self) -> None:
        ring = dp(RING)
        ThemedColor(C.SELECTED if self.active else C.TEXT_SECONDARY, alpha=self._alpha())
        Line(circle=(self.center_x, self.center_y, ring / 2 - dp(STROKE) / 2), **stroke(dp(STROKE)))
        if self.active:
            dot = ring / 2
            Ellipse(pos=(self.center_x - dot / 2, self.center_y - dot / 2), size=(dot, dot))
