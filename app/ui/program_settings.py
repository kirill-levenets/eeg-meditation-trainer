"""What the next Start runs, a timer or one of the profile's programs: the one owner of that choice, shown on the picker
beside Start, which makes it, on the idle live graph and in Settings' list of programs."""
from collections.abc import Callable

from app.logger import logger
from app.session.session_program import RunnablePlan, SessionProgram, runnable_plan
from app.settings.registry import BOOL, INT, STR, Setting, held
from app.ui.app_context import AppContext
from app.ui.session_sections.start_picker import StartChoice


class ProgramSettings:
    """A session runs a snapshot of the program (ProgramRun), so an edit made during a session waits for the next one."""

    def __init__(self, ctx: AppContext, section, live_screen, *,
                 show_series: Callable[[int, RunnablePlan | None], None], show_next_threshold: Callable[[], None]) -> None:
        self._ctx = ctx
        self._section = section
        self._live_screen = live_screen
        self._show_series = show_series  # (profile, its program's plan or None): the live graph's lines for the next Start
        self._show_next_threshold = show_next_threshold

    def settings(self) -> list[Setting]:
        """Held by the profile's settings and set beside Start: a Start reads them into the session's config, and a change
        during the run, a profile's reload included, applies to the next session."""
        return [held("timer_enabled", BOOL, False, lambda _on: self._show_choice()),
                held("timer_minutes", INT, 20, lambda _minutes: self._show_choice()),
                held("start_program", STR, "", lambda _id: self._show_choice())]  # its id, "" for the timer

    def programs(self) -> list[dict]:
        uid = self._ctx.user_id()
        return self._ctx.db.programs.all(uid) if uid else []

    def start_program(self) -> dict | None:
        """The program Start runs, None for a timer: one deleted since it was picked, or with nothing to run (a
        hand-edited record), leaves the timer."""
        chosen = self._ctx.setting("start_program")
        return next((p for p in self.programs() if p["id"] == chosen and SessionProgram(p["segments"])), None)

    def runs(self, program: dict) -> bool:
        """Whether it is the program Start runs."""
        chosen = self.start_program()
        return chosen is not None and chosen["id"] == program["id"]

    @property
    def name(self) -> str:
        """The name of the program Start runs; "" for a timer."""
        program = self.start_program()
        return program["name"] if program is not None else ""

    def for_session(self) -> SessionProgram | None:
        """The program the next Start runs; None for a simple session."""
        program = self.start_program()
        return SessionProgram(program["segments"]) if program is not None else None

    def refresh_live_series(self) -> None:
        """Idle preview of the next Start on the live graph: a program's metric set (legend + lines), otherwise the user's
        saved selection, and the threshold the Start scores against. No-op while a session runs or connects; one that has
        ended keeps its lines until it leaves the screen, and only the threshold is the next Start's."""
        if self._ctx.session.live():
            return
        uid = self._ctx.user_id()
        if not uid:
            return  # silent-ok: idle live-graph preview; nothing to show without a user
        if not self._ctx.session.on_graph():
            self._preview_series(uid)
        self._show_next_threshold()

    def _preview_series(self, uid: int) -> None:
        program = self.for_session()
        self._show_series(uid, runnable_plan(program) if program is not None else None)
        if program is not None:
            self._live_screen.set_training_series(None)  # no active segment in idle

    def sync_picker(self) -> None:
        """The picker beside Start and the idle live graph show what the next Start runs."""
        self._show_choice()
        self.refresh_live_series()

    def refresh(self) -> None:
        """The programs changed, or whose they are: Settings' list, the picker and the idle graph."""
        chosen = self.start_program()
        self._section.show(self.programs(), chosen["id"] if chosen is not None else "")
        self.sync_picker()

    def _show_choice(self) -> None:
        enabled, minutes = self._ctx.setting("timer_enabled"), self._ctx.setting("timer_minutes")
        self._live_screen.controls.picker.show(StartChoice(
            minutes=minutes if enabled else None, last_minutes=minutes, program=self.start_program(),
            programs=tuple(p for p in self.programs() if SessionProgram(p["segments"]))))

    def on_timer(self, minutes: int | None) -> None:
        """A length picked beside Start (None: no limit), which turns a program off."""
        if minutes is not None:
            self._ctx.change_setting("timer_minutes", minutes)
        self._ctx.change_setting("timer_enabled", minutes is not None)
        self.run_program("")

    def on_program(self, program_id: str) -> None:
        """A program picked beside Start."""
        if self._ctx.require_user("run a program") is None:
            return
        self.run_program(program_id)

    def run_program(self, program_id: str) -> None:
        """What Start runs from now on: this program, or for "" the timer."""
        self._ctx.change_setting("start_program", program_id)
        self.refresh()
        logger.info(f"Start runs {self.name or 'the timer'}")
