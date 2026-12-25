"""Scene: History, some weeks on. The calendar and the 14-day bars, the totals, the session list, and one session
opened: its numbers, its graph, another threshold tried. Runs on the demo database (demo_db.py). Run through
run_scene.sh."""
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
from app.ui.widgets.styled_button import StyledButton

W, H = scene.WIDTH, scene.HEIGHT


def chart(d):
    """The chart from the dates above it to its bottom."""
    dates = d.need(cls=StyledButton, where=d.is_history_period)
    bottom = d.rect(d.need(text="14d", cls=StyledButton))[1]
    return 0, bottom, W, d.rect(dates)[1] + dates.height - bottom


def detail_graph(d):
    return d.find(cls=ScrollableGraphWidget, where=lambda w: w.graph_id == "diary_metrics")


def what_if_title(d):
    return d.find(text="Try another threshold")


def bring_to_middle(d, find=detail_graph):
    """Drag the detail page until what `find` finds, its graph, sits mid-screen or the page ends, each drag starting off it (a drag on the graph pans it)."""
    last_y = None
    for _ in range(5):
        shown = find(d)
        if shown is None:
            y0, dy = H * 0.2, H * 0.6
        else:
            x, y, w, h = d.rect(shown)
            dy = H * 0.5 - (y + h / 2)
            if abs(dy) < H * 0.05 or (last_y is not None and abs(y - last_y) < dp(30)):
                return  # in the middle, or the page's end holds it (an overscroll's spring moves it a little)
            last_y = y
            y0 = y + h + dp(20) if dy > 0 else y - dp(20)
        y0 = min(max(y0, H * 0.12), H * 0.9)
        y1 = min(max(y0 + dy, H * 0.12), H * 0.92)
        yield from d.swipe(W * 0.5, y0, y1, seconds=1.0)
        yield 0.6


def steps(d, app):
    yield d.show_cursor(W * 0.55, H * 0.35)
    yield 0.6
    yield from d.tap(d.nav("History"))
    yield 1.5
    yield d.hide_cursor()
    yield from d.say(t("history.weeks"), chart(d), side="below")
    yield from d.say(t("history.calendar"), chart(d), also=[d.need(text="Cal", cls=StyledButton)], side="below")
    yield from d.tap(d.need(text="14d", cls=StyledButton))
    yield 1.2
    yield d.hide_cursor()
    yield from d.say(t("history.bars"), chart(d), also=[d.need(text="14d", cls=StyledButton)], side="below")
    totals = d.union(d.need(text="Total"), d.need(text="Best streak"), d.need(text="All time"))
    yield from d.say(t("history.totals"), (0, totals[1], W, totals[3]), side="below")
    first = d.need(where=d.is_history_row)
    yield from d.say(t("history.list"), first, side="below")
    yield from d.tap(first)
    yield 2.5
    yield d.hide_cursor()
    stats = d.union(d.need(text="Duration"), d.need(text="Mood Rating"))
    yield from d.say(t("history.detail"), (stats[0], stats[1], W - 2 * stats[0], stats[3]), side="below")
    yield from bring_to_middle(d)
    graph = d.need(cls=ScrollableGraphWidget, where=lambda w: w.graph_id == "diary_metrics")
    yield d.hide_cursor()
    x, y, w, h = graph._fit_icon_rect()
    wx, wy = graph.to_window(x, y)
    yield d.glide(wx + w / 2, wy + h / 2)
    yield d.tap_here()
    yield 1.2
    yield d.hide_cursor()
    gx, gy, gw, gh = graph._plot_rect()
    px, py = graph.to_window(gx, gy)
    yield from d.say(t("history.graph"), (px, py, gw, gh))
    yield from bring_to_middle(d, what_if_title)
    minus, plus = d.need(text="−", cls=StyledButton), d.need(text="+", cls=StyledButton)
    yield from d.tap(minus)
    yield 0.5
    yield from d.tap(minus)
    yield 0.8
    yield d.hide_cursor()
    fold = d.union(d.need(text="Try another threshold"), plus,
                   d.need(text="Longest Streak", where=lambda w: d.rect(w)[1] < d.rect(minus)[1]))
    yield from d.say(t("history.try_threshold"), (fold[0], fold[1], W - 2 * fold[0], fold[3]), side="below")
    yield 1.0


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=200).run(EEGMeditationApp(), steps)
