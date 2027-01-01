"""A session as the file it leaves the app in (#201): its info on top as `name,value` rows, an empty line, then its ticks.
Plain CSV, so a spreadsheet, a script and a text editor all read it. Kivy-free."""
import csv
import io
from collections.abc import Iterable
from datetime import timedelta

from app.session.manager import start_stamp
from app.ui.session_labels import session_label, session_score_rows, session_threshold, started_at

_ROW_NUMBERS = ("id", "session_id")  # the database's own: they mean nothing outside the app
_FORMULA_STARTS = ("=", "+", "-", "@")  # a spreadsheet runs a cell that begins with one


def session_file(session: dict, rows: list[dict], formulas: dict[str, tuple[str, list[float]]], profile: str, *,
                 personal: bool) -> bytes:
    """The file's bytes, b"" for a session with no ticks. `formulas` gives each formula line the session recorded, by its
    series key: (name, a value per row). Without `personal` the mood, labels and notes stay empty."""
    if not rows:
        return b""
    columns = _formula_columns(formulas, taken=rows[0])
    stored = [column for column in rows[0] if column not in _ROW_NUMBERS]
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerows((name, _cell(value)) for name, value in _info(session, rows, profile, personal))
    writer.writerow([])
    writer.writerow([*stored, *columns.values()])
    for i, row in enumerate(rows):
        named = {**row, "score_key": columns.get(row.get("score_key"), row.get("score_key"))}  # the column it was scored on
        writer.writerow([*(named[column] for column in stored), *(formulas[key][1][i] for key in columns)])
    return out.getvalue().encode("utf-8-sig")  # Excel takes a file without the marker for the system's 8-bit alphabet


def _info(session: dict, rows: list[dict], profile: str, personal: bool) -> Iterable[tuple[str, object]]:
    """Always these rows in this order, so a script skips a fixed number of lines; named as the session's page names them."""
    started = started_at(session)
    return (
        ("Profile", profile),
        ("Date", start_stamp(started) if started is not None else session.get("date_time")),
        ("Name", session_label(session)),
        ("Demo", "Yes" if session.get("is_demo") else "No"),
        ("Duration", timedelta(seconds=int(session.get("duration") or 0))),  # 0:20:00: a spreadsheet reads 20:00 as 8 pm
        ("Metric trained", dict(session_score_rows(session)).get("Metric trained")),
        ("Threshold", session_threshold(session, rows)),
        ("Mood", (session.get("mood_rating") or None) if personal else None),
        ("Labels", ", ".join(session.get("labels") or []) if personal else None),
        ("Notes", session.get("notes") if personal else None),
    )


def _formula_columns(formulas: dict[str, tuple[str, list[float]]], taken: Iterable[str]) -> dict[str, str]:
    """Each formula's column by its series key: its name, numbered where a stored column or another formula has it."""
    columns: dict[str, str] = {}
    used = set(taken)
    for key, (name, _values) in formulas.items():
        stem = column = _cell(name)
        n = 1
        while column in used:
            n += 1
            column = f"{stem} {n}"
        used.add(column)
        columns[key] = column
    return columns


def _cell(value: object) -> str:
    """A text as one line of a cell: a note's line break would shift the rows under it, and a leading = would run."""
    lines = ("" if value is None else str(value)).splitlines()
    text = " ".join(line.strip() for line in lines if line.strip())
    return f"'{text}" if text.startswith(_FORMULA_STARTS) else text
