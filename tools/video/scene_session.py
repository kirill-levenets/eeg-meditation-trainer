"""Scene: a session. Start on the 10-minute timer the setup scene left; the score line, the threshold line, the stats
and the SHAMATHA badge; Mark; Pause and Resume; Stop and the end card, with a note. Runs on the setup scene's
database. Run through run_scene.sh."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import sys

import demo_link
import scene
from texts import t

demo_link.install()

from kivy.metrics import dp

from app.ui.app_manager import EEGMeditationApp
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_sections.end_card import EndCard
from app.ui.session_sections.stats_strip import StatsStrip
from app.ui.widgets.styled_button import StyledButton

W, H = scene.WIDTH, scene.HEIGHT


def plot(d, graph):
    """The graph's plot area in window px."""
    x, y, w, h = graph._plot_rect()
    wx, wy = graph.to_window(x, y)
    return wx, wy, w, h


def threshold_band(d, graph, value):
    """A thin band around the threshold's dashed line."""
    x, y, w, h = plot(d, graph)
    scale = graph._y_scale(graph._visible_slices()[2])
    line_y = graph._y_of(value, scale, y, h)
    return x, line_y - dp(7), w, dp(14)


def steps(d, app):
    yield d.show_cursor(W * 0.55, H * 0.35)
    yield 0.6
    yield from d.tap(d.need(text="Start", cls=StyledButton))
    d.event("session_start")
    yield from d.until_connected()
    d.event("recording")
    yield d.hide_cursor()
    yield 10.0  # a line long enough to point at
    graph = d.need(cls=ScrollableGraphWidget, where=lambda w: w.graph_id == "live_metrics")
    yield from d.say(t("session.line"), plot(d, graph), side="above")
    threshold = app._session.manager.threshold
    yield from d.say(t("session.threshold"), threshold_band(d, graph, threshold), side="above")
    yield from d.say(t("session.stats"), d.need(cls=StatsStrip), side="above")
    yield from d.wait_for(lambda: d.find(text="SHAMATHA") is not None, 40, "the SHAMATHA badge")
    yield from d.say(t("session.badge"), d.need(text="SHAMATHA"), side="below")
    mark = d.need(text="Mark", cls=StyledButton)
    yield from d.tap(mark)
    yield 0.5
    yield from d.say(t("session.mark"), mark, side="above")
    yield from d.tap(d.need(text="Pause", cls=StyledButton))
    yield 0.6
    resume = d.need(text="Resume", cls=StyledButton)
    yield from d.say(t("session.pause"), resume, side="above")
    yield from d.tap(resume)
    yield 5.0
    yield from d.tap(d.need(text="Stop", cls=StyledButton))
    yield 1.0
    yield from d.tap(d.need(text="Stop", cls=StyledButton, where=lambda w: d.rect(w)[1] > H * 0.2))
    yield 1.5
    card = d.need(cls=EndCard)
    yield from d.say(t("session.end_card"), card._notes, side="below")
    yield from d.type_into(card._notes, t("session.note"), per_char=0.06)
    yield 0.4
    yield from d.tap(card.save_notes_btn)
    yield 1.2
    yield from d.tap(card.ok_btn)
    yield 1.5


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=200).run(EEGMeditationApp(), steps)
