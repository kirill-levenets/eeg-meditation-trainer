"""A profile's programs (#195), kept as one list with its settings, and the one-time conversion of the profiles from
before programs had ids."""
import json
import uuid
from collections.abc import Callable, Iterable

from app.logger import logger
from app.session.session_program import SessionProgram

MAX_PROGRAMS = 20  # what New and Duplicate stop at; the conversion and an Undo may pass it: they drop nothing
_PROGRAMS = "saved_programs"
_ASIDE = "unreadable_{}"  # where the conversion moves a value it can't read: the next save would write over it
# What a profile stored before: Simple or Program mode, and the copy Settings edited with the name it was loaded under.
_OLD_MODE, _OLD_COPY, _OLD_NAME = "timer_mode", "session_program", "session_program_name"


def new_program(name: str, segments: list[dict]) -> dict:
    """A program with an id of its own, never another's: a profile stores the id of the one Start runs."""
    return {"id": uuid.uuid4().hex, "name": name, "segments": segments}


def free_name(programs: Iterable[dict], stem: str) -> str:
    """`stem`, or with the first number none of the programs has it with: "Evening sit 2"."""
    taken = {program["name"] for program in programs}
    name, n = stem, 2
    while name in taken:
        name, n = f"{stem} {n}", n + 1
    return name


def _parsed(raw: str | None) -> list[dict] | None:
    """The dicts of a stored JSON list, [] for none stored; None for what isn't a list."""
    try:
        data = json.loads(raw or "[]")
    except (ValueError, TypeError, RecursionError):
        return None
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else None


def _read_list(raw: str | None) -> list[dict]:
    """_parsed, with nothing for what can't be read."""
    return _parsed(raw) or []


def _stored(entry: dict, place: int) -> dict:
    """A list entry with everything the app reads: an id, a name and a list of segments."""
    program_id, name, segments = entry.get("id"), entry.get("name"), entry.get("segments")
    return {"id": program_id if isinstance(program_id, str) and program_id else uuid.uuid4().hex,
            "name": name if isinstance(name, str) and name.strip() else f"Program {place}",
            "segments": _segments(segments) if isinstance(segments, list) else []}


def _segments(stored: list) -> list[dict]:
    """The segments a session runs, so the program's page shows no other: one with no length is dropped, as is a sound that
    isn't a text, which plays as none chosen."""
    return [{key: value for key, value in segment.items()
             if key not in ("feedback_sound", "end_sound") or value is None or isinstance(value, str)}
            for segment in SessionProgram(stored).segments]


class ProgramStore:
    """Each program a dict {id, name, segments}, in the order the user sees them. `read` gives a profile's setting and
    `write` stores several in one transaction, dropping the keys named."""

    def __init__(self, read: Callable[[int, str], str | None], write: Callable[..., None]) -> None:
        self._read = read
        self._write = write

    def all(self, user_id: int) -> list[dict]:
        """Every one with an id of its own, a name and segments to read, whatever a damaged record holds."""
        programs, taken = [], set()
        for entry in _read_list(self._read(user_id, _PROGRAMS)):
            program = _stored(entry, len(programs) + 1)
            if program["id"] in taken:
                program["id"] = uuid.uuid4().hex
            taken.add(program["id"])
            programs.append(program)
        return programs

    def add(self, user_id: int, program: dict, place: int | None = None) -> None:
        """At `place`, or at the end."""
        programs = self.all(user_id)
        programs.insert(len(programs) if place is None else place, program)
        self._save(user_id, programs)

    def change(self, user_id: int, program: dict) -> None:
        """The program with this id as it is now; one deleted meanwhile stays deleted."""
        self._save(user_id, [program if kept["id"] == program["id"] else kept for kept in self.all(user_id)])

    def remove(self, user_id: int, program_id: str) -> int | None:
        """Returns the place it had, None for one that isn't there."""
        programs = self.all(user_id)
        place = next((i for i, program in enumerate(programs) if program["id"] == program_id), None)
        if place is not None:
            programs.pop(place)
            self._save(user_id, programs)
        return place

    def convert(self, user_id: int) -> list[str]:
        """A profile last used before #195, a restored backup's too: every program gets an id, and the copy Settings
        edited, which Start ran, becomes a program of its own unless it is what its saved one holds. Start keeps running
        it if Program mode was on. One transaction, so a second load finds nothing to convert. Returns the keys whose
        value can't be read, moved aside."""
        mode, copy, name = (self._read(user_id, key) for key in (_OLD_MODE, _OLD_COPY, _OLD_NAME))
        stored = self._read(user_id, _PROGRAMS)
        damaged = {key: raw for key, raw in ((_PROGRAMS, stored), (_OLD_COPY, copy)) if _parsed(raw) is None}
        kept, programs = _read_list(stored), self.all(user_id)
        own_ids = [program["id"] for program in programs] == [entry.get("id") for entry in kept]
        if not damaged and mode is None and copy is None and name is None and own_ids:
            return []
        settings = {_ASIDE.format(key): raw for key, raw in damaged.items()}
        if segments := _segments(_read_list(copy)):
            name = (name or "").strip()
            edited = next((p for p in programs if p["name"] == name), None)
            if edited is None or edited["segments"] != segments:
                stem = f"{name} (edited)" if edited is not None else name or "My program"
                edited = new_program(free_name(programs, stem), segments)
                programs.append(edited)
            if mode == "program":
                settings["start_program"] = edited["id"]
        self._write(user_id, {_PROGRAMS: json.dumps(programs), **settings}, drop=(_OLD_MODE, _OLD_COPY, _OLD_NAME))
        logger.info(f"Programs converted for user {user_id}: {len(kept)} -> {len(programs)}, unreadable: {list(damaged)}")
        return list(damaged)

    def _save(self, user_id: int, programs: list[dict]) -> None:
        self._write(user_id, {_PROGRAMS: json.dumps(programs)})
