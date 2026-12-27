"""A History row's small score curve (#187): the ticks averaged in the database, read off the main thread as rows ask,
kept once read, and drawn beside a title it never cuts."""
import datetime
import threading

import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

import app.ui.row_curves as row_curves
from app.storage.database import DatabaseManager
from app.ui.graph_kinds import METRICS_COLORS
from app.ui.history_screen import HistoryScreen
from app.ui.history_sections import common
from app.ui.history_sections.score_curve import ScoreCurve
from app.ui.hooks import wire
from app.ui.row_curves import CURVE_HEADROOM, CURVE_POINTS, CURVE_TOP, RowCurves
from app.ui.theme import TEXT_SIZES, C, F, text_width
from tests._app import frames_until, on_window, open_history, saved_session, settle
from tests._context import stub_context

# ---- the query ----


@pytest.fixture
def db(tmp_path):
    d = DatabaseManager(db_path=str(tmp_path / "curves.db"))
    yield d
    d.close()


def _session(db, scores, target=70.0, **tick) -> int:
    rows = [{"timestamp": i * 0.5, "score_key": "shamatha_score", "score_value": score, "score_target": target, **tick}
            for i, score in enumerate(scores)]
    return db.checkpoint_session(None, {"duration": len(rows) // 2, "user_id": None}, rows)


def _curve(db, *ids, points, top=100.0, headroom=1.0):
    """The curve in the scores' own units: its shares of the height times the top."""
    return tuple((round(score * 100, 6), target and round(target * 100, 6))
                 for score, target in db.get_score_curve(ids, points, top, headroom))


def test_a_curve_is_the_average_of_each_equal_part_with_its_target(db):
    _session(db, [99] * 6)  # another session's ticks stay out of it
    sid = _session(db, [10, 20, 30, 40, 50, 60])
    assert _curve(db, sid, points=3) == ((15, 70), (35, 70), (55, 70))


def test_a_session_of_fewer_ticks_than_parts_has_a_part_a_tick_and_one_of_none_has_no_curve(db):
    assert _curve(db, _session(db, [10, 20]), points=40) == ((10, 70), (20, 70))
    assert _curve(db, _session(db, []), points=40) == ()


def test_ticks_are_averaged_in_time_order_not_in_the_order_they_were_written(db):
    rows = [{"timestamp": t, "score_value": score, "score_target": 70} for t, score in ((1.5, 40), (0.0, 10), (0.5, 20), (1.0, 30))]
    sid = db.checkpoint_session(None, {"duration": 2}, rows)
    assert [score for score, _target in _curve(db, sid, points=4)] == [10, 20, 30, 40]


def test_one_wild_tick_of_a_formula_counts_as_the_top_not_a_thousand_times_it(db):
    sid = _session(db, [50, 168134, -400, 50])
    assert _curve(db, sid, points=2) == ((75, 70), (25, 70))


def test_a_target_that_steps_inside_a_part_shows_its_higher_one(db):
    sid = _session(db, [10, 10])
    with db._write() as c:
        c.execute("UPDATE metrics SET score_target = 90 WHERE session_id = ? AND timestamp > 0", (sid,))
    assert _curve(db, sid, points=1) == ((10, 90),)


def test_a_tick_with_no_score_at_all_is_left_out(db):
    sid = _session(db, [10, 20, 30])
    with db._write() as c:
        c.execute("UPDATE metrics SET score_value = NULL, shamatha_score = NULL WHERE session_id = ? AND timestamp > 0.5", (sid,))
    assert _curve(db, sid, points=40) == ((10, 70), (20, 70))


def test_ticks_from_before_their_score_was_kept_read_as_shamatha_with_no_target(db):
    old = db.checkpoint_session(None, {"duration": 1}, [{"timestamp": 0, "shamatha_score": 40}, {"timestamp": 1, "shamatha_score": 60}])
    assert _curve(db, old, points=2) == ((40, None), (60, None))


def test_a_sets_sessions_run_end_to_end_in_the_order_given(db):
    later, first = _session(db, [30, 40], target=90.0), _session(db, [10, 20])  # ids don't say which came first
    assert _curve(db, first, later, points=4) == ((10, 70), (20, 70), (30, 90), (40, 90))


def test_a_target_up_to_100_has_one_scale_and_a_higher_one_room_over_it(db):
    usual, high = _session(db, [65], target=100.0), _session(db, [180, 168134], target=160.0)
    assert db.get_score_curve((usual,), 2, 130, 1.3) == ((0.5, pytest.approx(100 / 130)),)
    assert db.get_score_curve((high,), 2, 130, 1.3) == ((pytest.approx(180 / 208), pytest.approx(160 / 208)), (1, pytest.approx(160 / 208)))


@pytest.mark.parametrize("high_first", [True, False])
def test_a_set_with_different_targets_has_the_scale_of_its_highest(db, high_first):
    low, high = _session(db, [52]), _session(db, [170], target=160.0)
    parts = [(pytest.approx(52 / 208), pytest.approx(70 / 208)), (pytest.approx(170 / 208), pytest.approx(160 / 208))]
    ids = (high, low) if high_first else (low, high)
    assert db.get_score_curve(ids, 2, 130, 1.3) == tuple(reversed(parts) if high_first else parts)


# ---- the reader ----


class _List:
    def __init__(self) -> None:
        self.shown: list = []

    def show_curve(self, ids, curve) -> None:
        self.shown.append((ids, curve))


class _Gate:
    """A database whose first read waits until `open` is set."""

    def __init__(self, broken=()) -> None:
        self.open, self.started, self.broken, self.threads = threading.Event(), threading.Event(), broken, set()

    def get_score_curve(self, ids, points, top, headroom):
        self.threads.add(threading.current_thread())
        self.started.set()
        assert self.open.wait(5) and (points, top, headroom) == (CURVE_POINTS, CURVE_TOP, CURVE_HEADROOM)
        if ids in self.broken:
            raise OSError("disk I/O error")
        return ((ids[0], None),)


def _all_read(curves: RowCurves) -> None:
    for thread in [t for t in threading.enumerate() if t.name == "RowCurves"]:
        thread.join(5)
    assert not curves._reading


def test_the_last_row_asked_for_is_read_first_by_one_reader_off_the_main_thread():
    db, shown = _Gate(), _List()
    curves = RowCurves(stub_context(db=db), shown)
    curves.read((1,))
    assert db.started.wait(5)
    for sid in (2, 3, 4):  # a scroll past them while the first is read
        curves.read((sid,))
    db.open.set()
    _all_read(curves)
    assert [ids for ids, _curve in shown.shown] == [(1,), (4,), (3,), (2,)]
    assert len(db.threads) == 1 and threading.current_thread() not in db.threads
    curves.read((5,))  # the reader had ended: another starts
    _all_read(curves)
    assert shown.shown[-1] == ((5,), ((5, None),))


def test_a_curve_that_cant_be_read_is_reported_and_the_others_still_come(monkeypatch):
    reports = []
    monkeypatch.setattr(row_curves, "report_soft_error", lambda label, detail: reports.append((label, detail)))
    db, shown, queued = _Gate(broken={(2,)}), _List(), []
    curves = RowCurves(stub_context(db=db, on_main=queued.append), shown)
    db.open.set()
    for sid in (1, 2, 3):
        curves.read((sid,))
    _all_read(curves)
    for call in queued:  # the main thread's turn comes after the reader's
        call()
    assert sorted(ids for ids, _curve in shown.shown) == [(1,), (3,)]
    assert reports == [("score_curve_failed", "A row in History has no score curve: disk I/O error\n"
                                              "Tap the row to see its graphs.")]


# ---- the row ----


def _sessions(n: int = 3) -> list[dict]:
    return [{"id": i, "date_time": f"2026-12-{20 - i:02d}T07:05:00", "duration": 1200, "longest_streak": 270,
             "avg_shamatha": 70, "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": 72,
             "session_name": f"2026-12-{20 - i:02d} 07:05 - Mock"} for i in range(1, n + 1)]


@pytest.fixture
def history(monkeypatch):
    monkeypatch.setattr(common, "today", lambda: datetime.date(2026, 12, 23))
    EventLoop.ensure_window()
    h, box = HistoryScreen(), BoxLayout(size_hint=(None, None), size=(dp(393), dp(800)))
    h.asked = []
    wire(h.session_list, on_curve=h.asked.append)
    box.add_widget(h)
    Window.add_widget(box)
    yield h
    F.set_scale(1.0)
    Window.remove_widget(box)


def _row(h, key):
    return next(v for v in h.session_list._views() if v.key == key)


CURVE = ((0.2, 0.6), (0.8, 0.6), (0.5, 0.6))


def test_a_row_asks_for_its_curve_once_and_keeps_it_through_reloads(history):
    history.load_sessions(_sessions())
    settle()
    assert sorted(history.asked) == [(1,), (2,), (3,)]
    assert _row(history, 2)._curve._line.points == []  # not read yet: nothing drawn
    history.session_list.show_curve((2,), CURVE)
    drawn = list(_row(history, 2)._curve._line.points)
    assert len(drawn) == 2 * len(CURVE) and _row(history, 1)._curve._line.points == []
    history.set_select_mode(True)
    history.set_select_mode(False)
    history.load_sessions(_sessions())
    settle()
    assert len(history.asked) == 3 and _row(history, 2)._curve._line.points == drawn


def test_a_set_asks_for_its_sessions_together_in_start_order(history):
    history.load_sessions([{**s, "set_id": 9} for s in _sessions(2)], set_names={9: ""})
    settle()
    assert history.asked == [(2, 1)]  # session 2 started a day before 1


def test_a_reused_row_shows_the_curve_and_the_colour_of_the_session_it_shows_now(history):
    calm = {**_sessions(1)[0], "id": 7, "score_metric_key": "native_meditation", "score_metric_name": "NS Meditation"}
    history.load_sessions(_sessions(1))
    settle()
    history.session_list.show_curve((1,), CURVE)
    assert tuple(_row(history, 1)._curve._colour.rgba) == tuple(C.resolve(METRICS_COLORS["shamatha_score"]))
    history.load_sessions([calm])
    settle()
    curve = _row(history, 7)._curve
    assert curve._line.points == [] and curve._target.points == []
    assert tuple(curve._colour.rgba) == tuple(C.resolve(METRICS_COLORS["native_meditation"]))


def test_a_reused_row_fits_its_curve_to_the_texts_it_shows_now(history):
    history.parent.width = dp(360)
    history.load_sessions(_sessions(1))
    settle()
    short = _row(history, 1)
    wide = short._curve.width
    history.load_sessions([{**_sessions(1)[0], "score_metric_key": "custom_formula", "score_metric_name": "Calm ratio"}])
    settle()
    assert _row(history, 1) is short and dp(40) <= short._curve.width < wide  # the same row, its facts longer


def _title_is_whole(row) -> bool:
    title = row._title_label
    return text_width(title.text, title.font_size) <= title.width


@pytest.mark.parametrize("scale", [scale for scale, _name in TEXT_SIZES])
@pytest.mark.parametrize("select", [False, True])
@pytest.mark.parametrize("width", [320, 360, 393, 440, 800])
def test_the_curve_never_cuts_the_title_and_goes_where_there_is_no_room(history, width, select, scale):
    F.set_scale(scale)
    history.parent.width = dp(width)
    history.load_sessions([*_sessions(2), {**_sessions(1)[0], "id": 8, "date_time": "2025-12-24T07:05:00"}])  # a longer title
    history.set_select_mode(select)
    settle()
    for row in history.session_list._views():
        shown = row._curve.parent is not None
        assert _title_is_whole(row) or not shown, (row._title_label.text, row._title_label.width)
        assert not shown or dp(40) <= row._curve.width <= dp(104) + 1
        assert row._number_label.right == pytest.approx(row.right - dp(12), abs=1)
    if width >= 393 and not (select and scale > 1):  # the usual phone: a curve on every row, this year's at any text size
        assert all(row._curve.parent is not None for row in history.session_list._views() if row.key != 8 or scale == 1)


def test_another_text_size_fits_the_rows_on_screen_again(history):
    history.load_sessions(_sessions())
    settle()
    wide = _row(history, 1)._curve.width
    F.set_scale(max(scale for scale, _name in TEXT_SIZES))
    settle()
    assert _title_is_whole(_row(history, 1)) and _row(history, 1)._curve.width < wide
    F.set_scale(1.0)
    settle()
    assert _row(history, 1)._curve.width == wide


# ---- the line ----


def _drawn(curve) -> ScoreCurve:
    widget = ScoreCurve(size_hint=(None, None), pos=(100, 10), size=(dp(100), dp(56)))
    widget.show(curve, "shamatha_score")
    return widget


def test_the_line_runs_the_curves_width_on_one_scale_with_the_target_over_it():
    widget = _drawn(CURVE)
    xs, ys = widget._line.points[::2], widget._line.points[1::2]
    assert xs == pytest.approx([100, 100 + dp(50), 100 + dp(100)])
    height = dp(56) - 2 * dp(10)
    assert ys == pytest.approx([10 + dp(10) + height * score for score, _target in CURVE])
    assert widget._target.points[1::2] == pytest.approx([10 + dp(10) + height * 0.6] * 3)
    widget.pos = (0, 0)
    assert widget._line.points[0] == 0  # it moves with its row


@pytest.mark.parametrize("target", [100.0, 130.0, 160.0, 180.0])
def test_a_session_on_a_high_target_is_drawn_over_it_and_both_inside_the_row(db, target):
    sid = _session(db, [target + 5, target + 20], target=target)
    widget = _drawn(db.get_score_curve((sid,), CURVE_POINTS, CURVE_TOP, CURVE_HEADROOM))
    line, over = widget._line.points[1::2], widget._target.points[1::2]
    assert len(line) == 2 and all(y > t for y, t in zip(line, over)) and max(line) <= widget.top - dp(10)


def test_no_target_line_when_a_part_has_none_and_no_line_from_one_point():
    assert _drawn(((0.2, None), (0.4, 0.6)))._target.points == []
    assert _drawn(((0.2, 0.6),))._line.points == []


def test_a_theme_change_repaints_the_line_and_a_program_has_a_neutral_one():
    widget = _drawn(CURVE)
    widget.show(CURVE, "program")
    before = tuple(widget._colour.rgba)
    theme = C.theme_name
    try:
        with on_window(widget):
            C.set_theme("Light Cream" if theme != "Light Cream" else "Dark Green")
            assert tuple(widget._colour.rgba) == tuple(C.TEXT_SECONDARY) != before
    finally:
        C.set_theme(theme)


# ---- the app ----


def test_a_saved_sessions_row_gets_its_curve_from_the_database(fresh_app):
    sid = saved_session(fresh_app, ticks=8, duration=4)
    open_history(fresh_app, sid)
    rows = fresh_app._history_screen.session_list
    frames_until(lambda: rows._curves.get((sid,)))
    assert rows._curves[(sid,)] == ((60 / CURVE_TOP, None),) * 8
    assert len(_row(fresh_app._history_screen, sid)._curve._line.points) == 16
