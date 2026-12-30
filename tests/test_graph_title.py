"""What a graph says of itself, between its tools: what it shows."""
import pytest
from kivy.graphics import Rectangle
from kivy.metrics import dp

from app.ui.graph_glyphs import _TITLE_SIZES
from app.ui.graph_kinds import BAND_POWER, EEG_SIGNAL, METRICS, REBUILT_SIGNAL
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.theme import TEXT_SIZES, F, S

LARGEST = max(scale for scale, _name in TEXT_SIZES)


@pytest.fixture(autouse=True)
def _normal_text_after():
    yield
    F.set_scale(1.0)


def _graph(kind, width: float = 360, tools: bool = True, points: int = 0) -> ScrollableGraphWidget:
    graph = ScrollableGraphWidget(kind, size=(dp(width), dp(220)), pos=(0, 0))
    if tools:
        for set_callback in (graph.set_series_picker_callback, graph.set_expand_callback, graph.set_fit_callback):
            set_callback(lambda *_a: None)
    if points:
        graph.load_static_data({key: [50.0] * points for key in graph.series_keys()})
    graph._draw()
    return graph


def _title_rects(graph) -> list[Rectangle]:
    """What goes from the drawing when the title does."""
    def drawn() -> list[Rectangle]:
        graph._draw()
        return [i for i in graph._gfx.children if isinstance(i, Rectangle)]

    title, graph.title = graph.title, ""
    others = {(i.pos, i.size) for i in drawn()}
    graph.title = title
    return [i for i in drawn() if (i.pos, i.size) not in others]


@pytest.mark.parametrize(("kind", "title"), [
    (METRICS, "Scores"), (BAND_POWER, "Band power"), (EEG_SIGNAL, "EEG signal"),
    (REBUILT_SIGNAL, "Signal rebuilt from bands")])
def test_a_graph_says_what_it_shows_the_same_at_any_zoom(kind, title):
    graph = _graph(kind, points=2400)
    assert graph.title == title
    graph.set_zoom_seconds(600)
    graph.set_fitted(True)
    assert graph.title == title


@pytest.mark.parametrize("scale", [1.0, LARGEST])
@pytest.mark.parametrize("kind", [METRICS, BAND_POWER, EEG_SIGNAL, REBUILT_SIGNAL])
def test_the_title_fits_between_the_tools_of_a_narrow_phone(kind, scale):
    F.set_scale(scale)
    graph = _graph(kind, width=340)
    [rect] = _title_rects(graph)
    left, right = graph._series_icon_rect(), graph._fit_icon_rect()
    (x, y), (w, h) = rect.pos, rect.size
    assert x >= left[0] + left[2] and x + w <= right[0]
    assert y >= graph.top - S.TOUCH - 0.5 and y + h <= graph.top + 0.5


def test_a_graph_too_small_to_draw_keeps_no_title():
    graph = _graph(METRICS)
    graph.size = (5, 5)
    graph._draw()
    assert _title_rects(graph) == []


def test_a_graph_with_no_tools_has_no_strip_to_say_it_in():
    assert _title_rects(_graph(METRICS, tools=False)) == []


def test_the_title_is_as_large_as_fits_its_strip():
    graph = _graph(METRICS, width=900)
    whole = graph._make_text_texture(graph.title, size=_TITLE_SIZES[0])
    assert _title_rects(graph)[0].size[1] == whole.height
    F.set_scale(LARGEST)
    assert _title_rects(_graph(REBUILT_SIGNAL, width=320))[0].size[1] <= S.TOUCH
    assert _title_rects(_graph(REBUILT_SIGNAL, width=230)) == []  # no size fits: none rather than one over the plot
