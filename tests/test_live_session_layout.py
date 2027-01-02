import pytest
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

from app.metrics.mind_state import MindState
from app.session.session_watch import LOW_BATTERY_ALERT, NOISE_ALERT
from app.ui.live_session import _GRAPH_MIN_FIXED, LiveSessionScreen, _graph_height
from app.ui.session_sections.header import _STATE_TEXTS, IDLE
from app.ui.theme import TEXT_SIZES, C, F, S
from tests._app import on_window, settle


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

GAPS = 2 * S.GAP_SM  # the body's two gaps, between the graph, the stats and the controls


def test_a_tall_viewport_gives_the_graph_what_the_page_leaves():
    assert _graph_height(dp(800), dp(56), dp(44)) == dp(800) - dp(56) - dp(44) - GAPS


def test_a_short_one_gives_it_the_viewport_and_the_page_scrolls():
    viewport = _GRAPH_MIN_FIXED + dp(56) + dp(44) + GAPS - 1  # a pixel short of leaving enough
    assert _graph_height(viewport, dp(56), dp(44)) == viewport


def test_never_under_the_floor():
    assert _graph_height(dp(100), dp(56), dp(44)) == dp(240)


def test_leaving_exactly_the_threshold_is_tall_enough():
    assert _graph_height(_GRAPH_MIN_FIXED + dp(56) + dp(44) + GAPS, dp(56), dp(44)) == _GRAPH_MIN_FIXED


def test_the_desktop_default_window_shows_the_whole_page_at_every_text_size(fresh_app):
    """Kivy's default window, which the desktop app opens in, tabs included, shows the controls without a scroll."""
    old_size, old_scale = Window.size, F.SCALE
    page = fresh_app._live_screen.page
    try:
        with on_window(fresh_app._float_root):
            Window.size = (800, 600)
            for scale, name in TEXT_SIZES:
                F.set_scale(scale)
                settle()
                assert page.children[0].height <= page.height < 500, f"{name}: the page scrolls, Start out of view"
    finally:
        F.set_scale(old_scale)
        Window.size = old_size


@pytest.mark.parametrize("part", ["stats", "controls"])
def test_the_graph_gives_its_room_to_a_part_that_grows_by_itself(phone, part):
    """A text size change grows the stats under a header that keeps its height."""
    screen = LiveSessionScreen()
    phone.add_widget(screen)
    settle()
    graph = screen.graphs.area.height
    getattr(screen, part).height += dp(20)
    settle()
    assert screen.graphs.area.height == pytest.approx(graph - dp(20))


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
        assert (panel.x, panel.width, panel.top) == (screen._scroll.x, screen._scroll.width, screen._scroll.top)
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


@pytest.mark.parametrize("width", [280, 360])  # a folded phone's outer screen, where the longest name takes three lines
@pytest.mark.parametrize("scale", [scale for scale, _name in TEXT_SIZES])
def test_a_state_change_moves_nothing_on_a_phone(phone, scale, width):
    """The header holds the tallest state name ("Subtle / distraction" wraps in its third on a phone), so a state
    change mid-session leaves the view switch where it was."""
    F.set_scale(scale)
    phone.width = dp(width)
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
        parts.append(header._device_label.height)
        assert header.height == pytest.approx(max(header.profile_badge.height, max(parts) + 2 * S.GAP_SM))  # no taller
    finally:
        F.set_scale(1.0)


LARGEST = max(scale for scale, _name in TEXT_SIZES)


@pytest.fixture
def large_header(phone):
    """The Session header at the largest text in a phone `width` dp wide, its session an hour long."""
    screen = LiveSessionScreen()
    phone.add_widget(screen)
    header = screen.header

    def at(width: int):
        F.set_scale(LARGEST)
        phone.width = dp(width)
        header.set_start_time(0)
        header.update_timer("1:05:12")
        settle()
        return header

    yield at
    F.set_scale(1.0)


def _lines(label) -> list[str]:
    """The lines its text is drawn on."""
    return ["".join(word.text for word in line.words).strip() for line in label._label._cached_lines]


def _drawn_width(label) -> float:
    """Its widest line's: a wrapped label's texture is as wide as its column."""
    return max(line.w for line in label._label._cached_lines)


@pytest.mark.parametrize(("width", "names"), [
    (300, [name for name in _STATE_TEXTS if name != MindState.DISTRACTED]),  # a pixel wider than its column there
    (320, _STATE_TEXTS),
    (360, _STATE_TEXTS),
])
def test_no_state_name_breaks_inside_a_word_on_a_narrow_phone_at_the_largest_text(large_header, width, names):
    header = large_header(width)
    for name in names:
        header.update_state(name)
        settle()
        assert " ".join(_lines(header._state_label)) == name


@pytest.mark.parametrize("width", [320, 360])
def test_the_headsets_own_name_breaks_between_its_words_there(large_header, width):
    header = large_header(width)
    header.update_device_status(True, "MindWave Mobile")
    settle()
    assert _lines(header._device_label) == ["MindWave", "Mobile"]


@pytest.mark.parametrize("state", ["Subtle distraction", IDLE])
def test_an_hours_clock_stands_clear_of_the_texts_beside_it_on_a_phone(large_header, state):
    header = large_header(360)
    header.update_state(state)
    header.update_device_status(True, "MindWave Mobile")
    settle()
    clock, name, state_label = header._timer_label, header._device_label, header._state_label
    left, right = clock.center_x - _drawn_width(clock) / 2, clock.center_x + _drawn_width(clock) / 2
    assert name.x + name.padding[0] + _drawn_width(name) <= left
    assert right <= state_label.center_x - _drawn_width(state_label) / 2


def test_the_header_grows_with_a_long_headset_name_and_the_circle_stays_in_its_middle(large_header):
    header = large_header(320)
    header.update_device_status(True, "My spare MindWave Mobile")
    settle()
    assert header.height == pytest.approx(header._device_label.height + 2 * S.GAP_SM) and header.height > dp(48)
    assert header.profile_badge.center_y == pytest.approx(header.center_y)


def test_the_header_shows_a_state_off_its_list_whole_with_room_over_it(large_header):
    """A new state, or the profile prompt, stands on more lines than the names it is measured for."""
    header = large_header(360)
    assert header.height == header.profile_badge.height  # the names it knows need no more
    header.update_state("A state the engine adds one day, longer than any it names today")
    settle()
    assert header.height == pytest.approx(header._state_label.height + 2 * S.GAP_SM) and header.height > dp(48)


@pytest.mark.parametrize(("state", "role"), [
    (MindState.FOCUS, "STATE_FOCUS"), (MindState.SUBTLE, "STATE_SUBTLE"), (MindState.DISTRACTED, "STATE_DISTRACTED"),
    (MindState.SINKING, "STATE_SINKING"), (MindState.NEUTRAL, "STATE_NEUTRAL"), (IDLE, "TEXT_SECONDARY"),
    ("A state nobody named", "STATE_NEUTRAL"),
])
def test_each_state_shows_in_its_colour(state, role):
    header = LiveSessionScreen().header
    header.update_state(state)
    assert list(header._state_label.color) == list(getattr(C, role))
