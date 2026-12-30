"""Scene: the sections. The three tabs, then Settings' sections opened one at a time with what each holds; Timer,
Threshold and Audio are left to the setup scene. Runs on the connect scene's database. Run through run_scene.sh."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene
from texts import t

demo_link.install()

from app.ui.app_manager import EEGMeditationApp
from app.ui.help_screen import TITLE as HELP
from app.ui.widgets.styled_button import StyledButton

W, H = scene.WIDTH, scene.HEIGHT
NAV = (0, 0, W, 120)  # the bottom tabs, in window px
OPENED = [("Data backup", "tour.backup"), ("Display", "tour.display"), ("Theme", "tour.theme")]


def steps(d, app):
    yield d.show_cursor(W * 0.55, H * 0.30)
    yield 0.8
    yield from d.say(t("tour.tabs"), NAV)
    yield from d.tap(d.nav("History"))
    yield 1.2
    dates = d.need(cls=StyledButton, where=d.is_history_period)
    row = d.need(where=d.is_history_row)
    bottom = d.rect(row)[1]
    yield from d.say(t("tour.history"), (0, bottom, W, d.rect(dates)[1] + dates.height - bottom), side="below")
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    first, last = d.section("User profile"), d.need(text=HELP, cls=StyledButton)
    top = d.rect(first)[1] + first.height
    yield from d.say(t("tour.settings"), (0, d.rect(last)[1], W, top - d.rect(last)[1]))
    yield from d.say(t("tour.profile"), d.section_content("User profile"))
    yield from d.tap(d.section("User profile"))
    yield 0.8
    yield from d.say(t("tour.setup_sections"), d.section("Audio"),
                     also=[d.section("Programs"), d.section("Threshold")], side="below")
    for title, key in OPENED:
        yield from d.tap(d.section(title))
        yield 1.0
        if title == "Theme":
            yield from d.tap(d.need(text="Light cream"))
            yield 0.8
            yield from d.say(t(key), d.section_content(title), side="below")
            yield from d.tap(d.need(text="Dark blue"))
            yield 0.8
        else:
            yield from d.say(t(key), d.section_content(title), side="below")
        yield from d.tap(d.section(title))
        yield 0.6
    yield from d.tap(d.need(text=HELP, cls=StyledButton))
    yield 1.0
    connect = d.need(text="Connection troubleshooting").parent
    yield from d.say(t("tour.help"), d.need(text="Quick start").parent, also=[connect], side="below")
    yield from d.tap(connect)
    yield 1.0


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=150).run(EEGMeditationApp(), steps)
