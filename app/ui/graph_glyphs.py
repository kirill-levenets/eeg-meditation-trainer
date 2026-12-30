"""A graph's tools, in a strip over its plot: the series picker at the left, the fit and the fullscreen toggle (or
close) at the right, and between them what the graph shows. The same rect places each tool's icon and its tap target."""
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp

from app.ui.formatting import format_window
from app.ui.theme import ICONS_AVAILABLE, Icons, S
from app.ui.theme import C as TC
from app.ui.touch_utils import touch_in_window_rect

_ICON = 24  # dp, at any text size
_TITLE_SIZES = (12, 11, 10, 9, 8)  # dp at the normal text size: the largest that fits the strip
_LEAST_PLOT = dp(60)  # a graph that would be left with less, across or up, shows no tools


class GraphGlyphs:
    """Mixed into ScrollableGraphWidget, which provides _gfx, the plot rect and pads, and _redraw. GraphGestures asks
    _glyph_at which glyph a touch lands on and _press_glyph to draw it pressed; a glyph shows once it has a callback."""

    def _init_glyphs(self) -> None:
        """The glyphs' callbacks and pressed state; the host's __init__ calls it."""
        self._expand_callback = None
        self._expand_closes = False  # in fullscreen the last glyph is the close cross
        self._series_callback = None
        self._fit_callback = None
        self._pressed_glyph = None  # the rect function of the glyph under a finger, drawn pressed

    def _glyph_at(self, touch):
        """(callback, rect function) of the glyph under `touch` (hit-tested in WINDOW coordinates), or None."""
        for callback, rect in ((self._series_callback, self._series_icon_rect),
                               (self._expand_callback, self._expand_icon_rect),
                               (self._fit_callback, self._fit_icon_rect)):
            if callback is not None and touch_in_window_rect(self, touch, rect()):
                return callback, rect
        return None

    def _press_glyph(self, rect) -> None:
        if rect is not self._pressed_glyph:
            self._pressed_glyph = rect
            self._redraw()

    def set_expand_callback(self, callback, closes: bool = False) -> None:
        """The last glyph's tap: fullscreen, or with `closes` the close cross; None hides it."""
        self._expand_callback = callback
        self._expand_closes = closes
        self._redraw()

    def set_series_picker_callback(self, callback) -> None:
        """Set callback invoked with `self` when the series-picker glyph is tapped.

        Setting a callback reveals the glyph (at the left); pass None to hide it.
        """
        self._series_callback = callback
        self._redraw()

    def set_fit_callback(self, callback) -> None:
        """Set callback invoked with `self` when the fit-whole-session glyph is tapped; None hides the glyph."""
        self._fit_callback = callback
        self._redraw()

    def _tools_height(self) -> float:
        """The strip's height over the plot, 0 with no tools or no room for them."""
        if self._series_callback is self._expand_callback is self._fit_callback is None:
            return 0.0
        return 0.0 if min(self.width - 2 * S.TOUCH, self.height - S.TOUCH) < _LEAST_PLOT else S.TOUCH

    def _tool_rect(self, callback, from_right: int | None):
        """A tool's rect (x, y, w, h) in the strip, its icon level with the plot's side: the first at the left (None) or
        `from_right`th from the right; None while hidden."""
        if callback is None or not self._tools_height():
            return None
        plot_x, _y, plot_w, _h = self._plot_rect()
        side = (S.TOUCH - dp(_ICON)) / 2
        x = plot_x - side if from_right is None else plot_x + plot_w + side - S.TOUCH - from_right * (S.TOUCH + S.GAP)
        return max(self.x, min(x, self.right - S.TOUCH)), self.top - S.TOUCH, S.TOUCH, S.TOUCH

    def _series_icon_rect(self):
        return self._tool_rect(self._series_callback, None)

    def _expand_icon_rect(self):
        return self._tool_rect(self._expand_callback, 0)

    def _fit_icon_rect(self):
        return self._tool_rect(self._fit_callback, 1)

    def _draw_glyphs(self) -> None:
        pressed = self._pressed_glyph() if self._pressed_glyph is not None else None
        if pressed is not None:  # a light disc under the glyph a finger is on
            self._gfx.add(Color(*TC.TEXT[:3], 0.18))
            self._gfx.add(RoundedRectangle(pos=pressed[:2], size=pressed[2:], radius=[dp(10)]))
        self._draw_glyph(self._series_icon_rect(), Icons.FORMAT_LIST_BULLETED, "Lines")
        fit = (Icons.ARROW_COLLAPSE_HORIZONTAL, "Back") if self.fitted else (Icons.ARROW_EXPAND_HORIZONTAL, "All")
        self._draw_glyph(self._fit_icon_rect(), *fit)  # what a tap does: the whole session, or back to the window
        self._draw_glyph(self._expand_icon_rect(), *((Icons.CLOSE, "Close") if self._expand_closes
                                                     else (Icons.FULLSCREEN, "Full")))

    @property
    def title(self) -> str:
        """What the graph shows and how much time of it: 'Band power, last minute', 'Scores, whole session'; '' for one
        with no title."""
        if not self._shows:
            return ""
        if self.fitted and self._clock and self._total_points < self._max_viewport:  # full, it has dropped its oldest
            return f"{self._shows}, whole {self.whole}"
        return f"{self._shows}, {format_window(self._viewport_points / self._sample_rate, last=not self._scroll_offset)}"

    def _draw_title(self) -> None:
        """The title, and under it the summary, between the tools: in the largest size that fits the strip; none
        where the smallest doesn't."""
        self._title_gfx.clear()
        lines = [(text, colour) for text, colour in ((self.title, TC.TEXT_SECONDARY), (self._summary, TC.TEXT)) if text]
        if not lines or not self._tools_height():
            return
        first, after = self._series_icon_rect(), self._fit_icon_rect() or self._expand_icon_rect()
        left = first[0] + first[2] if first else self._plot_rect()[0]
        room = int((after[0] if after else self.right) - left - S.GAP_SM)
        for size in _TITLE_SIZES:
            textures = [self._make_text_texture(text, size=size, wrap_at=room) for text, _colour in lines]
            height = sum(texture.height for texture in textures)
            if height <= S.TOUCH:
                break
        else:
            return
        top = self.top - (S.TOUCH - height) / 2
        for texture, (_text, colour) in zip(textures, lines, strict=True):
            top -= texture.height
            self._paint_text(colour, self._title_gfx)
            self._title_gfx.add(Rectangle(texture=texture, size=texture.size, pos=(left, top)))

    def _draw_glyph(self, rect, icon: str, word: str) -> None:
        """The icon in the middle of its rect, or the word that says it where the icon font is missing."""
        if rect is None:
            return
        texture = self._make_text_texture(icon, size=_ICON, icon=True) if ICONS_AVAILABLE else self._make_text_texture(word)
        x, y, w, h = rect
        self._gfx.add(Color(*TC.TEXT_SECONDARY))
        self._gfx.add(Rectangle(texture=texture, size=texture.size,
                                pos=(x + (w - texture.width) / 2, y + (h - texture.height) / 2)))
