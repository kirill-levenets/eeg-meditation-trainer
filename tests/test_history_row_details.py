"""Each History row shows the session's date and time, its length and longest streak, its score as a number and a small
curve, the name given to it and its notes (#49, #187)."""

import datetime

import pytest
from kivy.base import EventLoop
from kivy.metrics import dp

from app.ui.history_screen import HistoryScreen
from app.ui.history_sections import common
from app.ui.history_sections.session_list import _LINE_H, _SessionRow
from app.ui.session_labels import (
    given_name,
    row_facts,
    row_number,
    row_title,
    session_label,
    session_notes_line,
    session_score_rows,
    session_stats_line,
    session_title,
)
from tests._app import frames, start_ticked_by_hand

WHEN = "2026-09-26T14:05:12.993002"  # as stored: ISO with a T and microseconds


# ---- a page's title: date, time and the name without an auto-generated time; a row's: the day and time alone ----


@pytest.mark.parametrize("name, title, label, given", [
    ("2026-09-26 14:05 - MindWave Mobile", "2026-09-26 14:05 - MindWave Mobile", "MindWave Mobile", False),  # new auto name
    ("14:05 - MindWave Mobile", "2026-09-26 14:05 - MindWave Mobile", "MindWave Mobile", False),  # old auto name
    ("Morning sit", "2026-09-26 14:05 - Morning sit", "Morning sit", True),  # renamed
    ("MindWave Mobile", "2026-09-26 14:05 - MindWave Mobile", "MindWave Mobile", True),  # ... even to the headset's name
    ("", "2026-09-26 14:05", "", False),  # unnamed
    ("06:30 - Before work", "2026-09-26 14:05 - 06:30 - Before work", "06:30 - Before work", True),  # a user's own time
    ("2026-09-25 14:05 - Yesterday's note", "2026-09-26 14:05 - 2026-09-25 14:05 - Yesterday's note",
     "2026-09-25 14:05 - Yesterday's note", True),  # another day's stamp is part of the name
])
def test_a_title_is_the_date_and_time_then_the_name_without_its_auto_time(name, title, label, given):
    session = {"date_time": WHEN, "session_name": name}
    assert session_title(session) == title
    assert session_label(session) == label
    assert given_name(session) == (label if given else "")  # a row names a session only as the user did


def test_a_rows_title_is_the_day_as_the_totals_name_it_and_the_time():
    assert row_title(WHEN, datetime.date(2026, 12, 23)) == "Sat 26 Sep · 14:05"
    assert row_title(WHEN, datetime.date(2027, 1, 1)) == "Sat 26 Sep 2026 · 14:05"
    assert row_title("garbage", datetime.date(2026, 12, 23)) == "garbage"


def test_a_title_with_an_unreadable_date_still_shows_it():
    assert session_title({"date_time": "garbage", "session_name": "x"}) == "garbage - x"


# ---- the stats line of a set's session, and a row's facts and number ----


def _scored(**kw) -> dict:
    return {"score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": 72.4,
            "session_program": "", "duration": 1500, "longest_streak": 270, **kw}


def test_the_stats_line_names_the_metric_the_session_was_scored_on():
    assert session_stats_line(_scored()) == "Shamatha 72 · 25m 00s · Streak 4m 30s"
    assert session_stats_line(_scored(score_metric_key="custom_formula", score_metric_name="Calm ratio",
                                      avg_score=133.0)) == "Calm ratio 133 · 25m 00s · Streak 4m 30s"


@pytest.mark.parametrize("program", ["", '[{"duration": 60}]'])
def test_a_session_that_saved_no_metric_keeps_its_old_line(program):
    # Before #51 no metric was saved (and the streak was measured on meditation): average shamatha and the duration.
    legacy = {"score_metric_key": "", "session_program": program, "avg_meditation": 44.0, "avg_shamatha": 70.0,
              "duration": 600, "longest_streak": 30}
    assert session_stats_line(legacy) == "Shamatha 70 · 10m 00s"


@pytest.mark.parametrize("session, rows", [
    (_scored(threshold_used=50), [("Metric trained", "Shamatha"), ("Average", "72"), ("Threshold", "50")]),
    (_scored(score_metric_key="custom_formula", score_metric_name="Calm ratio", avg_score=133.0, threshold_used=120),
     [("Metric trained", "Calm ratio"), ("Average", "133"), ("Threshold", "120")]),
    (_scored(avg_score=None, threshold_used=50), [("Metric trained", "Shamatha"), ("Threshold", "50")]),  # no scored tick
    (_scored(score_metric_key="program", score_metric_name="Evening ladder", avg_score=None, threshold_used=40,
             session_program='[{"duration": 60}]'), [("Metric trained", "Evening ladder (program)"), ("Threshold", "Per segment")]),
    (_scored(score_metric_key="program", score_metric_name="Program", avg_score=None, threshold_used=40,
             session_program='[{"duration": 60}]'), [("Metric trained", "Program"), ("Threshold", "Per segment")]),
    # Saved no metric: the average its History row shows, named for what it is, and the old threshold row.
    ({"score_metric_key": "", "session_program": "", "avg_shamatha": 61.6, "threshold_used": 50},
     [("Average Shamatha", "62"), ("Threshold used", "50")]),
    ({"score_metric_key": "", "session_program": '[{"duration": 60}]', "avg_shamatha": None, "threshold_used": 40},
     [("Average Shamatha", "0"), ("Threshold used", "40")]),
])
def test_the_score_rows_are_the_metric_its_average_and_threshold_or_the_old_rows(session, rows):
    assert session_score_rows(session) == rows


@pytest.mark.parametrize("session", [_scored(), {"score_metric_key": "", "session_program": "", "avg_shamatha": 70.4,
                                                  "duration": 600}])
def test_the_average_reads_as_on_the_history_row(session):
    average = next(value for label, value in session_score_rows(session) if label in ("Average", "Average Shamatha"))
    assert session_stats_line(session).split(" · ")[0].endswith(" " + average) and row_number(session) == average


def test_a_row_names_what_was_trained_only_when_it_isnt_shamatha():
    calm = _scored(score_metric_key="custom_formula", score_metric_name="Calm ratio", avg_score=133.0)
    assert (row_facts(_scored()), row_number(_scored())) == ("25m 00s · Streak 4m 30s", "72")
    assert (row_facts(calm), row_number(calm)) == ("25m 00s · Streak 4m 30s · Calm ratio", "133")


@pytest.mark.parametrize("on_target, share", [(525, "35%"), (0, "0%"), (1600, "100%")])  # its last one past its length
def test_a_programs_row_shows_the_share_of_the_time_on_target(on_target, share):
    program = _scored(score_metric_key="program", score_metric_name="Evening ladder", avg_score=None,
                      time_above_threshold=on_target)
    assert row_facts(program) == "25m 00s · Streak 4m 30s · Evening ladder"
    assert row_number(program) == share


def test_a_row_from_before_the_metric_was_saved_shows_its_shamatha_and_no_streak():
    legacy = {"score_metric_key": "", "avg_shamatha": 70.0, "duration": 600, "longest_streak": 30}
    assert (row_facts(legacy), row_number(legacy)) == ("10m 00s", "70")
    assert row_number({**legacy, "avg_shamatha": None}) == "0"


def test_an_average_of_0_is_a_number():
    assert row_number(_scored(avg_score=0.0)) == "0"


def test_a_row_with_nothing_scored_shows_no_number():
    assert row_number(_scored(avg_score=None, time_above_threshold=0)) == ""
    assert row_number(_scored(score_metric_key="program", avg_score=None, duration=0)) == ""


def test_a_program_session_shows_the_program_name_and_no_average():
    program = _scored(score_metric_key="program", score_metric_name="Evening ladder", avg_score=None,
                      session_program='[{"duration": 60}]')
    assert session_stats_line(program) == "Evening ladder · 25m 00s · Streak 4m 30s"


def test_no_streak_and_no_average_are_left_out():
    assert session_stats_line(_scored(longest_streak=0)) == "Shamatha 72 · 25m 00s"
    assert session_stats_line(_scored(avg_score=None, duration=20, longest_streak=None)) == "Shamatha · 20s"


# ---- the notes line: their first line ----


@pytest.mark.parametrize("notes, line", [
    ("Calm, then sleepy\nsecond line", "Calm, then sleepy"),
    ("\n  \n  Late start  \nmore", "Late start"),
    ("   \n ", ""),
    ("", ""),
    (None, ""),
])
def test_the_notes_line_is_the_first_line_with_text(notes, line):
    assert session_notes_line({"notes": notes}) == line


# ---- the rows ----


def _frames(n: int = 10) -> None:
    for _ in range(n):
        EventLoop.idle()


@pytest.fixture
def history():
    from kivy.core.window import Window
    EventLoop.ensure_window()
    h = HistoryScreen()
    Window.add_widget(h)
    _frames()
    yield h
    Window.remove_widget(h)


def _sessions() -> list[dict]:
    return [
        {"id": 1, "date_time": "2026-09-26T14:05:12", "session_name": "2026-09-26 14:05 - MindWave Mobile",
         "duration": 1500, "longest_streak": 270, "avg_shamatha": 70, "score_metric_key": "shamatha_score",
         "score_metric_name": "Shamatha", "avg_score": 72.4, "session_program": "", "notes": "Calm, then sleepy"},
        {"id": 2, "date_time": "2026-09-25T08:30:00", "session_name": "08:30 - MindWave Mobile", "duration": 600,
         "longest_streak": 0, "avg_shamatha": 50, "score_metric_key": "", "avg_meditation": 44.0,
         "session_program": "", "notes": ""},
    ]


def _views(h: HistoryScreen) -> dict:
    return {v.key: v for v in h.session_list._rv.layout_manager.children if isinstance(v, _SessionRow)}


def test_a_row_shows_its_three_lines_and_one_without_notes_shows_two(history, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: datetime.date(2026, 12, 23))
    history.load_sessions(_sessions())
    _frames()
    rows = _views(history)
    with_notes, without = rows[1], rows[2]
    assert (with_notes._title_label.text, with_notes._number_label.text) == ("Sat 26 Sep · 14:05", "72")
    assert with_notes._stats_label.text == "25m 00s · Streak 4m 30s"
    assert with_notes._notes_label.text == "Calm, then sleepy" and with_notes._notes_label.parent is not None
    assert (without._title_label.text, without._number_label.text) == ("Fri 25 Sep · 08:30", "50")
    assert without._notes_label.parent is None and without._name_label.parent is None  # detached, not empty lines
    assert with_notes.height > without.height == dp(56)
    assert with_notes._card.height == with_notes.height


def test_a_row_is_a_line_taller_for_a_name_given_to_its_session(history):
    plain, named = _scored(id=1), _scored(id=2, session_name="Morning sit")
    history.load_sessions([plain, named])
    _frames()
    heights = {item["key"]: item["height"] for item in history.session_list._rv.data}
    assert heights[2] == heights[1] + _LINE_H


def test_long_lines_are_cut_to_one_line_not_wrapped(history):
    sessions = _sessions()
    sessions[0]["session_name"] = "A very long custom session name that cannot fit on a phone row " * 2
    sessions[0]["notes"] = "Long notes that run well past the width of the row on a phone screen " * 3
    history.load_sessions(sessions)
    _frames()
    row = _views(history)[1]
    for label in (row._name_label, row._stats_label, row._notes_label):
        assert label.shorten and label.texture_size[0] <= label.width + 1
        assert label.texture_size[1] < 2 * label.font_size * 1.5  # a single line


def test_saved_notes_show_on_the_row_at_once(history):
    history.load_sessions(_sessions())
    _frames()
    history.update_session(2, notes="Restless\nthen fine")
    _frames()
    row = _views(history)[2]
    assert row._notes_label.text == "Restless" and row._notes_label.parent is not None
    assert row.height > dp(56)
    history.update_session(2, notes="")  # cleared: back to two lines
    _frames()
    row = _views(history)[2]
    assert row._notes_label.parent is None and row.height == dp(56)


# ---- the session detail and the default name ----


def test_the_session_detail_is_titled_with_the_date_the_time_and_the_name():
    from app.ui.diary_screen import DiaryScreen
    diary = DiaryScreen()
    diary.show_session(dict(_sessions()[0]))
    assert diary._title.text == "2026-09-26 14:05 - MindWave Mobile"


def _ended_session(app) -> tuple[dict, float]:
    """A demo session of two ticks, ended and saved: (its row, when it started)."""
    start_ticked_by_hand(app, ticks=2)
    started = app._session.manager.started_at
    app._controls.stop_and_save()
    frames()
    return app._db.get_all_sessions(app._current_user_id)[0], started


def test_a_new_session_is_named_with_its_date(fresh_app):
    row, started = _ended_session(fresh_app)
    assert row["session_name"] == datetime.datetime.fromtimestamp(started).strftime("%Y-%m-%d %H:%M") + " - Demo"


def test_a_long_session_title_is_cut_to_the_detail_screen_width():
    from app.ui.diary_screen import DiaryScreen
    diary = DiaryScreen()
    session = dict(_sessions()[0], session_name="Evening sit after a long day at work with lots of meetings")
    diary.show_session(session)
    title = diary._title
    title.width = dp(320)
    title.texture_update()
    assert title.texture_size[0] <= title.width + 1


def test_the_default_name_is_recognised_as_the_sessions_own_time(fresh_app):
    # The name and the row's date come from the same start: the title must not show the time twice.
    row, started = _ended_session(fresh_app)
    assert session_label(row) == "Demo"
    assert session_title(row) == datetime.datetime.fromtimestamp(started).strftime("%Y-%m-%d %H:%M") + " - Demo"


# ---- the session detail and the end card name what the threshold stats were measured on ----


def _diary_with(session):
    from app.ui.diary_screen import DiaryScreen
    diary = DiaryScreen()
    diary.show_session(dict(session))
    return diary


def _legend_texts(diary) -> list[str]:
    diary.graphs.show_tab("metrics")
    return [w.text for w in diary.graphs._legend.children]


def _detail_rows(diary) -> list[tuple[str, str]]:
    return [(title.text, value.text) for title, value in diary.stats.rows]


def _detail_row(diary, title: str):
    return next(value for t, value in diary.stats.rows if t.text == title)


def test_the_session_detail_names_the_metric_and_its_threshold_on_their_own_rows():
    diary = _diary_with(dict(_sessions()[0], threshold_used=50))
    assert _detail_rows(diary)[1:4] == [("Metric trained", "Shamatha"), ("Average", "72"), ("Threshold", "50")]
    assert "» Shamatha" in _legend_texts(diary)


def test_the_session_detail_shows_only_the_scored_stats():
    diary = _diary_with(dict(_sessions()[0], threshold_used=50))
    assert [title for title, _ in _detail_rows(diary)] == [
        "Duration", "Metric trained", "Average", "Threshold", "Time above threshold", "Longest streak", "Mood",
    ]  # the scored metric's average only: no average meditation or shamatha besides it, no time shamatha >= 90
    grid = diary.stats.container
    rows = len(grid.children) // 2
    assert rows == 7
    assert grid.height >= rows * dp(20) + (rows - 1) * grid.spacing[1] + grid.padding[1] + grid.padding[3]


def test_a_session_that_saved_no_metric_keeps_its_threshold_row_and_marks_no_series():
    diary = _diary_with(dict(_sessions()[1], threshold_used=50))
    assert _detail_rows(diary)[1:3] == [("Average Shamatha", "50"), ("Threshold used", "50")]
    assert "Metric trained" not in [title for title, _ in _detail_rows(diary)]
    assert not any(t.startswith("» ") for t in _legend_texts(diary))


def test_the_session_detail_follows_the_rows_of_each_session_it_shows():
    # A detail opened on a session that saved no metric after one that did, and back: no row is left from the last.
    diary = _diary_with(dict(_sessions()[0], threshold_used=50))
    for session, titles in [
        (dict(_sessions()[1], threshold_used=40), ["Duration", "Average Shamatha", "Threshold used",
                                                   "Time above threshold", "Longest streak", "Mood"]),
        (dict(_sessions()[0], threshold_used=60, avg_score=None), ["Duration", "Metric trained", "Threshold",
                                                                   "Time above threshold", "Longest streak",
                                                                   "Mood"]),
        (dict(_sessions()[0], threshold_used=60), ["Duration", "Metric trained", "Average", "Threshold",
                                                   "Time above threshold", "Longest streak", "Mood"]),
    ]:
        diary.show_session(session)
        assert [title for title, _ in _detail_rows(diary)] == titles
        assert len(diary.stats.container.children) == 2 * len(titles)
    assert _detail_row(diary, "Threshold").text == "60"


def test_a_program_session_marks_no_single_series():
    diary = _diary_with(dict(_sessions()[0], score_metric_key="program", score_metric_name="Evening ladder",
                             avg_score=None, session_program='[{"duration": 60, "target": 50}]'))
    assert _detail_rows(diary)[1:3] == [("Metric trained", "Evening ladder (program)"), ("Threshold", "Per segment")]
    assert not any(t.startswith("» ") for t in _legend_texts(diary))


def test_the_end_card_shows_the_name_duration_and_the_scored_stats(phone_window):
    from app.ui.live_session import LiveSessionScreen
    screen = LiveSessionScreen()
    phone_window.add_widget(screen)
    try:
        stats = {"duration": 600, "avg_shamatha": 70, "avg_meditation": 50, "time_above_threshold": 300,
                 "time_shamatha_90": 20, "longest_streak": 120, "threshold_used": 50,
                 "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": 70.0}
        screen.end_card.show(7, stats, title="2026-10-03 20:05 - MindWave Mobile")
        _frames()
        assert screen.end_card._title.text == "Session saved\n2026-10-03 20:05 - MindWave Mobile"
        assert _summary_rows(screen) == [("Duration", "10m 00s"), ("Metric trained", "Shamatha"), ("Average", "70"),
                                         ("Threshold", "50"), ("Time above threshold", "5m 00s"),
                                         ("Longest streak", "2m 00s")]
        card = screen.end_card._stats_card
        assert len(card.children) == 6  # the rows: the name is in the title
        assert card.height >= sum(c.height for c in card.children) + card.padding[1] + card.padding[3]
    finally:
        screen.end_card.hide()
        phone_window.remove_widget(screen)


def _summary_rows(screen) -> list[tuple[str, str]]:
    return [(label.text, value.text) for label, value in screen.end_card._stats.rows]


def test_the_end_card_follows_the_rows_of_each_session_it_shows():
    from app.ui.live_session import LiveSessionScreen
    screen = LiveSessionScreen()
    scored = {"duration": 600, "threshold_used": 50, "score_metric_key": "shamatha_score",
              "score_metric_name": "Shamatha", "avg_score": 70.0}
    for stats, titles in [
        (scored, ["Duration", "Metric trained", "Average", "Threshold", "Time above threshold", "Longest streak"]),
        ({"duration": 600, "threshold_used": 50}, ["Duration", "Average Shamatha", "Threshold used",
                                                   "Time above threshold", "Longest streak"]),
        (dict(scored, threshold_used=70), ["Duration", "Metric trained", "Average", "Threshold", "Time above threshold",
                                           "Longest streak"]),
    ]:
        screen.end_card.show(1, stats)
        assert [label for label, _ in _summary_rows(screen)] == titles
        assert len(screen.end_card._stats_card.children) == len(titles)
    assert _summary_rows(screen)[3] == ("Threshold", "70")


def test_the_end_card_is_titled_with_the_saved_session(fresh_app):
    app = fresh_app
    row, _started = _ended_session(app)
    assert app._live_screen.end_card.session_id == row["id"]
    assert app._live_screen.end_card._session_title == session_title(row) != ""


# ---- review round: widths at phone size, one name per series, a failed title read ----


def _natural_width(label) -> float:
    from kivy.core.text import Label as CoreLabel
    core = CoreLabel(text=label.text, font_size=label.font_size, bold=label.bold)
    core.refresh()
    return core.texture.size[0]


@pytest.fixture
def phone_window():
    from kivy.core.window import Window
    EventLoop.ensure_window()
    old = Window.size
    Window.size = (dp(360), dp(640))
    _frames()
    yield Window
    Window.size = old
    _frames()


def test_the_end_card_shows_a_long_scored_on_value_whole_on_a_phone(phone_window):
    from app.ui.live_session import LiveSessionScreen
    screen = LiveSessionScreen()
    phone_window.add_widget(screen)
    try:
        stats = {"duration": 600, "threshold_used": 40, "score_metric_key": "program",
                 "score_metric_name": "Morning ladder", "avg_score": None}
        screen.end_card.show(1, stats, title="2026-10-03 07:15 - MindWave Mobile")
        _frames()
        value = screen.end_card._stats.rows[1][1]
        assert value.text == "Morning ladder (program)"
        assert value.width >= _natural_width(value), (value.width, _natural_width(value))
    finally:
        screen.end_card.hide()
        phone_window.remove_widget(screen)


def test_the_session_detail_shows_a_long_scored_on_value_whole_on_a_phone(phone_window):
    from app.ui.diary_screen import DiaryScreen
    diary = DiaryScreen()
    phone_window.add_widget(diary)
    try:
        diary.show_session(dict(_sessions()[0], score_metric_key="program", score_metric_name="Morning ladder",
                                       avg_score=None, session_program='[{"duration": 60, "target": 50}]'))
        _frames()
        value = _detail_row(diary, "Metric trained")
        assert value.text == "Morning ladder (program)"
        assert value.width >= _natural_width(value), (value.width, _natural_width(value))
    finally:
        phone_window.remove_widget(diary)


def test_a_built_in_metric_goes_by_todays_name_in_the_row_and_the_legend_whatever_name_its_session_saved():
    from app.metrics.series_names import SERIES_NAMES
    diary = _diary_with(dict(_sessions()[0], score_metric_key="native_meditation", score_metric_name="NS Meditation",
                             threshold_used=50))
    assert _detail_row(diary, "Metric trained").text == "NeuroSky meditation"
    assert diary.graphs.metrics.series_name("native_meditation") == SERIES_NAMES["native_meditation"]
    assert "» NeuroSky meditation" in _legend_texts(diary)


def test_a_failed_title_read_still_shows_the_end_card(fresh_app, monkeypatch):
    import sqlite3

    app = fresh_app

    def unreadable(_sid):
        raise sqlite3.OperationalError("disk I/O error")

    start_ticked_by_hand(app, ticks=2)
    monkeypatch.setattr(app._db, "get_session", unreadable)
    app._controls.stop_and_save()  # the session is saved; only its title couldn't be read
    frames()
    assert app._live_screen.end_card.session_id is not None and app._live_screen.end_card._session_title == ""
