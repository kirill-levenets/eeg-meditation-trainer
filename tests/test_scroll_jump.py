"""A long list's jump button (#125, #188): over the bottom centre of Settings and of History's session list while the
user scrolls it, its arrow the way the list goes; a tap jumps to that end. Gone once the list has stood still a while,
within a screen of that end, and for a list that fits or is moved in code."""
import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.floatlayout import FloatLayout

from app.ui.history_screen import HistoryScreen
from app.ui.theme import Icons
from app.ui.widgets.scroll_jump import FADE_S, GAP, GLIDE_S, LINGER_S, SIDE, ScrollJump, rest_at
from tests._app import KIVY_CLOCK
from tests.test_settings_scroll import _fold, _frames, _shown, _tap

WHERE = pytest.mark.parametrize("where", ["settings", "history"])


def _jump(widget) -> ScrollJump:
    return next(w for w in widget.walk() if isinstance(w, ScrollJump))


def _arrow(jump: ScrollJump) -> str | None:
    """The way the button shown points, None when there is none: one gone is detached, never left transparent."""
    if jump.button.parent is None:
        return None
    assert jump.button.opacity == 1 and not jump.button.disabled
    return {Icons.ARROW_DOWN: "down", Icons.ARROW_UP: "up"}[jump.button.icon]


def _finger(jump: ScrollJump, down: float, *, lift: bool = True, seconds: float = 0.2) -> UnitTestTouch:
    """A finger drags the list `down` dp towards its end (up the glass), or back; it rests before it lifts: no fling."""
    x, y = jump.to_window(jump.x + dp(40), jump.center_y)
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    for k in range(1, 11):
        KIVY_CLOCK.run(seconds / 10)
        touch.touch_move(x, y + dp(down) * k / 10)
    if lift:
        KIVY_CLOCK.run(0.3)
        touch.touch_up()
        _frames()
    return touch


def _wheel(jump: ScrollJump, button: str) -> None:
    touch = UnitTestTouch(*jump.to_window(*jump.center))
    touch.profile = [*touch.profile, "button"]
    touch.button = button
    touch.touch_down()
    touch.touch_up()
    _frames()


def _at(jump: ScrollJump, y: float) -> None:
    rest_at(jump._view, y)
    _frames()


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


@WHERE
def test_the_arrow_points_the_way_the_finger_moves_the_list(request, where):
    jump = _jump(request.getfixturevalue(where))
    _at(jump, 0.5)
    assert _arrow(jump) is None  # moved in code: nobody is on the way anywhere
    _finger(jump, 120)
    assert _arrow(jump) == "down"
    _finger(jump, -120)
    assert _arrow(jump) == "up"


@WHERE
def test_it_goes_once_the_list_has_stood_still(request, where):
    jump = _jump(request.getfixturevalue(where))
    _at(jump, 0.5)
    _finger(jump, 120)
    KIVY_CLOCK.run(LINGER_S - 0.5)
    assert _arrow(jump) == "down"
    KIVY_CLOCK.run(0.5 + FADE_S + 0.1)
    assert _arrow(jump) is None


def test_it_waits_from_a_slow_drags_last_move_not_from_its_first(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _finger(jump, 120, seconds=1.2)  # ... then 0.3 s at rest before the lift
    KIVY_CLOCK.run(LINGER_S - 0.7)
    assert _arrow(jump) == "down"


def _flick(jump: ScrollJump) -> None:
    """A quick flick up the page: the list goes on towards its end after the finger lifts."""
    x, y = jump.to_window(jump.x + dp(40), jump.center_y)
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    for k in range(1, 7):
        KIVY_CLOCK.run(0.01)
        touch.touch_move(x, y + dp(240) * k / 6)
    touch.touch_up()
    KIVY_CLOCK.run(0.05)


def test_it_waits_from_the_end_of_a_fling_not_from_the_fingers_lift(history):
    view, jump = history.session_list._rv, _jump(history)
    _at(jump, 0.9)
    _flick(jump)
    last = [None]

    def still():
        before, last[0] = last[0], view.scroll_y
        return before == view.scroll_y
    KIVY_CLOCK.run(10, until=still)
    KIVY_CLOCK.run(LINGER_S - 0.3)
    assert _arrow(jump) == "down"


def test_it_stays_under_a_finger_that_rests_on_it(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _finger(jump, 120)
    KIVY_CLOCK.run(LINGER_S - 0.3)
    touch = UnitTestTouch(*jump.to_window(*jump.button.center))
    touch.touch_down()
    KIVY_CLOCK.run(1)
    assert _arrow(jump) == "down"
    touch.touch_up()


def test_a_list_moved_again_as_it_fades_keeps_it_whole(settings):
    jump = _jump(settings)
    _at(jump, 0.3)
    _finger(jump, 40)
    KIVY_CLOCK.run(LINGER_S + FADE_S, until=lambda: jump.button.opacity < 0.7)
    _wheel(jump, "scrollup")  # one step, over before the fade would be
    KIVY_CLOCK.run(2 * FADE_S)
    assert _arrow(jump) == "down"


def test_it_goes_when_the_page_gets_shorter_than_a_jump(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _finger(jump, 120)
    assert _arrow(jump) == "down"
    _fold(settings, "Help & Troubleshooting")._toggle()
    _frames()
    KIVY_CLOCK.run(FADE_S + 0.1)
    assert _arrow(jump) is None


def test_a_wheel_shows_it_too(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _wheel(jump, "scrollup")  # Kivy's name for a wheel turned towards the user: the page goes to its end
    assert _arrow(jump) == "down"
    _wheel(jump, "scrolldown")
    _wheel(jump, "scrolldown")
    assert _arrow(jump) == "up"


@pytest.mark.parametrize(("from_end", "down"), [("top", -40), ("end", 40)])
def test_within_a_screen_of_the_end_it_points_to_there_is_none(settings, from_end, down):
    jump, view = _jump(settings), settings._settings_scroll
    share = view.height * 0.9 / (view.viewport_size[1] - view.height)  # 0.9 of a screen from that end
    _at(jump, 1 - share if from_end == "top" else share)
    _finger(jump, down)
    assert _arrow(jump) is None
    _finger(jump, -3 * down)  # the other end is far
    assert _arrow(jump) == ("down" if from_end == "top" else "up")


def test_a_finger_that_trembles_does_not_turn_the_arrow(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    touch = _finger(jump, 120, lift=False)
    touch.touch_move(touch.x, touch.y - dp(6))
    _frames()
    assert _arrow(jump) == "down"
    touch.touch_move(touch.x, touch.y - dp(30))
    _frames()
    assert _arrow(jump) == "up"
    touch.touch_up()


def test_a_fold_opened_by_a_tap_moves_the_page_without_it(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _fold(settings, "Help & Troubleshooting")._set_collapsed(True)
    _frames()
    header = _fold(settings, "Help & Troubleshooting")._header
    _tap(*header.to_window(*header.center))  # its long text comes up under the header
    _frames()
    assert _arrow(jump) is None


def test_a_list_that_fits_has_none():
    holder, screen = _shown(360, 900)
    try:
        _fold(screen, "User Profile")._set_collapsed(True)  # every fold closed: the headers fit
        _frames()
        assert screen._accordion.height < screen._settings_scroll.height
        _finger(_jump(screen), 120)
        assert _arrow(_jump(screen)) is None
    finally:
        Window.remove_widget(holder)


def _tap_button(jump: ScrollJump, after: float = GLIDE_S + 0.3) -> None:
    _tap(*jump.button.to_window(*jump.button.center), after=after)
    if after:
        _frames()


@WHERE
def test_a_tap_jumps_to_the_end_and_back_to_the_top(request, where):
    jump = _jump(request.getfixturevalue(where))
    view = jump._view
    _at(jump, 1)
    _finger(jump, 120)
    _tap_button(jump)
    assert view.scroll_y == pytest.approx(0, abs=0.01) and _arrow(jump) is None  # there: nowhere left to jump
    _finger(jump, -120)
    assert _arrow(jump) == "up"
    _tap_button(jump)
    assert view.scroll_y == pytest.approx(1, abs=0.01) and _arrow(jump) is None


def test_a_tap_on_it_as_it_fades_still_jumps(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _finger(jump, 120)
    KIVY_CLOCK.run(LINGER_S + FADE_S, until=lambda: jump.button.opacity < 0.7)
    assert jump.button.parent is not None
    _tap_button(jump)
    assert jump._view.scroll_y == pytest.approx(0, abs=0.01)


def test_it_is_a_40_dp_circle_in_its_touch_box_centred_over_the_bottom(settings):
    jump = _jump(settings)
    _at(jump, 0.5)
    _finger(jump, 120)
    button = jump.button
    assert (button.width, button.height, button._radius()) == (SIDE, SIDE, dp(20))
    x, y, w, h = button.painted()
    assert (w, h) == (dp(40), dp(40)) and (x + w / 2, y + h / 2) == pytest.approx(button.center)
    assert button.center_x == pytest.approx(jump.center_x) and button.y == pytest.approx(jump.y + GAP)


def test_a_jump_tapped_while_the_list_still_flings_lands_at_the_end(settings):
    # A position set beside Kivy's scroll effect is overwritten by a fling still in flight; the jump goes through it.
    view, jump = settings._settings_scroll, _jump(settings)
    _at(jump, 0.9)
    _flick(jump)
    assert abs(view.effect_y.velocity) > 100 and _arrow(jump) == "down"  # still flinging
    _tap_button(jump)
    assert view.scroll_y == pytest.approx(0, abs=0.01)


def _gliding(jump: ScrollJump) -> None:
    """A jump to the end, on its way."""
    _at(jump, 1)
    _finger(jump, 120)
    _tap_button(jump, after=0)
    KIVY_CLOCK.run(1.5, until=lambda: jump._view.scroll_y < 0.8)


def test_a_jump_glides_rather_than_snaps(settings):
    view, jump = settings._settings_scroll, _jump(settings)
    _gliding(jump)
    seen = []
    KIVY_CLOCK.run(1.5, until=lambda: seen.append(view.scroll_y) or view.scroll_y < 0.01)
    assert any(0.02 < y < 0.75 for y in seen), f"no frame on the way to the end: {seen[:5]}"
    assert view.scroll_y == pytest.approx(0, abs=0.01)


def test_a_finger_on_the_list_stops_a_glide(settings):
    view, jump = settings._settings_scroll, _jump(settings)
    _gliding(jump)
    touch = UnitTestTouch(*view.to_window(view.center_x, view.center_y))
    touch.touch_down()
    caught = view.scroll_y
    KIVY_CLOCK.run(GLIDE_S)
    touch.touch_up()
    KIVY_CLOCK.run(0.3)
    assert caught > 0.02 and view.scroll_y == pytest.approx(caught, abs=0.02)


def test_a_new_history_list_during_a_glide_starts_at_the_top(history):
    jump, rv = _jump(history), history.session_list._rv
    _gliding(jump)
    history.session_list.show(list(history.session_list.shown), "No sessions yet")  # a reload: a session saved or deleted meanwhile
    KIVY_CLOCK.run(GLIDE_S + 0.2)
    assert rv.scroll_y == pytest.approx(1, abs=0.01)
