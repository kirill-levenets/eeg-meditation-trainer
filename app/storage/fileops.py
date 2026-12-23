"""File copies for app data: bytes only, never metadata, and never a partly written target."""

import ctypes
import os
import re
import secrets
import shutil
import stat
import sys
from collections.abc import Callable
from typing import BinaryIO

from app.logger import logger


def write_file_atomic(dst: str, write: Callable[[BinaryIO], None], mode: int | None = None) -> None:
    """Have `write` fill a temp file beside dst, then os.replace it in: dst is untouched or complete, with `mode` or
    the permissions a plain open() gives a new file (mkstemp's are the owner's alone)."""
    tmp = os.path.join(os.path.dirname(dst) or ".", f".{os.path.basename(dst)}.{secrets.token_hex(4)}.part")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o666)  # the umask applies
    try:
        with os.fdopen(fd, "wb") as f:
            write(f)
            f.flush()
            os.fsync(f.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, dst)
    except BaseException:
        discard_file(tmp)
        raise


def copy_file_atomic(src: str, dst: str) -> None:
    """Copy bytes + mode, atomically; no xattrs: Android's SELinux label copy raises EACCES in Python 3.11."""
    dst = os.path.realpath(dst)  # a symlinked target is written through, as copy2 did
    with open(src, "rb") as fsrc:
        mode = stat.S_IMODE(os.fstat(fsrc.fileno()).st_mode)
        write_file_atomic(dst, lambda fdst: shutil.copyfileobj(fsrc, fdst), mode)


# Its line in user-dirs.dirs, in the file's two forms, "$HOME/…" and absolute; a backslash escapes the character after it.
# A quote in a folder's name isn't escaped: the closing one is the first with nothing after it, or a blank and a comment.
_XDG_DOCUMENTS = re.compile(
    r'^\s*XDG_DOCUMENTS_DIR\s*=\s*"(?:(\$HOME)(?=["/])|(?=/))(.*?)"(?:[ \t]+#.*)?[ \t]*$', re.MULTILINE)


def _xdg_documents(home: str) -> str | None:
    """Linux names the folder in the user's language and keeps the name in user-dirs.dirs."""
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    try:
        with open(os.path.join(config, "user-dirs.dirs"), encoding="utf-8") as f:
            named = list(_XDG_DOCUMENTS.finditer(f.read()))
    except FileNotFoundError:
        return None  # a system without xdg-user-dirs
    except (OSError, ValueError) as e:
        logger.warning(f"user-dirs.dirs unreadable, taking ~/Documents: {e}")
        return None
    if not named:
        return None
    in_home, folder = named[-1].groups()  # the last of two lines, as the desktop takes it
    return os.path.normpath((home if in_home else "") + re.sub(r"\\(.)", r"\1", folder))


def _windows_documents() -> str | None:
    """The folder Windows shows as Documents: OneDrive, or the user, may have moved it out of the home."""
    path = ctypes.create_unicode_buffer(260)  # MAX_PATH, the call's fixed size
    csidl_personal, current_path = 5, 0
    failed = ctypes.windll.shell32.SHGetFolderPathW(None, csidl_personal, None, current_path, path)
    return None if failed else path.value


def documents_folder() -> str:
    """A desktop user's Documents folder by the name and place their system gives it; it may not exist."""
    home = os.path.expanduser("~")
    named = None
    if sys.platform == "win32":
        named = _windows_documents()
    elif sys.platform.startswith("linux"):
        named = _xdg_documents(home)
    return named or os.path.join(home, "Documents")  # macOS: this name on disk in every language


def user_documents() -> str:
    """The user's Documents folder, or their home where they have none: a desktop chooser starts there."""
    documents = documents_folder()
    return documents if os.path.isdir(documents) else os.path.expanduser("~")


def discard_file(path: str) -> None:
    """Remove a temp or leftover file; a missing file is fine, any other failure is logged."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        logger.warning(f"Could not remove {path}: {e}")
