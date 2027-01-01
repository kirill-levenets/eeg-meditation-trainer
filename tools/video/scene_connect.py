"""Scene: first start and connecting the headset. A profile is created, Start finds the paired (simulated) MindWave
and connects, the header shows it, and Settings > Device shows where a headset is picked. Run through run_scene.sh."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene
from texts import t

demo_link.install()

from app.ui.app_manager import EEGMeditationApp
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.user_picker import UserPickerForm

H = scene.HEIGHT


def steps(d, app):
    yield d.show_cursor(scene.WIDTH * 0.62, H * 0.30)
    yield 1.0
    form = d.need(cls=UserPickerForm)
    yield from d.say(t("connect.profile"), d.popup_of(form))
    yield from d.type_into(form._name_input, t("profile.name"))
    yield 0.4
    yield from d.tap(d.need(text="Create"))
    d.close_tips(app)  # Start's says what the bubble below does
    yield 1.5
    start = d.need(text="Start", cls=StyledButton)
    yield from d.say(t("connect.pair"), start)
    yield from d.tap(start)
    yield 0.6
    d.event("connect_flow")
    connecting = d.need(where=d.is_connecting)
    yield from d.say(t("connect.connecting"), connecting.parent, 2.6)
    yield 1.5
    stop = d.need(text="Stop", cls=StyledButton)
    yield from d.say(t("connect.connected"), (0, H * 0.955, scene.WIDTH, H * 0.04), 3.6)
    yield 2.0
    yield from d.tap(stop)
    yield 1.0
    confirm = d.find(text="Stop", cls=StyledButton, where=lambda w: d.rect(w)[1] > H * 0.2)
    if confirm is not None:
        yield from d.tap(confirm)
        yield 1.2
    ok = d.find(text="OK")
    if ok is not None:
        yield from d.tap(ok)
        yield 0.8
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    device = d.need(text="Device", cls=StyledButton)
    yield from d.tap(device)
    yield 1.2
    yield from d.say(t("connect.device"), device, 4.2)
    yield 1.0


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=120).run(EEGMeditationApp(), steps)
