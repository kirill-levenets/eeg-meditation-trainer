"""A graph's axes: where a value is drawn, the values its grid lines are at and how it writes one."""
import pytest
from kivy.graphics import Line
from kivy.metrics import dp

from app.ui.formatting import format_compact, format_window
from app.ui.graph_kinds import BAND_POWER, EEG_SIGNAL, METRICS, REBUILT_SIGNAL
from app.ui.graph_scale import LOG_FLOOR, CentredAxis, LinearAxis, LogAxis
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from tests._app import calls_of


def test_a_linear_axis_runs_from_zero_to_its_top_and_clamps():
    axis = LinearAxis(200.0)
    assert axis.heights([-5.0, 0.0, 50.0, 200.0, 900.0]) == [0.0, 0.0, 0.25, 1.0, 1.0]
    assert axis.grid() == [20.0 * i for i in range(11)] and axis.text(71.4) == "71"


def test_a_centred_axis_has_zero_in_its_middle():
    axis = CentredAxis(500.0)
    assert axis.heights([-900.0, -500.0, 0.0, 250.0, 900.0]) == [0.0, 0.0, 0.5, 0.75, 1.0]
    assert axis.grid() == [-500.0, -250.0, 0.0, 250.0, 500.0]


def test_on_a_log_axis_ten_times_the_power_is_the_same_step_up_anywhere():
    axis = LogAxis([5_000.0, 900_000.0])
    assert axis.top == 1_000_000.0 and axis.grid() == [1e3, 1e4, 1e5, 1e6]
    assert [axis.height(v) for v in axis.grid()] == pytest.approx([0, 1 / 3, 2 / 3, 1])
    assert axis.heights([0.0, -4.0, LOG_FLOOR / 2]) == [0.0, 0.0, 0.0]  # no logarithm, or under the floor


@pytest.mark.parametrize(("peaks", "floor", "top"), [
    ([], 1e3, 1e6), ([0.0], 1e3, 1e6), ([5e3], 1e3, 1e6), ([5e3, 1e6], 1e3, 1e6), ([5e3, 1.2e6], 1e3, 3e6),
    ([4e6], 1e3, 1e7), ([1.6e7], 1e3, 3e7), ([40.0, 700.0], 10.0, 1e4), ([0.0, 3.0, 2e4], 1.0, 3e4)])
def test_a_log_axis_holds_every_lines_peak_and_moves_seldom(peaks, floor, top):
    axis = LogAxis(peaks)
    assert (axis.floor, axis.top) == pytest.approx((floor, top))
    assert all(axis.height(peak) > 0 for peak in peaks if peak > 0) and axis.top >= max(peaks, default=0)
    assert axis.grid()[0] == axis.floor and axis.grid()[-1] <= axis.top


@pytest.mark.parametrize(("value", "text"), [(0, "0"), (950, "950"), (999.6, "1k"), (1000, "1k"), (4749, "4.7k"),
                                             (27377, "27k"), (945483, "945k"), (999_600, "1M"), (1_350_000, "1.4M"),
                                             (16_000_000, "16M")])
def test_a_power_reads_in_three_figures_at_most(value, text):
    assert format_compact(value) == text


@pytest.mark.parametrize(("seconds", "text"), [(1, "last 1 second"), (2, "last 2 seconds"), (60, "last minute"),
                                               (90, "last 90 seconds"), (120, "last 2 minutes"), (600, "last 10 minutes"),
                                               (3570, "last 1 h"), (5400, "last 1 h 30 min")])
def test_a_graphs_window_reads_as_a_length_of_time(seconds, text):
    assert format_window(seconds, last=True) == text


def test_a_window_scrolled_back_is_not_the_last():
    assert [format_window(s, last=False) for s in (2, 60, 600)] == ["2 seconds", "1 minute", "10 minutes"]


@pytest.mark.parametrize(("kind", "axis"), [(METRICS, LinearAxis), (EEG_SIGNAL, CentredAxis), (REBUILT_SIGNAL, CentredAxis),
                                            (BAND_POWER, LogAxis)])
def test_each_kind_of_graph_is_on_its_own_axis(kind, axis):
    graph = ScrollableGraphWidget(kind, size=(dp(360), dp(220)))
    graph.load_static_data({key: [50.0] * 100 for key in graph.series_keys()})
    assert type(graph._y_axis(graph._visible_slices()[2])) is axis


def test_a_log_axis_is_labelled_in_three_figures():
    assert [LogAxis([2_000_000.0]).text(v) for v in (1_000.0, 100_000.0)] == ["1k", "100k"]


def _verticals(graph) -> list[float]:
    """The x of each vertical grid line inside the plot, from its right edge, in seconds."""
    x, y, w, h = graph._plot_rect()
    seconds = graph._viewport_points / graph._sample_rate
    lines = [i.points for i in graph._gfx.children if isinstance(i, Line) and len(i.points) == 4]
    return sorted((x + w - p[0]) / w * seconds for p in lines if p[0] == p[2] and p[3] - p[1] == pytest.approx(h))


def test_a_graph_with_no_clock_has_a_grid_of_seconds_and_one_with_a_clock_its_times(monkeypatch):
    signal = ScrollableGraphWidget(EEG_SIGNAL, size=(dp(360), dp(220)))
    signal.load_static_data({"eeg": [50.0] * 512 * 10})
    for window in (2, 4):
        signal.set_zoom_seconds(window)
        signal._draw()
        steps = _verticals(signal)
        assert steps and all(b - a == pytest.approx(steps[0]) for a, b in zip(steps, steps[1:]))  # from the right edge on
        assert window / steps[0] == pytest.approx(round(window / steps[0]))
    times = {}
    for kind in (EEG_SIGNAL, METRICS):
        graph = ScrollableGraphWidget(kind, size=(dp(360), dp(220)))
        texts = calls_of(monkeypatch, graph, "_make_text_texture")
        graph.load_static_data({key: [50.0] * 1200 for key in graph.series_keys()})
        graph._draw()
        times[kind.shows] = [text for text, *_rest in texts if ":" in text]
    assert times["EEG signal"] == [] and times["Scores"]


def test_the_threshold_in_force_is_the_last_step_drawn():
    graph = ScrollableGraphWidget(METRICS, size=(dp(360), dp(220)))
    graph.load_static_data({key: [50.0] * 100 for key in graph.series_keys()})
    graph.set_threshold_steps([(0, 40), (50, 70)])
    x, y, w, h = graph._plot_rect()
    left, at, width, _none = graph.threshold_place
    assert at == pytest.approx(y + h * graph._y_axis({}).height(70))
    assert x < left and left + width == pytest.approx(x + w)
