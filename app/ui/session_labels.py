"""How a stored session is named and summarized on screen: History's rows and the session detail share it (#49)."""

import json
from datetime import datetime

from app.session.manager import start_stamp
from app.session.scoring import recorded_score
from app.ui.formatting import format_duration


def _started(session: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(session.get("date_time", "") or "")
    except ValueError:
        return None


def session_label(session: dict) -> str:
    """The name without the session's own start time, which a default name begins with: what the user renames, and
    what the title shows after the time. A time the user typed is part of the name."""
    name = session.get("session_name", "") or ""
    started = _started(session)
    if started is not None:
        # "YYYY-MM-DD HH:MM - " now, "HH:MM - " in older sessions; both made with the row's date_time.
        for prefix in (f"{start_stamp(started)} - ", f"{started:%H:%M} - "):
            if name.startswith(prefix):
                return name[len(prefix):]
    return name


def session_title(session: dict) -> str:
    """'YYYY-MM-DD HH:MM - name': every session says when it ran, whatever it was named."""
    started = _started(session)
    when = start_stamp(started) if started is not None else session.get("date_time", "") or ""
    label = session_label(session)
    return f"{when} - {label}" if label else when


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


def session_labels_line(session: dict) -> str:
    """The session's labels, by name, or '' when it has none."""
    return " · ".join(session.get("labels") or [])


def session_notes_line(session: dict) -> str:
    """The notes' first line with text, or '' when there are none."""
    return next((line.strip() for line in (session.get("notes") or "").splitlines() if line.strip()), "")


_THEN = " › "  # Roboto has no arrow glyph (→ renders as a box)


def _targets_text(session: dict) -> str:
    """The targets scored against, in order ('70 › 85', over three '70 › … › 80'), else the session's threshold."""
    try:
        targets = json.loads(session.get("score_targets") or "[]")
    except (ValueError, TypeError):
        targets = []
    if not isinstance(targets, list) or not all(isinstance(t, (int, float)) for t in targets):
        targets = []
    shown = [f"{t:g}" for t in targets] or [str(session.get("threshold_used", 0) or 0)]
    if len(shown) > 3:
        shown = [shown[0], "…", shown[-1]]
    return _THEN.join(shown)


def session_score_rows(session: dict) -> list[tuple[str, str]]:
    """(label, value) rows above Time Above Threshold and Longest Streak: the saved metric, its average and the
    threshold they were measured against, or a program, whose segments have their own (and no one average). A session
    that saved no metric keeps its old rows: the average shamatha its History row shows, and Threshold Used."""
    threshold = session.get("threshold_used", 0) or 0
    score = recorded_score(session)
    if score is None:
        return [("Avg Shamatha", average_text(session.get("avg_shamatha"))), ("Threshold Used", str(threshold))]
    key, name, avg = score
    if key == "program":
        return [("Metric", name if name == "Program" else f"{name} (program)"), ("Threshold", "Per segment")]
    average = [] if avg is None else [("Average", average_text(avg))]  # None: no tick was scored
    return [("Metric", name), *average, ("Threshold", _targets_text(session))]
