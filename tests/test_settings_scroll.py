"""A swipe, a mouse drag or the mouse wheel anywhere in Settings scrolls Settings, inside an open fold too, and a tap
there still lands: Settings is the one scroll view, a fold lays its content out at full height in it (#124)."""
import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.floatlayout import FloatLayout

from app.ui.settings_screen import SettingsScreen
from app.ui.theme import S, ThemedLabel
from tests._app import KIVY_CLOCK
from tests._views import PROGRAMS

PROFILES = [{"id": i, "name": f"Mock profile {i}"} for i in range(1, 4)]


def _frames(n: int = 6) -> None:
    for _ in range(n):
        EventLoop.idle()


def _shown(width, height):
    EventLoop.ensure_window()
    holder = FloatLayout(size_hint=(None, None), size=(dp(width), dp(height)))
    screen = SettingsScreen()
    holder.add_widget(screen)
    Window.add_widget(holder)
    _frames()
    return holder, screen


@pytest.fixture
def settings():
    """Settings on a phone held sideways (740 x 360 dp): an open Threshold and metric fold is taller than the screen. The Clock
    moves only by the test's frames: a scroll view decides between a tap and a drag, and a flick settles, on it."""
    with KIVY_CLOCK.held():
        holder, screen = _shown(740, 360)
        yield screen
        Window.remove_widget(holder)


@pytest.fixture
def tall_settings():
    """Settings on a phone held upright (360 x 600 dp): with every fold closed the page is shorter than the screen."""
    with KIVY_CLOCK.held():
        holder, screen = _shown(360, 600)
        yield screen
        Window.remove_widget(holder)


def _fold(screen, title):
    return next(s for s in screen._accordion._sections if s._header.text == title)


def many_programs(screen) -> None:
    """The Programs fold several screens long."""
    screen.programs.show([{**PROGRAMS[0], "id": str(i), "name": f"Sit {i}"} for i in range(40)], "0")


def _opened(screen, title, scroll_y):
    """The fold titled `title` open, Settings scrolled to `scroll_y`."""
    _fold(screen, title).open()
    _frames()
    screen._settings_scroll.scroll_y = scroll_y
    _frames()
    return _fold(screen, title)


def _on_screen(screen, widget):
    """The middle of the part of `widget` that Settings shows, in window coordinates."""
    view = screen._settings_scroll
    x, bottom = widget.to_window(widget.center_x, widget.y)
    _, top = widget.to_window(widget.center_x, widget.top)
    _, view_bottom = view.to_window(view.x, view.y)
    _, view_top = view.to_window(view.x, view.top)
    lo, hi = max(bottom, view_bottom), min(top, view_top)
    assert lo < hi, "the widget is scrolled out of view"
    return x, (lo + hi) / 2


def _drag(x, y, dy):
    """A finger, or the mouse with its button held, moved `dy` px (up for positive) over a tenth of a second."""
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    for k in range(1, 13):
        KIVY_CLOCK.run(0.01)
        touch.touch_move(x, y + dy * k / 12)
    touch.touch_up()
    KIVY_CLOCK.run(0.6)


def _wheel(x, y, button):
    touch = UnitTestTouch(x, y)
    touch.profile.append("button")
    touch.button = button
    touch.touch_down()
    touch.touch_up()
    KIVY_CLOCK.run(0.6)


def _tap(x, y, after: float = 0.5):
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    KIVY_CLOCK.run(0.03)
    touch.touch_up()
    KIVY_CLOCK.run(after)


@pytest.mark.parametrize(("dy", "way"), [(dp(80), "down the page"), (-dp(80), "up the page")])
def test_a_swipe_that_starts_inside_an_open_fold_scrolls_settings(settings, dy, way):
    fold = _opened(settings, "Threshold and metric", 0.5)
    before = settings._settings_scroll.scroll_y
    _drag(*_on_screen(settings, fold._content), dy)
    after = settings._settings_scroll.scroll_y
    assert (after < before) if dy > 0 else (after > before), f"a swipe {way} left Settings at {after:.2f}"


@pytest.mark.parametrize("button", ["scrollup", "scrolldown"])
def test_the_mouse_wheel_over_an_open_fold_scrolls_settings(settings, button):
    fold = _opened(settings, "Threshold and metric", 0.5)
    before = settings._settings_scroll.scroll_y
    _wheel(*_on_screen(settings, fold._content), button)
    after = settings._settings_scroll.scroll_y
    assert (after < before) if button == "scrollup" else (after > before), f"{button} left Settings at {after:.2f}"


def test_a_swipe_that_starts_on_a_profile_row_scrolls_settings(settings):
    settings.profile.picker.populate_users(PROFILES)
    settings.profile.reveal()
    _frames()
    before = settings._settings_scroll.scroll_y
    row = settings.profile.picker._list.rows.children[-1]  # the first row, Mock profile 1
    _drag(*_on_screen(settings, row), dp(80))
    assert settings._settings_scroll.scroll_y < before


def test_a_tap_inside_an_open_fold_reaches_its_button(settings):
    _opened(settings, "Threshold and metric", 0.5)
    preset = settings.threshold._controls[1].buttons()[130]
    settings._settings_scroll.scroll_to(preset, animate=False)
    _frames()
    _tap(*_on_screen(settings, preset))
    assert settings.threshold.value == 130


def _header_below_top(screen, fold):
    """How far the fold's header is below the top of Settings' view, in px, measured on screen."""
    view = screen._settings_scroll
    _, top = fold._header.to_window(fold._header.x, fold._header.top)
    _, view_top = view.to_window(view.x, view.top)
    return view_top - top


def _at_bottom(screen, title):
    """The fold titled `title`, its header the last thing Settings shows."""
    fold, view = _fold(screen, title), screen._settings_scroll
    view.scroll_to(fold, padding=0, animate=False)
    _frames()
    assert _header_below_top(screen, fold) == pytest.approx(view.height - fold.height, abs=1)
    return fold


def _tap_header(screen, fold, after: float = 0.5):
    _tap(*_on_screen(screen, fold._header), after)
    _frames()


@pytest.mark.parametrize(("title", "way_in"), [
    ("Programs", lambda screen: screen.show_programs()),
    ("User profile", lambda screen: screen.show_profiles()),
    ("Device", lambda screen: screen.device.focus_device_section("Found 2 MindWave devices.")),
])
@pytest.mark.parametrize("scroll_y", [1, 0])
def test_every_way_into_a_fold_shows_it_open_at_the_top(settings, title, way_in, scroll_y):
    """From wherever the page stands and whichever fold is open."""
    _opened(settings, "Display", scroll_y)
    way_in(settings)
    _frames()
    assert [f._header.text for f in settings._accordion._sections if not f._collapsed] == [title]
    assert _header_below_top(settings, _fold(settings, title)) == pytest.approx(0, abs=1)


def test_a_groups_heading_stands_over_its_rows_at_the_page_margin_and_off_the_group_above(tall_settings):
    rows = tall_settings._accordion.children[::-1]
    first, *others = [w for w in rows if isinstance(w, ThemedLabel)]
    for heading in (first, *others):
        line = heading._label._cached_lines[0]
        assert heading.halign == "left" and heading.padding[0] == S.PAGE_PAD and line.w < heading.width / 2, heading.text
    assert first.padding[1] == 0  # the title's own gap is over it
    assert {heading.padding[1] for heading in others} == {2 * S.GAP}


def test_a_tap_on_a_groups_heading_does_nothing(tall_settings):
    for heading in [w for w in tall_settings._accordion.children if isinstance(w, ThemedLabel)]:
        _tap(*_on_screen(tall_settings, heading))
    assert all(fold._collapsed for fold in tall_settings._accordion._sections)


def test_a_long_fold_tapped_open_at_the_bottom_of_settings_shows_its_header_at_the_top(settings):
    # Kivy keeps the scroll as a fraction of the page: a long fold's content pushed the header far above the screen.
    fold = _at_bottom(settings, "Display")
    _tap_header(settings, fold)
    assert not fold._collapsed
    assert _header_below_top(settings, fold) == pytest.approx(0, abs=1)


@pytest.mark.parametrize(("title", "moves"), [("User profile", False), ("Developer tools", True)])
def test_a_short_fold_tapped_open_at_the_bottom_moves_up_only_as_far_as_its_content_needs(settings, title, moves):
    # A profile list of none fits under its header where it was; Developer tools' content runs past the bottom, so it moves
    # up to show it.
    view = settings._settings_scroll
    view.scroll_y = 0
    _frames()
    fold = _fold(settings, title)
    before = _header_below_top(settings, fold)
    _tap_header(settings, fold)
    assert fold.height < view.height
    expected = min(before, view.height - fold.height)
    assert (expected < before - 1) is moves
    assert _header_below_top(settings, fold) == pytest.approx(expected, abs=1)


def test_a_fold_tapped_closed_keeps_its_header_where_it_was(settings):
    view = settings._settings_scroll
    fold = _at_bottom(settings, "Display")
    _tap_header(settings, fold)  # open, its header at the top
    acc = settings._accordion
    # Its header 180 dp down the 300 dp view: clear of the jump circles over the view's bottom.
    view.scroll_y = 1 - (acc.top - fold.top - dp(180)) / (acc.height - view.height)
    _frames()
    before = _header_below_top(settings, fold)
    assert before == pytest.approx(dp(180), abs=1)
    _tap_header(settings, fold)
    assert fold._collapsed
    assert _header_below_top(settings, fold) == pytest.approx(before, abs=1)


def test_a_fold_tapped_right_after_another_still_shows_its_header(tall_settings):
    # Audio closed makes the page shorter than the screen again and Kivy's scroll effect is still moving for a moment:
    # a position set beside it, not through it, was undone and the third fold's header landed 46 dp down.
    screen = tall_settings
    many_programs(screen)
    audio, programs = _fold(screen, "Audio"), _fold(screen, "Programs")
    _tap_header(screen, audio)  # open
    _tap_header(screen, audio, after=0.15)  # closed, and Programs tapped at once
    _tap_header(screen, programs)
    assert not programs._collapsed
    assert _header_below_top(screen, programs) == pytest.approx(0, abs=1)

