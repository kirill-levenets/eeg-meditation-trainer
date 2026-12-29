"""Screenshots for the landing page and store listings, without the cursor or bubbles: History (calendar, 14 days), a
session's detail and its graph, Settings' Threshold and Audio, and a live session in each of the four themes. Runs on
the demo database (demo_db.py); writes OUT/shot_*.png. Run through run_scene.sh with NO_RECORD=1."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene
from scene_history import bring_to_middle, detail_graph

demo_link.install()

from app.ui.app_manager import EEGMeditationApp
from app.ui.widgets.styled_button import StyledButton

W, H = scene.WIDTH, scene.HEIGHT
THEMES = ["Dark green", "Light cream", "Light green"]  # after the default Dark blue


def shot(d, name: str):
    """The screen without the cursor, once a layout or a tap's press has settled."""
    yield d.hide_cursor()
    yield 0.6
    yield d.shot(f"shot_{name}")


def history(d):
    yield from d.tap(d.nav("History"))
    yield 1.5
    yield from shot(d, "history_calendar")
    yield from d.tap(d.need(text="Days", cls=StyledButton))
    yield 1.2
    yield from shot(d, "history_14d")
    yield from d.tap(d.need(where=d.is_history_row))
    yield 2.5
    yield from shot(d, "detail")
    yield from bring_to_middle(d)
    graph = detail_graph(d)
    x, y, w, h = graph._fit_icon_rect()
    wx, wy = graph.to_window(x, y)
    yield d.glide(wx + w / 2, wy + h / 2)
    yield d.tap_here()
    yield 1.2
    yield from shot(d, "detail_graph")


def settings(d):
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    for title in ("Threshold", "Audio"):
        yield from d.tap(d.section(title))
        yield 1.0
        yield from shot(d, f"settings_{title.lower()}")
    yield from d.tap(d.section("Audio"))
    yield 0.6


def session(d, app):
    """A live session, shot once its line has risen and held above the threshold, before the scripted dip."""
    yield from d.tap(d.nav("Session"))
    yield 1.0
    yield from d.tap(d.need(text="Start", cls=StyledButton))
    yield from d.until_connected()
    yield d.hide_cursor()
    yield from d.wait_for(lambda: d.find(text="Shamatha") is not None, 60, "the Shamatha badge")
    held = sum(seconds for _blend, seconds in demo_link.SCRIPT[:4]) - 6  # 6 s before the dip, the script's 5th part
    yield from d.wait_for(lambda: app._session.manager.elapsed_seconds >= held, 60, "the held score")
    yield from shot(d, "session_dark_blue")


def themes(d):
    """The running session in each other theme: Settings › Theme, then back to the Session tab."""
    for name in THEMES:
        yield from d.tap(d.nav("Settings"))
        yield 1.0
        if d.find(text=name, cls=StyledButton) is None:
            yield from d.tap(d.section("Theme"))
            yield 1.0
        yield from d.tap(d.need(text=name, cls=StyledButton))
        yield 1.0
        yield from d.tap(d.nav("Session"))
        yield 1.5
        yield from shot(d, f"session_{name.lower().replace(' ', '_')}")


def steps(d, app):
    yield d.show_cursor(W * 0.55, H * 0.35)
    yield 0.6
    yield from history(d)
    yield from settings(d)
    yield from session(d, app)
    yield from themes(d)


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=280).run(EEGMeditationApp(), steps)
