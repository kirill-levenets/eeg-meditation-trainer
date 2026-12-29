"""Not a scene: opens each Settings section on the demo database and dumps its texts and a screenshot, for writing the
scenes' bubbles from what the screen really holds."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene

demo_link.install()

from app.ui.app_manager import EEGMeditationApp
from app.ui.widgets.styled_button import StyledButton

SECTIONS = ["User profile", "Device", "Data backup", "Display", "Custom formulas", "Theme", "Developer tools",
            "Help & troubleshooting"]


def steps(d, app):
    yield 2.0
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    d.dump("settings_top")
    yield from d.tap(d.need(text="User profile", cls=StyledButton))  # open by default: closed first
    yield 0.8
    for title in SECTIONS:
        header = d.need(text=title, cls=StyledButton)
        yield from d.tap(header)
        yield 1.0
        d.dump("section_" + title.split()[0].lower())
        yield from d.tap(d.need(text=title, cls=StyledButton))
        yield 0.8


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=200).run(EEGMeditationApp(), steps)
