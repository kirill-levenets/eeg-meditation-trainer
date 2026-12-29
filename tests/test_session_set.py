"""A session set's (#162) numbers, rows and ticks, Kivy-free: its members end to end, each against its own target, the
gap between them ending a streak; History's rows, a set once at its first member's start; the formula lines its members
share."""

import json

import pytest

from app.metrics.custom_formula import compile_formula
from app.metrics.formula_slots import FormulaSlots
from app.session.session_set import MIXED, SessionSet, list_entries, set_of, shared_formula_series
from app.session.what_if import Segment, join_ticks, line_steps, rescore, scored_ticks
from app.ui.detail_sections.graphs import detail_graph_data, steps_from_ticks
from app.ui.session_labels import row_facts, row_number, set_label, set_score_rows, set_title, what_if_text
from tests.test_what_if import SEGMENT_TICKS, _live


def _member(sid: int, start: str, **fields) -> dict:
    return {"id": sid, "date_time": f"2026-12-01T{start}:00", "duration": 600, "time_above_threshold": 100,
            "longest_streak": 30, "threshold_used": 70, "score_metric_key": "shamatha_score",
            "score_metric_name": "Shamatha", "avg_score": 60.0, "avg_shamatha": 60.0, **fields}


# ---- its numbers ----


def test_its_numbers_add_up_its_members_each_against_its_own_target():
    s = SessionSet(1, "", [_member(1, "18:00", duration=600, time_above_threshold=100, longest_streak=40, avg_score=50.0,
                                   threshold_used=60, score_targets="[60]"),
                           _member(2, "19:00", duration=1800, time_above_threshold=900, longest_streak=300,
                                   avg_score=70.0, threshold_used=80, score_targets="[80]")])
    assert (s.total("duration"), s.total("time_above_threshold"), s.longest_streak) == (2400, 1000, 300)
    assert s.score() == ("shamatha_score", "Shamatha", pytest.approx((50 * 600 + 70 * 1800) / 2400))
    assert set_score_rows(s) == [("Metric trained", "Shamatha"), ("Average", "65"), ("Threshold", "Per session")]
    same = SessionSet(1, "", [_member(1, "18:00", score_targets="[70]"), _member(2, "19:00", score_targets="[70]")])
    assert dict(set_score_rows(same))["Threshold"] == "70"


def test_members_that_trained_different_metrics_are_mixed_with_no_average_and_their_row_says_how_long_on_target():
    s = SessionSet(1, "", [_member(1, "18:00"), _member(2, "19:00", score_metric_key="meditation_score",
                                                       score_metric_name="Meditation")])
    assert s.score() == (MIXED, "Mixed", None)
    assert set_score_rows(s) == [("Metric trained", "Mixed"), ("Threshold", "Per session")]
    assert row_facts(s) == "Set of 2 · 20m 00s · Streak 30s · Mixed" and row_number(s) == "17%"  # 200 of 1,200 s
    old = SessionSet(1, "", [_member(1, "18:00"), _member(2, "19:00", score_metric_key="")])  # one from before #51
    assert old.score()[0] == MIXED


@pytest.mark.parametrize(("key", "names"), [("program", ("Settle", "Deepen")), ("custom_formula", ("Calm", "Focus"))])
def test_members_of_two_programs_or_two_formulas_of_one_slot_are_mixed_and_of_one_are_named(key, names):
    first, second = names
    two = SessionSet(1, "", [_member(1, "18:00", score_metric_key=key, score_metric_name=first),
                             _member(2, "19:00", score_metric_key=key, score_metric_name=second)])
    assert two.score() == (MIXED, "Mixed", None) and "Mixed" in row_facts(two)
    one = SessionSet(1, "", [_member(i, f"1{i}:00", score_metric_key=key, score_metric_name=first) for i in (1, 2)])
    assert one.score()[:2] == (key, first)


def _on_slot_1(sid: int, start: str, name: str, formula: str, avg: float) -> dict:
    """A session scored on formula slot 1, as it is saved: its line's name, and the slots recorded."""
    slots = FormulaSlots()
    slots.assign(0, name, formula)
    return _member(sid, start, score_metric_key="custom_formula", score_metric_name=slots.names[0], avg_score=avg,
                   custom_formulas=slots.session_record(lambda key: True, "custom_formula"))


def test_a_formula_is_told_by_what_it_computes_not_by_its_name():
    """Two formulas nobody named are both "Custom 1": their scores were averaged as one metric's."""
    changed = SessionSet(1, "", [_on_slot_1(1, "18:00", "", "alpha1 / beta1", 40.0),
                                 _on_slot_1(2, "19:00", "", "theta / delta", 80.0)])
    assert changed.score() == (MIXED, "Mixed", None)
    renamed = SessionSet(1, "", [_on_slot_1(1, "18:00", "Calm", "alpha1 / beta1", 40.0),
                                 _on_slot_1(2, "19:00", "Evening calm", "alpha1 / beta1", 80.0)])
    assert renamed.score() == ("custom_formula", "Calm", pytest.approx(60.0))
    retyped = SessionSet(1, "", [_on_slot_1(1, "18:00", "Calm", "alpha1 / beta1", 40.0),
                                 _on_slot_1(2, "19:00", "Calm", "(alpha1)/beta1", 80.0)])
    assert retyped.score() == ("custom_formula", "Calm", pytest.approx(60.0))


@pytest.mark.parametrize("record", ["null", "5", "true", "{}", '[{"slot": 0, "formula": 5}]', "[7]", "not json"])
def test_a_formula_record_that_cant_be_read_leaves_the_name_to_tell(record):
    s = SessionSet(1, "", [_member(i, f"1{i}:00", score_metric_key="custom_formula", score_metric_name="Calm",
                                   custom_formulas=record) for i in (1, 2)])
    assert s.score() == ("custom_formula", "Calm", pytest.approx(60.0))


def test_a_built_in_metric_is_one_whatever_name_a_version_showed_it_under():
    s = SessionSet(1, "", [_member(1, "18:00", score_metric_name="Shamatha score"), _member(2, "19:00")])
    assert s.score() == ("shamatha_score", "Shamatha", pytest.approx(60.0))


def test_members_from_before_any_saved_metric_show_their_shamatha_by_length():
    s = SessionSet(1, "", [_member(1, "18:00", score_metric_key="", avg_shamatha=40.0, duration=100),
                           _member(2, "19:00", score_metric_key="", avg_shamatha=80.0, duration=300)])
    assert s.score() is None
    assert row_number(s) == "70" and row_facts(s) == "Set of 2 · 6m 40s"  # their streak was Meditation's


def test_its_title_says_when_it_started_and_its_name_or_how_many_sessions_and_its_row_always_how_many():
    members = [_member(1, "18:05"), _member(2, "19:00"), _member(3, "20:00", longest_streak=90)]
    unnamed = SessionSet(1, "", members)
    assert set_title(unnamed) == "2026-12-01 18:05 - Set of 3" and set_label(unnamed) == "Set of 3"
    named = SessionSet(1, "Evening", members)
    assert set_title(named) == "2026-12-01 18:05 - Evening"
    assert row_facts(unnamed) == row_facts(named) == "Set of 3 · 30m 00s · Streak 1m 30s" and row_number(named) == "60"


# ---- History's rows ----


def test_a_set_is_one_row_at_its_first_members_start_with_all_its_members():
    a, b, c = (_member(1, "18:00", set_id=7), _member(2, "21:00", set_id=7), _member(3, "19:00"))
    every = [b, c, a]  # newest first, as History holds them
    rows = list_entries(every, every, {7: "Evening"})
    assert [r.id if isinstance(r, SessionSet) else r["id"] for r in rows] == [3, 7]  # 19:00, then the set at 18:00
    assert rows[1].name == "Evening" and rows[1].ids == [1, 2]


def test_a_set_shows_when_any_member_is_shown_and_brings_every_member():
    a, b, c = (_member(1, "18:00", set_id=7), _member(2, "21:00", set_id=7), _member(3, "19:00"))
    (row,) = list_entries([b], [a, b, c], {})  # a day filter or a label let only b through
    assert isinstance(row, SessionSet) and row.ids == [1, 2] and row.name == ""


def test_a_set_left_with_one_member_is_no_set():
    assert set_of(7, [_member(1, "18:00", set_id=7), _member(2, "19:00")], {}) is None
    assert set_of(7, [_member(2, "19:00", set_id=7), _member(1, "18:00", set_id=7)], {}).ids == [1, 2]


# ---- the formula lines it shares ----


def test_a_formula_line_shows_only_when_every_member_recorded_the_same_formula():
    def evaluators(**formulas):
        return {key: compile_formula(text)[0] for key, text in formulas.items()}

    first = evaluators(custom_formula="alpha1 / beta1", custom_formula_2="theta * 2", custom_formula_3="delta")
    second = evaluators(custom_formula="(alpha1)/beta1", custom_formula_2="theta * 3")
    series = [{"custom_formula": [1, 2], "custom_formula_2": [3], "custom_formula_3": [4]},
              {"custom_formula": [5], "custom_formula_2": [6]}]
    assert shared_formula_series([first, second], series) == {"custom_formula": [1, 2, 5]}
    assert shared_formula_series([first], series[:1]) == series[0]  # one session: all of its own


# ---- its ticks: end to end, a join ending a streak ----


def _parts():
    """Two members scored live: the first on shamatha against 70 (with its stats), the second on meditation against 50."""
    first_stats, first = _live([80, 90, 95, 60, 85, 99], [70] * 6)
    return first_stats, first, _live([55, 56, 40, 60, 61, 62, 63], [50] * 7, keys=["meditation_score"] * 7)[1]


def test_the_sets_ticks_are_its_members_end_to_end_each_against_its_own_target():
    first_stats, first, second = _parts()
    members = [{"threshold_used": 70}, {"threshold_used": 50}]
    ticks = join_ticks([scored_ticks(m, rows, {}) for m, rows in zip(members, (first, second))])
    assert ticks.segments == [Segment("shamatha_score", 70, 0, 6), Segment("meditation_score", 50, 6, 13, member=1)]
    assert ticks.recorded_steps == [(0, 70), (6, 50)] and ticks.key_steps == [(0, "shamatha_score"),
                                                                             (6, "meditation_score")]
    total, each = rescore(ticks, [None, None])
    assert (int(each[0].time_above), int(each[0].longest_streak)) == (first_stats["time_above_threshold"],
                                                                     first_stats["longest_streak"])
    assert total.time_above == each[0].time_above + each[1].time_above


def test_a_streak_never_spans_a_join():
    _stats, first = _live([10, 10, 90, 90], [70] * 4)  # ends above
    _stats, second = _live([90, 90, 90, 10], [70] * 4)  # starts above
    ticks = join_ticks([scored_ticks({"threshold_used": 70}, rows, {}) for rows in (first, second)])
    total, _each = rescore(ticks, [None, None])
    assert total.longest_streak == 1.5  # the second's three ticks, not five across the join
    one = scored_ticks({"threshold_used": 70}, first + second, {})  # the same ticks as one session: it carries
    assert rescore(one, [None])[0].longest_streak == 2.5


def test_each_member_has_its_own_what_if_control():
    _stats, first, second = _parts()
    ticks = join_ticks([scored_ticks({"threshold_used": t}, rows, {}) for t, rows in ((70, first), (50, second))])
    total, each = rescore(ticks, [100, None])  # the first member's moved past every value
    assert each[0].time_above == 0 and total.time_above == each[1].time_above
    assert line_steps(ticks, [100, None]) == [(0, 100), (6, 50)]


def _program(*segments: tuple[str, int]) -> str:
    return json.dumps([{"minutes": 1, "target": target, "formula": key} for key, target in segments])


def test_a_program_member_has_a_control_per_segment():
    keys = ["shamatha_score"] * SEGMENT_TICKS + ["meditation_score"] * SEGMENT_TICKS
    targets = [60] * SEGMENT_TICKS + [40] * SEGMENT_TICKS
    _stats, program_rows = _live([70] * len(keys), targets, keys=keys)
    _stats, simple_rows = _live([80, 80], [70, 70])
    members = [{"threshold_used": 70}, {"session_program": _program(("shamatha_score", 60), ("meditation_score", 40))}]
    ticks = join_ticks([scored_ticks(m, rows, {}) for m, rows in zip(members, (simple_rows, program_rows))])
    assert [(s.member, s.index, s.start, s.end) for s in ticks.segments] == [
        (0, 0, 0, 2), (1, 0, 2, 2 + SEGMENT_TICKS), (1, 1, 2 + SEGMENT_TICKS, 2 + 2 * SEGMENT_TICKS)]
    dated = [{"date_time": "2026-12-01T18:00:00", **members[0]}, {"date_time": "2026-12-01T19:30:00", **members[1]}]
    note, titles = what_if_text(ticks, dated)
    assert titles == ["1 · 18:00 · Shamatha · recorded 70", "2.1 · 19:30 · Shamatha · recorded 60",
                      "2.2 · 19:30 · Meditation · recorded 40"]
    assert note.startswith("Each session starts at its recorded target")


def test_a_set_with_a_member_it_cant_replay_cant_be_replayed():
    _stats, rows = _live([80, 80], [70, 70])
    assert join_ticks([scored_ticks({"threshold_used": 70}, rows, {}), None]) is None


def test_the_graphs_steps_come_from_the_ticks_where_the_rows_carry_no_record():
    old = [{"shamatha_score": 80.0}] * 3  # before the per-tick record (#83)
    newer = _live([80, 80], [50, 50])[1]
    members = [{"threshold_used": 70, "score_metric_key": "shamatha_score"}, {"threshold_used": 50}]
    ticks = join_ticks([scored_ticks(m, rows, {}) for m, rows in zip(members, (old, newer))])
    data = detail_graph_data(old + newer, {}, [3])
    assert data["threshold_steps"] is None and data["metrics"][2] == [3]
    steps_from_ticks(data, ticks)
    assert data["threshold_steps"] == [(0, 70), (3, 50)] and data["points"] == 5
    one = detail_graph_data(old, {})
    steps_from_ticks(one, scored_ticks(members[0], old, {}))
    assert one["threshold_steps"] is None  # one step: the line the open drew stays


def test_sessions_that_saved_no_metric_show_their_average_shamatha_and_the_threshold_they_ran_on():
    """From before a session recorded what it was scored on: the set's rows and the what-if's note still name a threshold."""
    old = [_member(i, at, score_metric_key="", avg_score=None, avg_shamatha=62.0, threshold_used=70, score_targets="")
           for i, at in ((1, "18:00"), (2, "19:00"))]
    assert set_score_rows(SessionSet(1, "", old)) == [("Average Shamatha", "62"), ("Threshold used", "70")]
    assert what_if_text(None, old[:1]) == ("Recorded at 70 · nothing is saved", None)
