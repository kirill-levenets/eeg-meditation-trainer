"""Several sessions' files as one ZIP (issue #7)."""
import zipfile
from collections.abc import Iterable
from typing import BinaryIO

from app.storage.file_names import free_name


def write_sessions_zip(f: BinaryIO, files: Iterable[tuple[str, bytes]]) -> int:
    """Write each (name, content) as `files` gives it, so only one is in memory at a time; two of one name are told apart
    by a number, and a session with nothing recorded (no content) is left out. Returns how many went in."""
    names: set[str] = set()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files:
            if content:
                name = free_name(name, names.__contains__)
                names.add(name)
                z.writestr(name, content)
    return len(names)
