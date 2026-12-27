"""The names of the files the app writes for its user: what a file is, whose and when, so that one that has left the app
can still be told apart."""
import hashlib
import os
import re
from collections.abc import Callable
from datetime import datetime

# Path separators, whitespace, control characters and the characters FAT/exFAT storage rejects.
_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\s\x00-\x1f]+')
# Keeps the name far below the 255-byte filename limit even for multi-byte (e.g. Cyrillic) names.
_MAX_OWNER_CHARS = 40


def file_name(what: str, user: dict | None, when: datetime, ext: str) -> str:
    """'eeg_session_Anna_2026-12-10_07-05.csv': the profile and the time up front, where a narrow save field still
    shows them."""
    return "_".join(filter(None, ("eeg", what, _owner(user), f"{when:%Y-%m-%d_%H-%M}"))) + f".{ext}"


def _owner(user: dict | None) -> str:
    """The profile's name made safe for a file, or a short hash of its id when nothing of the name is left."""
    if user is None:
        return ""
    name = _UNSAFE_CHARS.sub("_", user["name"] or "")[:_MAX_OWNER_CHARS].strip("._")
    return name or hashlib.sha256(str(user["id"]).encode()).hexdigest()[:8]


def free_name(name: str, taken: Callable[[str], bool]) -> str:
    """`name`, numbered while it is `taken`, as Android numbers a clash in Documents: 'name (1).csv'. The time in a name
    is a minute, so two sessions, or two exports, can ask for the same one."""
    stem, ext = os.path.splitext(name)
    free, n = name, 0
    while taken(free):
        n += 1
        free = f"{stem} ({n}){ext}"
    return free


def free_path(path: str) -> str:
    """`path`, its file's name numbered while the folder has one of that name."""
    folder, name = os.path.split(path)
    return os.path.join(folder, free_name(name, lambda n: os.path.lexists(os.path.join(folder, n))))
