"""Builds the demo database the video and the screenshots are taken on: one profile on the simulated MindWave, with
about six weeks of sessions, each recorded through the app's own session path (Start, its ticks, the timer's end)
faster than real time and dated in the past, each with a mood, a few with notes. Run through run_scene.sh with
NO_RECORD=1; the database is OUT/end.db. The same SEED gives the same sessions; the dates count back from the day it
runs."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import os
import random
import time
from dataclasses import dataclass
from datetime import datetime, timedelta

import demo_link
from texts import t
from tool_log import tool_log

demo_link.install()

from kivy.clock import Clock

from app.config import APP
from app.session import manager as session_manager
from app.session.manager import start_stamp
from app.storage.database import DatabaseManager
from app.storage.programs import new_program
from app.ui.app_manager import EEGMeditationApp

log = tool_log("demo_db")

SEED = 182  # arbitrary: one fixed history
DAYS = 42  # six weeks, enough to fill History's calendar
LIMIT = int(os.environ.get("DEMO_DB_LIMIT", "0"))  # build only the newest N sessions (a quick check); 0 = all
NOTES = {1: 5, 6: 3, 15: 3, 29: 4}  # the days back that carry a note (texts.py, note.<days>), with the mood that goes with it
PROGRAMS = {  # by its name's key in texts.py
    "program.evening": [{"minutes": 5, "target": 60, "formula": "shamatha_score"},
                        {"minutes": 15, "target": 80, "formula": "shamatha_score"},
                        {"minutes": 5, "target": 60, "formula": "meditation_score", "feedback_sound": "tone"}],
    "program.ladder": [{"minutes": 5, "target": target, "formula": "shamatha_score"} for target in (60, 75, 90, 105)],
}


@dataclass
class Planned:
    start: datetime
    minutes: int
    threshold: int
    script: list
    days_back: int
    mood: int


def plan(today: datetime) -> list[Planned]:
    """The sessions, oldest first: most days, longer and steadier as the weeks go on, the threshold raised twice."""
    rng = random.Random(SEED)
    moods = random.Random(SEED + 1)  # its own draws: the sessions stay as they were without moods
    sessions = []
    for back in range(DAYS, 0, -1):
        if rng.random() < 0.2:
            continue  # a missed day
        progress = 1 - back / DAYS
        minutes = rng.choice([10, 10, 15]) if progress < 0.35 else rng.choice([10, 15, 15, 20, 20, 30])
        hour, minute = rng.choice([(6, 40), (7, 5), (7, 30), (21, 10), (21, 40)])
        threshold = 70 if progress < 0.3 else (90 if progress > 0.8 else 80)
        settle = 0.38 + 0.37 * progress  # the relaxed share once settled: scores about 75 at first, 110 at the end
        day = (today - timedelta(days=back)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        mood = moods.choice([2, 3, 3, 4] if progress < 0.35 else [3, 4, 4, 5])
        sessions.append(Planned(day, minutes, threshold, script(rng, minutes, settle), back, mood))
    return sessions


def script(rng: random.Random, minutes: int, settle: float) -> list:
    """A session's states: a restless start, then settled stretches broken by short lapses."""
    parts = [({"distracted": 0.5, "focused": 0.5}, rng.uniform(40, 120)), ({"focused": 1.0}, rng.uniform(40, 100))]
    total = sum(seconds for _, seconds in parts)
    while total < minutes * 60 + 60:
        mix = min(0.9, max(0.2, settle + rng.uniform(-0.1, 0.1)))
        calm, lapse = rng.uniform(90, 300), rng.uniform(20, 80)
        lapse_state = {"focused": 1.0} if rng.random() < 0.7 else {"distracted": 0.6, "focused": 0.4}
        parts += [({"focused": 1 - mix, "relaxed": mix}, calm), (lapse_state, lapse)]
        total += calm + lapse
    return parts


class SessionClock:
    """The session manager's clock: a planned start, moved half a second a tick."""

    def __init__(self) -> None:
        self.now = time.time()

    def time(self) -> float:
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


def seed_profile() -> None:
    """The profile the app opens on, with the simulated headset as its own."""
    db = DatabaseManager(db_path=APP.DB_PATH)
    uid = db.create_user(t("profile.name"))
    db.set_setting("last_user_id", str(uid))
    for key, value in {"bt_device_address": demo_link.HEADSET["address"], "bt_device_name": demo_link.HEADSET["name"]}.items():
        db.set_user_setting(uid, key, value)
    db.set_user_json_setting(uid, "graph_series_diary_metrics", ["shamatha_score"])  # the detail's graph: the score alone
    for name, segments in PROGRAMS.items():
        db.programs.add(uid, new_program(t(name), segments))
    db.close()


class Builder:
    """Records the planned sessions in the running app, one Clock step at a time so its screen keeps up."""

    def __init__(self, app: EEGMeditationApp) -> None:
        self.app = app
        self.clock = SessionClock()
        session_manager.time = self.clock
        planned = plan(datetime.now())
        self.planned = planned[-LIMIT:] if LIMIT else planned
        self._steps = self._run()

    def advance(self, _dt=None) -> None:
        try:
            delay = next(self._steps)
        except StopIteration:
            os._exit(0)
        except Exception:
            log.exception("demo database build failed")
            os._exit(4)
        Clock.schedule_once(self.advance, delay)

    def _run(self):
        yield 2.0
        app = self.app
        began = time.monotonic()
        for i, s in enumerate(self.planned, 1):
            self.clock.now = s.start.timestamp()
            app._settings_screen.threshold.value = s.threshold  # the Settings threshold, which a Start reads
            app._program_settings.on_timer(s.minutes)  # as the picker beside Start sets it
            random.seed(SEED * 1000 + s.days_back)  # the mock draws its signal from the global random
            app._session.mock_stream = demo_link.ScriptedMock(s.script, virtual_clock=True)
            app._session.start_running = lambda: None  # no runner: this step is the session's writer, as in the tests
            try:
                app._controls.start_demo()
            finally:
                del app._session.start_running
            yield 0.1
            run = app._session.run
            for _ in range(s.minutes * 120 + 4):  # the timer's end saves it; a few more ticks do nothing
                self.clock.now += 0.5
                app._session.tick(run)
            yield 0.3
            sid = app._live_screen.end_card.session_id
            app._db.rename_session(sid, f"{start_stamp(s.start)} - {demo_link.HEADSET['name']}")
            with app._db._write() as c:  # the history stands for a headset's: its charts and totals count it
                c.execute("UPDATE sessions SET is_demo = 0 WHERE id = ?", (sid,))
            note = t(f"note.{s.days_back}") if s.days_back in NOTES else None
            mood = NOTES.get(s.days_back, s.mood)
            app._history.save_notes(sid, note, mood)
            app._shown.on_ok()
            log.info(f"{i}/{len(self.planned)} session {sid}: {start_stamp(s.start)}, {s.minutes} min, "
                     f"threshold {s.threshold}")
            yield 0.2
        app._settings_screen.threshold.value = 80
        yield 1.0  # its settle, which keeps it for the profile
        log.info(f"{len(self.planned)} sessions in {time.monotonic() - began:.0f} s")


def main() -> None:
    seed_profile()
    app = EEGMeditationApp()
    builder = Builder(app)
    Clock.schedule_once(builder.advance, 0)
    app.run()


if __name__ == "__main__":
    main()
