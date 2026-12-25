"""What a scrolled page needs beyond Kivy's: a view that keeps its place while its content changes, and a long list's
jump to its top or its end, a round arrow button over its scroll view, there only while it scrolls."""

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView

from app.ui.theme import C, F, Icons, S
from app.ui.widgets.styled_button import StyledButton

SIDE = S.TOUCH  # its touch box, the circle 40 dp in it: chrome, so it keeps its size at any text size (as F.glyph)
GAP = S.GAP  # under it
GLIDE_S = 0.6  # a jump's length, whatever the distance (arbitrary: unhurried, still quick)
LINGER_S = 2.0  # how long the button waits for a tap once the list stands still (arbitrary)
FADE_S = 0.2
_TURN = dp(16)  # how far back the list goes before the arrow turns: less is a finger's tremble


def rest_at(view: ScrollView, y: float) -> None:
    """`view` at rest at `y` (1 its top, 0 its end): through its effect, whose fling would undo a scroll_y set alone."""
    view.effect_y.reset(view.effect_y.max * y)
    view.scroll_y = y


class StableScrollView(ScrollView):
    """A ScrollView whose content height changes while it may be scrolled: a change keeps the pixel offset from the top."""

    def _update_effect_y_bounds(self, *args):
        # Kivy 2.3 rescales the fraction (max * scroll_y): past an edge the overscroll grew with every height change
        # until the list ran out of view (#56). Keep the offset from the top, where the list starts.
        effect = self.effect_y
        if not self._viewport or not effect:
            return
        new_max = self.height - self.viewport_size[1]
        if new_max == effect.max:  # the touch start/stop resync: keep Kivy's own overscroll bounce
            super()._update_effect_y_bounds(*args)
            return
        from_top = effect.max * (self.scroll_y - 1)
        effect.min = 0 if new_max < 0 else new_max
        effect.max = new_max
        effect.value = new_max + from_top


class ScrollJump(FloatLayout):
    """`view` at full size and, while the user scrolls it, the button over its bottom centre, its arrow the way the list
    goes: a tap jumps to that end. None within a screen of that end, nor for a list moved in code. A FloatLayout moves
    no coordinates, so the view's touches arrive as before."""

    def __init__(self, view: ScrollView, **kwargs) -> None:
        super().__init__(**kwargs)
        self._view = view
        view.size_hint, view.pos_hint = (1, 1), {"x": 0, "y": 0}
        self.add_widget(view)
        self.button = StyledButton(text="", icon=Icons.ARROW_DOWN, circle=True, bg_color=C.BG_CARD, text_color=C.TEXT,
                                   font_size=F.glyph(18), size_hint=(None, None), size=(SIDE, SIDE), padding=[0, 0])
        self.button.bind(on_release=self._jump)
        self._down = True  # the way the list last went
        self._at = 0.0  # how far below its top the view was then
        self._wheel = False  # a wheel's step is being taken: it moves the view with no speed and no finger on it
        self._fade: Animation | None = None  # while the button leaves
        self._leave_later = Clock.create_trigger(self._leave, LINGER_S)
        self.bind(pos=self._place, size=self._place)
        view.bind(scroll_y=self._moved, height=self._moved, viewport_size=self._moved)

    def _jump(self, *_args) -> None:
        """Eased through the scroll effect (a scroll_y set beside it is overwritten), stopped first so a fling can't fight it."""
        effect = self._view.effect_y
        self.stop()
        effect.reset(effect.value)
        end = effect.min if self._down else effect.max
        Animation(value=end, d=GLIDE_S, t="in_out_sine").start(effect)  # eased at both ends: no jolt at the start

    def stop(self) -> None:
        """A glide in progress ends where it is: a finger on the list, or the list moved in code, takes over."""
        Animation.cancel_all(self._view.effect_y, "value")

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.stop()
            if self.button.parent is not None and self.button.collide_point(*touch.pos):
                self._stay()
        self._wheel = touch.is_mouse_scrolling
        taken = super().on_touch_down(touch)
        self._wheel = False
        return taken

    def _place(self, *_args) -> None:
        self.button.pos = (self.center_x - SIDE / 2, self.y + GAP)

    def _moved(self, *_args) -> None:
        view, effect = self._view, self._view.effect_y
        beyond = max(view.viewport_size[1] - view.height, 0.0)  # the content not on screen
        at = min(max((1 - view.scroll_y) * beyond, 0.0), beyond)  # the bounce past an end goes nowhere
        step = at - self._at
        by_user = self._wheel or effect.is_manual or effect.velocity != 0
        if by_user and step:
            if (step > 0) != self._down and abs(step) < _TURN:
                return  # the next steps back add to this one
            self._down = step > 0
        self._at = at
        if (beyond - at if self._down else at) <= view.height:
            self._leave()
        elif by_user and step:
            self._show()

    def _show(self) -> None:
        self.button.set_icon(Icons.ARROW_DOWN if self._down else Icons.ARROW_UP)
        if self.button.parent is None:
            self.add_widget(self.button)
        self._stay()

    def _stay(self) -> None:
        """Whole, for LINGER_S from now."""
        if self._fade is not None:
            self._fade.cancel(self.button)
            self._fade = None
        self.button.opacity = 1
        self._leave_later.cancel()
        self._leave_later()

    def _leave(self, *_args) -> None:
        if self.button.parent is None or self._fade is not None:
            return
        self._leave_later.cancel()
        self._fade = Animation(opacity=0, d=FADE_S)
        self._fade.bind(on_complete=self._left)
        self._fade.start(self.button)

    def _left(self, *_args) -> None:
        """Detached: a transparent button would still take the taps on the row under it."""
        self._fade = None
        self.remove_widget(self.button)
