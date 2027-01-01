"""The demo history the video and the landing page's screenshots are taken on (tools/video/demo_db.py): one seed, one history."""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.storage.database import DatabaseManager

RUNNER = Path(__file__).resolve().parents[1] / "tools" / "video" / "run_scene.sh"
NEWEST = 3  # sessions per build: the newest three, which include the day with a note
DATED = {"id", "date_time", "session_name", "timestamp"}  # the dates count back from the day of the build


def build(out: Path) -> list[tuple[dict, list[dict]]]:
    """One build, in run_scene.sh's scratch home and data folder: its sessions, newest first, with their ticks."""
    env = {**os.environ, "NO_RECORD": "1", "DEMO_DB_LIMIT": str(NEWEST), "EEG_PYTHON": sys.executable}
    done = subprocess.run([str(RUNNER), "demo_db.py", str(out)], env=env, capture_output=True, text=True,
                          timeout=300, check=False)
    assert done.returncode == 0, done.stdout[-3000:]
    db = DatabaseManager(db_path=str(out / "end.db"))
    try:
        (user,) = db.get_all_users()
        assert user["name"] == "Anna"
        return [(s, db.get_session_metrics(s["id"])) for s in db.get_all_sessions(user["id"])]
    finally:
        db.close()


def undated(row: dict) -> dict:
    return {key: value for key, value in row.items() if key not in DATED}


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("Xvfb") is None, reason="the build runs the app on a virtual screen (Xvfb)")
def test_one_seed_builds_one_history(tmp_path):
    with ThreadPoolExecutor() as builds:  # each is a process of its own: at once
        first, second = builds.map(build, (tmp_path / "first", tmp_path / "second"))

    assert len(first) == NEWEST
    for session, ticks in first:
        assert session["duration"] > 0 and len(ticks) == session["duration"] * 2  # 2 Hz, the whole session
        assert session["mood_rating"] > 0 and session["is_demo"] == 0  # History's charts and totals count it
        assert session["session_name"].endswith(" - MindWave Mobile")
    assert any(session["notes"] for session, _ in first)
    assert len({session["date_time"][:10] for session, _ in first}) == NEWEST  # one a day: the calendar's squares

    for (one, one_ticks), (other, other_ticks) in zip(first, second, strict=True):
        assert undated(one) == undated(other)
        assert one["date_time"][11:] == other["date_time"][11:]
        assert [undated(tick) for tick in one_ticks] == [undated(tick) for tick in other_ticks]
