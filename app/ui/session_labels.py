"""How a stored session, or a set, is named and summarized on screen: on its History row, on its own page, in a confirm."""

import json
from datetime import date, datetime

from app.metrics.series_names import SERIES_NAMES
from app.session.manager import start_stamp
from app.session.scoring import recorded_score
from app.session.session_program import (
    PROGRAM_FORMULA_KEYS,
    formula_name,
    recorded_program,
    runnable_plan,
    segment_target,
    stored_minutes,
)
from app.session.session_set import MIXED, SessionSet
from app.session.what_if import ScoredTicks, Segment, program_keys
from app.ui.formatting import format_duration, format_length
from app.ui.period_totals import day_text

_SHAMATHA = "shamatha_score"  # what most sessions train: a History row names any other


def started_at(session: dict) -> datetime | None:
    """When a stored session began; None when its row doesn't say."""
    try:
        return datetime.fromisoformat(session.get("date_time", "") or "")
    except ValueError:
        return None


def session_label(session: dict) -> str:
    """The name without the session's own start time, which a default name begins with: what the user renames, and
    what the title shows after the time. A time the user typed is part of the name."""
    name = session.get("session_name", "") or ""
    started = started_at(session)
    if started is not None:
        # "YYYY-MM-DD HH:MM - " now, "HH:MM - " in older sessions; both made with the row's date_time.
        for prefix in (f"{start_stamp(started)} - ", f"{started:%H:%M} - "):
            if name.startswith(prefix):
                return name[len(prefix):]
    return name


def given_name(session: dict) -> str:
    """The name the user gave the session, or '' while it has its default: the start and the headset's name."""
    name = session_label(session)
    return name if name == session.get("session_name") else ""


def session_title(session: dict) -> str:
    """'YYYY-MM-DD HH:MM - name': every session says when it ran, whatever it was named."""
    return _titled(session.get("date_time", "") or "", session_label(session))


def set_size(session_set: SessionSet) -> str:
    """What a row or a set with no name of its own is called: 'Set of 3'."""
    return f"Set of {len(session_set.members)}"


def set_label(session_set: SessionSet) -> str:
    """The name given to the set, else how many sessions it holds: what the user renames, and what its title shows
    after its start."""
    return session_set.name or set_size(session_set)


def set_title(session_set: SessionSet) -> str:
    """'YYYY-MM-DD HH:MM - name', at its first session's start."""
    return _titled(session_set.date_time, set_label(session_set))


def _titled(date_time: str, label: str) -> str:
    started = started_at({"date_time": date_time})
    when = start_stamp(started) if started is not None else date_time
    return f"{when} - {label}" if label else when


def row_title(date_time: str, today: date) -> str:
    """'Wed 23 Dec · 07:05', the day as the totals name it: what tells one History row from another."""
    started = started_at({"date_time": date_time})
    return f"{day_text(started.date(), today)} · {started:%H:%M}" if started is not None else date_time


def mood_text(mood: int | None) -> str:
    """A session's mood, 1 to 5; 0, or none stored, is no rating."""
    return str(mood) if mood else "Not rated"


def average_text(value) -> str:
    """An average as History's row, the session detail and the end card all show it."""
    return f"{value or 0:.0f}"


def session_stats_line(session: dict) -> str:
    """The metric the session was scored on and its average, the duration, the longest streak. A session that saved
    no metric (before #51) keeps its old line, average shamatha and the duration: its streak was measured on
    meditation, so it isn't shown next to a shamatha average."""
    duration = format_duration(int(session.get("duration", 0) or 0))
    score = recorded_score(session)
    if score is None:
        return f"Shamatha {average_text(session.get('avg_shamatha'))} · {duration}"
    _key, name, avg = score
    # No average for a program (one metric per segment, on different scales) or a session with no scored tick.
    parts = [name if avg is None else f"{name} {average_text(avg)}", duration]
    streak = int(session.get("longest_streak", 0) or 0)
    if streak:
        parts.append(f"Streak {format_duration(streak)}")
    return " · ".join(parts)


def _row_score(entry: dict | SessionSet) -> tuple[str, str, float | None]:
    """recorded_score for a row of either kind; average Shamatha for one that saved no metric (before #51)."""
    score = _recorded(entry)
    if score is not None:
        return score
    average = entry.weighted("avg_shamatha") if isinstance(entry, SessionSet) else entry.get("avg_shamatha")
    return _SHAMATHA, "Shamatha", average or 0


def _recorded(entry: dict | SessionSet) -> tuple[str, str, float | None] | None:
    return entry.score() if isinstance(entry, SessionSet) else recorded_score(entry)


def row_metric(entry: dict | SessionSet) -> str:
    """The key of the metric a row's curve and number are of; "program" or MIXED for several."""
    return _row_score(entry)[0]


def row_number(entry: dict | SessionSet) -> str:
    """The average score, or the share of the time on target ('35%') where there is no one average: a program's
    segments, or a set's sessions, on different metrics. '' for a session with no scored tick."""
    key, _name, average = _row_score(entry)
    if average is not None:
        return average_text(average)
    seconds, on_target = _row_total(entry, "duration"), _row_total(entry, "time_above_threshold")
    if key not in ("program", MIXED) or seconds <= 0:
        return ""
    return _share(on_target, seconds)


def _share(on_target: float, seconds: float) -> str:
    return f"{min(100, 100 * on_target / seconds):.0f}%"


def on_target_line(on_target: float, seconds: float) -> str:
    """What matters in a session's graph, in one line: 'On target 4m 10s (33%)'; '' before its first second."""
    held = int(on_target)  # the seconds shown and their share agree
    return f"On target {format_duration(held)} ({_share(held, seconds)})" if seconds >= 1 else ""


def _row_total(entry: dict | SessionSet, key: str) -> float:
    return entry.total(key) if isinstance(entry, SessionSet) else float(entry.get(key) or 0)


def row_facts(entry: dict | SessionSet) -> str:
    """What a row's curve and number don't say: a set's count, the length, the longest streak (within one session; none
    when only from before #51, whose streak was Meditation's) and what was trained unless it is Shamatha: last, since a
    name of any length is what a narrow row cuts."""
    key, name, _average = _row_score(entry)
    if isinstance(entry, SessionSet):
        parts, streak = [set_size(entry)], entry.longest_streak
    else:
        parts, streak = [], entry.get("longest_streak")
    parts.append(format_duration(int(_row_total(entry, "duration"))))
    if streak and _recorded(entry) is not None:
        parts.append(f"Streak {format_duration(int(streak))}")
    if key != _SHAMATHA:
        parts.append(name)
    return " · ".join(parts)


def set_score_rows(session_set: SessionSet) -> list[tuple[str, str]]:
    """A session's score rows for a set: the metric its sessions share (Mixed when they differ), their average by
    length, and the threshold, one for all or per session."""
    targets = {_targets_text(m) for m in session_set.members}
    threshold = targets.pop() if len(targets) == 1 else "Per session"
    score = session_set.score()
    if score is None:
        return [("Average Shamatha", average_text(session_set.weighted("avg_shamatha"))), ("Threshold used", threshold)]
    key, name, avg = score
    if key == MIXED:
        return [("Metric trained", name), ("Threshold", "Per session")]
    if key == "program":
        return [("Metric trained", name if name == "Program" else f"{name} (program)"), ("Threshold", "Per segment")]
    return [("Metric trained", name), *([] if avg is None else [("Average", average_text(avg))]), ("Threshold", threshold)]


def what_if_text(ticks: ScoredTicks, members: list[dict]) -> tuple[str, list[str] | None]:
    """The what-if's note and its controls' titles, None for one control: a program's segments, a set's sessions (a
    program's segment by segment)."""
    if len(members) > 1:
        return ("Each session starts at its recorded target · nothing is saved",
                [_set_segment_title(s, members[s.member]) for s in ticks.segments])
    session = members[0]
    if session.get("session_program"):
        return ("Each segment starts at its recorded target · nothing is saved",
                [f"{s.index + 1} · {_segment_name(s)} · recorded {s.target:g}" for s in ticks.segments])
    recorded = dict(session_score_rows(session))
    return f"Recorded at {recorded.get('Threshold') or recorded.get('Threshold used', '')} · nothing is saved", None


def _set_segment_title(segment: Segment, member: dict) -> str:
    started = started_at(member)
    place = f"{segment.member + 1}.{segment.index + 1}" if member.get("session_program") else f"{segment.member + 1}"
    when = f" · {started:%H:%M}" if started is not None else ""
    return f"{place}{when} · {_segment_name(segment)} · recorded {segment.target:g}"


def _segment_name(segment: Segment) -> str:
    return segment.name or SERIES_NAMES.get(segment.key, segment.key)


def session_labels_line(session: dict) -> str:
    """The session's labels, by name, or '' when it has none."""
    return " · ".join(session.get("labels") or [])


def session_notes_line(session: dict) -> str:
    """The notes' first line with text, or '' when there are none."""
    return next((line.strip() for line in (session.get("notes") or "").splitlines() if line.strip()), "")


_THEN = " › "  # Roboto has no arrow glyph (→ renders as a box)


def _targets(session: dict) -> list[str]:
    """The targets scored against, in order, else the session's threshold."""
    try:
        targets = json.loads(session.get("score_targets") or "[]")
    except (ValueError, TypeError):
        targets = []
    if not isinstance(targets, list) or not all(isinstance(t, (int, float)) for t in targets):
        targets = []
    return [f"{t:g}" for t in targets] or [str(session.get("threshold_used", 0) or 0)]


def _targets_text(session: dict) -> str:
    """The targets as a card's one line holds them: '70 › 85', over three '70 › … › 80'."""
    shown = _targets(session)
    if len(shown) > 3:
        shown = [shown[0], "…", shown[-1]]
    return _THEN.join(shown)


def session_threshold(session: dict, rows: list[dict]) -> str:
    """All a session was scored against, for its file: every target in order ('70, 85'), or a program's segments, each
    with its length, the metric its ticks (`rows`) were scored on and its target ('5 min Shamatha at 50; 10 min Calm at
    60')."""
    program = recorded_program(session.get("session_program") or "")
    if program is None:
        return ", ".join(_targets(session))
    return "; ".join(f"{format_length(stored_minutes(segment))} {_program_metric(key, segment)} at {segment_target(segment)}"
                     for key, segment in zip(program_keys(runnable_plan(program), rows), program.segments))


def _program_metric(key: str, segment: dict) -> str:
    return (key in PROGRAM_FORMULA_KEYS and formula_name(segment)) or SERIES_NAMES.get(key, key)


def session_score_rows(session: dict) -> list[tuple[str, str]]:
    """(label, value) rows above Time above threshold and Longest streak: the saved metric, its average and the
    threshold they were measured against, or a program, whose segments have their own (and no one average). A session
    that saved no metric keeps its old rows: the average shamatha its History row shows, and Threshold used."""
    threshold = session.get("threshold_used", 0) or 0
    score = recorded_score(session)
    if score is None:
        return [("Average Shamatha", average_text(session.get("avg_shamatha"))), ("Threshold used", str(threshold))]
    key, name, avg = score
    if key == "program":
        return [("Metric trained", name if name == "Program" else f"{name} (program)"), ("Threshold", "Per segment")]
    average = [] if avg is None else [("Average", average_text(avg))]  # None: no tick was scored
    return [("Metric trained", name), *average, ("Threshold", _targets_text(session))]
