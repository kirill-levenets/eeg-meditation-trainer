"""The Session screen's tips: where a bubble stands, which tip shows when, and that a closed one stays closed."""
import pytest
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

from app.eeg.neurosky_stream import NeuroSkyStream
from app.settings.registry import stored_value
from app.ui import tips
from app.ui.help_texts import load_help_topics
from app.ui.theme import S
from app.ui.tips import GRAPH, IN_ORDER, LENGTH, START, TARGET
from app.ui.widgets.tip import _WIDEST, TAIL_H, TipBubble, bubble_place
from tests._app import (
    FedSession,
    calls_of,
    frames,
    on_window,
    program_mode,
    raw_sample,
    reload_with,
    saved_session,
    settle,
    start_connecting,
    tap,
    tick,
)

AREA = (10.0, 10.0, 340.0, 700.0)
SIZE = (300.0, 100.0)


@pytest.mark.parametrize(("target", "above"), [
    ((160, 40, 60, 48), True),  # near the bottom, Start's place: over it
    ((160, 650, 60, 48), False),  # near the top: under it
    ((160, 340, 60, 48), True),  # room on both sides: over it, the finger comes from below
])
def test_a_bubble_stands_where_there_is_room_and_its_tail_touches_the_target(target, above):
    x, y, tail_x, stands_above = bubble_place(target, SIZE, AREA)
    assert stands_above == above
    assert y == (target[1] + target[3] + TAIL_H if above else target[1] - TAIL_H - SIZE[1])
    assert target[0] <= tail_x <= target[0] + target[2]


@pytest.mark.parametrize(("y", "above"), [(60, True), (100, False)])
def test_with_room_on_neither_side_a_bubble_takes_the_roomier_one(y, above):
    """A phone held sideways."""
    area = (10, 10, 700, 200)
    _x, at_y, _tail, stands_above = bubble_place((160, y, 60, 48), SIZE, area)
    assert stands_above == above and area[1] <= at_y <= area[1] + area[3] - SIZE[1]


@pytest.mark.parametrize("target", [(10, 300, 10, 48), (340, 300, 10, 48), (0, 0, 360, 720), (10, 705, 340, 0)])
def test_a_bubble_never_leaves_the_area_nor_its_tail_the_bubble(target):
    x, y, tail_x, _above = bubble_place(target, SIZE, AREA)
    assert AREA[0] <= x and x + SIZE[0] <= AREA[0] + AREA[2]
    assert AREA[1] <= y and y + SIZE[1] <= AREA[1] + AREA[3]
    assert x + S.RADIUS < tail_x < x + SIZE[0] - S.RADIUS


@pytest.fixture
def app(fresh_app):
    """On the window, on a profile that has seen no tip."""
    with on_window(fresh_app._float_root):
        reload_with(fresh_app, tips_done="")
        frames()
        yield fresh_app


def _shown(app) -> str | None:
    """The tip on the screen, by its key: the one whose bubble is attached."""
    frames()
    bubbles = [w for w in app._live_screen.overlays.children if isinstance(w, TipBubble)]
    assert len(bubbles) <= 1
    return next((key for key, tip in app._tips._tips.items() if bubbles and tip.text == bubbles[0].label.text), None)


def _bubble(app) -> TipBubble:
    [bubble] = [w for w in app._live_screen.overlays.children if isinstance(w, TipBubble)]
    return bubble


def _got_it(app) -> None:
    tap(_bubble(app), "Got it")


def _stored(app) -> set[str]:
    return set((app._db.get_user_setting(app._current_user_id, "tips_done") or "").split())


def _end(app) -> None:
    """The session ends and its card is closed."""
    app._controls.stop_and_save()
    frames()
    assert app._live_screen.end_card.parent is not None and _shown(app) is None
    app._live_screen.end_card.hide()


def test_a_new_profile_meets_the_tips_one_per_moment_and_never_again(app, monkeypatch):
    assert _shown(app) == START
    fed = FedSession(app, monkeypatch)
    for _ in range(2):  # the session's own line starts at the second: till then the tip would jump from the idle one
        assert _shown(app) is None
        fed.tick()
    assert _shown(app) == GRAPH and _stored(app) == {START}  # it connected: Start's tip has done its work
    graphs = app._live_screen.graphs
    left, _y, width, _h = graphs.metrics.threshold_place
    plot_left, _bottom, plot_width, _height = graphs.metrics._plot_rect()
    assert left > plot_left + plot_width / 2 and left + width == pytest.approx(plot_left + plot_width)  # two ticks long
    assert _bubble(app)._target[1:4:2] == pytest.approx((app._live_screen.overlays.to_widget(
        *graphs.metrics.to_window(left, graphs.metrics.threshold_place[1]))[1], 0))  # at the line, not the graph
    assert not [w for w in _bubble(app).walk() if getattr(w, "text", None) == "More"]  # a session runs: nowhere to go
    app._controls.toggle_pause()
    assert _shown(app) == GRAPH
    app._controls.toggle_pause()
    graphs.show_view("raw")
    assert _shown(app) is None  # its graph is off the page
    graphs.show_view("metrics")
    app._fullscreen.present(graphs.metrics)
    assert _shown(app) is None
    app._fullscreen.close()
    assert _shown(app) == GRAPH
    _got_it(app)
    assert _shown(app) is None
    _end(app)
    assert _shown(app) == TARGET
    _got_it(app)
    assert _shown(app) is None  # the next one waits for another session's end
    fed = FedSession(app, monkeypatch)
    assert _shown(app) is None
    _end(app)
    assert _shown(app) == LENGTH
    _got_it(app)
    assert _stored(app) == set(IN_ORDER) and _shown(app) is None
    app._activate_user(app._current_user_id)
    assert _shown(app) is None


def test_a_session_that_ran_under_a_screen_lock_needs_no_start_tip(app, monkeypatch):
    """It connected and ended between two frames: the app draws none while the phone is locked."""
    assert _shown(app) == START
    start_connecting(app, monkeypatch)
    monkeypatch.setattr(NeuroSkyStream, "is_connected", property(lambda _stream: True))
    monkeypatch.setattr(NeuroSkyStream, "seconds_since_last_packet", property(lambda _stream: 0.2))
    monkeypatch.setattr(app._real_stream, "read_sample", raw_sample)
    tick(app)
    tick(app)
    app._controls.stop_and_save()
    frames()
    app._live_screen.end_card.hide()
    assert _stored(app) == {START} and _shown(app) == TARGET


def test_a_session_saved_by_an_app_closed_under_a_lock_needs_no_start_tip(app):
    """Its events never came; the profile has nothing stored but the tips it closed: none."""
    saved_session(app)
    app._activate_user(app._current_user_id)
    assert _shown(app) == TARGET


def test_a_closed_start_tip_brings_no_other_before_a_first_session(app):
    _shown(app)
    _got_it(app)
    app._activate_user(app._current_user_id)  # the app opened again
    assert _shown(app) is None


def test_a_graph_tip_nobody_closed_holds_back_none_of_the_others(app, monkeypatch):
    """Eyes closed, a session is meditated through to its end."""
    fed = FedSession(app, monkeypatch)
    fed.tick()
    fed.tick()
    assert _shown(app) == GRAPH
    _end(app)
    assert _shown(app) == TARGET


def test_a_profile_done_with_them_has_none_of_the_last_ones_left_on_the_screen(app):
    first, other = app._current_user_id, app._db.create_user("second")
    app._db.set_user_setting(other, "tips_done", " ".join(IN_ORDER))
    assert _shown(app) == START
    app._activate_user(other)
    assert _shown(app) is None
    app._activate_user(first)
    assert _shown(app) == START


def test_waiting_for_its_time_a_tip_reads_nothing_from_the_database(app, monkeypatch):
    saved_session(app)
    reload_with(app, tips_done=f"{START} {GRAPH}")
    program_mode(app, [{"minutes": 5, "formula": "meditation_score", "target": 60}])
    frames()
    reads = calls_of(monkeypatch, app._program_settings, "programs")
    assert _shown(app) is None and not reads


def test_doing_what_a_tip_tells_of_closes_it(app):
    saved_session(app)
    reload_with(app, tips_done=f"{START} {GRAPH}")
    assert _shown(app) == TARGET
    app._live_screen.stats.target_slot.dispatch("on_release")
    assert _stored(app) == {START, GRAPH, TARGET}
    reload_with(app, tips_done=f"{START} {GRAPH} {TARGET}")
    assert _shown(app) == LENGTH
    app._live_screen.controls.picker.button.dispatch("on_release")
    assert _stored(app) == set(IN_ORDER)


def test_a_control_used_before_its_tip_came_needs_no_tip(app):
    app._live_screen.controls.picker.button.dispatch("on_release")
    assert _stored(app) == {LENGTH} and _shown(app) == START


def test_a_profile_with_sessions_and_nothing_stored_knows_its_first_sessions_tips(fresh_app):
    app = fresh_app
    app._activate_user(app._db.create_user("second"))
    assert app._tips._done == frozenset()  # a new profile has all of them ahead
    saved_session(app)
    app._activate_user(app._current_user_id)
    assert app._tips._done == {START, GRAPH}


def test_each_profile_has_its_own(app):
    first = app._current_user_id
    _shown(app)
    _got_it(app)
    other = app._db.create_user("second")
    app._activate_user(other)
    assert _shown(app) == START
    app._activate_user(first)
    assert _shown(app) is None


def test_a_tip_leaves_the_screen_under_a_card_a_warning_and_another_screen(app):
    screen = app._live_screen
    assert _shown(app) == START
    screen.show_alert("The headset's battery is low")
    assert _shown(app) is None
    screen.hide_alert()
    assert _shown(app) == START
    app._nav.switch("settings")
    assert _shown(app) is None
    app._nav.switch("live_session")
    assert _shown(app) == START
    screen.connect_overlay.show("Connecting to Mock...")
    assert _shown(app) is None
    screen.connect_overlay.hide()


def test_more_opens_the_tips_topic_and_back_returns_to_the_session(app):
    _shown(app)
    tap(_bubble(app), "More")
    assert app._sm.current == "help" and app._help_screen.shown == "start"
    app._nav.on_keyboard(None, 27)
    assert app._sm.current == "live_session" and _shown(app) == START  # More doesn't close it


def test_every_tips_more_leads_to_a_topic_there_is(app):
    topics = {topic.key for topic in load_help_topics("en")}
    assert {tip.topic for tip in app._tips._tips.values()} - {None} <= topics


def test_the_target_tip_waits_for_a_target_to_tap(app):
    """Avg shows none, and a program sets its own: the one on what Start runs comes meanwhile, but not for a program."""
    saved_session(app)
    reload_with(app, tips_done=f"{START} {GRAPH}")
    app._live_screen.stats.set_mode("aggregate")
    assert _shown(app) == LENGTH
    app._live_screen.stats.set_mode("live")
    assert _shown(app) == TARGET
    program_mode(app, [{"minutes": 5, "formula": "meditation_score", "target": 60}])
    assert _shown(app) is None


def test_a_bubble_follows_its_target_and_goes_when_it_scrolls_out_of_view(app, monkeypatch):
    layer, screen = app._tips._layer, app._live_screen
    assert _shown(app) == START
    bubble, start = layer.bubble, screen.controls.start
    _x, top = start.to_window(start.x, start.top)
    assert bubble.to_window(*bubble.pos)[1] == pytest.approx(top + TAIL_H, abs=1) and bubble.height < dp(200)
    screen.graphs.area.height = 3 * screen.page.height  # the page is long: Start is below the fold
    screen.page.scroll_y = 1
    assert _shown(app) is None
    screen.page.scroll_y = 0
    assert _shown(app) == START
    fed = FedSession(app, monkeypatch)
    fed.tick()
    fed.tick()
    assert _shown(app) is None  # the page's end shows, the target's line is off the top
    screen.page.scroll_y = 0.5
    assert _shown(app) == GRAPH


def test_a_tap_on_a_bubble_doesnt_reach_what_it_covers(app, monkeypatch):
    _shown(app)
    bubble, reached = _bubble(app), calls_of(monkeypatch, app._live_screen.page, "on_touch_down")
    x, y = bubble.to_window(*bubble.label.center)  # its text, which takes no tap itself
    for at, count in ((y, 0), (y + bubble.height, 1)):
        finger = UnitTestTouch(x, at)
        finger.touch_down()
        finger.touch_up()
        assert len(reached) == count


@pytest.mark.parametrize(("area", "width"), [(200, 200), (900, _WIDEST)])
def test_a_bubble_is_as_wide_as_the_page_up_to_a_readable_width(area, width):
    bubble = TipBubble("Too easy or too hard? Tap Target to change the score to hold.")
    bubble.point_at((10, 300, 40, 48), (0, 0, area, 700))
    assert bubble.width == width
    settle()
    assert bubble.label.texture_size[0] <= bubble.label.width < width
    assert bubble.height == bubble.label.texture_size[1] + bubble.padding[1] + bubble.padding[3]


def test_the_tips_stop_running_once_all_are_closed(app):
    reload_with(app, tips_done=" ".join(IN_ORDER))
    frames()
    assert not app._tips._following.is_triggered


def test_stored_keys_of_a_tip_that_is_gone_are_kept_and_harmless(app):
    reload_with(app, tips_done="start gone")
    [setting] = [s for s in app._user_settings._store._settings if s.key == "tips_done"]
    assert stored_value(app._db, app._current_user_id, setting) == {START, "gone"}
    assert _shown(app) is None and tips.GRAPH not in app._tips._done
