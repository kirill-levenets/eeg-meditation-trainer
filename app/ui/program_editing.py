"""Settings › Programs' edits, each stored as it is made: programs made, renamed, copied and deleted, their segments
changed, and Undo for what a delete took."""
import sqlite3

from app.crash_handler import report_soft_error
from app.logger import logger
from app.storage.programs import MAX_PROGRAMS, free_name, new_program
from app.ui.app_context import AppContext
from app.ui.formatting import format_length
from app.ui.program_screen import NEW_SEGMENT
from app.ui.program_settings import ProgramSettings


class ProgramEditing:
    """The program on its page. A new one is stored with its first edit, so one left as it came was never kept."""

    def __init__(self, ctx: AppContext, page, programs: ProgramSettings) -> None:
        self._ctx = ctx
        self._page = page
        self._programs = programs
        self._program: dict | None = None  # on the page; None while it is closed
        self._stored = True
        self._typed: str | None = None  # a name that can be kept, until the typing settles
        self._refused = ""  # why the name typed last can't be

    def open(self, program_id: str) -> None:
        program = next((p for p in self._programs.programs() if p["id"] == program_id), None)
        if program is None:
            logger.warning(f"No program {program_id!r} to open")
            return
        self._show(program, stored=True)

    def new(self) -> None:
        if self._ctx.require_user("make a program") is None or self._full():
            return
        self._show(new_program(free_name(self._programs.programs(), "New program"), [dict(NEW_SEGMENT)]), stored=False)

    def _full(self) -> bool:
        if len(self._programs.programs()) < MAX_PROGRAMS:
            return False
        self._ctx.info("Program library full", f"You can keep up to {MAX_PROGRAMS} programs. Delete one to make another.")
        return True

    def _show(self, program: dict, *, stored: bool) -> None:
        self._program, self._stored, self._typed, self._refused = program, stored, None, ""
        self._page.show(program, runs=self._programs.runs(program), live=self._ctx.session.live())
        self._ctx.switch_screen(self._page.name)

    def _store(self, program: dict) -> None:
        """The page's program as an edit leaves it."""
        uid = self._ctx.require_user("save a program")
        if uid is None:
            return
        if self._stored:
            self._ctx.db.programs.change(uid, program)
        else:
            self._ctx.db.programs.add(uid, program)
        self._program, self._stored = program, True
        self._programs.refresh()

    def rename(self, text: str) -> str:
        """The name as typed so far, kept once the typing settles: returns why it can't be, "" when it can."""
        name = text.strip()
        others = {p["name"] for p in self._programs.programs() if p["id"] != self._program["id"]}
        self._refused = ("A program needs a name." if not name
                         else "Another program has this name." if name in others else "")
        self._typed = None if self._refused else name
        self._ctx.after_settle("program_name", self.keep_name)
        return self._refused

    def keep_name(self) -> None:
        """Store the name typed, if one is waiting: the typing settled, or the page or the app is being left."""
        name, self._typed = self._typed, None
        if name is None or self._program is None or name == self._program["name"]:
            return
        try:
            self._store({**self._program, "name": name})
        except sqlite3.Error as e:  # an app being paused must still save the rest; its next pause with the page open tries it again
            self._typed = name
            report_soft_error("program_save_failed", f"The program's name wasn't saved: {e}\nType it again to save it.")

    def put_segment(self, index: int | None, segment: dict, place: int) -> None:
        """A segment edited, its place in the program included; `index` None for a new one."""
        segments = list(self._program["segments"])
        if index is not None:
            segments.pop(index)
        segments.insert(place, segment)
        self._put_segments(segments)

    def delete_segment(self, index: int) -> None:
        segments = list(self._program["segments"])
        segment, program_id = segments.pop(index), self._program["id"]
        self._put_segments(segments)
        self._ctx.toast(f"Segment {index + 1} deleted.", undo=lambda: self._restore_segment(program_id, index, segment))

    def _put_segments(self, segments: list[dict]) -> None:
        self._store({**self._program, "segments": segments})
        self._page.show_segments(segments)
        self._page.show_runs(self._programs.runs(self._program))  # one with nothing to run doesn't until it has a segment

    def _restore_segment(self, program_id: str, index: int, segment: dict) -> None:
        """Back at its place in the program as it is now, on its page or not."""
        uid = self._ctx.require_user("undo a delete")
        program = next((p for p in self._programs.programs() if p["id"] == program_id), None)
        if uid is None or program is None:
            return
        segments = list(program["segments"])
        segments.insert(index, segment)
        if self._program is not None and self._program["id"] == program_id:
            self._put_segments(segments)
            return
        self._ctx.db.programs.change(uid, {**program, "segments": segments})
        self._programs.refresh()

    def duplicate(self) -> None:
        """A copy of the program, on the page in its place."""
        self.keep_name()
        if not self._stored:
            self._store(self._program)
        if self._full():
            return
        program = self._program
        copy = new_program(free_name(self._programs.programs(), f"{program['name']} copy"), list(program["segments"]))
        self._show(copy, stored=False)
        self._store(copy)
        self._ctx.toast(f"You are now in the copy, {copy['name']}.")

    def delete(self) -> None:
        """At once, with Undo, which brings it back in its place. Start's choice stays on its id, which runs the timer
        meanwhile: Start runs the program again with it back, unless something was picked since."""
        uid = self._ctx.require_user("delete a program")
        if uid is None:
            return
        self.keep_name()
        if not self._stored:  # nothing to delete: leaving the page drops it
            self._ctx.switch_screen("settings")
            return
        program, store = self._program, self._ctx.db.programs
        ran = self._programs.runs(program)
        place = store.remove(uid, program["id"])
        self._program = None
        self._programs.refresh()
        self._ctx.switch_screen("settings")
        logger.info(f"Program {program['name']!r} deleted")

        def undo() -> None:
            self.keep_name()  # typed on the page open by now: the name may be the deleted one's
            new = [] if self._program is None or self._stored else [self._program]  # has its name before it is stored
            store.add(uid, {**program, "name": free_name([*store.all(uid), *new], program["name"])}, place)
            self._programs.refresh()

        self._ctx.toast(f"{program['name']} deleted.{self._start_now() if ran else ''}", undo=undo)

    def _start_now(self) -> str:
        """What Start runs with its program gone."""
        if not self._ctx.setting("timer_enabled"):
            return " Start now runs with no time limit."
        return f" Start now runs the {format_length(self._ctx.setting('timer_minutes'))} timer."

    def left(self) -> None:
        """The page left: a name typed is kept, or if it can't be, and for a new program nothing was done to, a toast says
        what became of it."""
        if self._program is None:  # deleted
            return
        self.keep_name()
        program, self._program = self._program, None
        if not self._stored:
            self._ctx.toast(f"{program['name']} was left as it came, so it isn't kept.")
        elif self._refused:
            self._ctx.toast(f"{self._refused} It is still {program['name']}.")
