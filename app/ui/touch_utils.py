"""Touch hit-testing helpers.

Kivy's automatic nested touch dispatch through ScrollViews / custom containers
is unreliable, so this app routes touches manually and hit-tests sub-regions
(History session rows, the graph expand glyph, ...).

Coordinate frame matters: a ScrollView translates its canvas, so its children's
x/y are content coordinates. Compare in WINDOW coordinates — the touch's window
position (`widget.to_window(*touch.pos)` with `touch.pos` in that widget's parent
frame; `touch.sx/sy` ignore the app's screen rotation) against the target's
rendered window rect (`widget.to_window(...)`). See
`touch_in_window_rect` (a graph's glyphs) and `GraphAwareScrollView._graph_under_touch`.
`point_in_rect` is the shared rect test used on both sides, `window_rect` a rect as rendered.
"""
from time import time

from kivy.base import EventLoop


def point_in_rect(px: float, py: float, rect) -> bool:
    """True if (px, py) lies within rect (x, y, w, h). A None rect is never hit."""
    if rect is None:
        return False
    x, y, w, h = rect
    return x <= px <= x + w and y <= py <= y + h


# touch.ud key: the GraphAwareScrollView that handed this touch to a graph, which hands a vertical swipe back to it.
ROUTED_BY = "graph_aware_scroll_view"


def window_rect(widget, rect=None) -> tuple[float, float, float, float]:
    """`rect` (x, y, w, h) in the widget's frame, the widget's own by default, as rendered in window coordinates."""
    x, y, w, h = rect if rect is not None else (widget.x, widget.y, widget.width, widget.height)
    x0, y0 = widget.to_window(x, y)
    x1, y1 = widget.to_window(x + w, y + h)
    return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)


def touch_in_window_rect(widget, touch, rect) -> bool:
    """True if `touch` (in the widget's parent frame) falls in the widget's `rect`, compared in window coordinates,
    the one frame not ambiguous under GraphAwareScrollView's forwarding; touch.sx/sy ignore Rotate Screen."""
    if rect is None:
        return False
    return point_in_rect(*widget.to_window(*touch.pos), window_rect(widget, rect))


def down_together(touch, last) -> bool:
    """Whether `touch` was down while `last`, a finger lifted since, still was: one press, though a ScrollView hands a
    finger to its controls only as it lifts when another rests there, and may hand over one lift twice. A lift still
    ahead of now is from before the clock was set back: it says nothing of a touch since."""
    return last is not None and touch.time_start < last.time_end <= time()


def part_of_press(touch, last) -> bool:
    """down_together for a control that acts on the press: `last` pressed it, and may be on it still."""
    return last in EventLoop.touches or down_together(touch, last)
