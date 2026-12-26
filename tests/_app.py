"""The app made by its real constructor and build(), as main.py makes it, on a temp DB: what conftest's `build_app`
fixture hands the app-level tests. A flow on its own is built by its constructor with tests/_context.stub_context."""
import gc
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import pytest
from kivy.animation import Animation
from kivy.app import App
from kivy.base import EventLoop
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.effects import kinetic
from kivy.effects import scroll as scroll_effect
from kivy.input import motionevent
from kivy.input.postproc import doubletap, tripletap
from kivy.tests.common import UnitTestTouch
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.behaviors import button as button_behavior
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup

import app.ui.app_manager as am
from app.config import APP
from app.eeg import bt_links
from app.eeg.neurosky_stream import NeuroSkyStream
from app.storage.database import DatabaseManager
from app.storage.programs import new_program
from app.ui import touch_utils
from app.ui.line_colours import LINE_COLOURS
from app.ui.session_sections import control_bar
from app.ui.theme import C, F, Icons
from app.ui.widgets.styled_button import StyledButton


def frames(n: int = 10) -> None:
    for _ in range(n):
        EventLoop.idle()


SETTLE_FRAMES = 30  # arbitrary: ten times the most a text-size view's change took (3)


def settle() -> None:
    """Frames until no layout, texture or redraw is left due: as many as the change takes, not a fixed count."""
    for _ in range(SETTLE_FRAMES):
        EventLoop.idle()
        if not any(not event.loop and event.timeout <= 0 for event in Clock.get_events()):  # before-frame ones too
            return
    raise AssertionError(f"still laying out after {SETTLE_FRAMES} frames")


class Finger(UnitTestTouch):
    """A touch whose lift is stamped, as the phone's window provider and the mouse's stamp theirs."""

    def touch_up(self, *args) -> None:
        self.update_time_end()
        super().touch_up(*args)


def set_the_clock_back(monkeypatch) -> None:
    """By hand or by the network, an hour: a touch's times are the wall clock's. The Clock's own isn't."""
    for module in (motionevent, *WALL_CLOCK_READERS):
        monkeypatch.setattr(module, "time", lambda: KIVY_CLOCK.time() - 3600)


def drop_dead_widgets() -> None:
    """What earlier tests left: their pending Clock events run (one holds a TextInput, and through its parents a whole
    screen, strongly), then the garbage is collected, so a theme switch has no dead widget to look at."""
    frames()
    gc.collect()


def frames_until(done, seconds: float = 3.0) -> None:
    """Frames until `done()`; a wait that runs out fails its test, or a popup that never closes would pass for closed."""
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, f"still waiting after {seconds} s"
        EventLoop.idle()
        time.sleep(0.002)  # what is waited for is mostly another thread's work: spinning frames takes its CPU


LEFTOVERS_S = 5  # longer than any timer or animation a test leaves pending
FAST_TICK_S = 0.05  # a session's tick where a test waits for its real runner (`fast_ticks`): 0.5 s in the app
FRAME_S = 1 / 60  # Kivy's frame: its default cap, and the frame its fling physics are tuned to (std_dt)


WALL_CLOCK_READERS = (control_bar, touch_utils)  # the app's modules that compare a touch's times with now


class KivyClock:
    """The time Kivy reads in tests, from this module's import to the run's end: real time plus how far tests moved it
    on. A test moves it with `advance` or `run` instead of waiting for a Clock timer or a glide: no real time passes,
    and no slow frame makes the timer late."""

    def __init__(self) -> None:
        if Clock._max_fps:  # a held Clock never reaches the next frame's time: every frame would sleep forever
            raise RuntimeError("KIVY_CLOCK needs KCFG_GRAPHICS_MAXFPS=0 before Kivy loads, as conftest.py sets it")
        self._real = Clock.time  # the real one: read before this clock replaces it
        self._ahead = 0.0  # how far tests moved the Clock past real time
        self._held: float | None = None  # the Clock's time while `held`
        Clock.time = self.time
        # They read Python's clock: a touch's times, a double or triple tap's, a flick's speed, a press's least show, the
        # control bar's last change, a press's fingers.
        for module in (motionevent, doubletap, tripletap, kinetic, scroll_effect, button_behavior, *WALL_CLOCK_READERS):
            module.time = self.time
        control_bar.monotonic = lambda: self.time() + 1000  # another origin than the wall clock's, as in the app

    def time(self) -> float:
        return self._real() + self._ahead if self._held is None else self._held

    def busy(self, seconds: float) -> None:
        """As if the code running now worked `seconds`, as a slow handler does: the time moves on, no frame runs."""
        if self._held is None:
            self._ahead += seconds
        else:
            self._held += seconds

    def advance(self, seconds: float) -> None:
        """As if `seconds` passed: the Clock's events due by then run, in one frame."""
        self.busy(seconds)
        EventLoop.idle()

    def run(self, seconds: float, until: Callable[[], bool] = lambda: False) -> None:
        """Frames FRAME_S apart for `seconds`, or until `until()`: a glide or a flick moves as in the app, at once.
        The last frame ends at `seconds` exactly: a gesture's touches stay as far apart as the test spaced them."""
        done = 0.0
        while not until() and done < seconds:
            step = min(FRAME_S, seconds - done)
            done += step
            self.advance(step)

    def finish_animations(self) -> None:
        """Time passes until every fade and glide has ended; one that repeats (a spinner) goes on after five steps."""
        for _ in range(5):
            if not Animation._instances:
                return
            self.advance(LEFTOVERS_S)

    @contextmanager
    def held(self) -> Iterator[None]:
        """Real time stops counting for the Clock and only `advance` moves it: a timer not yet due stays so."""
        if self._held is not None:
            raise RuntimeError("KIVY_CLOCK.held() does not nest: the inner one's end would let real time count again")
        self._held = self.time()
        try:
            EventLoop.idle()  # the Clock's last tick is now: a timer armed next counts from here
            yield
        finally:
            self._ahead = self._held - self._real()  # the Clock goes on from where it was held, never back
            self._held = None


KIVY_CLOCK = KivyClock()


@contextmanager
def on_window(*widgets) -> Iterator[None]:
    """The widgets on the window until the block ends, as the app's root is on a phone: a theme switch or a text size
    change reaches a widget off the window only as it is attached (theme._OffWindow). Then back at the size and place
    they had, which the window changed: the shared app is laid out at its own size for the next test."""
    EventLoop.ensure_window()
    places = [(list(widget.size), list(widget.pos)) for widget in widgets]
    for widget in widgets:
        Window.add_widget(widget)
    try:
        yield
    finally:
        for widget, (size, pos) in zip(widgets, places):
            Window.remove_widget(widget)
            widget.size, widget.pos = size, pos


def tap(parent, label: str) -> None:
    next(w for w in parent.walk() if getattr(w, "text", None) == label).dispatch("on_release")


def pick(button, label: str) -> list[str]:
    """Open the list a picker's button opens and tap `label` in it; the rows offered, top to bottom."""
    before = popups()
    button.dispatch("on_release")
    [opened] = [p for p in popups() if p not in before]
    rows = [w.text for w in opened.content.walk(restrict=True) if isinstance(w, StyledButton) and w.text != "Cancel"]
    tap(opened.content, label)
    return rows


def ticked(popup) -> list[str]:
    """The rows a list popup marks as the ones in use."""
    return [w.text for w in popup.content.walk(restrict=True) if isinstance(w, StyledButton) and w.icon == Icons.CHECK]


IDLE, RUNNING, PAUSED = ["Start", "picker"], ["Pause", "Stop", "Mark"], ["Resume", "Stop"]


def session_buttons(app) -> list[str]:
    """What the Session screen's control bar holds, left to right (IDLE, RUNNING or PAUSED); the button beside Start
    shows what Start runs, so it goes by "picker"."""
    bar = app._live_screen.controls
    return ["picker" if button is bar.picker.button else button.text for button in reversed(bar.children)]


def tap_profile(app, name: str) -> None:
    """A tap on the profile's row in Settings › User Profile (its name, then its session count)."""
    rows = app._settings_screen.profile.picker._list.rows.children
    button = next(row.children[-1] for row in rows if row.children[-1].text.split(" (")[0] == name)
    button.dispatch("on_release")


def popups() -> list[Popup]:
    """The popups now open, the newest first."""
    return [w for w in Window.children if isinstance(w, Popup)]


def popup_titles() -> list[str]:
    return [p.title for p in popups()]


def popup_message(popup: Popup) -> str:
    """A message popup's text."""
    return next(w.text for w in popup.content.walk() if isinstance(w, Label) and not isinstance(w, ButtonBehavior))


def last_used(name: str = "me", **settings):
    """A seed: one profile, the one the app starts on, on the mock headset; `settings` are its stored settings."""
    def seed(db):
        uid = db.create_user(name)
        db.set_setting("last_user_id", str(uid))
        for key, value in {"use_mock": "True", **settings}.items():
            db.set_user_setting(uid, key, value)
    return seed


def setting_writes(app, monkeypatch) -> list[tuple[str, str]]:
    """Every per-user setting the app writes from now on, as (key, value) in order; the writes still reach the DB."""
    writes: list = []
    one, many = app._db.set_user_setting, app._db.set_user_settings

    def set_one(uid, key, value):
        writes.append((key, value))
        return one(uid, key, value)

    def set_many(uid, values):
        writes.extend(values.items())
        return many(uid, values)

    monkeypatch.setattr(app._db, "set_user_setting", set_one)
    monkeypatch.setattr(app._db, "set_user_settings", set_many)
    return writes


def tick(app) -> None:
    """One tick of the current run, here: the test is its writer (no runner thread was started)."""
    app._session.tick(app._session.run)


def start_ticked_by_hand(app, ticks: int = 0) -> None:
    """A mock session whose ticks the test runs: Start without its runner, so the test writes it (commands run where
    they are sent), then `ticks` of them."""
    app._session.start_running = lambda: None  # over the method, for this Start only
    try:
        app._controls.start()
    finally:
        del app._session.start_running
    for _ in range(ticks):
        tick(app)
    frames()  # what the ticks queued for the main thread


def reload_with(app, json_settings: dict | None = None, **settings: str) -> None:
    """The active profile with these stored settings, loaded as a profile's pick loads them."""
    uid = app._current_user_id
    for key, value in settings.items():
        app._db.set_user_setting(uid, key, value)
    for key, value in (json_settings or {}).items():
        app._db.set_user_json_setting(uid, key, value)
    app._activate_user(uid)
    frames()


def saved_session(app, ticks: int = 4, name: str = "a sit", **stats) -> int:
    """A finished session of the active profile, as a session's last checkpoint stores it; History is told, as an
    ending tells it."""
    rows = [{"timestamp": t * 0.5, "shamatha_score": 60.0} for t in range(ticks)]
    sid = app._db.checkpoint_session(None, {"duration": ticks // 2, "threshold_used": 70, **stats,
                                            "user_id": app._current_user_id, "session_name": name}, rows)
    app._history.mark_dirty()
    return sid


def open_history(app, sid: int) -> None:
    """The History screen, its list loaded with session `sid` in it."""
    app._nav.switch("history")
    frames_until(lambda: app._history_screen.session_list.session_by_id(sid) is not None)


def open_detail(app, sid: int) -> None:
    """History, then session `sid`'s detail, everything its worker loads in place."""
    open_history(app, sid)
    app._detail.on_session_select(sid)
    detail = app._diary_screen
    frames_until(lambda: detail.session_id == sid and detail.graphs._ready >= {"metrics", "raw", "freq"}
                 and not detail.bands.loading and not detail.levels.loading and not detail.what_if.loading)


def raw_sample(seed: float = 1.0, with_waveform: bool = True) -> dict:
    """A NeuroSky-shaped raw sample with distinct band values per seed."""
    sample = {"delta": seed, "theta": seed + 1, "alpha1": seed + 2, "alpha2": seed + 3, "beta1": seed + 4,
              "beta2": seed + 5, "gamma1": seed + 6, "gamma2": seed + 7, "battery": -1}
    if with_waveform:
        sample["raw_eeg_waveform"] = [seed, seed + 0.5, seed + 1.0]
    return sample


def tick_metrics(seed: float = 1.0) -> dict:
    """What the engine computes for a tick, distinct per seed."""
    return {"shamatha_score": seed, "distraction": seed + 1, "sinking": seed + 2, "subtle_distraction": seed + 3,
            "native_attention": seed + 4, "native_meditation": seed + 5, "state": "Shamatha"}


class FedSession:
    """A mock session whose ticks the test runs on the data it gives: `tick(raw, metrics)` runs one tick with the
    headset's sample `raw` and the engine's result for it `metrics` (the last given when left out; the tick works on
    that very dict). `thresholds` is the base threshold each tick gave the engine."""

    def __init__(self, app, monkeypatch, *, start: bool = True) -> None:
        self.app, self.raw, self.metrics, self.thresholds = app, raw_sample(), tick_metrics(), []
        monkeypatch.setattr(app._session.mock_stream, "read_sample", lambda: self.raw)
        monkeypatch.setattr(app._session.engine, "process_sample", self._computed)
        if start:
            start_ticked_by_hand(app)

    def _computed(self, _raw: dict, threshold: float) -> dict:
        self.thresholds.append(threshold)
        return self.metrics

    def tick(self, raw: dict | None = None, metrics: dict | None = None, *, shown: bool = True) -> None:
        """One tick; with `shown`, what it queued for the main thread has run when it returns."""
        self.raw = self.raw if raw is None else raw
        self.metrics = self.metrics if metrics is None else metrics
        tick(self.app)
        if shown:
            frames()

    def end_by_timer_on_next_tick(self) -> None:
        self.app._session.timer.set_enabled(True)
        self.app._session.timer.remaining_seconds = APP.UPDATE_FREQUENCY / 2


class HeadsetSession:
    """A session on a real headset whose Bluetooth link is the test's (`connected`, `since_packet`: seconds since
    its last packet) and whose ticks the test runs, on the engine result it gives (`metrics`). Start, the BT wait
    and the wait's first data are the app's own; without `start` the run is left in its wait."""

    def __init__(self, app, monkeypatch, *, start: bool = True) -> None:
        self.app, self.connected, self.since_packet = app, False, 0.0
        self.raw = dict.fromkeys(("delta", "theta", "alpha1", "alpha2", "beta1", "beta2", "gamma1", "gamma2"), 10.0)
        self.metrics = tick_metrics()
        monkeypatch.setattr(NeuroSkyStream, "is_connected", property(lambda _stream: self.connected))
        monkeypatch.setattr(NeuroSkyStream, "seconds_since_last_packet", property(lambda _stream: self.since_packet))
        monkeypatch.setattr(app._real_stream, "read_sample", lambda: self.raw)
        monkeypatch.setattr(app._session.engine, "process_sample", lambda _raw, _threshold: self.metrics)
        start_connecting(app, monkeypatch)
        if start:
            self.connected, self.since_packet = True, 0.2
            tick(app)  # the wait's tick that sees the first data
            frames()

    def tick(self, *, shown: bool = True) -> None:
        """One tick; with `shown`, what it queued for the main thread has run when it returns."""
        tick(self.app)
        if shown:
            frames()


def calls_of(monkeypatch, obj, name: str, log: list | None = None, label: str | None = None) -> list:
    """The real `obj.name`, recorded: each call appends `label` (or its positional arguments) to the returned list."""
    log = [] if log is None else log
    real = getattr(obj, name)

    def recorded(*args, **kwargs):
        log.append(args if label is None else label)
        return real(*args, **kwargs)

    monkeypatch.setattr(obj, name, recorded)
    return log


def program_mode(app, segments: list[dict], name: str = "Evening sit") -> None:
    """A program of `segments` kept with the profile's and picked beside Start; with none, the timer is."""
    program = new_program(name, [dict(s) for s in segments])
    if segments:
        app._db.programs.add(app._current_user_id, program)
    app._program_settings.run_program(program["id"] if segments else "")


HEADSET = ("00:11:22:33:44:55", "MindWave Mobile")


def start_connecting(app, monkeypatch, *, runner: bool = False) -> None:
    """Press Start on a headset that never answers, so the run stays in its BT wait; the reader's start is the
    Bluetooth boundary. Unless `runner`, no runner starts: the test runs the wait's ticks (`tick`)."""
    def reader_started() -> bool:
        app._real_stream._running = True
        return True

    monkeypatch.setattr(app._real_stream, "start", reader_started)
    if not runner:
        monkeypatch.setattr(app._session, "start_running", lambda: None)
    app._user_settings.change("use_mock", False)
    app._real_stream.set_device(*HEADSET)
    app._controls.start()


def _environment(monkeypatch, db_path) -> list:
    """What every built app runs in: a temp DB, the mock headset (so no profile load scans), English help, and no
    process-wide crash hooks. Returns the list the app's crash-handler install is recorded in."""
    monkeypatch.setattr(APP, "DB_PATH", str(db_path))
    monkeypatch.setattr(APP, "USE_MOCK_DEVICE", True)
    monkeypatch.setenv("LANGUAGE", "en")
    monkeypatch.setattr(bt_links, "scan_paired", lambda: [])
    installed: list = []
    monkeypatch.setattr(am, "install_crash_handler", installed.append)
    return installed


def _build(seed, installed: list):
    seeding = DatabaseManager(db_path=APP.DB_PATH)
    seed(seeding)
    seeding.close()
    app = am.EEGMeditationApp()
    app.build()
    assert installed[-1] is app
    return app


def _close_modals() -> None:
    for modal in [w for w in Window.children if isinstance(w, ModalView)]:  # the gate's too
        modal.dismiss(animation=False)


def runner_alive(app) -> bool:
    """The run's runner thread lives: it alone writes the session's state."""
    runner = app._session._runner
    return runner is not None and runner.is_alive()


def _join_runner(app) -> None:
    """A runner a test started ends with its run: dropped here, it exits at its next step."""
    runner = app._session._runner
    app._session.run = None
    if runner is not None:
        runner.join(timeout=2.0)


def retire(app) -> None:
    _join_runner(app)  # a session a test left running: no runner, mock reader or sound for the next
    app._session.mock_stream.stop()
    app._audio.cleanup()
    KIVY_CLOCK.advance(LEFTOVERS_S)  # what it scheduled runs while it is whole: a gate's popup opened in a later test
    _close_modals()
    Window.unbind(on_key_down=app._on_key_down, on_keyboard=app._nav.on_keyboard)
    app._db.close()


def built_apps(tmp_path, monkeypatch):
    """Yields build(seed): the app built on a DB that `seed(db)` prepared; what each app left process-wide is undone
    after the test."""
    installed = _environment(monkeypatch, tmp_path / "meditation.db")
    theme, scale, colours, rotation, keyboard = (C.theme_name, F.SCALE, LINE_COLOURS.name, Window.rotation,
                                                 Window.softinput_mode)
    running = App.get_running_app()  # Kivy's one running app is the last one constructed: the shared app's again after
    apps = []

    def build(seed=last_used()):
        apps.append(_build(seed, installed))
        return apps[-1]

    try:
        yield build
    finally:
        while apps:
            retire(apps.pop())
        App._running_app = running
        C.set_theme(theme)
        F.set_scale(scale)
        LINE_COLOURS.set(colours)
        Window.rotation = rotation
        Window.softinput_mode = keyboard


def drop_settle_triggers(app) -> None:
    """The app's settle triggers cancelled and dropped: one is made again on use, with the settle window then."""
    for trigger in app._user_settings._settle_triggers.values():
        trigger.cancel()
    app._user_settings._settle_triggers.clear()


class SharedApp:
    """One built app for the whole test run. Each test takes it on a new default profile, after the app's own paths
    have ended what the last test left: a session discarded, popups closed, the last profile deleted. A test that
    seeds its own database, needs the gate, or restores or stops the app builds its own (`build_app`). The app owns
    the process-wide device mode (APP.USE_MOCK_DEVICE) while it lives: a test beside it that needs a mode sets it."""

    def __init__(self, app) -> None:
        self.app = app
        self._profiles = 0

    def rest(self) -> None:
        """After a test: nothing of it keeps running or showing, for whichever test comes next (it may build its own
        app, in the same window)."""
        app = self.app
        assert not getattr(app, "_restoring", False), "a test that restores the database needs build_app"
        if app._session.ui_paused:
            app.on_resume()
        if app._session.live():
            app._controls.discard()
        if app._session.run is not None:  # a Start that never became a session: still scanning, or asked to pick one
            app._controls.cancel("IDLE")
        _join_runner(app)
        frames()  # what the test queued lands before its popups are closed
        _close_modals()
        app._fullscreen.close()
        drop_settle_triggers(app)  # a slider the test moved: nothing of it lands in the next one
        app._nav._last_back = 0.0  # as build() leaves it: this test's back press is not the next one's first

    def fresh(self):
        app = self.app
        App._running_app = app  # whatever app a test before this one constructed
        self._profiles += 1
        uid = app._db.create_user(f"me{self._profiles}")
        app._db.set_user_setting(uid, "use_mock", "True")
        if app._gate.active():  # the last test deleted its profile: out through the gate's own pick
            app._gate.pick_existing(uid)
        else:
            app._activate_user(uid)  # every setting at its default, the shown session dropped
        for user in app._db.get_all_users():
            if user["id"] != uid:
                app._profiles.on_delete(user["id"])
        app._profiles.refresh()
        app._nav.switch("live_session")
        frames()
        _close_modals()
        assert app._current_user_id == uid and app._session.run is None and not app._gate.active(), "the shared app is not idle"
        return app


def shared_apps(db_dir):
    """Yields the run's SharedApp, built once on its own temp DB. One for the run, and never one per test: a built app
    that is dropped leaves some 30,000 objects behind for good (Kivy 2.3.0's Python 3.12 wheel keeps a traceback per
    exception its widgets' teardown catches), and every collection after that walks them."""
    with pytest.MonkeyPatch.context() as monkeypatch:
        installed = _environment(monkeypatch, db_dir / "meditation.db")
        theme, scale, colours, rotation, keyboard = (C.theme_name, F.SCALE, LINE_COLOURS.name, Window.rotation,
                                                     Window.softinput_mode)
        shared = SharedApp(_build(last_used("me0"), installed))
        try:
            yield shared
        finally:
            retire(shared.__dict__.pop("app"))
            App._running_app = None
            C.set_theme(theme)
            F.set_scale(scale)
            LINE_COLOURS.set(colours)
            Window.rotation = rotation
            Window.softinput_mode = keyboard
