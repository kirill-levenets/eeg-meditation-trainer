"""What the user typed, kept as JSON among the settings: a damaged value is read as far as it can be, and the whole of it
goes to a setting of its own (`ASIDE`) before the next save would write over it."""
import json
from collections.abc import Callable
from types import MappingProxyType
from typing import Any

from app.metrics.custom_formula import compile_formula
from app.session.session_program import read_minutes

ASIDE = "unreadable_{}"  # the setting a damaged value is moved to, named by its own key
_SEGMENT_TEXTS = ("formula", "feedback_sound", "end_sound")  # each may be none; a custom formula is a dict instead


def readable(raw: str | None, kind: type, keep: Callable[[Any], Any]) -> tuple[Any, bool]:
    """(what `keep` leaves of a stored `kind`, a list or a dict; whether that isn't all of it). None stored is an empty
    one, and so is a value that can't be read at all."""
    try:
        data = json.loads(raw) if raw else kind()
    except (ValueError, RecursionError):
        return keep(kind()), True
    if not isinstance(data, kind):
        return keep(kind()), True
    kept = keep(data)
    return kept, kept != data


def is_text(value: Any) -> bool:
    """A str that can be drawn: JSON can spell half a character, which Kivy's text can't take."""
    try:
        return isinstance(value, str) and value.encode() is not None
    except UnicodeEncodeError:
        return False


def records(data: list) -> list[dict]:
    return [entry for entry in data if isinstance(entry, dict)]


def _segment(stored: dict) -> dict:
    segment = {key: value for key, value in stored.items() if key not in _SEGMENT_TEXTS or value is None or is_text(value)}
    formula = stored.get("formula")
    if isinstance(formula, dict) and is_text(formula.get("formula")):
        segment["formula"] = {key: value if key != "name" or is_text(value) else "" for key, value in formula.items()}
    return segment


def segment_records(data: list) -> list[dict]:
    """A program's segments: one whose length can't be read is none, a formula or a sound that can't be is left out, as in
    one saved with none chosen, and a formula with a damaged name goes by its text."""
    return [_segment(entry) for entry in records(data) if read_minutes(entry) is not None]


def program_records(data: list) -> list[dict]:
    """A program with a damaged name goes by its place, as one saved without."""
    return [{**entry, "name": entry["name"] if is_text(entry.get("name")) else "",
             "segments": segment_records(entry["segments"]) if isinstance(entry.get("segments"), list) else []}
            for entry in records(data)]


def _saved_formulas(data: list) -> list[dict]:
    """An entry whose formula isn't a text is none; one whose name isn't goes by its formula, as one saved without."""
    return [entry if is_text(entry.get("name")) else {**entry, "name": ""}
            for entry in records(data) if is_text(entry.get("formula"))]


def _slot_formulas(data: list) -> list[dict]:
    """A slot is known by its place, so a damaged one stays, empty where it can't be read; a formula that can't run would
    leave its slot empty too, and the next save would write that over it."""
    slots = [entry if isinstance(entry, dict) else {} for entry in data]
    return [{"name": slot["name"] if is_text(slot.get("name")) else "",
             "formula": slot["formula"] if is_text(slot.get("formula")) and compile_formula(slot["formula"])[0] else ""}
            for slot in slots]


def _headset_names(data: dict) -> dict[str, str]:
    return {address: name for address, name in data.items() if is_text(name)}


# The settings the database reads itself, each with its kind and what can be read of it.
_KEPT = MappingProxyType({"saved_formulas": (list, _saved_formulas), "active_formulas": (list, _slot_formulas),
                          "bt_device_aliases": (dict, _headset_names)})


def read(key: str, raw: str | None) -> tuple[Any, bool]:
    """`readable`, for a setting of `_KEPT`."""
    return readable(raw, *_KEPT[key])
