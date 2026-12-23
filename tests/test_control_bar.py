"""The Session screen's control bar holds only the buttons the session's state takes, through every way a session starts,
pauses and ends (#187)."""
import pytest
from kivy.input import motionevent
from kivy.tests.common import UnitTestTouch

from app.session.session_watch import SessionWatch
from app.ui.live_session import LiveSessionScreen
from app.ui.session_sections import control_bar
from app.ui.session_sections.control_bar import ControlBar
from app.ui.theme import THEMES, C, F, Icons
from tests._app import (
    IDLE,
    KIVY_CLOCK,
    PAUSED,
    RUNNING,
    FedSession,
    HeadsetSession,
    frames,
    on_window,
    popup_titles,
    popups,
    session_buttons,
    settle,
    start_connecting,
    start_ticked_by_hand,
    tap,
)


@pytest.fixture(autouse=True)
def look_put_back():
    theme = C.theme_name
    yield
    C.set_theme(theme)
    F.set_scale(1.0)


def _header(app):
    return app._live_screen.header


def _touch(button) -> UnitTestTouch:
    return UnitTestTouch(*button.to_window(*button.center))


_LIFTED = 0.25  # seconds: a page hands a button its finger's lift 0.2 s late (Kivy's ScrollView)


def _tap(button) -> None:
    touch = _touch(button)
    touch.touch_down()
    touch.touch_up()
    KIVY_CLOCK.advance(_LIFTED)


# ---- the buttons of each state ----


def test_a_session_changes_the_bar_as_it_starts_pauses_resumes_and_is_stopped(fresh_app):
    app = fresh_app
    assert session_buttons(app) == IDLE
    start_ticked_by_hand(app, ticks=2)
    assert session_buttons(app) == RUNNING
    app._live_screen.controls.pause.dispatch("on_release")
    frames()
    assert session_buttons(app) == PAUSED
    app._live_screen.controls.resume.dispatch("on_release")
    frames()
    assert session_buttons(app) == RUNNING
    app._live_screen.controls.stop.dispatch("on_release")
    (confirm,) = popups()
    assert confirm.title == "Stop session?" and session_buttons(app) == RUNNING  # nothing ends before the answer
    tap(confirm.content, "Stop")
    frames()
    assert session_buttons(app) == IDLE and app._live_screen.end_card.session_id is not None


def test_a_paused_session_is_stopped_through_the_same_question(fresh_app):
    app = fresh_app
    start_ticked_by_hand(app, ticks=2)
    app._controls.toggle_pause()
    frames()
    app._live_screen.controls.stop.dispatch("on_release")
    (confirm,) = popups()
    assert confirm.title == "Stop session?" and session_buttons(app) == PAUSED
    tap(confirm.content, "Stop")
    frames()
    assert session_buttons(app) == IDLE and app._live_screen.end_card.session_id is not None


def test_the_timer_ending_a_session_leaves_the_idle_buttons(fresh_app, monkeypatch):
    fed = FedSession(fresh_app, monkeypatch)
    fed.end_by_timer_on_next_tick()
    fed.tick()
    assert session_buttons(fresh_app) == IDLE


def test_a_lost_signal_ending_a_session_leaves_the_idle_buttons(fresh_app, monkeypatch):
    session = HeadsetSession(fresh_app, monkeypatch)
    assert session_buttons(fresh_app) == RUNNING
    session.since_packet = SessionWatch.STALE_DATA_THRESHOLD + 1
    session.tick()
    assert session_buttons(fresh_app) == IDLE


def test_the_running_buttons_come_with_the_headsets_first_data(fresh_app, monkeypatch):
    """Until then nothing can be paused, stopped or marked, and the connecting card holds Cancel."""
    session = HeadsetSession(fresh_app, monkeypatch, start=False)
    assert fresh_app._session.connecting() and session_buttons(fresh_app) == IDLE
    session.connected, session.since_packet = True, 0.2
    session.tick()
    assert session_buttons(fresh_app) == RUNNING


def test_a_start_that_looks_for_a_headset_keeps_the_idle_buttons(fresh_app, monkeypatch):
    app, found = fresh_app, []
    app._user_settings.change("use_mock", False)
    monkeypatch.setattr(app._headset, "find_paired", found.append)
    app._controls.start()
    assert len(found) == 1 and app._live_screen.connect_overlay.opacity > 0 and session_buttons(app) == IDLE
    found[0]([])  # none paired
    assert session_buttons(app) == IDLE


def test_a_button_the_state_does_not_take_is_off_the_screen_not_greyed(fresh_app):
    """A disabled widget takes the taps on whatever it overlaps."""
    bar = fresh_app._live_screen.controls
    for show in (bar.show_idle, bar.show_running, bar.show_paused):
        show()
        assert not any(button.disabled for button in bar.children)


# ---- a paused session says so ----


def test_the_header_reads_paused_until_the_session_resumes(fresh_app, monkeypatch):
    app = fresh_app
    fed = FedSession(app, monkeypatch)
    fed.metrics["state"] = "Subtle Distraction"
    fed.tick()
    app._controls.toggle_pause()
    frames()
    assert _header(app)._state_label.text == "Paused"
    assert list(_header(app)._state_label.color) == list(C.TEXT)
    app._controls.toggle_pause()
    frames()
    assert _header(app)._state_label.text == "Subtle Distraction"  # the last tick's, until the next


def test_a_session_resumed_before_its_first_reading_reads_running(fresh_app):
    """No state was measured yet."""
    app = fresh_app
    start_ticked_by_hand(app)
    for shown in ("Paused", "Running"):
        app._controls.toggle_pause()
        frames()
        assert _header(app)._state_label.text == shown


def test_a_pause_on_target_puts_the_sign_out_and_reads_paused(fresh_app, monkeypatch):
    app = fresh_app
    fed = FedSession(app, monkeypatch)
    _header(app).set_shamatha(True)
    app._controls.toggle_pause()
    frames()
    assert not _header(app)._shamatha_active and _header(app)._state_label.text == "Paused"
    assert fed.app._session.manager.state.name == "PAUSED"


def test_a_paused_session_still_reads_paused_after_the_screen_was_locked(fresh_app, monkeypatch):
    app = fresh_app
    FedSession(app, monkeypatch).tick()
    app._controls.toggle_pause()
    frames()
    app.on_pause()
    app.on_resume()
    frames()
    assert _header(app)._state_label.text == "Paused" and session_buttons(app) == PAUSED


# ---- taps around a change of the bar ----


@pytest.fixture
def screen():
    """The Session screen on the window, its buttons' taps in `screen.taps`."""
    live = LiveSessionScreen()
    live.taps = []
    for name in ("start", "pause", "stop", "mark"):
        setattr(live.controls, f"on_{name}", lambda name=name: live.taps.append(name))
    with on_window(live):
        settle()
        yield live


@pytest.mark.parametrize("seconds", [0.0, 0.3], ids=["a quick tap", "a held one"])
@pytest.mark.parametrize("held", ["pause", "stop", "mark"])
def test_a_finger_on_a_button_as_the_session_ends_by_itself_presses_nothing(screen, held, seconds):
    """The timer ends the session under the finger. The page hands a quick tap down as the finger lifts, by then on Start
    (a new session, through the saved card); a held one is on the button that left, whose Stop would cancel a session
    already saved."""
    bar = screen.controls
    bar.show_running()
    settle()
    KIVY_CLOCK.advance(1)
    touch = _touch(getattr(bar, held))
    touch.touch_down()
    KIVY_CLOCK.advance(seconds)
    settle()
    assert getattr(bar, held).state == ("down" if seconds else "normal")
    bar.show_idle()
    settle()
    touch.touch_up()
    KIVY_CLOCK.advance(_LIFTED)
    assert screen.taps == [] and getattr(bar, held).state == "normal"
    KIVY_CLOCK.advance(1)
    _tap(bar.start)
    assert screen.taps == ["start"]


def test_every_button_of_every_state_takes_its_tap(screen):
    bar = screen.controls
    for show, expected in ((bar.show_idle, {"start"}), (bar.show_running, {"pause", "stop", "mark"}),
                           (bar.show_paused, {"pause", "stop"})):
        show()
        settle()
        KIVY_CLOCK.advance(1)
        screen.taps.clear()
        for button in [b for b in bar.children if b is not bar.duration.button]:
            _tap(button)
        assert set(screen.taps) == expected and len(screen.taps) == len(expected)


def test_a_finger_on_a_button_of_a_bar_shown_again_as_it_was_presses_it(screen):
    bar = screen.controls
    bar.show_running()
    settle()
    KIVY_CLOCK.advance(1)
    touch = _touch(bar.mark)
    touch.touch_down()
    KIVY_CLOCK.advance(0.3)
    bar.show_running()
    touch.touch_up()
    KIVY_CLOCK.advance(_LIFTED)
    assert screen.taps == ["mark"]


def test_the_first_buttons_take_a_tap_at_once():
    """They took no others' place."""
    with KIVY_CLOCK.held():
        live, taps = LiveSessionScreen(), []
        live.controls.on_start = lambda: taps.append("start")
        with on_window(live):
            settle()
            _tap(live.controls.start)
    assert taps == ["start"]


def test_the_buttons_take_their_taps_after_the_clock_was_set_back(screen, monkeypatch):
    """By hand or by the network: a touch's time is the wall clock's."""
    bar = screen.controls
    bar.show_running()
    settle()
    for module in (motionevent, control_bar):
        monkeypatch.setattr(module, "time", lambda: KIVY_CLOCK.time() - 3600)
    KIVY_CLOCK.advance(1)
    _tap(bar.pause)
    assert screen.taps == ["pause"]


@pytest.mark.parametrize(("apart", "lasting"), [(0.1, 0.0), (0.25, 0.0), (0.2, 0.2)])
@pytest.mark.parametrize("across", [0.1, 0.5, 0.95])
def test_a_double_tap_on_start_only_starts(fresh_app, across, apart, lasting):
    """The mock session runs at once: the second tap falls on the running bar, its Pause or its Stop by the place."""
    app = fresh_app
    with KIVY_CLOCK.held(), on_window(app._float_root):  # a slow start would count towards the time between the taps
        settle()
        KIVY_CLOCK.advance(1)
        start = app._live_screen.controls.start
        place = start.to_window(start.x + start.width * across, start.center_y)
        start_ticked_by_hand(app)
        KIVY_CLOCK.advance(apart)
        touch = UnitTestTouch(*place)
        touch.touch_down()
        KIVY_CLOCK.advance(lasting)
        touch.touch_up()
        KIVY_CLOCK.advance(_LIFTED)
        frames()
        assert session_buttons(app) == RUNNING and popup_titles() == []


def test_a_second_tap_on_start_does_nothing_while_the_headset_connects(fresh_app, monkeypatch):
    app = fresh_app
    with on_window(app._float_root):
        settle()
        start = app._live_screen.controls.start
        start_connecting(app, monkeypatch)
        settle()
        run = app._session.run
        _tap(start)
        assert app._session.run is run and popup_titles() == []


@pytest.mark.parametrize("state", ["connecting", "running", "paused"])
def test_a_second_start_leaves_the_first_ones_session(fresh_app, monkeypatch, state):
    """Two fingers on Start lift one after the other: the first one's session goes on, its reader the only one."""
    app = fresh_app
    HeadsetSession(app, monkeypatch, start=state != "connecting")
    if state == "paused":
        app._controls.toggle_pause()
        frames()
    run, phase = app._session.run, app._session.run.phase
    app._controls.start()
    assert app._session.run is run and run.phase is phase and app._session.live()


# ---- its look ----


@pytest.mark.parametrize("theme", list(THEMES))
def test_one_button_is_filled_in_each_state_and_none_in_the_delete_colour(screen, theme):
    """Red is for what destroys: Stop saves the session."""
    C.set_theme(theme)
    bar = screen.controls
    for show, filled in ((bar.show_idle, bar.start), (bar.show_running, bar.stop), (bar.show_paused, bar.stop)):
        show()
        settle()
        assert [b for b in bar.children if not b.tonal] == [filled]
        assert list(filled.bg_color) == list(C.ACCENT) and list(filled.bg_pressed) == list(C.ACCENT_DIM)
        assert all(list(b.bg_color)[:3] != pytest.approx(list(C.DANGER)[:3]) for b in bar.children)


def test_resume_has_the_icon_of_start_not_of_pause():
    bar = ControlBar()
    assert (bar.start.icon, bar.pause.icon, bar.resume.icon) == (Icons.PLAY, Icons.PAUSE, Icons.PLAY)


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_every_button_holds_its_word_on_one_line_at_the_phones_width(phone, scale):
    F.set_scale(scale)
    screen = LiveSessionScreen()
    phone.add_widget(screen)
    bar = screen.controls
    for show in (bar.show_idle, bar.show_running, bar.show_paused):
        show()
        settle()
        for button in bar.children:
            assert button.fits_on_one_line(button.width), (scale, button.text, button.width)
            assert button.x >= bar.x and button.right <= bar.right + 1, (scale, button.text)
