"""A list whose rows a finger slides aside (#210): dragged left, a row uncovers the button at its right end, one row at
a time."""
import math

from kivy.animation import Animation
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.recycleview import RecycleView
from kivy.uix.widget import Widget

from app.ui.theme import S
from app.ui.touch_utils import point_in_rect, window_rect
from app.ui.widgets.scroll_jump import StableScrollView, rest_at
from app.ui.widgets.styled_button import StyledButton

_SLIDE_S = 0.15  # a row let go slides to where it rests (arbitrary: brief)
_STILL = dp(2)  # the list has scrolled past this: a resting scroll effect rounds its place to a whole pixel


class SwipeRow(Widget):
    """A row of a SwipeListView: its `front`, over the whole row, slides left off `under`, the button at its right end,
    which is attached only while the front is off it. Subclasses make that button (`make_under`)."""

    slide = NumericProperty(0.0)  # how far the front is to the left

    def __init__(self, front: Widget, **kwargs) -> None:
        super().__init__(**kwargs)
        self.key = None  # what it shows now: the list reuses its rows
        self._front, self._under = front, None
        front.size_hint = (None, None)
        self.add_widget(front)
        self.bind(pos=self._place, size=self._place, slide=self._place)

    def make_under(self) -> StyledButton:
        raise NotImplementedError

    @property
    def under(self) -> StyledButton:
        """Built at the row's first swipe: most rows never have one."""
        if self._under is None:
            self._under = self.make_under()
        return self._under

    @property
    def reach(self) -> float:
        """How far the front slides to uncover the button, a finger's room between the two."""
        return self.under.width + S.GAP

    def slide_to(self, slide: float, at_once: bool = False) -> None:
        Animation.cancel_all(self, "slide")
        if at_once:
            self.slide = slide
        else:
            Animation(slide=slide, d=_SLIDE_S, t="out_quad").start(self)

    def _place(self, *_args) -> None:
        self._front.size, self._front.pos = self.size, (self.x - self.slide, self.y)
        if self.slide > 0:
            if self.under.parent is None:
                self.add_widget(self.under, index=len(self.children))  # drawn first: the front covers it
            self.under.height = self.height
            self.under.pos = (self.right - self.under.width, self.y)
        elif self._under is not None:
            self.remove_widget(self._under)


class SwipeListView(StableScrollView, RecycleView):
    """A RecycleView of SwipeRows. A row acts as the finger lifts, so one that rested on it first can still scroll the
    list or slide the row; a finger gone further across than along slides the row it came down on, until it lifts."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.swipes = True  # whether a row may be slid aside
        self.swiped = None  # the key of the row slid aside, or sliding under a finger
        self._finger = None  # the touch that went sideways, until it lifts
        self._grip = 0.0  # where that finger's x has the row at rest
        self._scrolled_to = 0.0  # where the list was as the row was taken
        self.bind(scroll_y=self._close_when_scrolled)
        Window.bind(on_touch_down=self._close_unless_on_it)  # the whole app's: the bottom tabs' too

    def close(self, at_once: bool = False) -> None:
        """The row slid aside back in place, from under a finger too."""
        row, self.swiped = self.row(self.swiped), None
        if row is not None:
            row.slide_to(0, at_once)

    def _close_unless_on_it(self, _window, touch) -> None:
        """A finger has come down: anywhere but on the row slid aside closes it, and then does what it does there."""
        row = self.row(self.swiped)
        if row is not None and not all(point_in_rect(*touch.pos, window_rect(widget)) for widget in (self, row)):
            self.close()

    def row(self, key) -> SwipeRow | None:
        """The row on screen that shows `key`."""
        return next((row for row in self._rows() if row.key == key), None) if key is not None else None

    def _rows(self) -> list[SwipeRow]:
        return [row for row in self.layout_manager.children if isinstance(row, SwipeRow)]

    def _from_top(self) -> float:
        return (1 - self.scroll_y) * (self.viewport_size[1] - self.height)

    def _close_when_scrolled(self, *_args) -> None:
        if self.swiped is not None and abs(self._from_top() - self._scrolled_to) > _STILL:
            self.close()

    # ── A finger on the list ──

    def _change_touch_mode(self, *_args) -> None:
        """Kivy's, which hands a finger that rests for scroll_timeout to the rows, a press: theirs is the lift."""

    def on_scroll_start(self, touch, check_children: bool = True) -> bool | None:
        if self.collide_point(*touch.pos) and not touch.is_mouse_scrolling:
            self._touch = None  # the last finger to land has the list: Kivy would hand it to the row under it at once
        return super().on_scroll_start(touch, check_children)

    def on_scroll_move(self, touch) -> bool | None:
        state = touch.ud.get(self._get_uid())
        if state is None or state["mode"] != "unknown":
            return super().on_scroll_move(touch)
        across, along = abs(touch.x - touch.ox), abs(touch.y - touch.oy)
        if max(across, along) <= self.scroll_distance:
            return True  # a tap so far
        if across > along:
            self._take(touch)
            return True
        state["mode"] = "scroll"
        return super().on_scroll_move(touch)

    def _take(self, touch) -> None:
        """The finger is the row's from here, or nobody's where no row may slide: neither a scroll nor a tap."""
        self._touch = None  # as Kivy lets go of a finger it hands over
        fits = self.viewport_size[1] <= self.height  # its one place of rest is the top, wherever it was pulled to
        rest_at(self, 1.0 if fits else min(max(self.scroll_y, 0.0), 1.0))  # bouncing on is a scroll: it closes the row
        self.effect_y.cancel()
        place = self.to_local(touch.ox, touch.oy)
        row = next((row for row in self._rows() if row.collide_point(*place)), None) if self.swipes else None
        self._finger = touch
        if row is not None:
            self.swiped, self._scrolled_to = row.key, self._from_top()
            self._grip = touch.ox + math.copysign(self.scroll_distance, touch.x - touch.ox) + row.slide

    def on_touch_move(self, touch) -> bool | None:
        if touch is not self._finger:
            return super().on_touch_move(touch)
        row = self.row(self.swiped)
        if touch.grab_current is self and row is not None:
            row.slide = min(max(self._grip - touch.x, 0.0), row.reach)
        return True

    def on_touch_up(self, touch) -> bool | None:
        if touch is not self._finger:
            return super().on_touch_up(touch)
        if touch.grab_current is self:
            touch.ungrab(self)
            self._finger = None
            row = self.row(self.swiped)
            if row is not None and row.slide >= row.reach / 2:
                row.slide_to(row.reach)
            else:
                self.close()
        return True
