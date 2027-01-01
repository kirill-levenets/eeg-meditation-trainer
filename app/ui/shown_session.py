"""The session the Session screen shows: its graphs and readout, which the running session's events draw, the end card
over them once it has ended, and the profile it belongs to."""
import sqlite3
import time
from collections.abc import Callable

from app.logger import logger
from app.metrics.formula_slots import FORMULA_KEYS
from app.metrics.mind_state import MindState
from app.session.manager import SessionState, elapsed_clock
from app.session.session_events import (
    Alert,
    Connected,
    Connecting,
    Paused,
    ProgramShown,
    Resumed,
    SegmentStarted,
    Ticked,
    Waiting,
)
from app.ui.app_context import AppContext
from app.ui.graph_series import show_program_series
from app.ui.session_labels import session_title
from app.ui.theme import C


class ShownSession:
    """The Session screen shows one profile's session: its owner is set at Start, and picking another profile drops it.
    The end card only adds notes to its session or deletes it (every ending has saved it); every close goes through
    `close`, and the card's notes are written, as it closes, the screen is left or the app pauses, only when they changed
    since the last save."""

    def __init__(  # noqa: PLR0913 - what the display reads and writes, and the change it tells the app of
            self, ctx: AppContext, live_screen, audio, history, session, *, on_cleared: Callable[[], None]) -> None:
        self._ctx = ctx
        self._on_cleared = on_cleared  # the session left the screen, no Start in sight: the graph is the preview's again
        self._live_screen = live_screen
        self._audio = audio
        self._history = history  # the card's notes and delete go through History's one path
        self._session = session  # its record's session_id, kept after its stop, and its mirror of the live graphs
        self.owner: int | None = None  # the profile whose session the Session screen shows: set at Start
        self._saved_notes = ""  # as last saved, from the card or the session's page, for the session the card shows
        live_screen.bind(on_pre_leave=self.flush_notes)

    @property
    def mirror(self):
        """The display's graphs, kept by the session's runner through a screen lock."""
        return self._session.mirror

    def take(self, uid: int | None) -> None:
        """A Start: the display empties for the new session, which belongs to `uid`."""
        self._empty()
        self.owner = uid

    def release(self) -> None:
        """No session came of the Start: the display, which it emptied, is no profile's. Emptied again, as a tick may have
        come in the frame of its Cancel."""
        self._empty()
        self.owner = None

    def ended_on_graph(self) -> bool:
        """An ended session's lines are still on the live graph."""
        return bool(self.mirror.metrics) and not self._session.live()

    def recorded(self, key: str) -> str | None:
        """The formula of a slot as the session on the live graph last ran it, None if it has no values of its line."""
        if any(key in metrics for metrics in tuple(self.mirror.metrics)):
            return self._session.formulas.for_key(key).formula
        return None

    def show(self, event) -> None:
        """Main thread: what the running session's event changes on the Session screen."""
        screen = self._live_screen
        match event:
            case Ticked():
                self._show_tick(event)
            case Connected():
                screen.controls.show_running()
                screen.header.update_state("Running")
                screen.header.set_recording(True)
                screen.set_start_time(self._session.manager.started_at)
                screen.connect_overlay.hide()  # the session starts its feedback right after (RunningSession._deliver)
            case Paused():
                screen.controls.show_paused()
                screen.header.set_recording(False)
                screen.header.set_shamatha(False)
                screen.header.update_state("Paused")
            case Resumed():
                screen.controls.show_running()
                screen.header.set_recording(True)
                # Until the next tick's; before the first, no state was measured.
                screen.header.update_state(self.mirror.last_state if self.mirror.last_metrics else "Running")
            case SegmentStarted(key=key, line_name=line_name):
                if line_name is not None:  # a custom segment's line: labelled and shown
                    screen.graphs.metrics.set_series_name(key, line_name)
                    screen.graphs.metrics.set_visible(key, True)
                screen.set_training_series(key)  # bold + » on the trained series
            case ProgramShown(plan=plan):
                show_program_series(screen.graphs.metrics, plan)
            case Connecting(name=name):
                screen.header.update_device_status(False, device_name=name, connecting=True)
                screen.connect_overlay.show(f"Connecting to {name}...")
            case Waiting(message=message):
                screen.connect_overlay.update(message)
            case Alert(message=message):
                screen.show_alert(message)
            case _:
                logger.error(f"No Session screen handler for {event!r}")

    def _show_tick(self, tick: Ticked) -> None:
        screen = self._live_screen
        screen.graphs.metrics.add_point(tick.metrics, threshold=tick.target, scored=tick.score_key)  # coloured from this point
        screen.stats.update(tick.live)
        screen.header.update_state(tick.metrics.get("state", MindState.NEUTRAL))
        screen.header.set_scored(tick.score_key)
        if tick.shamatha is not None:
            screen.header.set_shamatha(tick.shamatha)
        if tick.scored is not None:
            screen.set_training_series(tick.scored)
        screen.header.update_timer(tick.elapsed)
        screen.graphs.add_raw_sample(tick.raw_sample)
        if tick.marked:
            screen.graphs.metrics.add_marker()
            screen.graphs.raw.add_marker()
            screen.graphs.band.add_marker()

    def show_retry(self, message: str) -> None:
        """The retry screen of a start whose BT wait ended without a session."""
        self._live_screen.connect_overlay.show_retry(message)

    def lines(self) -> frozenset[str]:
        """The lines the live graph shows now."""
        return frozenset(self._live_screen.graphs.metrics.visible_keys())

    def update_state(self, state: str) -> None:
        """The Session screen's state line, outside a session: why a Start didn't go ahead, how a start ended."""
        self._live_screen.header.update_state(state)

    def scanning(self) -> None:
        """A Start looks for the profile's headset among the paired devices."""
        self._live_screen.connect_overlay.show("Scanning for MindWave...")

    def found(self, name: str) -> None:
        self._live_screen.connect_overlay.update(f"Found {name}\nConnecting...")

    def scan_failed(self, message: str, demo: bool) -> None:
        """A Start's scan found no headset to start on: Retry offered with `message`, and a `demo` session."""
        self._live_screen.connect_overlay.show_retry(message, demo=demo)

    def starting(self, demo: bool) -> None:
        """A session's setup: its graphs marked when it is a `demo`, no training mark until a program's first segment."""
        self._live_screen.graphs.show_demo(demo)
        self._live_screen.set_training_series(None)

    def show_threshold(self, value: float) -> None:
        """The threshold in force, on the strip and drawn until the ticks step the line."""
        self._live_screen.graphs.metrics.set_threshold(float(value))
        self._live_screen.stats.set_target(value)

    def hide_overlay(self) -> None:
        self._live_screen.connect_overlay.hide()

    def reload_whole(self) -> None:
        """An ending's, before the session's reset: the whole session on the graphs, and its score. A formula applied in the
        pause it ended in shows by now, but has no value: its line would lie at 0."""
        self._reload_graphs()
        for key in FORMULA_KEYS:
            if self.recorded(key) is None:
                self._live_screen.graphs.metrics.set_visible(key, False)
        self._live_screen.stats.update(self._session.manager.live_score())

    def _reload_graphs(self) -> None:
        """The live graphs reloaded from the mirror with the whole session: a locked stretch never reached them tick by
        tick."""
        try:
            self._live_screen.graphs.load_mirror(self.mirror.snapshot())
        except Exception:  # noqa: BLE001 - logged; a failed redraw must not keep the rest of the screen stale
            logger.exception("graph reload from the mirror failed")

    def resumed(self) -> None:
        """Back from a pause (the screen unlocked): a running session's graphs, readout and clock, which its runner kept
        off the screen meanwhile, drawn again in one batch. Not after its ending: the end card covers them, and the
        ending's teardown is that first frame's work (with the reload too it was long enough for an ANR)."""
        if self._session.manager.state != SessionState.RUNNING:
            logger.info("on_resume: session not RUNNING, no graph reload")
            return
        started = time.monotonic()
        self._reload_graphs()
        if self.mirror.last_metrics:  # no tick yet: the readout still shows the start's
            self._live_screen.stats.update(self._session.manager.live_score())
            self._live_screen.header.update_state(self.mirror.last_state)
            run = self._session.run
            self._live_screen.header.set_scored(run.sign_key)  # it may have changed while the screen was locked
            self._live_screen.header.set_shamatha(run.shamatha_active)
        self._live_screen.header.update_timer(self._session.manager.elapsed_formatted)
        logger.info(f"on_resume: refresh complete in {time.monotonic() - started:.3f}s")

    def idle(self) -> None:
        """The screen's part of every teardown: idle controls, no training mark, no shamatha pill, not recording (the
        headset's link is the headset's: Headset.show_selected)."""
        self._live_screen.set_training_series(None)
        self._live_screen.controls.show_idle()
        self._live_screen.header.set_shamatha(False)
        self._live_screen.header.set_recording(False)

    def finished(self, stats: dict | None, session_id: int | None) -> None:
        """An ending's last: Finished with the saved duration (the clock froze at a lock), History told, and the end card
        of a saved session, titled as its History row."""
        self._live_screen.header.update_state("Finished")
        if stats:
            self._live_screen.header.update_timer(elapsed_clock(stats.get("duration", 0)))
        self._history.mark_dirty()
        if not (stats and session_id):
            return
        try:
            saved = self._ctx.db.get_session(session_id)
        except sqlite3.Error:
            logger.exception(f"Session {session_id} saved, but its title couldn't be read for the end card")
            saved = None
        self._saved_notes = ""
        self._live_screen.end_card.show(session_id, stats, title=session_title(saved) if saved else "")

    def flush_notes(self, *_args) -> None:
        """Write the card's notes only if they changed since the last save, so an untouched card writes nothing."""
        card = self._live_screen.end_card
        if card.session_id and card.notes != self._saved_notes:
            self._history.save_notes(card.session_id, notes=card.notes)  # back through on_notes_saved

    def on_notes_saved(self, session_id: int, notes: str) -> None:
        """A session's notes were saved, here or on its page: its card shows them, so its OK never puts an older text back.
        A text the card couldn't save stays on it."""
        card = self._live_screen.end_card
        if card.session_id != session_id:
            return
        if card.notes == self._saved_notes:
            card.notes = notes
        self._saved_notes = notes.strip()  # as the card reads its own

    def on_ok(self, *args) -> None:
        self.close(keep_notes=True)

    def close(self, keep_notes: bool) -> None:
        """Close the end card and stop its bell; its notes are saved only while its session still exists."""
        if keep_notes:
            self.flush_notes()
        self._audio.stop_timer_bell()
        self._live_screen.end_card.hide()

    def on_sessions_deleted(self, ids: list[int]) -> None:
        """History deleted these sessions: the Session screen lets go of one it shows (the end card, its display)."""
        if self._session.recorder.session_id in ids or self._live_screen.end_card.session_id in ids:
            self.drop(keep_notes=False)

    def drop(self, keep_notes: bool) -> None:
        """Take the shown session off the Session screen: its end card, if open, and its display."""
        if self._live_screen.end_card.session_id is not None:
            self.close(keep_notes)
        self.clear()
        self.owner = None

    def on_delete(self, *args) -> None:
        sid = self._live_screen.end_card.session_id
        if not sid:
            return  # silent-ok: the card is not showing a session

        # The delete closes the card and stops the gong once the session is gone; a failed one leaves both.
        self._ctx.confirm("Delete this session?", "This can't be undone.",
                          "Delete", lambda: self._history.delete_sessions([sid]), ok_color=C.DESTROY)

    def clear(self) -> None:
        """Empty the Session screen of its session, for what the next Start runs to show there."""
        self._empty()
        self._on_cleared()

    def _empty(self) -> None:
        """Graphs with their DEMO, their mirrors, threshold steps and the readout."""
        self.mirror.clear()
        self._live_screen.graphs.show_demo(False)
        self._live_screen.graphs.metrics.clear_data()
        self._live_screen.graphs.raw.clear_data()
        self._live_screen.graphs.band.clear_data()
        self._live_screen.graphs.metrics.set_threshold_steps(None)  # each tick's target steps it, a program's too
        self._live_screen.clear_readout()
