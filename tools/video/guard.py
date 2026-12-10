"""Imported first by every video tool: refuses to run outside the scratch environment run_scene.sh makes, since a
start under the user's HOME, display or data folder would write their Kivy logs and settings, or their database."""
import os
import sys

_run = os.environ.get("EEG_VIDEO_RUN", "")
_problems = []
if not _run:
    _problems.append("EEG_VIDEO_RUN is unset: start this through tools/video/run_scene.sh")
else:
    for _var in ("HOME", "KIVY_HOME", "XDG_DATA_HOME"):
        if not os.environ.get(_var, "").startswith(_run + "/"):
            _problems.append(f"{_var} is outside the scratch run folder")
    if not os.environ.get("DISPLAY") or os.environ.get("DISPLAY") != os.environ.get("EEG_VIDEO_DISPLAY"):
        _problems.append("DISPLAY is not the virtual screen run_scene.sh started")
if _problems:
    sys.exit("video guard: " + "; ".join(_problems))
