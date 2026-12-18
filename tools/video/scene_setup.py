"""Scene: setting a session up. The duration button beside Start and its picker; Settings > Threshold: the metric the
sound follows and the threshold; Settings > Audio: the feedback sound and its test. Runs on the tour scene's database
and leaves a 10-minute timer for the session scene. Run through run_scene.sh."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene
from texts import t

demo_link.install()

from app.ui.app_manager import EEGMeditationApp
from app.ui.widgets.styled_button import StyledButton

W, H = scene.WIDTH, scene.HEIGHT


def steps(d, app):
    yield d.show_cursor(W * 0.55, H * 0.30)
    yield 0.8
    picker = d.need(where=lambda w: type(w).__name__ == "ControlBar").duration.button
    yield from d.say(t("setup.duration"), picker)
    yield from d.tap(picker)
    yield 1.0
    ten = d.need(text="10 min", cls=StyledButton)
    yield from d.say(t("setup.picker"), d.popup_of(ten).children[0], side="above")
    yield from d.tap(ten)
    yield 1.0
    yield from d.say(t("setup.duration_set"), picker)
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    yield from d.tap(d.section("Threshold"))
    yield 1.2
    metric = d.need(text="Audio control metric:")
    last_option = d.need(text="Custom Formula", where=lambda w: not isinstance(w, StyledButton))
    yield from d.say(t("setup.metric"), d.union(metric, last_option), side="below")
    minus, plus = d.need(text="−", cls=StyledButton), d.need(text="+", cls=StyledButton)
    yield from d.say(t("setup.threshold"), d.union(minus, plus), side="above")
    yield from d.tap(plus)
    yield 0.8
    preset = d.need(text="80", cls=StyledButton)
    yield from d.tap(preset)
    yield 0.8
    yield from d.say(t("setup.threshold_step"), minus, also=[plus, preset.parent], side="above")
    yield from d.tap(d.section("Audio"))
    yield 1.2
    rain = d.need(text="Rain", cls=StyledButton)
    yield from d.say(t("setup.audio"), rain, also=[d.need(text="Feedback sound:")], side="below")
    test = d.need(text="Test Audio", cls=StyledButton)
    yield from d.tap(test)
    yield from d.say(t("setup.test_audio"), test, side="below")
    yield 4.0


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=150).run(EEGMeditationApp(), steps)
