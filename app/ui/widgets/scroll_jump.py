"""A long list's jump to its top or its end: round arrow buttons centred over the bottom of its scroll view."""

from kivy.animation import Animation
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView

from app.ui.theme import C, F, Icons, S
from app.ui.widgets.styled_button import StyledButton

SIDE = dp(44)  # a circle's diameter: chrome, not text, so it keeps its size at any text size (as its glyph, F.glyph)
GAP = S.GAP  # under the circles and between them
GLIDE_S = 0.6  # a jump's length, whatever the distance (arbitrary: unhurried, still quick)


def rest_at(view: ScrollView, y: float) -> None:
    """`view` at rest at `y` (1 its top, 0 its end): through its effect, whose fling would undo a scroll_y set alone."""
    view.effect_y.reset(view.effect_y.max * y)
    view.scroll_y = y


class ScrollJump(FloatLayout):
    """`view` at full size with the circles over its bottom centre: up while the view is more than a screen below its
    top, down while more than a screen above its end, neither for a list that fits. A FloatLayout moves no
    coordinates, so the view's touches arrive as before; `content`, the view's laid-out child, gets room at its end so
    its last row can scroll out from under the circles."""

    def __init__(self, view: ScrollView, content: BoxLayout, **kwargs) -> None:
        super().__init__(**kwargs)
        self._view = view
        view.size_hint, view.pos_hint = (1, 1), {"x": 0, "y": 0}
        self.add_widget(view)
        left, top, right, bottom = content.padding
        content.padding = [left, top, right, bottom + SIDE + 2 * GAP]
        self.up = self._circle(Icons.ARROW_UP, self.to_top)
        self.down = self._circle(Icons.ARROW_DOWN, self.to_end)
        self._row = BoxLayout(size_hint=(None, None), size=(0, SIDE), spacing=GAP)
        self.add_widget(self._row)
        self.bind(pos=self._place, size=self._place)
        self._row.bind(width=self._place)
        view.bind(scroll_y=self._sync, height=self._sync, viewport_size=self._sync)

    @staticmethod
    def _circle(icon: str, jump) -> StyledButton:
        button = StyledButton(text="", icon=icon, circle=True, bg_color=C.PRIMARY, font_size=F.glyph(18),
                              size_hint=(None, None), size=(SIDE, SIDE), padding=[0, 0])
        button.bind(on_release=jump)
        return button

    def to_top(self, *_args) -> None:
        self._glide(self._view.effect_y.max)

    def to_end(self, *_args) -> None:
        self._glide(self._view.effect_y.min)

    def _glide(self, target: float) -> None:
        """Eased through the scroll effect (a scroll_y set beside it is overwritten), stopped first so a fling can't fight it."""
        effect = self._view.effect_y
        self.stop()
        effect.reset(effect.value)
        Animation(value=target, d=GLIDE_S, t="in_out_sine").start(effect)  # eased at both ends: no jolt at the start

    def stop(self) -> None:
        """A glide in progress ends where it is: a finger on the list, or the list moved in code, takes over."""
        Animation.cancel_all(self._view.effect_y, "value")

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.stop()
        return super().on_touch_down(touch)

    def _place(self, *_args) -> None:
        self._row.pos = (self.center_x - self._row.width / 2, self.y + GAP)

    def _sync(self, *_args) -> None:
        """The circles with somewhere to jump attached, the others detached (a hidden one would still take taps)."""
        view = self._view
        beyond = view.viewport_size[1] - view.height  # the content not on screen
        shown = [circle for circle, away in ((self.up, (1 - view.scroll_y) * beyond), (self.down, view.scroll_y * beyond))
                 if away > view.height]
        if list(reversed(self._row.children)) == shown:
            return
        self._row.clear_widgets()
        for circle in shown:
            self._row.add_widget(circle)
        self._row.width = len(shown) * SIDE + max(len(shown) - 1, 0) * GAP
