"""The names of the files the app writes for its user: what a file is, whose and when, so that one that has left the app
can still be told apart."""
import hashlib
import os
import re
from collections.abc import Callable
from datetime import datetime

_UNSAFE = r'\\/:*?"<>|\x00-\x1f'  # path separators, control characters and the characters FAT/exFAT storage rejects
_UNSAFE_CHARS = re.compile(rf"[{_UNSAFE}\s]+")
_UNSAFE_TYPED = re.compile(f"[{_UNSAFE}]+")  # a name the user typed keeps its words apart
# Keeps the name far below the 255-byte filename limit even for multi-byte (e.g. Cyrillic) names.
_MAX_OWNER_CHARS = 40
_MAX_TYPED_BYTES = 220  # the same limit, less the ending, a clash's number and the temp file's 15 bytes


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


def typed_name(text: str, offered: str) -> str:
    """The file name typed in place of the `offered` one: safe for a file ('sit 12/10' is 'sit 12_10.csv') and with its
    ending; the offered one when nothing of it is left."""
    ending = os.path.splitext(offered)[1]
    stem = _UNSAFE_TYPED.sub("_", " ".join(text.split())).rstrip(" .")  # a tab or a pasted line end is a space
    if stem.lower().endswith(ending):
        stem = stem[:-len(ending)]
    stem = stem.strip(" .").encode()[:_MAX_TYPED_BYTES].decode(errors="ignore").rstrip(" .")
    return f"{stem}{ending}" if stem else offered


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
