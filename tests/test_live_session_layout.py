from kivy.core.window import Window
from kivy.metrics import dp

from app.ui.live_session import _BODY_TOP, _GRAPH_MIN_FIXED, LiveSessionScreen, _graph_height
from app.ui.theme import TEXT_SIZES, F, S
from tests._app import settle


def _reflowed(viewport_h: float) -> LiveSessionScreen:
    """The Session screen laid out again for a scroll viewport this tall."""
    screen = LiveSessionScreen()
    screen._scroll.height = viewport_h
    screen._reflow()
    return screen


def test_reflow_assigns_graph_height_from_scroll():
    screen = _reflowed(900.0)
    leftover = 900.0 - screen.stats.height - screen.controls.height - GAPS
    assert leftover >= _GRAPH_MIN_FIXED and screen.graphs.area.height == leftover  # tall enough: the graph takes what is left


def test_reflow_respects_floor_on_small_scroll():
    assert _reflowed(100.0).graphs.area.height == dp(240)


# ── The height on its own: what the page leaves, the viewport, or the floor ──

GAPS = 2 * S.GAP_SM + _BODY_TOP  # the body's two gaps, between the graph, the stats and the controls, and its top


def test_a_tall_viewport_gives_the_graph_what_the_page_leaves():
    assert _graph_height(dp(800), dp(56), dp(44)) == dp(800) - dp(56) - dp(44) - GAPS


def test_a_short_one_gives_it_the_viewport_and_the_page_scrolls():
    viewport = _GRAPH_MIN_FIXED + dp(56) + dp(44) + GAPS - 1  # a pixel short of leaving enough
    assert _graph_height(viewport, dp(56), dp(44)) == viewport


def test_never_under_the_floor():
    assert _graph_height(dp(100), dp(56), dp(44)) == dp(240)


def test_leaving_exactly_the_threshold_is_tall_enough():
    assert _graph_height(_GRAPH_MIN_FIXED + dp(56) + dp(44) + GAPS, dp(56), dp(44)) == _GRAPH_MIN_FIXED


def test_the_desktop_default_window_shows_the_whole_page_at_every_text_size():
    """Kivy's default window, which the desktop app opens in, shows the controls without a scroll."""
    old_size, old_scale = Window.size, F.SCALE
    screen = LiveSessionScreen()
    Window.add_widget(screen)
    try:
        Window.size = (800, 600)
        for scale, name in TEXT_SIZES:
            F.set_scale(scale)
            settle()
            body = screen._scroll.children[0]
            assert body.height <= screen._scroll.height, f"{name}: the page scrolls, Start out of view"
    finally:
        Window.remove_widget(screen)
        F.set_scale(old_scale)
        Window.size = old_size
