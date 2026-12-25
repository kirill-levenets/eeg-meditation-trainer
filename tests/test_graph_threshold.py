"""The threshold on a graph (rules 11 and 12): one solid line in its own colour, level by level, its value at its end
where no line's own value covers it, and each earlier step's value over that step."""

import pytest
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp

from app.ui import raw_eeg_screen
from app.ui.graph_kinds import METRICS, GraphKind
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.theme import C


def _graph(ticks: int = 400, value: float = 50.0) -> ScrollableGraphWidget:
    g = ScrollableGraphWidget(GraphKind(colors={"a": (1, 1, 1, 1)}, scales={"a": 100}, viewport_seconds=200),
                              size=(dp(400), dp(300)), pos=(0, 0))
    g.load_static_data({"a": [value] * ticks})
    return g


def _levels(g) -> list[tuple[float, float, float]]:
    """(left, right, y) of each piece of line drawn in the threshold's colour, opaque."""
    drawn, paint = [], None
    for ins in g._gfx.children:
        if isinstance(ins, Color):
            paint = tuple(ins.rgba)
        elif isinstance(ins, Line) and paint == pytest.approx(C.resolve(C.THRESHOLD_LINE)):
            left, y, right, same = ins.points
            assert y == same and paint[3] == 1.0 and ins.dash_offset == 0  # solid
            drawn.append((left, right, y))
    return drawn


def _texts(g) -> dict[str, Rectangle]:
    names = {cl.texture: key[0] for key, cl in raw_eeg_screen._LABEL_CACHE.items()}
    return {names[ins.texture]: ins for ins in g._gfx.children if isinstance(ins, Rectangle) and ins.texture in names}


def test_one_value_is_one_unbroken_line_across_the_plot_with_its_value_after_its_end():
    g = _graph()
    g.set_threshold(73)
    g._draw()
    x, _y, w, _h = g._plot_rect()
    [(left, right, y)] = _levels(g)
    assert (left, right) == (x, x + w)
    label = _texts(g)["73"]
    assert label.pos[0] >= x + w and label.pos[1] + label.size[1] / 2 == pytest.approx(y)


@pytest.mark.parametrize("steps", [None, [(0, 40), (200, 73)]])
def test_a_lines_own_value_leaves_the_thresholds_place_to_it(steps):
    """The score sits on its target at a session's best: its value was drawn over the target's."""
    g = _graph(value=74.0)
    g.set_threshold_steps(steps) if steps else g.set_threshold(73)
    g._draw()
    texts = _texts(g)
    threshold, score = texts["73"], texts["74"]
    assert threshold.pos[1] + threshold.size[1] / 2 == pytest.approx(_levels(g)[-1][2])  # the threshold's stays put
    assert abs(score.pos[1] - threshold.pos[1]) >= dp(11)


def test_steps_are_drawn_level_by_level_each_with_its_value_the_last_at_the_plots_edge():
    g = _graph()
    g.set_threshold_steps([(0, 40), (200, 73)])
    g._draw()
    x, _y, w, _h = g._plot_rect()
    first, last = _levels(g)
    assert first[0] == pytest.approx(x) and last[1] == pytest.approx(x + w, abs=dp(1)) and first[2] < last[2]
    assert first[1] == pytest.approx(last[0])  # one ends where the next begins
    texts = _texts(g)
    assert texts["40"].pos[0] + texts["40"].size[0] == pytest.approx(first[1])  # over its own step's end
    assert texts["73"].pos[0] >= x + w


def test_a_step_out_of_view_draws_nothing_and_one_too_narrow_for_its_value_shows_none():
    g = _graph(ticks=1000)  # 400 in view, the last ones
    g.set_threshold_steps([(0, 30), (700, 41), (703, 73)])
    g._draw()
    texts = _texts(g)
    assert len(_levels(g)) == 3 and "30" in texts and "41" not in texts and "73" in texts
    g.set_threshold_steps([(0, 30), (500, 73)])
    g._draw()
    assert len(_levels(g)) == 1 and "30" not in _texts(g)


def test_an_earlier_steps_value_is_on_a_patch_of_the_graphs_colour():
    g = _graph()
    g.set_threshold_steps([(0, 40), (200, 73)])
    g._draw()
    drawn = list(g._gfx.children)
    at = drawn.index(_texts(g)["40"])
    patch = next(i for i in reversed(range(at)) if isinstance(drawn[i], Rectangle))
    assert (drawn[patch].pos, drawn[patch].size) == (drawn[at].pos, drawn[at].size)
    assert next(tuple(i.rgba) for i in reversed(drawn[:patch]) if isinstance(i, Color)) == pytest.approx(
        C.resolve(C.GRAPH_BG))


@pytest.mark.parametrize("steps", [None, [(0, 40), (200, 73)]])
def test_a_graph_without_value_labels_shows_no_thresholds_value(steps):
    g = _graph()
    g._show_value_labels = False
    g.set_threshold_steps(steps) if steps else g.set_threshold(73)
    g._draw()
    assert _levels(g) and not {"40", "73"} & set(_texts(g))


def test_the_threshold_set_again_on_a_cleared_graph_is_drawn_the_same():
    g = ScrollableGraphWidget(METRICS, graph_id="live_metrics", size=(dp(400), dp(300)), pos=(0, 0))
    g.set_threshold(73)
    g._draw()
    before = _levels(g)
    g.clear_data()
    g.set_threshold(60)
    g.set_threshold(73)
    g._draw()
    assert _levels(g) == before and len(before) == 1
