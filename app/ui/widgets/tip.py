"""A tip: a bubble whose tail touches the control it tells of, and the layer that keeps it there over a scrolling page."""
from collections.abc import Callable

from kivy.graphics import RoundedRectangle, Triangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.theme import C, F, S, ThemedColor, fit_height_to_children, wrapped_label
from app.ui.widgets.styled_button import text_button

Rect = tuple[float, float, float, float]  # x, y, width, height

_WIDEST = dp(320)
TAIL_H, TAIL_HALF = dp(8), dp(9)


def bubble_place(target: Rect, size: tuple[float, float], area: Rect) -> tuple[float, float, float, bool]:
    """(x, y, the tail's x, whether it stands above): the bubble centred on the target, over it when `area` has the room
    there, under it when only that side has, else on the roomier side, and always inside `area`."""
    (x, y, w, h), (width, height), (left, bottom, area_w, area_h) = target, size, area
    room_above, room_below = bottom + area_h - (y + h) - TAIL_H, y - bottom - TAIL_H
    above = room_above >= height or (room_below < height and room_above >= room_below)
    at_y = y + h + TAIL_H if above else y - TAIL_H - height
    at_x = min(max(x + w / 2 - width / 2, left), left + area_w - width)
    inset = S.RADIUS + TAIL_HALF  # the tail never leaves the straight part of the edge
    tail_x = min(max(x + w / 2, at_x + inset), at_x + width - inset)
    return at_x, min(max(at_y, bottom), bottom + area_h - height), tail_x, above


def _is_in(widget, holder) -> bool:
    """`widget` is somewhere under `holder`: one taken off the page (a button of another state, a fullscreen graph) isn't."""
    while widget is not holder and widget.parent not in (None, widget):  # the window is its own parent
        widget = widget.parent
    return widget is holder


class TipBubble(BoxLayout):
    """The text over its buttons, dark on a light theme and light on a dark one, so it reads as laid over the screen and
    not as a card of it."""

    def __init__(self, text: str, **on_press: Callable[[], None]) -> None:
        """`on_press`: each button's handler by its text, an underscore for a space."""
        pad = S.GAP * 1.5
        super().__init__(orientation="vertical", size_hint=(None, None), width=_WIDEST,
                         padding=[pad, pad, pad, 0 if on_press else pad])  # the buttons' own box is the room under them
        fit_height_to_children(self)
        self._target: Rect = (0, 0, 0, 0)
        self._area: Rect = (0, 0, _WIDEST, _WIDEST)
        with self.canvas.before:
            ThemedColor(C.TEXT)
            self._fill = RoundedRectangle(radius=[S.RADIUS])
            self._tail = Triangle()
        self.label = wrapped_label(text=text, font_size=F.BODY, color=C.BG)
        self.add_widget(self.label)
        if on_press:
            row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
            row.add_widget(Widget())
            for name, handler in on_press.items():
                button = text_button(name.replace("_", " "), text_color=C.BG, font_size=F.BODY, bold=True, hugs=True,
                                     size_hint_x=None)
                button.bind(on_release=lambda _b, handler=handler: handler())
                row.add_widget(button)
            self.add_widget(row)
        self.bind(size=self._place)

    def point_at(self, target: Rect, area: Rect) -> None:
        """The tail at `target`, the bubble inside `area`, both in its parent's coordinates."""
        if (target, area) != (self._target, self._area):
            self._target, self._area = target, area
            self.width = min(_WIDEST, area[2])
            self._place()

    def _place(self, *_args) -> None:
        x, y, tail_x, above = bubble_place(self._target, self.size, self._area)
        self.pos = x, y
        self._fill.pos, self._fill.size = self.pos, self.size
        base = y if above else self.top
        tip = base - TAIL_H if above else base + TAIL_H
        self._tail.points = [tail_x - TAIL_HALF, base, tail_x + TAIL_HALF, base, tail_x, tip]

    def on_touch_down(self, touch) -> bool:
        """A tap on it never reaches what it covers."""
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)


class TipLayer:
    """The page's one bubble, right over the page and under its cards: attached while its target is in view."""

    def __init__(self, host, scroll) -> None:
        self._host = host  # the FloatLayout that holds the page and what is laid over it
        self._scroll = scroll  # the page's scroller: what it hides is out of view
        self.bubble: TipBubble | None = None

    def put(self, bubble: TipBubble | None, widget: Widget | None = None, part: Rect | None = None) -> None:
        """`bubble` at `widget`, or at `part` of it in its own coordinates; none at one out of view."""
        target = self._in_view(widget, part) if bubble is not None else None
        if self.bubble is not None and (target is None or bubble is not self.bubble):
            self._host.remove_widget(self.bubble)
            self.bubble = None
        if target is None:
            return
        host = self._host
        bubble.point_at(target, (host.x + S.GAP, host.y + S.GAP, host.width - 2 * S.GAP, host.height - 2 * S.GAP))
        if self.bubble is None:
            host.add_widget(bubble, index=len(host.children) - 1)  # over the page
            self.bubble = bubble

    def _in_view(self, widget, part: Rect | None) -> Rect | None:
        """The target in the host's coordinates, None unless it is on the page and all of it shows."""
        if not _is_in(widget, self._scroll):
            return None
        x, y, width, height = part or (*widget.pos, *widget.size)
        x, y = widget.to_window(x, y)
        _left, bottom = self._scroll.to_window(*self._scroll.pos)
        if y < bottom - 1 or y + height > bottom + self._scroll.height + 1:
            return None
        return (*self._host.to_widget(x, y), width, height)
