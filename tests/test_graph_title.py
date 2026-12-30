"""What a graph says of itself, between its tools: what it shows and how much time of it, and under it the summary."""
import pytest
from kivy.graphics import Rectangle
from kivy.metrics import dp

from app.session.session_set import SessionSet
from app.ui.diary_screen import DiaryScreen
from app.ui.graph_glyphs import _TITLE_SIZES
from app.ui.graph_kinds import BAND_POWER, EEG_SIGNAL, METRICS, REBUILT_SIGNAL
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_labels import on_target_line
from app.ui.theme import TEXT_SIZES, F, S
from tests._app import calls_of

LARGEST = max(scale for scale, _name in TEXT_SIZES)
SUMMARY = "On target 1h 59m 59s (100%)"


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
    return [i for i in graph._title_gfx.children if isinstance(i, Rectangle)]


@pytest.mark.parametrize(("kind", "title"), [
    (METRICS, "Scores, last minute"), (BAND_POWER, "Band power, last minute"), (EEG_SIGNAL, "EEG signal, last 2 seconds"),
    (REBUILT_SIGNAL, "Signal rebuilt from bands, last 2 seconds")])
def test_a_graph_says_what_it_shows_and_how_much_time_of_it(kind, title):
    assert _graph(kind).title == title


def test_the_title_follows_the_zoom_the_scroll_and_the_fit():
    graph = _graph(METRICS, points=2400)  # 20 minutes
    graph.set_zoom_seconds(600)
    assert graph.title == "Scores, last 10 minutes"
    graph.set_scroll_offset(100)
    assert graph.title == "Scores, 10 minutes"
    graph.set_fitted(True)
    assert graph.title == "Scores, whole session"


def test_a_fitted_graph_that_dropped_its_oldest_points_doesnt_say_whole_session():
    graph = ScrollableGraphWidget(METRICS, max_points=2400, size=(dp(360), dp(220)))
    graph.load_static_data({"shamatha_score": [50.0] * 3000})
    graph.set_fitted(True)
    assert graph.title == "Scores, last 20 minutes"
    signal = _graph(EEG_SIGNAL, points=512 * 30)  # it keeps a minute: never the session
    signal.set_fitted(True)
    assert signal.title == "EEG signal, last 30 seconds"


@pytest.mark.parametrize("scale", [1.0, LARGEST])
@pytest.mark.parametrize("kind", [METRICS, BAND_POWER, EEG_SIGNAL, REBUILT_SIGNAL])
def test_the_title_and_summary_fit_between_the_tools_of_a_narrow_phone(kind, scale):
    F.set_scale(scale)
    graph = _graph(kind, width=340)
    if kind is METRICS:  # the one with a summary
        graph.set_summary(SUMMARY)
    rects = _title_rects(graph)
    assert len(rects) == (2 if kind is METRICS else 1)
    left, right = graph._series_icon_rect(), graph._fit_icon_rect()
    for rect in rects:
        (x, y), (w, h) = rect.pos, rect.size
        assert x >= left[0] + left[2] and x + w <= right[0]
        assert y >= graph.top - S.TOUCH - 0.5 and y + h <= graph.top + 0.5
    assert all(a.pos[1] >= b.pos[1] + b.size[1] - 0.5 for a, b in zip(rects, rects[1:]))  # the title over the summary


def test_a_fitted_set_says_so():
    graph = _graph(METRICS, points=600)
    graph.whole = "set"
    graph.set_fitted(True)
    assert graph.title == "Scores, whole set"


def test_a_sets_page_and_a_sessions_say_whose_whole_they_show():
    detail = DiaryScreen()
    detail.show_set(SessionSet(1, "", [{"id": 1, "duration": 60}, {"id": 2, "duration": 60}]))
    assert {graph.whole for graph in detail.graphs.all} == {"set"}
    detail.show_session({"id": 1, "duration": 60})
    assert {graph.whole for graph in detail.graphs.all} == {"session"}


def test_a_graph_too_small_to_draw_keeps_no_title():
    graph = _graph(METRICS)
    graph.size = (5, 5)
    graph._draw()
    assert _title_rects(graph) == []


def test_a_new_summary_redraws_the_title_alone(monkeypatch):
    graph = _graph(METRICS, points=100)
    redraws = calls_of(monkeypatch, graph, "_draw")
    graph.set_summary("On target 10s (20%)")
    assert len(_title_rects(graph)) == 2
    graph.set_summary("")
    assert len(_title_rects(graph)) == 1 and not redraws


def test_a_graph_with_no_tools_has_no_strip_to_say_it_in():
    assert _title_rects(_graph(METRICS, tools=False)) == []


def test_the_title_is_as_large_as_fits_its_strip():
    graph = _graph(METRICS, width=900)
    whole = graph._make_text_texture(graph.title, size=_TITLE_SIZES[0])
    assert _title_rects(graph)[0].size[1] == whole.height
    F.set_scale(LARGEST)
    assert _title_rects(_graph(REBUILT_SIGNAL, width=320))[0].size[1] <= S.TOUCH
    assert _title_rects(_graph(REBUILT_SIGNAL, width=230)) == []  # no size fits: none rather than one over the plot


@pytest.mark.parametrize(("on_target", "seconds", "line"), [
    (250, 750, "On target 4m 10s (33%)"), (0, 10, "On target 0s (0%)"), (0.5, 12, "On target 0s (0%)"), (10.4, 10, "On target 10s (100%)"), (0, 0.4, "")])
def test_the_live_summary_is_the_time_on_target_and_its_share(on_target, seconds, line):
    assert on_target_line(on_target, seconds) == line
