"""Bundle multiple per-session CSV exports into one ZIP (issue #7)."""
import zipfile
from collections.abc import Iterable

from app.storage.file_names import free_name


def build_sessions_zip(path: str, session_csvs: Iterable[tuple[str, str]]) -> int:
    """Write a ZIP at `path` with one entry per non-empty CSV, given as (its file's name, the CSV); two of one name are
    told apart by a number.

    Returns the number of entries written. Sessions with empty CSV (no data) are
    skipped; if nothing would be written, no file is created and 0 is returned.
    """
    entries: dict[str, str] = {}
    for name, csv in session_csvs:
        if csv:
            entries[free_name(name, entries.__contains__)] = csv
    if not entries:
        return 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, csv in entries.items():
            z.writestr(name, csv)
    return len(entries)
