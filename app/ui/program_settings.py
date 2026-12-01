"""Settings → Timer: simple or program mode, the program a profile edits and its saved programs, and the Session
screen's duration picker, which shows what the next Start runs."""
from collections.abc import Callable

from app.logger import logger
from app.session.session_program import SessionProgram, runnable_plan
from app.settings.registry import BOOL, INT, Setting, kept
from app.ui.app_context import AppContext
from app.ui.graph_series import show_program_series
from app.ui.settings_sections.common import SavedNames, saved_program_label


class ProgramSettings:
    """The profile's timer mode and the program it edits, with that program's name. A session runs a snapshot of it
    (ProgramRun), so an edit made during a session waits for the next one."""

    def __init__(self, ctx: AppContext, timer_section, live_screen, *,
                 show_saved_series: Callable[[int], None], show_next_threshold: Callable[[], None]) -> None:
        self._ctx = ctx
        self._timer_section = timer_section
        self._editor = timer_section.editor
        self._live_screen = live_screen
        self._names = SavedNames("program", "the current segments", saved_program_label, ctx.confirm)
        self._show_saved_series = show_saved_series
        self._show_next_threshold = show_next_threshold
        self.mode = "simple"
        self.segments: list[dict] = []
        self.name = ""  # the loaded or saved program's name

    def settings(self) -> list[Setting]:
        """The simple timer, held by its Settings controls: a Start reads them into the session's config, and a change
        during the run, a profile's reload included, applies to the next session."""
        timer = self._timer_section
        return [kept("timer_enabled", BOOL, lambda: timer.timer_enabled, lambda v: setattr(timer, "timer_enabled", v)),
                kept("timer_minutes", INT, lambda: timer.timer_minutes, lambda v: setattr(timer, "timer_minutes", v))]

    def persist(self, uid: int | None) -> None:
        """Persist the active editable program + its name + timer mode for a user."""
        if not uid:
            return  # silent-ok: persistence helper; no active user = nothing to persist
        self._ctx.db.set_user_json_setting(uid, "session_program", self.segments)
        self._ctx.db.set_user_setting(uid, "timer_mode", self.mode)
        self._ctx.db.set_user_setting(uid, "session_program_name", self.name)

    def load(self, uid: int) -> None:
        """Restore the active editable program + its name + timer mode for a user, and show them in Settings."""
        self.segments = self._ctx.db.get_user_json_setting(uid, "session_program", default=[]) or []
        self.mode = self._ctx.db.get_user_setting(uid, "timer_mode") or "simple"
        self.name = self._ctx.db.get_user_setting(uid, "session_program_name") or ""
        self._show_in_settings()

    def _show_in_settings(self) -> None:
        self._editor.show(self.segments, self.name)
        self._timer_section.show_mode(self.mode)

    def program(self) -> SessionProgram:
        return SessionProgram(self.segments)

    def for_session(self) -> SessionProgram | None:
        """The program the next Start runs; None for a simple session."""
        prog = self.program()
        return prog if self.mode == "program" and prog else None

    def governs_live_series(self) -> bool:
        """A program is in force: the one the next Start runs, which the idle live graph previews."""
        return self.for_session() is not None

    def refresh_live_series(self) -> None:
        """Idle preview of the next Start on the live graph: in program mode with a loaded program its metric set (legend
        + lines), otherwise the user's saved selection, and the threshold the Start scores against. No-op while a
        session runs or connects (the session owns the graph then)."""
        if self._ctx.session.live():
            return
        uid = self._ctx.user_id()
        if not uid:
            return  # silent-ok: idle live-graph preview; nothing to show without a user
        if self.governs_live_series():
            show_program_series(self._live_screen.graphs.metrics, runnable_plan(self.program()))
            self._live_screen.set_training_series(None)  # no active segment in idle
        else:
            self._show_saved_series(uid)
        self._show_next_threshold()

    def sync_picker(self) -> None:
        """Refresh the live duration picker: a large 'P' in program mode, else the duration."""
        self._live_screen.controls.duration.refresh(
            self._timer_section.timer_enabled,
            self._timer_section.timer_minutes,
            program_active=self.governs_live_series(),
        )
        self.refresh_live_series()  # idle preview of the program's metric set

    def on_duration_preset(self, value) -> None:
        """Handle Live Session duration tap: a fixed duration is a simple-timer
        choice, so it also leaves program mode."""
        if value is None:
            self._timer_section.timer_enabled = False
        else:
            self._timer_section.timer_enabled = True
            self._timer_section.timer_minutes = value
        self.mode = "simple"
        self._timer_section.show_mode("simple")
        self.persist(self._ctx.user_id())
        self._ctx.setting_changed("timer_enabled")
        self._ctx.setting_changed("timer_minutes")
        self.sync_picker()

    def on_mode_change(self, mode: str) -> None:
        self.mode = mode
        self._edited()

    def on_changed(self, segments: list) -> None:
        self.segments = segments
        self._edited()

    def _edited(self) -> None:
        """An edit of the mode or the program: saved, and the idle preview follows it."""
        self.persist(self._ctx.user_id())
        self.sync_picker()

    def on_save(self, name: str) -> None:
        """Save the active program under `name`. Unique names: an existing name
        overwrites (after confirm); a new name is added directly."""
        name = name.strip()
        if not name:
            self._ctx.info("Name required", "Enter a name for the program before saving.")
            return
        uid = self._ctx.require_user("save a program")
        if uid is None:
            return
        self._names.save_unique(self._ctx.db.get_saved_programs(uid), name, lambda index: self._save(index, name))

    def _save(self, index, name: str) -> None:
        """Add (index=None) or overwrite (index set) a saved program by name."""
        uid = self._ctx.user_id()
        if index is None:
            if not self._ctx.db.add_saved_program(uid, name, self.segments):
                self._ctx.info(
                    "Program library full",
                    f"You can keep up to {self._ctx.db._MAX_SAVED_PROGRAMS} saved "
                    f"programs. Delete one before saving another.",
                )
                return
            logger.info(f"Saved new program '{name}'")
        else:
            if not self._ctx.db.update_saved_program(uid, index, name, self.segments):
                logger.warning(f"Overwrite skipped: program index {index} out of range")
                return  # no write happened — don't flash a false 'Saved' confirmation
            logger.info(f"Overwrote program '{name}'")
        self.name = name  # the active program now carries this name
        self.persist(uid)
        self.refresh_saved()
        self._editor.show_name(name)
        self._editor.confirm_saved()

    def has_unsaved_changes(self) -> bool:
        """True when the active program differs from its saved namesake (or is unnamed but
        non-empty) — i.e. loading another program would actually discard edits."""
        if not self.segments:
            return False
        if not self.name:
            return True
        saved = next((p for p in self._ctx.db.get_saved_programs(self._ctx.user_id()) if p.get("name") == self.name), None)
        if saved is None:
            return True
        return saved.get("segments") != self.segments

    def on_load(self, index: int) -> None:
        """Load a saved program from Settings or the Session screen's 'Programs…' pick, and switch to program mode."""
        uid = self._ctx.require_user("load a program")
        if uid is None:
            return
        progs = self._ctx.db.get_saved_programs(uid)
        if not (0 <= index < len(progs)):
            return
        name = progs[index].get("name", "")
        # Only warn when there's something to lose; otherwise load straight away.
        if not self.has_unsaved_changes():
            self._load(index, name)
            return
        self._ctx.confirm(
            "Load program",
            f"Load '{name}'?\nUnsaved changes to the current program will be lost.",
            "Load",
            lambda i=index, n=name: self._load(i, n),
        )

    def _load(self, index: int, name: str) -> None:
        uid = self._ctx.user_id()
        progs = self._ctx.db.get_saved_programs(uid)
        if not (0 <= index < len(progs)):
            return
        self.segments = progs[index]["segments"]
        self.name = name
        self.mode = "program"
        self.persist(uid)
        self._show_in_settings()
        self.sync_picker()
        self.refresh_saved()  # re-highlight the now-current program in the picker
        logger.info(f"Loaded program '{name}'")

    def on_delete(self, index: int) -> None:
        uid = self._ctx.require_user("delete a program")
        if uid is None:
            return
        self._names.confirm_delete(self._ctx.db.get_saved_programs(uid), index, self._delete)

    def _delete(self, index: int) -> None:
        self._ctx.db.remove_saved_program(self._ctx.user_id(), index)
        logger.info(f"Deleted saved program #{index}")
        self.refresh_saved()

    def refresh_saved(self) -> None:
        """Push the current saved-programs list to the settings + session UIs."""
        uid = self._ctx.user_id()
        progs = self._ctx.db.get_saved_programs(uid) if uid else []
        self._editor.show_saved(progs)
        self._live_screen.controls.duration.set_programs(progs, self.name)
