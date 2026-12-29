import pytest
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

from app.metrics.mind_state import MindState
from app.session.session_watch import LOW_BATTERY_ALERT, NOISE_ALERT
from app.ui.live_session import _BODY_TOP, _GRAPH_MIN_FIXED, LiveSessionScreen, _graph_height
from app.ui.session_sections.header import IDLE
from app.ui.theme import TEXT_SIZES, C, F, S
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


def test_a_warning_lies_over_the_graph_moves_nothing_and_a_tap_puts_it_away():
    """A warning that comes mid-session moves neither the view switch nor the graph: it lies over the graph's top,
    a tap puts it away, and the next warning or the next session's start decides again."""
    screen = LiveSessionScreen()
    Window.add_widget(screen)
    panel = screen._alert_label

    def page() -> tuple[float, float, float]:
        return screen.graphs.toggle.y, screen._scroll.height, screen.graphs.area.height

    try:
        settle()
        before = page()
        screen.show_alert(NOISE_ALERT.format(freq=50))  # the longest warning
        settle()
        assert page() == before
        assert panel.parent is not None and panel.height > 0
        assert (panel.x, panel.width, panel.top) == (screen._scroll.x, screen._scroll.width, screen._scroll.top - _BODY_TOP)
        assert screen._float_root.children[-2] is panel  # just over the page, under the end card and the connect card
        touch = UnitTestTouch(*panel.to_window(*panel.center))
        touch.touch_down()
        touch.touch_up()
        settle()
        assert panel.parent is None and page() == before
        screen.show_alert(LOW_BATTERY_ALERT.format(pct=7))
        settle()
        assert panel.parent is not None and panel.text == LOW_BATTERY_ALERT.format(pct=7)
        tap = UnitTestTouch(0, 0)
        tap.pos = panel.center
        assert panel.on_touch_down(tap) is True  # taken: not a tap on the graph's buttons under it
        screen.show_alert(LOW_BATTERY_ALERT.format(pct=7))
        settle()
        screen.clear_readout()
        settle()
        assert panel.parent is None and page() == before
    finally:
        Window.remove_widget(screen)


@pytest.mark.parametrize("scale", [scale for scale, _name in TEXT_SIZES])
def test_a_state_change_moves_nothing_on_a_phone(phone, scale):
    """The header holds the tallest state name ("Subtle / distraction" wraps in its third on a phone), so a state
    change mid-session leaves the view switch where it was."""
    F.set_scale(scale)
    try:
        screen = LiveSessionScreen()
        phone.add_widget(screen)
        header, places, parts = screen.header, set(), []
        for state in MindState:
            header.update_state(state)
            settle()
            parts.append(header._state_label.height)
            places.add((header.height, screen.graphs.toggle.y))
        header.set_shamatha(True)
        settle()
        places.add((header.height, screen.graphs.toggle.y))
        assert len(places) == 1, places
        parts += [header.profile_badge.height, header._device_label.height]
        assert header.height == pytest.approx(max(parts))  # the tallest name whole, and no taller
    finally:
        F.set_scale(1.0)


def test_the_header_follows_the_width_and_shows_a_state_off_its_list_whole(phone):
    """Wider, "Subtle distraction" takes one line and the header gives back the room, even while a one-line state
    shows; a text it doesn't list (a new state, the profile prompt) still shows whole."""
    screen = LiveSessionScreen()
    phone.add_widget(screen)
    header = screen.header
    header.update_state("Neutral")
    settle()
    narrow = header.height
    phone.width = dp(900)
    settle()
    parts = (header.profile_badge.height, header._state_label.height, header._device_label.height)
    assert header.height < narrow and header.height == pytest.approx(max(parts))
    phone.width = dp(360)
    header.update_state("A state the engine adds one day, longer than any it names today")
    settle()
    assert header.height >= header._state_label.height - 0.5


@pytest.mark.parametrize(("state", "role"), [
    (MindState.FOCUS, "STATE_FOCUS"), (MindState.SUBTLE, "STATE_SUBTLE"), (MindState.DISTRACTED, "STATE_DISTRACTED"),
    (MindState.SINKING, "STATE_SINKING"), (MindState.NEUTRAL, "STATE_NEUTRAL"), (IDLE, "TEXT_SECONDARY"),
    ("A state nobody named", "STATE_NEUTRAL"),
])
def test_each_state_shows_in_its_colour(state, role):
    header = LiveSessionScreen().header
    header.update_state(state)
    assert list(header._state_label.color) == list(getattr(C, role))
