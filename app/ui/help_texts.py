"""The help topics, from app/assets/help/ in the device's language."""

import os
import re
from dataclasses import dataclass

from app import android_jni
from app.logger import logger

HELP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "help")
_HELP_FILE_LANG = {"uk": "ua"}  # the help files' suffix where it isn't the ISO 639 code


def help_language() -> str:
    """The first wanted language with a help file, else English: Android's locale, or LANGUAGE's list in order and then
    the first of LC_ALL / LC_MESSAGES / LANG (Windows and macOS builds usually set none of these)."""
    try:
        if android_jni.on_android():
            wanted = [android_jni.language()]
        else:
            first_set = next((os.environ[v] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "")
            wanted = [*os.environ.get("LANGUAGE", "").split(":"), first_set]
    except Exception:  # noqa: BLE001 - the help falls back to English rather than fail to open
        logger.exception("Device language lookup failed; help in English")
        wanted = []
    for tag in wanted:
        code = re.match(r"[A-Za-z]*", tag).group().lower()
        code = _HELP_FILE_LANG.get(code, code)
        if code and os.path.exists(os.path.join(HELP_DIR, f"help_{code}.txt")):
            return code
    return "en"


@dataclass(frozen=True)
class Topic:
    """A help topic: `key` names it in every language, `lines` are its paragraphs and list items."""

    key: str
    name: str
    lines: tuple[str, ...]


def load_help_topics(lang: str = "en") -> list[Topic]:
    """The topics of help_{lang}.txt, English when it has none: each starts at its '## [key] Title' line."""
    path = os.path.join(HELP_DIR, f"help_{lang}.txt")
    with open(path if os.path.exists(path) else os.path.join(HELP_DIR, "help_en.txt"), encoding="utf-8") as f:
        _before, *parts = re.split(r"^## \[(\w+)\] (.+)$", f.read(), flags=re.MULTILINE)
    return [Topic(key, name, tuple(line for line in body.split("\n") if line.strip()))
            for key, name, body in zip(parts[::3], parts[1::3], parts[2::3], strict=True)]
