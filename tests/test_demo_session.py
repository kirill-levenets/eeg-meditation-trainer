"""A demo is one session's choice (#209): Start is always the headset's, a demo session is marked in the database and
written DEMO across its graphs, and it is left out of History's charts and totals."""
import json
import sqlite3
from datetime import date, datetime

import pytest
from kivy.graphics import Line, Mesh, Rectangle
from kivy.metrics import dp

from app.session.session_set import SessionSet
from app.storage.backup import restore_backup
from app.storage.database import DatabaseManager
from app.storage.session_sets import SetStore
from app.ui.graph_kinds import BAND_POWER, EEG_SIGNAL, METRICS
from app.ui.line_colours import LINE_COLOURS, MONO, OPTIONS
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_labels import row_facts, session_stats_line
from app.ui.theme import THEMES, C, F
from app.ui.theme import _contrast as contrast
from tests._app import (
    HeadsetSession,
    calls_of,
    frames,
    frames_until,
    open_history,
    popup_titles,
    popups,
    saved_session,
    start_ticked_by_hand,
    tap,
)


def _ended_demo(app, ticks: int = 4) -> int:
    """A demo session run and saved: its id."""
    start_ticked_by_hand(app, ticks=ticks)
    app._controls.stop_and_save()
    frames()
    return app._session.recorder.session_id


# ---- in the database ----


def test_a_demo_session_is_marked_in_the_database_and_a_rename_leaves_the_mark(fresh_app, monkeypatch):
    app = fresh_app
    demo = _ended_demo(app)
    app._history.on_rename_session(demo, "Morning")
    app._shown.on_ok()
    HeadsetSession(app, monkeypatch).tick()
    app._controls.stop_and_save()
    frames()
    real = app._session.recorder.session_id
    assert [app._db.get_session(sid)["is_demo"] for sid in (demo, real)] == [1, 0]
    assert app._db.get_session(demo)["session_name"] == "Morning"


_STARTED = "2026-10-16T07:05:12.345678"
OLD_NAMES = {  # a name as an older version saved it, or its user typed it: is it a demo session's?
    "2026-10-16 07:05 - Demo": 1, "2026-10-16 07:05 - Mock": 1, "07:05 - Mock": 1,
    "2026-10-16 07:05 - MindWave Mobile": 0, "07:05 - MindWave Mobile": 0,
    "Morning - Demo": 0, "Demo": 0, "2026-10-17 07:05 - Demo": 0, "2026-10-16 07:05 - Demo day": 0, "": 0,
}


def _old_database(path, sets: tuple = (), headsets: dict | None = None) -> None:
    """A database from before the mark, with a session under each of OLD_NAMES, these of them in sets, and the names its
    user gave the headsets."""
    db = DatabaseManager(db_path=str(path))
    uid = db.create_user("me")
    ids = {name: db.checkpoint_session(None, {"user_id": uid, "session_name": name,
                                              "started_at": datetime.fromisoformat(_STARTED).timestamp()}, [])
           for name in OLD_NAMES}
    for names in sets:
        db.sets.combine(uid, [ids[name] for name in names])
    db.set_setting("bt_device_aliases", json.dumps(headsets or {}))
    db.close()
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE sessions DROP COLUMN is_demo")
    conn.commit()
    conn.close()


def _marks(db) -> dict[str, int]:
    return {s["session_name"]: s["is_demo"] for s in db.get_all_sessions(1)}


def test_an_old_databases_demo_sessions_are_marked_once_by_the_names_they_were_given(tmp_path):
    path = tmp_path / "old.db"
    _old_database(path)
    db = DatabaseManager(db_path=str(path))
    assert _marks(db) == OLD_NAMES
    real = next(s["id"] for s in db.get_all_sessions(1) if s["session_name"] == "Demo")
    db.rename_session(real, "2026-10-16 07:05 - Demo")
    db.close()
    db = DatabaseManager(db_path=str(path))  # the next launch: a name given since marks nothing
    assert db.get_session(real)["is_demo"] == 0
    db.close()


def test_a_first_launch_cut_short_leaves_the_marking_to_the_next(tmp_path, monkeypatch):
    """The column and its marks are one transaction: a launch that only added the column would be the last to look."""
    path = tmp_path / "old.db"
    _old_database(path)
    with monkeypatch.context() as cut, pytest.raises(OSError, match="killed"):
        cut.setattr(SetStore, "part_demos", lambda _c: (_ for _ in ()).throw(OSError("killed")))
        DatabaseManager(db_path=str(path))
    db = DatabaseManager(db_path=str(path))
    assert _marks(db) == OLD_NAMES
    db.close()


def test_an_old_backups_demo_sessions_are_marked_when_it_is_restored(tmp_path):
    old, live = tmp_path / "backup.db", tmp_path / "live.db"
    _old_database(old)
    DatabaseManager(db_path=str(live)).close()  # this version's, with the column
    restore_backup(str(old), str(live))
    db = DatabaseManager(db_path=str(live))  # the relaunch after a restore
    assert _marks(db) == OLD_NAMES
    db.close()


def test_a_name_the_user_gave_a_headset_marks_nothing(tmp_path):
    path = tmp_path / "old.db"
    _old_database(path, headsets={"00:11:22:33:44:55": "Demo"})
    db = DatabaseManager(db_path=str(path))
    assert {name for name, marked in _marks(db).items() if marked} == {"2026-10-16 07:05 - Mock", "07:05 - Mock"}
    db.close()


def test_an_old_databases_demo_sessions_leave_the_sets_they_share_with_a_headsets(tmp_path):
    path = tmp_path / "old.db"
    demo, mock, short = (name for name, marked in OLD_NAMES.items() if marked)
    real, other, third, *_ = (name for name, marked in OLD_NAMES.items() if not marked)
    for sets, left in (([(demo, real, other)], [{real, other}]), ([(demo, real)], []), ([(demo, mock)], [{demo, mock}]),
                       ([(demo, mock, real), (short, other, third)], [{other, third}])):
        path.unlink(missing_ok=True)
        _old_database(path, sets=sets)
        db = DatabaseManager(db_path=str(path))
        in_sets = {}
        for sid, set_id in db.sets.membership(1).items():
            in_sets.setdefault(set_id, set()).add(db.get_session(sid)["session_name"])
        assert list(in_sets.values()) == left and len(db.sets.names(1)) == len(left) and len(_marks(db)) == len(OLD_NAMES)
        db.close()


# ---- Start and the demo ----


def test_settings_runs_one_demo_session_in_place_of_what_the_session_screen_shows(fresh_app):
    app = fresh_app
    _ended_demo(app)
    app._live_screen.end_card.notes = "Typed just now"
    first = app._live_screen.end_card.session_id
    app._ctx.switch_screen("settings")
    app._settings_screen.device.focus_device_section()
    app._session.start_running = lambda: None  # no runner: the session is only begun
    try:
        tap(app._settings_screen.device._device_section, "Try a demo session")
    finally:
        del app._session.start_running
    frames()
    assert app._session.on_demo() and app._session.stream is app._session.mock_stream
    assert app._session.run.noise_detector is None  # a made-up signal has no mains noise to look for
    assert app._sm.current == "live_session"
    assert app._live_screen.end_card.session_id is None and app._db.get_session(first)["notes"] == "Typed just now"


def test_a_demo_is_refused_while_a_session_runs(fresh_app, monkeypatch):
    app = fresh_app
    HeadsetSession(app, monkeypatch)
    run = app._session.run
    app._controls.start_demo()
    assert popup_titles() == ["Session in progress"] and app._session.run is run and not app._session.on_demo()


def test_a_demo_pressed_while_start_scans_is_the_one_session(fresh_app, monkeypatch):
    app, found = fresh_app, []
    monkeypatch.setattr(app._headset, "find_paired", found.append)
    app._controls.start()
    start_ticked_by_hand(app)
    run = app._session.run
    found[0]([])  # Start's scan ends after it
    assert app._session.run is run and app._session.on_demo() and app._live_screen.connect_overlay.opacity == 0


def test_a_demo_pressed_as_a_session_ends_leaves_the_ending_its_card(fresh_app):
    app = fresh_app
    start_ticked_by_hand(app, ticks=2)
    run = app._session.run
    app._session.stop()  # its runner's part: what it queued for the screen hasn't run
    app._controls.start_demo()
    assert app._session.run is run
    frames()
    assert app._session.run is None and app._live_screen.end_card.session_id is not None
    start_ticked_by_hand(app)
    assert app._session.on_demo()


def test_a_discard_stops_the_demos_signal_and_leaves_the_headsets_link(fresh_app, monkeypatch):
    app = fresh_app
    demos, links = (calls_of(monkeypatch, stream, "stop") for stream in (app._session.mock_stream, app._real_stream))
    start_ticked_by_hand(app)
    app._controls.discard()
    assert len(demos) == 1 and links == []
    HeadsetSession(app, monkeypatch)
    assert app._session.run.noise_detector is not None
    app._controls.discard()
    assert len(demos) == 1 and links == []


# ---- DEMO across the graphs ----


def _graph(kind, width: float = 380, height: float = 300) -> ScrollableGraphWidget:
    g = ScrollableGraphWidget(kind, size=(dp(width), dp(height)), size_hint=(None, None))
    g.load_static_data({key: [50.0] * 60 for key in kind.colors})
    return g


def _demo_word(g) -> Rectangle | None:
    """The word as the graph draws it now, None without it."""
    texture = g._make_text_texture("DEMO", size=64, bold=True)
    return next((ins for ins in g._gfx.children if isinstance(ins, Rectangle) and ins.texture is texture), None)


@pytest.fixture
def _theme_and_size():
    theme, scale = C.theme_name, F.SCALE
    yield
    C.set_theme(theme)
    F.set_scale(scale)


@pytest.mark.usefixtures("_theme_and_size")
@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("theme", list(THEMES))
@pytest.mark.parametrize("kind, height", [(METRICS, 300), (EEG_SIGNAL, 130), (BAND_POWER, 130)])
def test_demo_is_large_behind_the_lines_and_leaves_them_their_contrast(kind, height, theme, scale):
    C.set_theme(theme)
    F.set_scale(scale)
    g = _graph(kind, height=height)
    assert _demo_word(g) is None
    g.set_demo(True)
    word = _demo_word(g)
    drawn = list(g._gfx.children)
    at = drawn.index(word)
    x, y, w, h = g._plot_rect()
    assert x < word.pos[0] and word.pos[0] + word.size[0] < x + w and y < word.pos[1] and word.pos[1] + word.size[1] < y + h
    assert word.size[0] == pytest.approx(0.7 * w) or word.size[1] == pytest.approx(0.5 * h)
    assert not any(isinstance(ins, (Line, Mesh)) for ins in drawn[:at])  # the grid, the threshold and the lines over it
    colour = next(ins for ins in reversed(drawn[:at]) if hasattr(ins, "rgba")).rgba
    assert contrast(colour, C.resolve(C.GRAPH_BG)) == pytest.approx(1.5, abs=0.01)
    assert min(contrast(C.resolve(line), colour) for line in kind.colors.values()) >= 2.99
    g.set_demo(False)
    assert _demo_word(g) is None


@pytest.mark.usefixtures("_theme_and_size")
@pytest.mark.parametrize("theme", list(THEMES))
def test_a_scored_line_in_any_gradient_reads_over_the_word(theme):
    C.set_theme(theme)
    g = _graph(METRICS)
    g.set_gradient_series("shamatha_score")
    g.set_demo(True)
    chosen = LINE_COLOURS.name
    try:
        for name in (name for name, _label in OPTIONS if name != MONO):
            LINE_COLOURS.set(name)
            g._redraw()
            [line] = [ins for ins in g._gfx.children if isinstance(ins, Mesh)]
            pixels = line.texture.pixels
            drawn = [[c / 255 for c in pixels[i:i + 3]] for i in range(0, len(pixels), 4)]
            word = next(ins for ins in g._gfx.children if hasattr(ins, "rgba") and ins.rgba[:3] == list(g._demo_colour()))
            for ground in (word.rgba, C.resolve(C.GRAPH_BG)):
                assert min(contrast(colour, ground) for colour in drawn) >= 2.95, name  # 3:1, each colour in 8 bits
    finally:
        LINE_COLOURS.set(chosen)


@pytest.mark.usefixtures("_theme_and_size")
@pytest.mark.parametrize("theme", list(THEMES))
def test_the_line_at_100_reads_over_the_word(theme):
    C.set_theme(theme)
    g = _graph(METRICS)
    g.set_demo(True)
    without = [ins.rgba for ins in g._gfx.children if hasattr(ins, "rgba")]
    g.set_reference_line(100)
    g._redraw()
    drawn = [ins.rgba for ins in g._gfx.children if hasattr(ins, "rgba")]
    [grey] = [rgba for rgba in drawn if drawn.count(rgba) > without.count(rgba)]
    assert grey[3] == 1 and contrast(grey, g._demo_colour()) >= 2.99
    g.set_demo(False)
    assert [0.6, 0.6, 0.6, 0.7] in [pytest.approx(ins.rgba) for ins in g._gfx.children if hasattr(ins, "rgba")]


def test_the_live_graphs_say_demo_from_its_start_till_a_session_on_the_headset(fresh_app, monkeypatch):
    app, graphs = fresh_app, fresh_app._graphs.live
    assert [g._demo for g in graphs] == [False] * 3
    start_ticked_by_hand(app, ticks=2)
    assert [g._demo for g in graphs] == [True] * 3
    app._controls.stop_and_save()
    frames()
    app._shown.on_ok()
    assert [g._demo for g in graphs] == [True] * 3  # its lines stay under the closed card
    HeadsetSession(app, monkeypatch).tick()
    assert [g._demo for g in graphs] == [False] * 3 and app._session.stream is app._headset.stream


def test_a_saved_demo_sessions_page_says_demo_a_set_of_them_too_and_the_next_ones_does_not(fresh_app):
    app, detail = fresh_app, fresh_app._diary_screen
    demo, another, real = (saved_session(app, name=n, is_demo=d) for n, d in (("one", 1), ("two", 1), ("three", 0)))
    demos = app._db.sets.combine(app._current_user_id, [demo, another])
    open_history(app, real)

    def said(open_page, key: int) -> tuple:
        open_page(key)
        frames_until(lambda: detail.graphs._ready >= {"metrics", "raw", "freq"} and not detail.bands.loading
                     and not detail.levels.loading and not detail.what_if.loading)
        return tuple(g._demo for g in app._graphs.detail)

    opened = [(app._detail.on_session_select, demo), (app._detail.on_session_select, real),
              (app._history_screen.session_list.on_open_set, demos), (app._detail.on_session_select, real)]
    assert [said(*page) for page in opened] == [(True,) * 3, (False,) * 3, (True,) * 3, (False,) * 3]


# ---- History ----


def _session(sid: int, when: str, **fields) -> dict:
    return {"id": sid, "date_time": f"{when}T07:30:00", "session_name": f"Session {sid}", "duration": 600,
            "time_above_threshold": 300, "longest_streak": 120, "avg_shamatha": 40.0, "avg_score": 40.0,
            "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "is_demo": 0, **fields}


def _shown_numbers(app) -> tuple:
    """What the charts and the totals hold: each day's average on both, the table."""
    area = app._history_screen.chart_area
    return (dict(area._heatmap._day_values), dict(area._bars._day_values),
            [[cell.text for cell in row] for row in area._totals_rows])


def test_a_demo_session_changes_no_chart_day_and_no_total(fresh_app):
    screen = fresh_app._history_screen
    real = [_session(1, "2026-12-10"), _session(2, "2026-12-12")]
    demos = [_session(3, "2026-12-10", is_demo=1, duration=6000, longest_streak=3000, avg_shamatha=95.0),
             _session(4, "2026-12-11", is_demo=1), _session(5, "2026-11-01", is_demo=1)]
    screen.load_sessions(real, keep_filter=False)
    alone = _shown_numbers(fresh_app)
    assert "20m 00s" in alone[2][3]  # all time: the two real ones
    screen.load_sessions(real + demos, keep_filter=False)
    assert _shown_numbers(fresh_app) == alone
    assert {e["id"] for e in screen.session_list.shown} == {1, 2, 3, 4, 5}
    screen._on_day_tap("2026-12-11")  # a day with a demo session alone: empty on the chart, listed by its tap
    assert [e["id"] for e in screen.session_list.shown] == [4]
    for _day in range(2):  # paging back reaches the demo from before the first session, after midnight too
        assert screen.chart_area._first_day == date(2026, 11, 1)
        screen.chart_area._drawn_for = None
        screen.chart_area.follow_today()
    screen.remove_sessions([1])
    screen.load_sessions([s for s in real if s["id"] != 1], keep_filter=False)
    without = _shown_numbers(fresh_app)
    screen.load_sessions(real + demos, keep_filter=False)
    screen.remove_sessions([1])
    assert _shown_numbers(fresh_app) == without


def test_a_demo_sessions_row_says_demo_first_whatever_its_name():
    real, demo = _session(1, "2026-12-10"), _session(2, "2026-12-10", is_demo=1, session_name="Morning")
    assert row_facts(demo) == f"Demo · {row_facts(real)}" == "Demo · 10m 00s · Streak 2m 00s"
    assert session_stats_line(demo) == f"Demo · {session_stats_line(real)}"
    assert row_facts(SessionSet(1, "", [demo, demo])).startswith("Demo · Set of 2 · ")
    assert row_facts(SessionSet(1, "", [real, demo])).startswith("Demo · ")  # one made before demo sessions stayed apart
    assert row_facts(SessionSet(1, "", [real, real])).startswith("Set of 2 · ")
    before = {"score_metric_key": "", "score_metric_name": "", "avg_score": None}  # before #51: no metric saved
    assert session_stats_line({**demo, **before}) == f"Demo · {session_stats_line({**real, **before})}"


def test_a_set_takes_demo_sessions_or_the_headsets_never_both(fresh_app):
    app = fresh_app
    demos = [saved_session(app, name=n, is_demo=1) for n in ("one", "two")]
    real = [saved_session(app, name=n) for n in ("three", "four")]
    open_history(app, demos[0])
    app._sets.combine([demos[0], *real])
    [refusal] = popups()
    assert popup_titles() == ["Demo and headset sessions"] and app._db.sets.membership(app._current_user_id) == {}
    refusal.dismiss(animation=False)
    app._sets.combine(demos)
    app._sets.combine(real)
    assert popup_titles() == [] and len(set(app._db.sets.membership(app._current_user_id).values())) == 2
