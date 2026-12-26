from unittest.mock import MagicMock

import pytest

from app.session.program_run import ProgramRun
from app.session.session_events import Notice, SegmentStarted
from app.session.session_program import SessionProgram
from app.session.session_run import SessionRun
from app.ui.live_session import LiveSessionScreen
from tests._app import (
    FedSession,
    calls_of,
    frames,
    popup_titles,
    popups,
    program_mode,
    reload_with,
    start_connecting,
    start_ticked_by_hand,
)
from tests._program_run import make_run, shown_on


def test_program_transition_fires_once_per_boundary():
    from app.session.session_program import SessionProgram
    p = SessionProgram([{"minutes": 1, "target": 50, "formula": "shamatha_score"},
                        {"minutes": 1, "target": 70, "formula": "meditation_score"}])
    fn = ProgramRun.transition
    assert fn(-1, 0.0, p) == (0, p.segments[0], True)     # initial entry
    assert fn(0, 10.0, p) == (0, p.segments[0], False)    # same segment, no cross
    assert fn(0, 60.0, p) == (1, p.segments[1], True)     # crossed into segment 1
    assert fn(1, 120.0, p) == (1, p.segments[1], False)   # past end, clamps, no re-cross


def test_session_program_json_records_the_program_it_began_with():
    import json

    snapshot = [{"minutes": 10, "target": 50, "formula": "shamatha_score"}]
    # What the session records is the run's own program: a mid-session edit in Settings changes the stored one, not this.
    assert json.loads(make_run(program=SessionProgram(snapshot)).segments_json()) == snapshot
    # A simple session records nothing.
    assert make_run().segments_json() == ""


def test_program_custom_formula_plots_and_marks(fresh_app, monkeypatch):
    app = fresh_app
    program_mode(app, [{"minutes": 1, "target": 120, "formula": {"name": "AlphaPwr", "formula": "alpha1"}}])
    fed = FedSession(app, monkeypatch)
    marks = calls_of(monkeypatch, app._live_screen, "set_training_series")
    metrics = {"shamatha_score": 50}
    fed.tick({**fed.raw, "alpha1": 80.0}, metrics)
    graph = app._live_screen.graphs.metrics
    assert metrics["program_formula"] == 80.0  # custom formula evaluated + plotted
    assert app._session.program_run.audio_key == "program_formula"  # transient program drive
    assert app._user_settings.value("audio_metric") == "shamatha_score"  # user's baseline left untouched
    assert graph.series_name("program_formula") == "Program: AlphaPwr"  # "Program: <formula>"
    assert graph.is_visible("program_formula")  # shown on graph
    assert marks[-1] == ("program_formula",)  # legend-marked


def test_a_segment_whose_formula_cant_run_drives_and_shows_shamatha(fresh_app, monkeypatch):
    # Its segments sound, show and are scored on Shamatha, never on a key nothing computes (0: constant max noise).
    app = fresh_app
    program_mode(app, [{"minutes": 1, "target": 120, "formula": {"name": "Broken", "formula": "alpha1 +"}},
                       {"minutes": 1, "target": 80, "formula": {"name": "AlphaPwr", "formula": "alpha1"}}])
    fed = FedSession(app, monkeypatch)
    marks = calls_of(monkeypatch, app._live_screen, "set_training_series")
    metrics = {"shamatha_score": 50}
    fed.tick({**fed.raw, "alpha1": 80.0}, metrics)
    graph, score = app._live_screen.graphs.metrics, app._session.manager.live_score()
    assert app._session.program_run.audio_key == "shamatha_score"
    assert metrics.get(app._session.drive_key(), 0) == 50  # what the tick sounds: shamatha, not 0
    assert (score.value, score.target) == (50, 120)  # scored on what it sounds
    assert marks[-1] == ("shamatha_score",)
    assert [p.title for p in popups()] == ["Formula error in this program"]  # the session's start says which
    assert (graph.is_visible("shamatha_score"), graph.is_visible("program_formula"),
            graph.is_visible("program_formula_2")) == (True, False, True)
    assert metrics["program_formula_2"] == 80.0  # the segment whose formula runs keeps its own line


@pytest.mark.parametrize("formulas, listed", [
    ([{"name": "Broken", "formula": "alpha1 +"}], '"Broken"'),
    ([{"name": "A", "formula": "alpha1 +"}, {"name": "B", "formula": "*"}], '"A", "B"'),  # no plural to get wrong
    ([{"name": "Calm", "formula": "alpha1 * 2"}], None),
])
def test_a_program_start_names_the_formulas_that_cant_run_in_a_popup(formulas, listed):
    # A toast is gone in two seconds and was clipped at the larger text sizes; a meditator may not be looking.
    events = []
    run = make_run(emit=lambda _run, event: events.append(event))
    run.begin(SessionRun(1), SessionProgram([{"minutes": 1, "target": 50, "formula": f} for f in formulas]), [], "P")
    notices = [e for e in events if isinstance(e, Notice)]
    if listed is None:
        assert notices == []
    else:
        assert notices == [Notice("Formula error in this program", f"Can't run {listed}: Shamatha is used instead."
                                  "\nSettings › Programs edits the program.")]


def test_the_start_popup_waits_for_the_next_frame(fresh_app, monkeypatch):
    # The start finishes its setup first, whatever the popup does: the notice goes out as its run's event.
    app = fresh_app
    program_mode(app, [{"minutes": 1, "target": 50, "formula": {"name": "Broken", "formula": "*"}}])
    monkeypatch.setattr(app._session, "start_running", lambda: None)  # the test's frames run the session's events
    app._controls.start()
    assert "Formula error in this program" not in popup_titles()
    frames()
    assert popup_titles() == ["Formula error in this program"]


def test_program_shows_exactly_its_metric_set_whole_session():
    """A program shows EXACTLY its metric set for the whole session — built-in
    series + one program-formula line for its custom formula, shown throughout (not
    per-segment). Unrelated user selections are hidden during the program and
    restored on stop; only the legend marker moves as segments cross."""
    screen = LiveSessionScreen()
    graph, shown = screen.graphs.metrics, shown_on(screen)
    run = make_run(show=shown.show)
    # User had a custom slot + shamatha on; an unrelated metric off.
    graph.set_visible("custom_formula", True)
    graph.set_visible("shamatha_score", True)
    graph.set_visible("program_formula", False)

    prog = SessionProgram([
        {"minutes": 1, "target": 50, "formula": "shamatha_score"},
        {"minutes": 1, "target": 80, "formula": {"name": "Alpha", "formula": "alpha1"}},
    ])
    run.begin(SessionRun(1), prog, [], "")
    # Exactly the program's set, shown the whole program:
    assert graph.is_visible("shamatha_score") is True      # built-in program metric
    assert graph.is_visible("program_formula") is True     # custom line shown all program
    assert graph.is_visible("custom_formula") is False     # user slot hidden (not in program)
    assert graph.series_name("program_formula") == "Program: Alpha"

    # A built-in segment KEEPS the program line visible — only the marker moves.
    shown.show(SegmentStarted("shamatha_score", None))
    assert graph.is_visible("program_formula") is True
    # The custom segment relabels and keeps it visible.
    shown.show(SegmentStarted("program_formula", "Program: Alpha"))
    assert graph.is_visible("program_formula") is True
    assert graph.series_name("program_formula") == "Program: Alpha"

    run.end()  # the ended session keeps the graph, its lines still marked as a program's (tests/test_finished_graph.py)
    assert graph.program_keys == {"shamatha_score", "program_formula"} == set(graph.visible_keys())


def test_program_with_two_distinct_customs_shows_three_lines():
    """A program with two DIFFERENT custom formulas plots each on its own line
    (program_formula + program_formula_2), so a 3-distinct-metric program shows 3
    lines — not one shared 'Program' line. The per-tick eval fills each line."""
    screen = LiveSessionScreen()
    g = screen.graphs.metrics
    run = make_run(session_manager=MagicMock(elapsed_seconds=0), show=shown_on(screen).show)

    prog = SessionProgram([
        {"minutes": 1, "target": 50, "formula": "shamatha_score"},
        {"minutes": 1, "target": 75, "formula": {"name": "A", "formula": "alpha1"}},
        {"minutes": 1, "target": 90, "formula": {"name": "B", "formula": "beta1"}},
    ])
    run.begin(SessionRun(1), prog, [], "")

    # Three distinct lines, all visible the whole program.
    assert set(g.visible_keys()) == {"shamatha_score", "program_formula", "program_formula_2"}
    assert g.series_name("program_formula") == "Program: A"
    assert g.series_name("program_formula_2") == "Program: B"

    # Both custom lines are evaluated every tick into their own series.
    metrics = {"shamatha_score": 50}
    run.tick(SessionRun(1), metrics, {"alpha1": 11.0, "beta1": 22.0})
    assert metrics["program_formula"] == 11.0
    assert metrics["program_formula_2"] == 22.0


def _saved_live_series(app) -> list | None:
    return app._db.get_user_json_setting(app._current_user_id, "graph_series_live_metrics")


def test_idle_program_preview_shows_program_set(fresh_app, monkeypatch):
    """With a program picked, the live graph previews EXACTLY the program's metric set before any
    session starts, and again once a cancelled start or an ended session has left the graph; a timer restores the user's
    saved selection. A program's set is never persisted over it."""
    app = fresh_app
    reload_with(app, {"graph_series_live_metrics": ["shamatha_score"]})
    g = app._live_screen.graphs.metrics
    program_mode(app, [{"minutes": 1, "target": 50, "formula": "meditation_score"},  # outside the saved selection
                       {"minutes": 1, "target": 80, "formula": {"name": "Alpha", "formula": "alpha1"}}])
    preview = {"meditation_score", "program_formula"}
    assert set(g.visible_keys()) == preview and g.program_keys == preview  # idle preview
    assert g.series_name("program_formula") == "Program: Alpha"
    app._graph_series.persist(g)  # a program governs the live graph: its set is not the manual one
    assert _saved_live_series(app) == ["shamatha_score"]

    for begun in (False, True):  # a start cancelled while it connects, then a program session that ran
        if begun:
            app._user_settings.change("use_mock", True)
            start_ticked_by_hand(app, ticks=1)
            app._controls.stop_and_save()
            frames()
            app._shown.drop(keep_notes=False)
        else:
            start_connecting(app, monkeypatch)
            app._controls.cancel()
        assert g.program_keys == preview and g.is_visible("meditation_score")  # the idle series derived again
        app._graph_series.persist(g)
        assert _saved_live_series(app) == ["shamatha_score"]

    program_mode(app, [{"minutes": 1, "target": 50, "formula": "meditation_score"}])  # another picked
    assert g.program_keys == {"meditation_score"}

    program_mode(app, [])  # a timer picked: the saved selection, the user's own again
    assert set(g.visible_keys()) == {"shamatha_score"} and g.program_keys == frozenset()
    g.set_visible("distraction", True)
    app._graph_series.persist(g)
    assert set(_saved_live_series(app)) == {"shamatha_score", "distraction"}


def test_diary_rebuilds_stepped_threshold():
    import json

    from app.ui.diary_screen import DiaryScreen
    screen = DiaryScreen()
    segs = [{"minutes": 10, "target": 50, "formula": "shamatha_score"},
            {"minutes": 10, "target": 70, "formula": "meditation_score"}]
    screen.graphs.show_program(json.dumps(segs))   # parses + pushes steps to the metrics graph
    assert screen.graphs.metrics.threshold_steps == [(0, 50.0), (1200, 70.0)]
    screen.graphs.show_program("")                  # clears the stepped line for non-program sessions
    assert screen.graphs.metrics.threshold_steps is None


def test_a_running_programs_series_are_not_saved_once_start_runs_a_timer(fresh_app):
    """Its program can be deleted in Settings during a session, which leaves the next Start the timer: the live graph
    still shows the program's set, which closing the series picker must not save as the profile's own selection."""
    app = fresh_app
    reload_with(app, {"graph_series_live_metrics": ["shamatha_score"]})
    program_mode(app, [{"minutes": 1, "target": 50, "formula": "meditation_score"}])
    start_ticked_by_hand(app)
    program_mode(app, [])
    assert app._live_screen.graphs.metrics.visible_keys() == ["meditation_score"]
    app._graph_series.persist(app._live_screen.graphs.metrics)
    assert _saved_live_series(app) == ["shamatha_score"]
