"""The session detail's parts on their own: the band section and the graphs wait for their data, show it as it arrives
and say when it won't come, each on its own; the stats rows reuse their labels; Share saves the notes first."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.config import APP
from app.eeg.band_spec import BAND_KEYS
from app.metrics.noise_detector import PowerLineDetector
from app.ui.detail_sections.bands import BandSection
from app.ui.detail_sections.graphs import DetailGraphs, _synthesize_waveform, detail_graph_data
from app.ui.detail_sections.stats import stats_rows
from app.ui.diary_screen import DiaryScreen
from app.ui.hooks import wire

TOTALS = {"delta": 4.0, "theta": 2.0, "alpha1": 1.0, "alpha2": 1.0, "beta1": 0.5, "beta2": 0.5, "gamma1": 0.2,
          "gamma2": 0.1}
ROWS = [{"shamatha_score": 40 + i, "alpha1_raw": 100.0, "marker": 0} for i in range(6)]


def _page() -> BoxLayout:
    return BoxLayout(orientation="vertical")


def _shown(bands: BandSection):
    return bands._holder.children[0]


def test_band_totals_that_arrived_stay_when_the_rest_fails():
    bands = BandSection(_page())
    bands.show_loading()
    assert _shown(bands) is bands._placeholder and bands._placeholder.text == "Loading…"
    bands.show_totals(TOTALS)
    bands.show_failed()  # the metric rows failed after the totals came
    assert _shown(bands) is bands.totals
    bands.show_loading()  # the next session
    bands.show_failed()
    assert _shown(bands) is bands._placeholder and bands._placeholder.text.startswith("Couldn't load")


def test_each_graph_tab_shows_its_graph_once_its_data_is_in():
    graphs = DetailGraphs(_page())
    graphs.show_loading("shamatha_score", demo=False)
    data = detail_graph_data(ROWS, {})
    graphs.fill("raw", data)  # the shown tab is Metrics: still waiting
    assert graphs._area.children == [graphs._placeholder] and graphs._placeholder.text == "Loading…"
    graphs._tabs.buttons["raw"].dispatch("on_release")  # a tap on Raw EEG
    assert graphs.tab == "raw" and graphs._area.children == [graphs.raw]
    assert graphs.fill_order() == ["raw", "metrics", "freq"]
    graphs._tabs.buttons["freq"].dispatch("on_release")
    graphs.show_failed()
    assert graphs._area.children == [graphs._placeholder] and graphs._placeholder.text.startswith("Couldn't load")
    graphs.show_tab("raw")
    assert graphs._area.children == [graphs.raw]  # what arrived is still shown


def test_the_rebuilt_signal_is_the_sessions_last_minute():
    ticks, kept = 200, int(60 / APP.UPDATE_FREQUENCY)
    silent = {f"{key}_raw": 0.0 for key in BAND_KEYS}
    rows = [{**silent, "alpha1_raw": 1e6 if i == ticks - kept else 0.0, "marker": i == ticks - kept}
            for i in range(ticks)]
    graphs = DetailGraphs(_page())
    graphs.fill("raw", detail_graph_data(rows, {}))
    signal = list(graphs.raw._data["eeg"])
    assert len(signal) == 60 * APP.RAW_RATE_HZ
    assert any(signal[:APP.RAW_PER_TICK]) and not any(signal[APP.RAW_PER_TICK:])  # it starts with its first kept tick
    assert graphs.raw._markers == [0]


def test_the_rebuilt_signal_waves_at_its_bands_frequency():
    rows = [{**{f"{key}_raw": 0.0 for key in BAND_KEYS}, "alpha1_raw": 1e6}] * 8
    signal, _start = _synthesize_waveform(rows)
    strength = {hz: PowerLineDetector.goertzel(signal, hz, APP.RAW_RATE_HZ) for hz in (4.5, 9.0, 18.0, 36.0)}
    assert max(strength, key=strength.get) == 9.0


def test_the_legend_marks_the_series_the_session_was_scored_on():
    graphs = DetailGraphs(_page())
    graphs.show_loading("shamatha_score", demo=False)
    graphs.fill("metrics", detail_graph_data(ROWS, {}))
    marked = [w.text for w in graphs._legend.children if "»" in w.text]
    assert len(marked) == 1 and graphs.metrics.series_name("shamatha_score") in marked[0]
    graphs.show_tab("freq")
    assert not [w for w in graphs._legend.children if "»" in w.text]  # band power is no score


def test_the_stats_rows_reuse_their_labels_and_size_the_grid():
    stats = stats_rows(_page())
    stats.show([("Duration", "10m"), ("Metric trained", "Shamatha"), ("Threshold", "50")])
    first = list(stats.rows)
    stats.show([("Duration", "5m"), ("Threshold used", "60")])
    assert stats.rows == first[:2] and [(t.text, v.text) for t, v in stats.rows] == [("Duration", "5m"),
                                                                                       ("Threshold used", "60")]
    assert len(stats.container.children) == 4
    assert stats.container.height == 2 * dp(20) + dp(4) + 2 * dp(4)  # two rows, the spacing between, the padding


def test_a_failed_load_tells_the_what_if_and_the_levels_too():
    detail = DiaryScreen()
    detail.show_session({"id": 1, "date_time": "2026-10-10T07:30:00", "duration": 600})
    assert detail.what_if.loading and detail.levels.loading
    detail.show_load_failed()
    assert not detail.what_if.loading and detail.what_if._message.text.startswith("Couldn't load")
    assert not detail.levels.loading and detail.levels._placeholder.text.startswith("Couldn't load")


def test_share_hands_on_the_session_shown_with_its_edited_notes_saved_first():
    detail = DiaryScreen()
    detail.show_session({"id": 7, "date_time": "2026-10-10T07:30:00", "duration": 600, "notes": ""})
    did = []
    wire(detail, on_save_notes=lambda sid, **fields: did.append((sid, fields)) or True,
         on_share_session=lambda sid: did.append(sid))
    detail.notes.notes_input.text = "quiet"
    next(w for w in detail.walk() if getattr(w, "text", "") == "Share session").dispatch("on_release")
    assert did == [(7, {"notes": "quiet"}), 7]
