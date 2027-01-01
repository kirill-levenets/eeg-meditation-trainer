"""A session's file (#201): its info in the same rows every time, an empty line, its ticks; what the user typed stays one
cell of text; a formula's column is told by its name, and score_key names the column a tick was scored on."""
import csv
import io
import json

import pytest

from app.ui.session_file import session_file

INFO_ROWS = ["Profile", "Date", "Name", "Demo", "Duration", "Metric trained", "Threshold", "Mood", "Labels", "Notes"]
PROGRAM = [{"minutes": 5, "target": 50, "formula": "shamatha_score"},
           {"minutes": 90, "target": 60, "formula": {"name": "Calm", "formula": "alpha1 / beta1"}},
           {"minutes": 10, "target": 70, "formula": {"name": "Broken", "formula": "alpha1 +"}}]


def _session(**fields) -> dict:
    return {"id": 7, "date_time": "2026-12-10T07:05:12", "session_name": "2026-12-10 07:05 - Morning", "duration": 1200,
            "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": 62.0,
            "threshold_used": 60, "score_targets": "[60]", "mood_rating": 4, "labels": ["calm", "home"],
            "notes": "Slept well", **fields}


def _rows(n: int = 2, **fields) -> list[dict]:
    return [{"id": 100 + i, "session_id": 7, "timestamp": i * 0.5, "alpha1_raw": 10.0 + i, "score_key": "shamatha_score",
             "score_value": 55.0, "score_target": 60.0, **fields} for i in range(n)]


def _read(session: dict, rows: list[dict] | None = None, formulas=None, *, personal: bool = True) -> tuple[dict, list[dict]]:
    """(the info, the ticks) as a script reads them: the first eleven lines, then a table."""
    data = session_file(session, _rows() if rows is None else rows, formulas or {}, "Anna", personal=personal)
    lines = data.decode("utf-8-sig").split("\r\n")
    info = list(csv.reader(lines[:10]))
    assert [row[0] for row in info] == INFO_ROWS and all(len(row) == 2 for row in info) and lines[10] == ""
    return dict(info), list(csv.DictReader(io.StringIO("\r\n".join(lines[11:]))))


def test_the_whole_file():
    assert session_file(_session(), _rows(), {}, "Anna", personal=True).decode("utf-8") == (
        "\ufeffProfile,Anna\r\nDate,2026-12-10 07:05\r\nName,Morning\r\nDemo,No\r\nDuration,0:20:00\r\n"
        "Metric trained,Shamatha\r\nThreshold,60\r\nMood,4\r\nLabels,\"calm, home\"\r\nNotes,Slept well\r\n\r\n"
        "timestamp,alpha1_raw,score_key,score_value,score_target\r\n"
        "0.0,10.0,shamatha_score,55.0,60.0\r\n0.5,11.0,shamatha_score,55.0,60.0\r\n")


def test_a_session_with_no_tick_has_no_file():
    assert session_file(_session(), [], {}, "Anna", personal=True) == b""


@pytest.mark.parametrize("typed, cell", [
    ("Спокійно, без думок", "Спокійно, без думок"),
    ('He said "sit", I sat', 'He said "sit", I sat'),
    ("one\ntwo\r\n\r\n  three\u2028four", "one two three four"),
    ("=1+1", "'=1+1"), ("- a list", "'- a list"), ("  @home", "'@home"), ("\n+5", "'+5"),
    ("a = b", "a = b"), (None, ""),
])
def test_what_the_user_typed_is_one_cell_of_text(typed, cell):
    info, ticks = _read(_session(notes=typed, session_name=typed, labels=[typed] if typed else []))
    assert (info["Notes"], info["Name"], info["Labels"]) == (cell, cell, cell) and len(ticks) == 2


def test_a_demo_session_says_so_whatever_it_was_named():
    assert _read(_session(is_demo=1, session_name="Morning"))[0]["Demo"] == "Yes"


def test_without_the_personal_part_its_rows_stay_empty():
    info, ticks = _read(_session(), personal=False)
    assert (info["Mood"], info["Labels"], info["Notes"]) == ("", "", "")
    assert (info["Profile"], info["Name"], info["Threshold"], len(ticks)) == ("Anna", "Morning", "60", 2)


@pytest.mark.parametrize("fields, metric, threshold", [
    ({"score_targets": "[70, 85, 60, 65.5]"}, "Shamatha", "70, 85, 60, 65.5"),  # moved during the session: all, in order
    ({"score_targets": "", "score_metric_key": "", "threshold_used": 45}, "", "45"),  # before #51: no metric was saved
    ({"score_metric_key": "custom_formula", "score_metric_name": "=Mine"}, "'=Mine", "60"),
    ({"score_metric_key": "program", "score_metric_name": "Evening", "session_program": json.dumps(PROGRAM)},
     "Evening (program)", "5 min Shamatha at 50; 1 h 30 min Calm at 60; 10 min Shamatha at 70"),  # Broken ran on Shamatha
    ({"score_metric_key": "", "session_program": json.dumps(PROGRAM[:1])}, "", "5 min Shamatha at 50"),
    ({"session_program": "{not json"}, "Shamatha", "60"),
])
def test_what_it_was_trained_on(fields, metric, threshold):
    info, _ticks = _read(_session(**fields))
    assert (info["Metric trained"], info["Threshold"]) == (metric, threshold)


@pytest.mark.parametrize("scored_on, metric", [("program_formula_2", "Broken"), (None, "Broken"), ("shamatha_score", "Shamatha")])
def test_a_formula_that_cant_run_is_named_as_its_build_scored_it(scored_on, metric):
    """v1.5.0 and before scored it on its own line, which their ticks say or which they left unsaid; later ones on Shamatha."""
    rows = _rows(score_key=scored_on, score_value=0.0 if scored_on else None, score_target=70.0 if scored_on else None)
    info, _ticks = _read(_session(score_metric_key="program", session_program=json.dumps(PROGRAM[1:])), rows)
    assert info["Threshold"] == f"1 h 30 min Calm at 60; 10 min {metric} at 70"


def test_a_segments_target_is_the_one_it_was_scored_against():
    program = [{"minutes": 5, "target": "61.9", "formula": "shamatha_score"}, {"minutes": 5, "formula": "shamatha_score"}]
    info, _ticks = _read(_session(session_program=json.dumps(program)))
    assert info["Threshold"] == "5 min Shamatha at 61; 5 min Shamatha at 50"


def test_a_session_never_rated_with_a_length_past_an_hour():
    info, _ticks = _read(_session(mood_rating=0, duration=5025))
    assert (info["Mood"], info["Duration"]) == ("", "1:23:45")


def test_each_formula_has_a_column_of_its_name_which_score_key_points_to():
    rows = _rows(score_key="custom_formula")
    rows[1]["score_key"] = "custom_formula_3"
    _info, ticks = _read(_session(), rows, {
        "custom_formula": ("Calm", [1.5, 2.5]), "custom_formula_2": ("Calm", [3.0, 4.0]),  # two of one name
        "custom_formula_3": ("alpha1_raw", [5.0, 6.0]),  # one a stored column has
        "program_formula": ("=Mine", [7.0, 8.0])})
    assert [t["'=Mine"] for t in ticks] == ["7.0", "8.0"]
    assert [(t["Calm"], t["Calm 2"], t["alpha1_raw"], t["alpha1_raw 2"]) for t in ticks] == [
        ("1.5", "3.0", "10.0", "5.0"), ("2.5", "4.0", "11.0", "6.0")]
    assert [t["score_key"] for t in ticks] == ["Calm", "alpha1_raw 2"]


def test_ticks_from_before_their_score_was_saved_leave_it_empty():
    _info, ticks = _read(_session(), _rows(score_key=None, score_value=None, score_target=None))
    assert {(t["score_key"], t["score_value"], t["score_target"]) for t in ticks} == {("", "", "")}
