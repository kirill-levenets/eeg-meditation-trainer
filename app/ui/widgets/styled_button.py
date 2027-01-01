"""The app's button: a rounded fill that shifts when pressed, its glyph colour readable on it, an optional icon.
Its box is the touch target; at the touch floor the shape is painted 40 dp tall inside it (Material's 40 in 48)."""

from kivy.animation import Animation
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from app.ui.theme import (
    ICONS_AVAILABLE,
    TEXT_FLOOR,
    C,
    F,
    Icons,
    S,
    ThemedMixin,
    TouchTarget,
    dimmed_fg,
    outline,
    painted_inset,
    readable_fg,
    stroke,
    text_fills_box,
    text_width,
    text_wraps_at_width,
    with_contrast,
)
from app.ui.touch_utils import down_together

_SPARE = dp(1)  # each side's spare beyond the text: a text that just fits wraps on some screens
_ICON_W = dp(26)  # an icon's box beside a text, at the least
_ICON_ROOM = dp(6)  # what the box has over the glyph
BARE = [0, 0, 0, 0]  # a fill that paints nothing: the surface shows through (a text button, a switch's unchosen side)
_SHADOW = ((dp(4), 0.05), (dp(2.5), 0.07), (dp(1), 0.10))  # a floating circle's: each ring's reach and opacity
_TICK_W, _TICK_H, _TICK_IN = dp(10), dp(7), dp(4)  # a chosen option's tick, in its top right corner, clear of its text
_TONAL, _TONAL_DOWN = 0.12, 0.22  # a tonal button's fill: its colour's share over the surface, at rest and pressed


class PressBehavior(ButtonBehavior):
    """One press is one action: Kivy's acts on every finger's lift, and here only on the last one's to land."""

    def on_touch_down(self, touch) -> bool | None:
        if self.collide_point(*touch.pos) and down_together(touch, self.last_touch):
            return True
        return super().on_touch_down(touch)

    def on_touch_up(self, touch) -> bool | None:
        if touch.grab_current is self and touch is not self.last_touch:
            touch.ungrab(self)
            return True
        return super().on_touch_up(touch)


class StyledButton(TouchTarget, ThemedMixin, PressBehavior, BoxLayout):
    """Rounded button with press color shift. Replaces default Kivy Button.

    Usage:
        btn = StyledButton(text="Start", bg_color=C.GO)  # glyph colour: AUTO for the fill
        btn.bind(on_release=callback)
    """
    text = StringProperty("")
    bg_color = ListProperty(list(C.ACTION))
    bg_pressed = ListProperty([0, 0, 0, 0])  # auto-derived if left empty
    text_color = ListProperty(list(C.TEXT))
    font_size = NumericProperty(0)  # F.BODY unless given; its text and icon follow it (_follow_font_size)
    bold = BooleanProperty(True)
    icon = StringProperty("")  # optional left-side icon text
    tonal = BooleanProperty(False)  # its colour at a tint as the fill, the text in the colour: less weight than a fill
    fills_box = BooleanProperty(False)  # painted over its whole box: a row across the screen, such as a fold's heading
    chosen = BooleanProperty(False)  # the option in use among several laid out side by side: ringed, ticked in its corner
    circle = BooleanProperty(False)  # an icon-only button floating over content: round, outlined, with a shadow
    _ring_alpha = NumericProperty(0.0)  # press-ring opacity: snaps on at press, fades on release

    _RING_MAX = 0.9
    _RING_FADE = 0.28  # seconds

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        if "size" not in kwargs:  # Kivy sets a height given beside it after it
            kwargs.setdefault("height", S.TOUCH)
        kwargs.setdefault("bg_color", C.ACTION)
        kwargs.setdefault("font_size", F.BODY)
        padding = kwargs.pop("padding", None)  # fixed sides; by default they fit the text (_fit_padding)
        self._halign = kwargs.pop("halign", "center")
        self._icon_slot = kwargs.pop("icon_slot", False)  # the icon's room kept without one: a glyph that comes and goes
        self._grows = kwargs.pop("grows", False)  # the text wraps and the button is as tall as it, at least `height`
        self._hugs = kwargs.pop("hugs", False)  # as wide as its text (and icon) on one line, at least S.TOUCH
        # AUTO while text_color is None (the default; assign None to return to it): the light or dark glyph with the
        # higher contrast against THIS button's bg, re-picked whenever the bg changes. A palette text_color (C.X)
        # follows the theme through ThemedMixin; any other is fixed. A selected state is a SELECTED fill + AUTO.
        self._auto_text = True
        super().__init__(**kwargs)
        self._apply_role_text()
        self.padding = padding if padding is not None else [S.BTN_PAD, 0]
        self._fits_padding = padding is None and not self._grows  # a wrapping text needs no narrower sides
        self._fit_measure: tuple = ((), 0.0)  # (what was measured, its one-line width)
        self._build_children()


        self.bind(
            text=self._update_label,
            bold=self._update_label,
            text_color=self._paint_glyphs,
            bg_color=self._repaint,
            size=self._redraw,
            pos=self._redraw,
            disabled=self._on_disabled,
            _ring_alpha=self._redraw,
            circle=self._redraw,
            chosen=self._redraw,
            fills_box=self._redraw,
            tonal=self._redraw,
            font_size=self._follow_font_size,
        )
        if self._fits_padding:
            self.bind(width=self._fit_padding, text=self._fit_padding, bold=self._fit_padding, icon=self._fit_padding)
            self._fit_padding()
        if self._hugs:
            self.size_hint_x = None
            self._label.bind(text=self._hug, font_size=self._hug, bold=self._hug)  # read after the button's own
            self.bind(icon=self._hug)
            self._hug()
        self._redraw()
        C.add_listener(self._repaint)

    def _build_children(self) -> None:
        """The text label, with the icon beside it or instead of it (no text)."""
        self._label = Label(text=self.text, color=self.text_color, font_size=self.font_size, bold=self.bold,
                            halign=self._halign, valign="middle")
        if self._grows:
            self._least_height = self.height
            text_wraps_at_width(self._label)
            self._label.bind(texture_size=self._grow)
        else:
            text_fills_box(self._label)
        self._icon_label, self._icon_extra = None, 0.0  # the icon's size over the button's font
        if (self.icon or (self._icon_slot and self.text)) and ICONS_AVAILABLE:
            if not self.text:
                self._icon_extra, layout = dp(6), {"centred": True}
            else:
                self._icon_extra, layout = dp(4), {"centred": False, "size_hint_x": None}
            self._icon_label = self._make_icon_label(**layout)
            self._fit_icon()
            self.add_widget(self._icon_label)
        if self._icon_label is None or self.text:  # an icon-only button shows no text label
            self.add_widget(self._label)

    def _grow(self, _label, texture_size) -> None:
        self.height = max(self._least_height, texture_size[1] + 2 * S.GAP_SM)

    def _make_icon_label(self, centred: bool, **layout) -> Label:
        """The icon glyph _icon_extra above the button's font; a centred one fills its box."""
        label = Label(text=self.icon, font_name="Icons", font_size=self.font_size + self._icon_extra,
                      color=self.text_color, **layout)
        if centred:
            label.halign, label.valign = "center", "middle"
            text_fills_box(label)
        return label

    def _follow_font_size(self, *_args) -> None:
        """The text and icon take the button's font, as a text size change re-applies it."""
        if self._icon_label is not None:  # before the text, whose change measures the width of both
            self._icon_label.font_size = self.font_size + self._icon_extra
            self._fit_icon()
        self._label.font_size = self.font_size
        if self._fits_padding:
            self._fit_padding()

    def _fit_icon(self) -> None:
        """The icon keeps its distance from the text beside it at a larger text size, where its glyph filled a fixed box."""
        if self._icon_label.size_hint_x is None:
            self._icon_label.width = max(_ICON_W, self._icon_label.font_size + _ICON_ROOM)

    def _measures_text(self) -> bool:
        """Whether a text is shown whose width can be read (a markup's tags would count as letters)."""
        return self._label.parent is not None and bool(self._label.text) and not self._label.markup

    def _one_line_width(self) -> float:
        """The width the text (and icon) take on one line at the button's own size, whatever size it is drawn at now
        (_fit_font): measured once per text, icon and size."""
        text_shown = self._measures_text()
        key = (self._label.text, self.icon, self.font_size, self.bold, text_shown, self.spacing)
        if key != self._fit_measure[0]:
            width = 0.0
            if text_shown:
                width += text_width(self._label.text, self.font_size, self.bold)
            if self._icon_label is not None:
                if self._icon_label.size_hint_x is None:
                    width += self._icon_label.width + (self.spacing if text_shown else 0)
                else:  # an icon-only button: the glyph's own width
                    width += text_width(self._icon_label.text, self._icon_label.font_size, font_name="Icons")
            self._fit_measure = (key, width)
        return self._fit_measure[1]

    def _fit_font(self) -> None:
        """At a larger text size the text grows as far as the button holds it on one line: a second one wouldn't fit a
        box at the touch floor."""
        self._label.font_size = self.font_size
        if F.SCALE == 1 or self._grows or self._hugs or not self._measures_text() or self.fits_on_one_line(self.width):
            return
        text = text_width(self._label.text, self.font_size, self.bold)
        room = self.width - 2 * (S.BTN_PAD_NARROW + _SPARE) - (self._one_line_width() - text)
        self._label.font_size = self.font_size * max(1 / F.SCALE, room / text)

    def _fit_padding(self, *_args) -> None:
        """BTN_PAD sides, narrower (to BTN_PAD_NARROW) on a button too narrow for its text on one line, wider on one with an
        icon beside a centred text, so the two stay together in the middle; a row across the screen keeps its icon left."""
        self._fit_font()
        side = (self.width - self._one_line_width()) / 2 - _SPARE
        paired = (self._icon_label is not None and self._measures_text() and self._halign == "center"
                  and not self.fills_box)
        self.padding = [max(S.BTN_PAD_NARROW, side if paired else min(S.BTN_PAD, side)), 0]

    def natural_width(self) -> float:
        """The width that holds its text (and icon) on one line with its full sides (its own, when it was given them)."""
        side = S.BTN_PAD if self._fits_padding else self.padding[0]
        return self._one_line_width() + 2 * (side + _SPARE)

    def _hug(self, *_args) -> None:
        self.width = max(S.TOUCH, self.natural_width())

    def fits_on_one_line(self, width: float) -> bool:
        """Whether a button `width` wide holds its text on one line at its full size, its sides at their narrowest."""
        return width >= self._one_line_width() + 2 * (S.BTN_PAD_NARROW + _SPARE)

    def _ring_rgb(self):
        """Press-ring colour: derived from the SURROUNDING surface (C.TEXT tracks the theme —
        light on dark, dark on light), NOT the button fill, so the ring stays visible on the
        card/app bg it's drawn onto. Same rule as the graph expand glyph."""
        return list(C.TEXT)[:3]

    def set_icon(self, glyph: str) -> None:
        """Swap the icon glyph (a chevron's open/folded state); a button built without an icon font shows none."""
        if self._icon_label is not None:
            self._icon_label.text = glyph  # before `icon`, whose change re-fits the sides to the glyph shown
        self.icon = glyph

    def _repaint(self, *_args) -> None:
        """A fill change (AUTO's glyph colour follows it) or a theme switch (the disabled fill and the press
        ring come from the palette): the glyph colour again, then the drawing."""
        self._apply_role_text()
        self._redraw()

    def __setattr__(self, name, value):
        if name == "text_color":
            self._auto_text = value is None
            if value is None:
                value = readable_fg(self.bg_color)
        super().__setattr__(name, value)

    def _apply_role_text(self):
        """AUTO: resolve the glyph colour against the current bg (-> _update_colors via binding)."""
        if self._auto_text:
            super().__setattr__("text_color", readable_fg(self.bg_color))  # past our __setattr__: stays AUTO

    def _update_label(self, *args):
        self._label.text = self.text
        self._label.bold = self.bold

    def _get_bg(self):
        if self.disabled:
            return C.BG_CARD
        if self.state == "down":
            if self.bg_pressed != [0, 0, 0, 0]:
                return self.bg_pressed
            # Auto-dim: darken by 30%
            return [c * 0.7 for c in self.bg_color[:3]] + [self.bg_color[3]]
        return self.bg_color

    def painted(self) -> tuple[float, float, float, float]:
        """The painted shape (x, y, width, height): 4 dp in from the top and bottom of a box at the touch floor or
        taller, from a circle's sides too; the whole box for a row (fills_box) or a box under the floor."""
        inset = 0 if self.fills_box else painted_inset(self.height)
        side = inset if self.circle else 0
        return self.x + side, self.y + inset, self.width - 2 * side, self.height - 2 * inset

    def _radius(self) -> float:
        _x, _y, width, height = self.painted()
        return min(width, height) / 2 if self.circle else S.RADIUS

    def _redraw(self, *args):
        self.canvas.before.clear()
        x, y, w, h = self.painted()
        radius = self._radius()
        with self.canvas.before:
            if self.circle:
                for spread, alpha in _SHADOW:
                    Color(0, 0, 0, alpha)
                    RoundedRectangle(pos=(x - spread, y - spread - dp(1.5)), size=(w + 2 * spread, h + 2 * spread),
                                     radius=[radius + spread])
            if self.tonal and not self.disabled:
                Color(*self.bg_color[:3], _TONAL_DOWN if self.state == "down" else _TONAL)
            else:
                Color(*self._get_bg())
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[radius])
            if self.circle:
                Color(*C.TEXT_MUTED)
                outline((x, y, w, h), radius, dp(1))
            if self.chosen:
                self._draw_chosen(x, y, w, h)
            # Press ring (issue #33): edge-visible cue that lingers on release. Colour
            # contrasts with the surrounding surface, not the fill (see _ring_rgb).
            if self._ring_alpha > 0 and not self.disabled:
                Color(*self._ring_rgb(), self._ring_alpha)
                outline((x, y, w, h), radius, dp(4))
        self._paint_glyphs()

    def _draw_chosen(self, x: float, y: float, w: float, h: float) -> None:
        """The ring and the tick, in the colour of every choice."""
        Color(*C.SELECTED)
        outline((x, y, w, h), S.RADIUS, dp(2))
        left, top = x + w - _TICK_IN - _TICK_W, y + h - _TICK_IN
        Line(points=[left, top - _TICK_H * 0.55, left + _TICK_W * 0.35, top - _TICK_H, left + _TICK_W, top],
             **stroke(dp(1.8)))

    def _glyph_color(self) -> list[float]:
        """The text colour; on a tonal button, as near it as reads at TEXT_FLOOR on its pressed tint over a card and
        over the screen, the two surfaces a button sits on."""
        if not self.tonal:
            return list(self.text_color)
        rgb = tuple(self.text_color[:3])
        for surface in (C.BG_CARD, C.BG):
            tint = [c * _TONAL_DOWN + s * (1 - _TONAL_DOWN) for c, s in zip(self.bg_color[:3], surface[:3], strict=True)]
            rgb = with_contrast(rgb, tint, TEXT_FLOOR)
        return [*rgb, 1.0]

    def _paint_glyphs(self, *_args) -> None:
        """The one writer of the text and icon colour: the glyph colour, or on a disabled button 60 % of the readable one
        on its grey fill, legible (~4:1) without reading as live; pressed, only the fill dims. A disabled Label draws
        disabled_color, so both are set."""
        fg = dimmed_fg(self._get_bg()) if self.disabled else self._glyph_color()
        for label in self._glyphs():
            label.color = label.disabled_color = fg

    def _glyphs(self) -> list[Label]:
        """The labels drawn in the button's own colour."""
        return [label for label in (self._label, self._icon_label) if label is not None]

    def on_state(self, *args):
        if self.state == "down":
            Animation.cancel_all(self, "_ring_alpha")
            self._ring_alpha = self._RING_MAX  # snap on: visible before the fade
        else:
            Animation(_ring_alpha=0.0, duration=self._RING_FADE, t="out_quad").start(self)
        self._redraw()

    def _on_disabled(self, *args):
        # Disabling a pressed button gives no release event, so clear the ring here — else
        # re-enabling later repaints a stuck full-opacity ring.
        if self.disabled:
            Animation.cancel_all(self, "_ring_alpha")
            self._ring_alpha = 0.0
        self._redraw()


class RowButton(StyledButton):
    """A button that holds what is laid out in it (several texts, a drawing) in place of one text, and is tapped as a
    whole: a card, a list's row. As tall as that is unless its layout gives it a height; the labels given to `tint`
    take the button's own colour, any other keeps its role."""

    TICK_ROOM = _TICK_IN + _TICK_W + S.GAP_SM  # what a row that can be `chosen` leaves free at its right for the tick

    def __init__(self, **kwargs) -> None:
        self._tinted: list[Label] = []
        fits = "height" not in kwargs and "size_hint_y" not in kwargs
        kwargs.setdefault("padding", [S.BTN_PAD, S.CARD_PAD])
        super().__init__(**kwargs)
        self.remove_widget(self._label)
        if fits:
            self.bind(minimum_height=lambda *_a: setattr(self, "height", max(S.TOUCH, self.minimum_height)))

    def tint(self, *labels: Label) -> None:
        self._tinted += labels
        self._paint_glyphs()

    def _glyphs(self) -> list[Label]:
        return self._tinted


def text_button(text: str, **kwargs) -> StyledButton:
    """A low-emphasis action: its text (and icon) alone, no shape until pressed; a view's secondary actions."""
    kwargs.setdefault("bg_color", BARE)
    kwargs.setdefault("text_color", C.TEXT_SECONDARY)
    kwargs.setdefault("font_size", F.SMALL)
    kwargs.setdefault("bold", False)
    return StyledButton(text=text, **kwargs)


def delete_button(**kwargs) -> StyledButton:
    """A row's delete: the bin on a tonal danger fill, one look wherever a row shows one. History's, out of sight until
    its row is swiped, says Delete on the danger fill."""
    kwargs.setdefault("size_hint_x", None)
    kwargs.setdefault("width", S.TOUCH)
    return StyledButton(text="" if ICONS_AVAILABLE else "X", icon=Icons.DELETE, bg_color=C.DESTROY, text_color=C.DESTROY,
                        tonal=True, bold=False, font_size=F.SMALL, **kwargs)


def pick_row(text: str, mark: str = "", **kwargs) -> StyledButton:
    """A row of a list to pick from, `mark` (Icons.CHECK) on what is picked: the mark's room is always kept, so one that
    comes or goes moves no text; a text that wraps grows the row."""
    return StyledButton(text=text, icon=mark, icon_slot=True, halign="left", grows=True, font_size=F.SMALL,
                        bg_color=C.BG_CARD, text_color=C.TEXT, bold=False, **kwargs)


def rename_button(**kwargs) -> StyledButton:
    """The pencil that opens a name's inline editor (RenameRow), one look wherever a name can be changed."""
    kwargs.setdefault("size_hint_x", None)
    kwargs.setdefault("width", S.TOUCH)
    return StyledButton(text="", icon=Icons.PENCIL, bg_color=C.ACTION, text_color=C.ACTION, tonal=True, bold=False,
                        font_size=F.SMALL, **kwargs)


def neutral_button(text: str, **kwargs) -> StyledButton:
    """An action beside a view's prominent one (Pause beside Stop), or one of several alike (Select mode's): a grey
    tint, no colour of its own."""
    return StyledButton(text=text, bg_color=C.TEXT, text_color=C.TEXT, tonal=True, **kwargs)


def danger_button(text: str, icon: str = "", **kwargs) -> StyledButton:
    """A destructive action on a page or a card (Delete session, Restore): the danger colour on the quiet fill, so it
    never reads as the view's main action. Its confirmation's button takes the danger fill."""
    kwargs.setdefault("bg_color", C.BG_CARD)
    kwargs.setdefault("text_color", C.DESTROY)
    return StyledButton(text=text, icon=icon, **kwargs)


def cancel_button(text: str = "Cancel", **kwargs) -> StyledButton:
    """A modal's dismiss button (Cancel / Close): one neutral look in every popup, never mistaken for its action."""
    kwargs.setdefault("bg_color", C.BG_CARD)
    kwargs.setdefault("text_color", C.TEXT_SECONDARY)
    return StyledButton(text=text, **kwargs)
