"""A long list's jump circles (#125): centred over the bottom of Settings and of History's session list, up while more
than a screen below the top, down while more than a screen above the end, neither for a list that fits; a tap jumps,
and the list's end has room to scroll its last row out from under them."""
import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.floatlayout import FloatLayout

from app.ui.history_screen import HistoryScreen
from app.ui.widgets.scroll_jump import GAP, GLIDE_S, SIDE, ScrollJump
from tests._app import KIVY_CLOCK
from tests.test_settings_scroll import _fold, _frames, _shown, _tap


def _jump(widget) -> ScrollJump:
    return next(w for w in widget.walk() if isinstance(w, ScrollJump))


def _shown_circles(jump: ScrollJump) -> list[str]:
    """Which circles are attached, left to right; a hidden one is detached, never transparent."""
    names = {id(jump.up): "up", id(jump.down): "down"}
    for circle in (jump.up, jump.down):
        assert circle.opacity == 1 and not circle.disabled
    return [names[id(c)] for c in reversed(jump._row.children)]


@pytest.fixture
def settings():
    """Settings on a phone held upright (360 x 600 dp) with Help & Troubleshooting open: several screens long. The
    Clock moves only by the test's frames: a glide and a fling move on it."""
    with KIVY_CLOCK.held():
        holder, screen = _shown(360, 600)
        _fold(screen, "Help & Troubleshooting").open()
        _frames()
        yield screen
        Window.remove_widget(holder)


@pytest.fixture
def history():
    """History's session list, 40 sessions long, on a phone held upright."""
    EventLoop.ensure_window()
    with KIVY_CLOCK.held():
        holder = FloatLayout(size_hint=(None, None), size=(dp(360), dp(640)))
        screen = HistoryScreen()
        holder.add_widget(screen)
        Window.add_widget(holder)
        screen.session_list.show([{"id": i, "date_time": f"2026-11-{28 - i // 2:02d} {'07:12' if i % 2 else '21:40'}:00",
                                   "duration": 1200, "avg_shamatha": 60.0, "time_above_threshold": 300,
                                   "longest_streak": 60, "session_name": ""} for i in range(40)], "No sessions yet")
        _frames()
        yield screen
        Window.remove_widget(holder)


@pytest.mark.parametrize(("scroll_y", "circles"), [(1, ["down"]), (0.5, ["up", "down"]), (0, ["up"])])
def test_which_circles_show_at_the_top_in_the_middle_and_at_the_end(settings, scroll_y, circles):
    settings._settings_scroll.scroll_y = scroll_y
    _frames()
    assert _shown_circles(_jump(settings)) == circles


def test_within_a_screen_of_the_top_only_the_down_circle_shows(settings):
    view = settings._settings_scroll
    beyond = view.viewport_size[1] - view.height
    view.scroll_y = 1 - (view.height * 0.9) / beyond  # 0.9 of a screen below the top
    _frames()
    assert _shown_circles(_jump(settings)) == ["down"]


def test_a_list_that_fits_shows_neither_circle():
    holder, screen = _shown(360, 900)
    try:
        _fold(screen, "User Profile")._set_collapsed(True)  # every fold closed: the headers fit
        _frames()
        assert screen._accordion.height < screen._settings_scroll.height
        assert _shown_circles(_jump(screen)) == []
    finally:
        Window.remove_widget(holder)


def _tap_circle(circle) -> None:
    _tap(*circle.to_window(*circle.center), after=0.8)
    _frames()


@pytest.mark.parametrize("where", ["settings", "history"])
def test_a_tap_on_a_circle_jumps_to_the_end_and_back_to_the_top(request, where):
    screen = request.getfixturevalue(where)
    jump = _jump(screen)
    view = jump._view
    _tap_circle(jump.down)
    assert view.scroll_y == pytest.approx(0, abs=0.01) and _shown_circles(jump) == ["up"]
    _tap_circle(jump.up)
    assert view.scroll_y == pytest.approx(1, abs=0.01) and _shown_circles(jump) == ["down"]


def test_the_circles_are_round_and_centred_over_the_bottom(settings):
    jump = _jump(settings)
    settings._settings_scroll.scroll_y = 0.5
    _frames()
    assert jump.up._radius() == jump.down._radius() == SIDE / 2
    assert jump._row.center_x == pytest.approx(jump.center_x) and jump._row.y == pytest.approx(jump.y + GAP)


def _lowest(widgets) -> float:
    return min(w.to_window(w.x, w.y)[1] for w in widgets)


@pytest.mark.parametrize("where", ["settings", "history"])
def test_at_the_end_the_last_row_clears_the_circles(request, where):
    screen = request.getfixturevalue(where)
    jump = _jump(screen)
    jump._view.scroll_y = 0
    KIVY_CLOCK.run(0.3)
    if where == "settings":
        last = _lowest([screen._accordion.children[0]])  # Help & Troubleshooting, open
    else:
        last = _lowest([w for w in jump._view.layout_manager.children if getattr(w, "_card", None) is not None])
    assert last >= jump.up.to_window(jump.up.x, jump.up.top)[1]


def test_a_jump_tapped_while_the_list_still_flings_lands_at_the_top(settings):
    # A position set beside Kivy's scroll effect is overwritten by a fling still in flight; the jump goes through it.
    view, jump = settings._settings_scroll, _jump(settings)
    view.scroll_y = 0.5
    _frames()
    x, y = view.to_window(view.center_x, view.center_y)
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    for k in range(1, 7):  # a quick flick up the page
        KIVY_CLOCK.run(0.01)
        touch.touch_move(x, y + dp(240) * k / 6)
    touch.touch_up()
    KIVY_CLOCK.run(0.05)
    assert abs(view.effect_y.velocity) > 100  # still flinging
    _tap_circle(jump.up)
    assert view.scroll_y == pytest.approx(1, abs=0.01)


def test_a_jump_glides_rather_than_snaps(settings):
    view, jump = settings._settings_scroll, _jump(settings)
    view.scroll_y = 1
    _frames()
    seen = []
    _tap(*jump.down.to_window(*jump.down.center), after=0)
    KIVY_CLOCK.run(1.5, until=lambda: seen.append(view.scroll_y) or view.scroll_y < 0.01)
    assert any(0.02 < y < 0.98 for y in seen), f"no frame between the top and the end: {seen[:5]}"
    assert view.scroll_y == pytest.approx(0, abs=0.01)


def test_a_finger_on_the_list_stops_a_glide(settings):
    view, jump = settings._settings_scroll, _jump(settings)
    view.scroll_y = 1
    _frames()
    _tap(*jump.down.to_window(*jump.down.center), after=0)
    KIVY_CLOCK.run(1.5, until=lambda: view.scroll_y < 0.9)  # on its way
    touch = UnitTestTouch(*view.to_window(view.center_x, view.center_y))
    touch.touch_down()
    caught = view.scroll_y
    KIVY_CLOCK.run(GLIDE_S)
    touch.touch_up()
    KIVY_CLOCK.run(0.3)
    assert caught > 0.02 and view.scroll_y == pytest.approx(caught, abs=0.02)


def test_a_new_history_list_during_a_glide_starts_at_the_top(history):
    jump, rv = _jump(history), history.session_list._rv
    _tap(*jump.down.to_window(*jump.down.center), after=0)
    KIVY_CLOCK.run(1.5, until=lambda: rv.scroll_y < 0.9)
    history.session_list.show(list(history.session_list.shown), "No sessions yet")  # a reload: a session saved or deleted meanwhile
    KIVY_CLOCK.run(GLIDE_S + 0.2)
    assert rv.scroll_y == pytest.approx(1, abs=0.01)
