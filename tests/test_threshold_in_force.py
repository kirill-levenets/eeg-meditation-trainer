"""The Settings threshold is the target in force for a simple session: the sound, the scoring and the SHAMATHA pill
follow it together, from the next tick, and a drag is one change at the value it settles on; a program's segments own
their targets. The live graph steps its threshold line where the ticks' target changes, and so does the session
detail."""

from types import SimpleNamespace

import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.tests.common import UnitTestTouch

from app.session.manager import NO_SCORE, SessionManager, SessionState
from app.session.scoring import target_steps
from app.ui.detail_sections.graphs import detail_graph_data
from app.ui.graph_kinds import GraphKind
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_sections.stats_strip import _TargetSlot
from app.ui.settings_screen import SettingsScreen
from app.ui.user_settings import UserSettings
from app.ui.widgets.rows import SliderRow
from tests._app import (
    KIVY_CLOCK,
    FedSession,
    calls_of,
    frames,
    frames_until,
    popup_message,
    popups,
    program_mode,
    reload_with,
    tap,
    tick_metrics,
)
from tests.test_bt_wait_reconnect import wait  # noqa: F401  (fixture)
from tests.test_session_detail_open import (  # noqa: F401  (fixture)
    _frames,
    _select,
    app,
)

SEGMENTS = [{"minutes": 5, "formula": "shamatha_score", "target": 60},
            {"minutes": 5, "formula": "meditation_score", "target": 80}]


def _simple(app_, monkeypatch, threshold: int = 70) -> FedSession:
    """A simple session against the Settings threshold, its ticks the test's."""
    reload_with(app_, threshold=str(threshold))
    return FedSession(app_, monkeypatch)


def _program(app_, monkeypatch, segments=SEGMENTS, threshold: int = 70) -> FedSession:
    """A program session (the Settings threshold beside it), its ticks the test's."""
    reload_with(app_, threshold=str(threshold))
    program_mode(app_, segments)
    return FedSession(app_, monkeypatch)


def _next_target(app_) -> float:
    return app_._session.manager.add_metric({"shamatha_score": 60.0})["score_target"]


def _settled() -> None:
    """The slider's settle window has passed."""
    KIVY_CLOCK.advance(UserSettings.SETTLE_S)


def test_the_sign_crosses_at_the_base_in_force(fresh_app, monkeypatch):
    fed = _simple(fresh_app, monkeypatch, threshold=50)
    calm = {**tick_metrics(), "shamatha_score": 60.0}
    for _ in range(3):  # three ticks above the base of 50: the pill comes on
        fed.tick(metrics=calm)
    assert fresh_app._session.run.shamatha_active
    fresh_app._controls.apply_threshold(70)  # the slider settled above the score
    for _ in range(3):
        fed.tick(metrics=calm)
    assert not fresh_app._session.run.shamatha_active


def test_the_sound_and_the_sign_read_the_ticks_target_and_the_engine_the_base(fresh_app, monkeypatch):
    # A segment's target reaches the sound through the tick it is scored on; the engine's state keeps the base.
    app_ = fresh_app
    fed = _program(app_, monkeypatch, [{"minutes": 1, "formula": "shamatha_score", "target": 70},
                                       {"minutes": 1, "formula": "shamatha_score", "target": 60}])
    sounded = calls_of(monkeypatch, app_._audio, "update")
    fed.tick()  # the first segment: its target is the base the session started with
    assert sounded[-1][1] == 70 and fed.thresholds[-1] == 70
    app_._session.manager._start_time -= 61  # the next tick is in the second segment, with its own target
    fed.tick()
    assert sounded[-1][1] == 60 and fed.thresholds[-1] == 70
    between = {**tick_metrics(), "shamatha_score": 65.0}  # above the segment's 60, below the base's 70
    for _ in range(3):
        fed.tick(metrics=between)
    assert app_._session.run.shamatha_active  # the sign follows the target the tick is scored on, not the base


def test_a_segment_scored_on_another_metric_counts_the_signs_crossing_anew(fresh_app, monkeypatch):
    fed = _program(fresh_app, monkeypatch, [{"minutes": 1, "formula": "shamatha_score", "target": 60},
                                             {"minutes": 1, "formula": "meditation_score", "target": 70}])
    header = fresh_app._live_screen.header
    for _ in range(3):
        fed.tick(metrics={**tick_metrics(), "shamatha_score": 90.0, "meditation_score": 10.0})
    assert header._shamatha_active and header._state_label.text == "SHAMATHA"
    fresh_app._session.manager._start_time -= 61  # the next tick is in the meditation segment, far under its target
    fed.tick(metrics={**tick_metrics(), "shamatha_score": 90.0, "meditation_score": 10.0})
    assert not header._shamatha_active


def test_a_new_segments_metric_lights_the_sign_after_its_own_three_ticks(fresh_app, monkeypatch):
    fed = _program(fresh_app, monkeypatch, [{"minutes": 1, "formula": "shamatha_score", "target": 60},
                                             {"minutes": 1, "formula": "meditation_score", "target": 70}])
    header = fresh_app._live_screen.header
    for shamatha in (90.0, 90.0, 90.0, 40.0, 40.0):  # lit, then two of the three ticks under it that put it out
        fed.tick(metrics={**tick_metrics(), "shamatha_score": shamatha, "meditation_score": 90.0})
    assert header._shamatha_active
    fresh_app._session.manager._start_time -= 61  # the meditation segment, above its target from its first tick
    for _ in range(2):
        fed.tick(metrics={**tick_metrics(), "shamatha_score": 40.0, "meditation_score": 90.0})
        assert not header._shamatha_active
    fed.tick(metrics={**tick_metrics(), "shamatha_score": 40.0, "meditation_score": 90.0})
    assert header._shamatha_active and header._state_label.text == "On target"


def test_the_sign_follows_the_metric_the_session_is_scored_on_and_says_on_target(fresh_app, monkeypatch):
    reload_with(fresh_app, threshold="70", audio_metric="native_meditation")
    fed = FedSession(fresh_app, monkeypatch)
    header = fresh_app._live_screen.header
    for _ in range(3):  # shamatha above the threshold, the scored metric under it: no sign
        fed.tick(metrics={**tick_metrics(), "shamatha_score": 90.0, "native_meditation": 50.0})
    assert not header._shamatha_active
    for _ in range(3):
        fed.tick(metrics={**tick_metrics(), "shamatha_score": 10.0, "native_meditation": 80.0})
    assert header._shamatha_active and header._state_label.text == "On target"


def test_a_pause_puts_the_sign_out_and_a_resume_lights_it_again_only_after_its_ticks(fresh_app, monkeypatch):
    fed = _simple(fresh_app, monkeypatch, threshold=50)
    header = fresh_app._live_screen.header
    calm = {**tick_metrics(), "shamatha_score": 60.0}
    for _ in range(3):
        fed.tick(metrics=calm)
    assert header._shamatha_active and header._state_label.text == "SHAMATHA"
    for _ in range(2):  # under it, not yet long enough to put it out: two of the three ticks it waits for
        fed.tick(metrics={**calm, "shamatha_score": 40.0})
    assert header._shamatha_active
    fresh_app._controls.toggle_pause()
    _frames()
    assert not header._shamatha_active and not fresh_app._session.run.shamatha_active
    fresh_app._controls.toggle_pause()  # resumed
    for _ in range(2):
        fed.tick(metrics=calm)
    assert not header._shamatha_active  # held above for 1 s only
    fed.tick(metrics=calm)
    assert header._shamatha_active


# ---- one path applies the threshold ----


def test_a_new_threshold_is_the_next_ticks_target_and_the_base(fresh_app, monkeypatch):
    _simple(fresh_app, monkeypatch)
    fresh_app._controls.apply_threshold(85)
    assert _next_target(fresh_app) == 85 and fresh_app._session.manager.threshold == 85  # the one owner, read per tick


def test_a_new_threshold_never_reaches_a_running_program(fresh_app, monkeypatch):
    # A settle that lands late, or the profile's settings reloaded (re-picking the active profile), mid-program.
    fed = _program(fresh_app, monkeypatch)
    fed.tick()
    fresh_app._controls.apply_threshold(85)
    assert _next_target(fresh_app) == 60 and fresh_app._session.manager.threshold == 60  # the segment's stays in force


def test_after_a_program_session_the_slider_applies_again_in_simple_mode(fresh_app, monkeypatch):
    app_ = fresh_app
    _program(app_, monkeypatch).tick()
    app_._controls.stop_and_save()
    frames()
    app_._program_settings.on_mode_change("simple")
    app_._settings_screen.threshold.value = 85
    _settled()
    assert app_._session.manager.threshold == 85


def test_a_slider_drag_is_one_change_at_the_value_it_settles_on(fresh_app, monkeypatch):
    # A drag from 70 to 85 used to put every step in force: ticks scored against 72, 76, 81..., each a step of the line.
    app_ = fresh_app
    _simple(app_, monkeypatch)
    for v in range(71, 86):
        app_._settings_screen.threshold.value = v
        assert _next_target(app_) == 70  # still the value in force while the slider moves
    _settled()
    assert _next_target(app_) == 85
    assert app_._session.manager.compute_statistics()["score_targets"] == "[70, 85]"
    assert app_._db.get_user_setting(app_._current_user_id, "threshold") == "85"  # written once it settled too


def test_a_session_waiting_for_the_headset_starts_with_the_threshold_set_during_the_wait(wait):  # noqa: F811
    a, stream, tick = wait
    tick(6.0, connected=True)
    a._controls.apply_threshold(85)
    tick(7.0, connected=True, bands=5.0, packet=True)
    assert a._session.manager.state == SessionState.RUNNING
    assert _next_target(a) == 85


# ---- the tick: stored row, mirror, live graph ----


def _points_drawn(app_, monkeypatch) -> list[tuple]:
    """Each point the live graph is given from here on, as (threshold, scored series)."""
    drawn, add = [], app_._live_screen.graphs.metrics.add_point
    monkeypatch.setattr(app_._live_screen.graphs.metrics, "add_point",
                        lambda m, **kw: (drawn.append((kw.get("threshold"), kw.get("scored"))), add(m, **kw))[1])
    return drawn


def test_each_ticks_row_and_mirror_point_record_its_target(fresh_app, monkeypatch):
    app_ = fresh_app
    fed = _simple(app_, monkeypatch)
    drawn = _points_drawn(app_, monkeypatch)
    for i in range(3):
        if i == 2:
            app_._controls.apply_threshold(85)
        fed.tick(metrics=tick_metrics(seed=80.0))
    assert [(r["score_key"], r["score_value"], r["score_target"]) for r in app_._session.recorder._buffer] == [
        ("shamatha_score", 80.0, 70), ("shamatha_score", 80.0, 70), ("shamatha_score", 80.0, 85)]
    assert [(m["score_target"], m["score_key"]) for m in app_._shown.mirror.metrics] == [
        (70, "shamatha_score"), (70, "shamatha_score"), (85, "shamatha_score")]
    assert drawn == [(70, "shamatha_score"), (70, "shamatha_score"), (85, "shamatha_score")]


def test_each_ticks_screen_update_shows_the_score_as_of_that_tick(fresh_app, monkeypatch):
    """The score is taken with the tick, not when the main thread gets to it (#113)."""
    app_ = fresh_app
    fed = _simple(app_, monkeypatch)
    shown = calls_of(monkeypatch, app_._live_screen.stats, "update")
    for _ in range(3):
        fed.tick(metrics=tick_metrics(seed=80.0), shown=False)  # the main thread held
    frames()
    assert [score.time_above for (score,) in shown] == [0.5, 1.0, 1.5]


def test_a_programs_ticks_carry_each_segments_scored_series_to_the_graph_and_the_mirror(fresh_app, monkeypatch):
    """The live line's colouring per point (#113): a tick past the boundary is scored, drawn and mirrored on the next
    segment's series."""
    app_ = fresh_app
    fed = _program(app_, monkeypatch, [{"minutes": 1, "target": 70, "formula": "shamatha_score"},
                                       {"minutes": 1, "target": 60, "formula": "meditation_score"}])
    drawn = _points_drawn(app_, monkeypatch)
    fed.tick(metrics=tick_metrics(seed=80.0))
    app_._session.manager._start_time -= 61  # the next tick is past the first segment's minute
    fed.tick(metrics={**tick_metrics(seed=80.0), "meditation_score": 55.0})
    keys = ["shamatha_score", "meditation_score"]
    assert [m["score_key"] for m in app_._shown.mirror.metrics] == keys
    assert [scored for _threshold, scored in drawn] == keys


def test_a_tick_the_session_paused_under_is_not_recorded(fresh_app, monkeypatch):
    # The pause lands between the tick's RUNNING check and its scoring: the tick isn't part of the session, so it
    # leaves no row and no graph point (it used to be stored, unscored).
    app_ = fresh_app
    fed = _simple(app_, monkeypatch)
    real_add = app_._session.manager.add_metric

    def pause_first(metric):
        app_._session.manager.pause()
        return real_add(metric)

    monkeypatch.setattr(app_._session.manager, "add_metric", pause_first)
    app_._controls.mark()
    fed.tick()
    assert app_._session.recorder._buffer == [] and len(app_._shown.mirror.metrics) == 0
    assert app_._live_screen.graphs.metrics.total_points == 0
    assert app_._session.run.pending_marker  # it goes on the next tick that is recorded


def test_the_live_graph_reloaded_from_the_mirror_steps_its_line(fresh_app, monkeypatch):
    # After a screen lock the graph is refilled from the mirror: the steps come back with the data.
    app_ = fresh_app
    fed = _simple(app_, monkeypatch)
    for i in range(4):
        if i == 2:
            app_._controls.apply_threshold(85)
        fed.tick(metrics=tick_metrics(seed=80.0))
    app_._live_screen.graphs.metrics.set_threshold_steps(None)
    app_._live_screen.graphs.load_mirror(app_._shown.mirror.snapshot())
    assert app_._live_screen.graphs.metrics._threshold_steps == [(0, 70), (2, 85)]


# ---- the graph ----


def _graph() -> ScrollableGraphWidget:
    return ScrollableGraphWidget(GraphKind(colors={"shamatha_score": (1, 0, 0, 1)}, scales={"shamatha_score": 100.0}))


def test_points_with_a_threshold_step_the_line_where_it_changes():
    g = _graph()
    targets = [70, 70, 85, 85, 72]
    for t in targets:
        g.add_point({"shamatha_score": 60.0}, threshold=t)
    assert g._threshold_steps == target_steps(targets) == [(0, 70), (2, 85), (4, 72)]


def test_points_without_a_threshold_leave_the_line_as_set():
    g = _graph()
    g.set_threshold(70.0)
    g.add_point({"shamatha_score": 60.0})
    assert g._threshold_steps is None and g._threshold_value == 70.0


# ---- the session detail ----


def _rows(targets) -> list[dict]:
    return [{"timestamp": i * 0.5, "shamatha_score": 60.0, "score_key": "shamatha_score", "score_value": 60.0,
             "score_target": t} for i, t in enumerate(targets)]


def test_the_detail_data_steps_the_line_from_the_ticks():
    assert detail_graph_data(_rows([70, 70, 85]), {})["threshold_steps"] == [(0, 70), (2, 85)]
    assert detail_graph_data(_rows([None, None]), {})["threshold_steps"] is None  # saved before targets were recorded


def test_the_detail_draws_a_sessions_threshold_steps(app):  # noqa: F811
    a, workers = app
    sid = a._db.checkpoint_session(None, {"duration": 2, "threshold_used": 70, "score_metric_key": "shamatha_score",
                                          "score_metric_name": "Shamatha", "avg_score": 60.0,
                                          "score_targets": "[70, 85]", "user_id": a._current_user_id,
                                          "session_name": "s"}, _rows([70, 70, 85, 85]))
    _select(a, sid)
    workers.pop()()
    _frames(3)
    graph = a._diary_screen.graphs.metrics
    assert graph._threshold_steps == [(0, 70), (2, 85)]
    assert ("Threshold", "70 › 85") in [(t.text, v.text) for t, v in a._diary_screen.stats.rows]


def test_a_session_saved_before_the_targets_keeps_its_line(app):  # noqa: F811
    a, workers = app
    _select(a, a.sessions["A"])  # rows without targets, threshold_used 70
    workers.pop()()
    _frames(3)
    graph = a._diary_screen.graphs.metrics
    assert graph._threshold_steps is None and graph._threshold_value == 70.0


# ---- a session's start and its ending ----


@pytest.mark.parametrize("program, first_target", [(False, 70), (True, 60)])
def test_a_session_start_puts_its_threshold_in_force_and_clears_the_last_sessions_steps(program, first_target,
                                                                                        fresh_app, monkeypatch):
    # Both kinds step their line from the ticks: a program no longer draws its segments upfront. The start applies its
    # own threshold, whatever the last session left in force.
    app_ = fresh_app
    graph = app_._live_screen.graphs.metrics
    reload_with(app_, threshold="70")
    app_._session.manager.set_threshold(33)  # what the last session left
    graph.set_threshold_steps([(0, 50)])  # and its steps
    if program:
        program_mode(app_, SEGMENTS)
    FedSession(app_, monkeypatch)
    assert graph._threshold_steps is None and graph._threshold_value == float(first_target)
    assert app_._session.manager.threshold == first_target
    assert app_._session.manager.state == SessionState.RUNNING
    assert _next_target(app_) == first_target


def test_an_old_session_opened_after_a_new_one_does_not_keep_its_steps(app):  # noqa: F811
    a, workers = app
    sid = a._db.checkpoint_session(None, {"duration": 2, "threshold_used": 70, "score_targets": "[70, 85]",
                                          "user_id": a._current_user_id, "session_name": "s"}, _rows([70, 85]))
    _select(a, sid)
    workers.pop()()
    _frames(3)
    a._detail.on_diary_back()
    _select(a, a.sessions["A"])
    workers.pop()()
    _frames(3)
    assert a._diary_screen.graphs.metrics._threshold_steps is None


def test_a_settle_runs_the_latest_function_given_for_its_input(fresh_app):
    ran = []
    fresh_app._user_settings.after_settle("x", lambda: ran.append(1))
    fresh_app._user_settings.after_settle("x", lambda: ran.append(2))
    assert ran == []
    _settled()
    assert ran == [2]


def test_a_touch_on_the_locked_controls_says_why_while_the_program_runs(fresh_app, monkeypatch):
    _program(fresh_app, monkeypatch)
    assert fresh_app._controls.refuse_program_threshold() is True
    (popup,) = popups()
    assert (popup.title, popup_message(popup)) == (
        "Session in progress", "This program sets its own targets. Stop the current session before changing the "
                               "threshold.")


def test_a_touch_after_the_program_ended_is_not_refused(fresh_app, monkeypatch):
    # The timer ended it on the tick thread; the unlock is still queued for the main thread.
    fed = _program(fresh_app, monkeypatch)
    fed.end_by_timer_on_next_tick()
    fed.tick(shown=False)
    assert fresh_app._session.manager.state == SessionState.FINISHED
    assert fresh_app._controls.refuse_program_threshold() is False and popups() == []


@pytest.mark.parametrize("program", [False, True])
def test_a_program_session_locks_the_threshold_controls_and_its_end_unlocks_them(program, fresh_app, monkeypatch):
    app_ = fresh_app
    (_program if program else _simple)(app_, monkeypatch)
    lock = app_._settings_screen.threshold._lock
    assert (lock == app_._controls.refuse_program_threshold) if program else (lock is None)
    app_._controls.stop_and_save()  # every ending
    frames()
    assert app_._settings_screen.threshold._lock is None


def test_the_locked_controls_take_no_touch_and_each_touch_says_why():
    # During a program: a drag, a -/+ click or a preset used to move the slider; several of them could change the
    # threshold with one easily missed message. Now nothing moves, and every touch says why.
    screen = SettingsScreen()
    EventLoop.ensure_window()
    Window.add_widget(screen)
    try:
        next(x for x in screen.walk() if type(x).__name__ == "_AccordionSection"
             and x._header.text == "Threshold").open()
        for _ in range(8):
            EventLoop.idle()
        slider_row, presets = screen.threshold._controls
        minus, slider, _label, plus = reversed(slider_row.children)
        preset = presets.children[0]

        def tap(widget, dx=0.0):
            x, y = widget.to_window(widget.center_x + dx, widget.center_y)
            touch = UnitTestTouch(x, y)
            touch.touch_down()
            touch.touch_up()
            for _ in range(2):
                EventLoop.idle()

        screen.threshold.value = 70
        refused = []
        screen.threshold.lock(lambda: refused.append(1) or True)
        for widget, dx in ((minus, 0), (plus, 0), (slider, slider.width / 3), (preset, 0)):
            tap(widget, dx)
        assert screen.threshold.value == 70 and len(refused) == 4
        assert slider_row.opacity == presets.opacity == 0.5
        wheel = SimpleNamespace(is_mouse_scrolling=True, pos=slider.center)  # a mouse wheel steps a slider
        assert screen.threshold._on_controls_touch(slider_row, wheel) is True and len(refused) == 5
        screen.threshold.lock(lambda: False)  # the program has just ended: the touch goes through
        tap(plus)
        assert screen.threshold.value == 75
        screen.threshold.lock(None)
        tap(plus)
        assert screen.threshold.value == 80 and slider_row.opacity == 1.0
    finally:
        Window.remove_widget(screen)


def test_a_slider_move_just_before_starting_a_program_is_not_applied_during_it(fresh_app, monkeypatch):
    # The settle window ended after Start: the program refused the pending value and said "Saved for your next
    # session" about a change made before it started.
    app_ = fresh_app
    reload_with(app_, threshold="70")
    program_mode(app_, SEGMENTS)
    app_._settings_screen.threshold.value = 80  # its apply is still pending
    FedSession(app_, monkeypatch)
    _settled()
    assert app_._session.manager.threshold == 60 and popups() == []  # the slider's pending apply, cancelled by Start


def test_a_running_session_ignores_another_start():
    sm = SessionManager()
    sm.start(threshold=70)
    sm.start(threshold=40)
    assert sm.add_metric({"shamatha_score": 60.0})["score_target"] == 70


def test_a_program_start_that_fails_in_its_setup_leaves_the_controls_unlocked(fresh_app, monkeypatch):
    app_ = fresh_app
    program_mode(app_, SEGMENTS)

    def failing(*_args):
        raise RuntimeError("bad custom sound file")

    monkeypatch.setattr(app_._session.program_run, "begin", failing)
    with pytest.raises(RuntimeError):
        app_._controls.start()
    assert app_._settings_screen.threshold._lock is None


def test_a_session_start_holds_the_phone_awake(fresh_app, monkeypatch):
    holds = calls_of(monkeypatch, fresh_app._session.keep_awake, "hold")
    _simple(fresh_app, monkeypatch)
    assert len(holds) == 1  # the wake lock, the screen-on flag, the foreground service


# ---- the last session's graphs, while idle ----


def _ended(app_, monkeypatch, fed_session=_simple) -> None:
    """A session of three ticks, ended, its card closed: its graphs are still on screen."""
    fed = fed_session(app_, monkeypatch)
    for _ in range(3):
        fed.tick()
    app_._controls.stop_and_save()
    frames()
    app_._shown.on_ok()
    assert app_._live_screen.graphs.metrics.total_points == 3


def _live_points(app_) -> list[int]:
    screen = app_._live_screen
    return [screen.graphs.metrics.total_points, screen.graphs.raw.total_points, screen.graphs.band.total_points]


def test_moving_the_slider_while_idle_clears_the_last_sessions_graphs(fresh_app, monkeypatch):
    app_ = fresh_app
    _ended(app_, monkeypatch)
    app_._settings_screen.threshold.value = 85
    mirror = app_._shown.mirror
    assert _live_points(app_) == [0, 0, 0] and app_._live_screen.graphs.metrics._threshold_steps is None
    assert not mirror.metrics and not mirror.bands and not mirror.waveform
    _settled()  # the settled value
    assert app_._live_screen.graphs.metrics._threshold_value == 85.0 and app_._session.manager.threshold == 85


def test_reapplying_the_settings_threshold_keeps_the_graphs(fresh_app, monkeypatch):
    # After a program, the threshold in force is a segment's target (60) while Settings shows 70: re-picking the
    # profile reloads its settings and applies 70, which is no change of the Settings threshold.
    app_ = fresh_app
    _ended(app_, monkeypatch, _program)
    assert app_._session.manager.threshold == 60
    app_._activate_user(app_._current_user_id)
    _settled()
    assert app_._live_screen.graphs.metrics.total_points == 3
    assert app_._session.manager.threshold == 60  # still Program mode: the next Start's is the first segment's target


def test_nothing_to_clear_before_any_session(fresh_app, monkeypatch):
    cleared = calls_of(monkeypatch, fresh_app._live_screen.graphs.metrics, "clear_data")
    fresh_app._settings_screen.threshold.value = 85
    assert cleared == []


def test_moving_the_slider_during_a_simple_session_keeps_its_graphs(fresh_app, monkeypatch):
    app_ = fresh_app
    fed = _simple(app_, monkeypatch)
    for _ in range(3):
        fed.tick()
    steps = app_._live_screen.graphs.metrics._threshold_steps
    app_._settings_screen.threshold.value = 85
    assert app_._live_screen.graphs.metrics.total_points == 3 and app_._live_screen.graphs.metrics._threshold_steps == steps


# ---- while idle, the threshold in force is the one the next Start scores against ----


def _idle_line(app_) -> tuple[float, int]:
    """The graph's scalar line and the session manager's threshold."""
    return app_._live_screen.graphs.metrics._threshold_value, app_._session.manager.threshold


@pytest.mark.parametrize("mode, expected", [("simple", 70), ("program", 60)])
def test_a_profile_load_shows_the_next_starts_threshold(mode, expected, fresh_app):
    reload_with(fresh_app, {"session_program": SEGMENTS}, threshold="70", timer_mode=mode)
    assert _idle_line(fresh_app) == (expected, expected)


def test_a_mode_switch_shows_the_next_starts_threshold_both_ways(fresh_app):
    app_ = fresh_app
    reload_with(app_, threshold="70")
    program_mode(app_, SEGMENTS)
    assert _idle_line(app_) == (60, 60)
    app_._program_settings.on_mode_change("simple")
    assert _idle_line(app_) == (70, 70)
    app_._program_settings.on_duration(None)  # the Session screen's picker: a length leaves Program mode
    assert _idle_line(app_) == (70, 70)


def test_a_program_loaded_edited_or_emptied_shows_the_next_starts_threshold(fresh_app):
    app_ = fresh_app
    reload_with(app_, threshold="70")
    app_._db.add_saved_program(app_._current_user_id, "Calm", SEGMENTS)
    app_._program_settings.on_load(0)  # loading switches to Program mode
    assert app_._program_settings.mode == "program" and _idle_line(app_) == (60, 60)
    app_._program_settings.on_changed([{**SEGMENTS[0], "target": 55}, SEGMENTS[1]])
    assert _idle_line(app_) == (55, 55)
    app_._program_settings.on_changed([{**SEGMENTS[0], "minutes": 7}, SEGMENTS[1]])  # the first target stays 60
    assert _idle_line(app_) == (60, 60)
    app_._program_settings.on_changed([])  # no program: a Start runs a simple session
    assert _idle_line(app_) == (70, 70)


@pytest.mark.parametrize("fed_session, switch_to, expected", [(_program, "simple", 70), (_simple, "program", 60)])
def test_a_sessions_end_shows_the_next_starts_threshold(fed_session, switch_to, expected, fresh_app, monkeypatch):
    # Settings › Timer's mode can change during a session; the next Start uses it, so its threshold is in force after.
    app_ = fresh_app
    reload_with(app_, {"session_program": SEGMENTS})  # the program the switch to Program mode runs
    fed = fed_session(app_, monkeypatch)
    fed.tick()
    app_._program_settings.on_mode_change(switch_to)
    assert app_._session.manager.threshold == (60 if fed_session is _program else 70)  # the running session's
    app_._controls.stop_and_save()
    frames()
    assert _idle_line(app_) == (expected, expected)


def test_a_finished_session_keeps_its_own_line_and_the_next_starts_shows_once_it_goes(fresh_app, monkeypatch):
    # After a program, Simple mode: the finished session's stepped line stays its record; deleting it from its end card
    # empties the graph, which showed the program's target then, not the next simple Start's.
    app_ = fresh_app
    fed = _program(app_, monkeypatch)
    for _ in range(3):
        fed.tick()
    app_._controls.stop_and_save()
    frames()
    graph = app_._live_screen.graphs.metrics
    steps = graph._threshold_steps
    app_._program_settings.on_mode_change("simple")
    assert graph.total_points == 3 and graph._threshold_steps == steps == [(0, 60)]
    assert _idle_line(app_) == (70, 70)
    sid = app_._live_screen.end_card.session_id
    app_._history.delete_sessions([sid])
    frames_until(lambda: app_._db.get_session(sid) is None and graph.total_points == 0)
    assert graph._threshold_steps is None and _idle_line(app_) == (70, 70)


def test_a_slider_change_while_idle_moves_the_line_only_in_simple_mode(fresh_app):
    app_ = fresh_app
    reload_with(app_, threshold="70")
    program_mode(app_, SEGMENTS)
    app_._settings_screen.threshold.value = 85
    _settled()
    assert _idle_line(app_) == (60, 60)  # a program ignores the Settings threshold
    app_._program_settings.on_mode_change("simple")
    assert _idle_line(app_) == (85, 85)


def test_the_next_starts_threshold_never_reaches_a_running_session(fresh_app, monkeypatch):
    # A session runs on its config: a mode switch during it waits for the next Start.
    _simple(fresh_app, monkeypatch).tick()
    program_mode(fresh_app, SEGMENTS)  # the next Start's would be 60
    fresh_app._controls.show_next_threshold()
    assert fresh_app._session.manager.threshold == 70 and _next_target(fresh_app) == 70


def test_in_program_mode_moving_the_slider_keeps_the_last_sessions_graphs(fresh_app, monkeypatch):
    # The slider moves neither the next Start's threshold nor its line there: the finished session has no reason to go.
    app_ = fresh_app
    _ended(app_, monkeypatch, _program)
    app_._settings_screen.threshold.value = 85
    _settled()
    assert app_._live_screen.graphs.metrics.total_points == 3 and _idle_line(app_) == (60, 60)


# --- Target: the threshold picked on the Session screen ---


def _target_shown(app_) -> str:
    """The stats strip's Target, without its arrow."""
    strip = app_._live_screen.stats
    return next(v.text for t, v in zip(strip._titles, strip._values, strict=True) if t.text == "Target").split("[")[0].strip()


def _pick_target(app_, value: int) -> None:
    """A tap on Target, then the value: a quick pick, or the slider and its button."""
    app_._live_screen.stats.on_target()
    popup = popups()[0]
    assert popup.title == "Target threshold"
    offered = [getattr(w, "text", "") for w in popup.content.walk()]
    if str(value) not in offered:
        next(w for w in popup.content.walk() if isinstance(w, SliderRow)).slider.value = value
        tap(popup.content, f"Set {value}")
    else:
        tap(popup.content, str(value))
    frames_until(lambda: not popups())


@pytest.mark.parametrize("value", [100, 115])  # a quick pick, and one between them
def test_a_target_picked_while_idle_is_the_next_starts(fresh_app, monkeypatch, value):
    app_ = fresh_app
    reload_with(app_, threshold="70")
    assert _target_shown(app_) == "70"
    _pick_target(app_, value)
    assert (_target_shown(app_), _idle_line(app_)) == (str(value), (value, value))
    assert app_._settings_screen.threshold.value == value  # the one setting, in both places
    _settled()
    assert app_._db.get_user_setting(app_._current_user_id, "threshold") == str(value)
    FedSession(app_, monkeypatch)
    assert _next_target(app_) == value


def test_a_target_picked_in_a_simple_session_is_in_force_at_once(fresh_app, monkeypatch):
    _simple(fresh_app, monkeypatch, threshold=70)
    _pick_target(fresh_app, 115)
    assert fresh_app._session.manager.threshold == _next_target(fresh_app) == 115 and _target_shown(fresh_app) == "115"


def test_a_program_loaded_during_a_simple_session_leaves_its_target_to_pick(fresh_app, monkeypatch):
    _simple(fresh_app, monkeypatch, threshold=70)
    program_mode(fresh_app, SEGMENTS)  # the next Start's
    _pick_target(fresh_app, 115)
    assert _next_target(fresh_app) == 115


def test_a_score_without_a_target_leaves_the_one_in_force_shown(fresh_app):
    reload_with(fresh_app, threshold="70")
    fresh_app._live_screen.stats.update(NO_SCORE)
    assert _target_shown(fresh_app) == "70"


def test_cancel_leaves_the_target_as_it_was(fresh_app):
    reload_with(fresh_app, threshold="70")
    fresh_app._live_screen.stats.on_target()
    next(w for w in popups()[0].content.walk() if isinstance(w, SliderRow)).slider.value = 115
    tap(popups()[0].content, "Cancel")
    assert _idle_line(fresh_app) == (70, 70) and _target_shown(fresh_app) == "70"


@pytest.mark.parametrize("running", [True, False])
def test_with_a_program_target_says_where_its_targets_are_set(fresh_app, monkeypatch, running):
    app_ = fresh_app
    if running:
        _program(app_, monkeypatch)
    else:
        reload_with(app_, threshold="70")
        program_mode(app_, SEGMENTS)
    assert _target_shown(app_) == "60"
    app_._live_screen.stats.on_target()
    [popup] = popups()
    assert popup.title != "Target threshold" and "sets its own target" in popup_message(popup)
    assert _idle_line(app_)[1] == 60 and app_._settings_screen.threshold.value == 70


def test_the_avg_side_has_no_target_to_tap(fresh_app):
    """Its slot there is the average: only the live side's Target sets one."""
    strip, taps = fresh_app._live_screen.stats, []
    strip.on_target = lambda: taps.append(1)
    for mode, tapped in (("aggregate", []), ("live", [1])):
        strip.set_mode(mode)
        slot = next(w for w in strip.walk() if isinstance(w, _TargetSlot))
        slot.dispatch("on_release")
        assert taps == tapped
