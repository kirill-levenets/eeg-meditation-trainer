"""The live graphs' mirror: the markers a reload puts back where the live graphs put them, its raw buffer as big as the
raw graph's, and its buffers read and changed only under its lock."""
from collections import deque

from app.config import APP
from app.session.live_mirror import LiveMirror
from app.session.recorder import RecordedTick
from app.ui.live_session import LiveSessionScreen
from tests._app import FedSession, raw_sample, tick_metrics
from tests._noted_lock import NotedLock


def _marked_mirror(ticks: int, marked: set, waveform: int = 3) -> LiveMirror:
    mirror = LiveMirror()
    for i in range(ticks):
        raw = raw_sample(seed=float(i), with_waveform=False)
        if waveform:
            raw["raw_eeg_waveform"] = [float(i)] * waveform
        mirror.record(RecordedTick(tick_metrics(seed=float(i)), raw, {"score_target": 50, "score_key": "shamatha_score"},
                                   i in marked))
    return mirror


def _markers(screen) -> list:
    return [list(g._markers) for g in (screen.graphs.metrics, screen.graphs.band, screen.graphs.raw)]


def test_a_reload_keeps_the_markers_where_the_live_graphs_put_them():
    screen = LiveSessionScreen()
    screen.graphs.load_mirror(_marked_mirror(3, {1}).snapshot())
    assert _markers(screen) == [[1], [1], [5]]  # its tick, and its tick's last raw sample (3 per tick)


def test_a_full_buffer_shifts_the_markers_and_drops_the_ones_it_dropped(monkeypatch):
    monkeypatch.setattr(APP, "GRAPH_POINTS_MAX", 3)  # the metrics and bands keep the last 3 ticks
    screen = LiveSessionScreen()
    screen.graphs.load_mirror(_marked_mirror(5, {0, 3}, waveform=0).snapshot())
    assert _markers(screen) == [[1], [1], [255, 1023]]  # the raw buffer still holds every sample: 256 of no signal a tick


def test_a_full_raw_buffer_shifts_its_markers_and_drops_the_ones_it_dropped(monkeypatch):
    monkeypatch.setattr(APP, "RAW_WAVEFORM_MAX", 6)  # the raw graph and the mirror keep the last 6 samples
    screen = LiveSessionScreen()
    screen.graphs.load_mirror(_marked_mirror(5, {0, 3}).snapshot())  # 3 samples a tick: 15, the first 9 dropped
    assert _markers(screen)[2] == [2]  # tick 3's last sample, the 12th; tick 0's went with its sample


def test_a_cleared_mirror_forgets_its_markers():
    mirror = _marked_mirror(3, {1})
    mirror.clear()
    mirror.record(RecordedTick(tick_metrics(), raw_sample(), {"score_target": 50, "score_key": "shamatha_score"}, False))
    screen = LiveSessionScreen()
    screen.graphs.load_mirror(mirror.snapshot())
    assert _markers(screen) == [[], [], []]


def test_a_marked_tick_is_mirrored_with_its_marker(fresh_app, monkeypatch):
    fed = FedSession(fresh_app, monkeypatch)
    fresh_app._controls.mark()  # the Mark button
    fed.tick()
    fed.tick()
    assert fresh_app._shown.mirror.marks == [(0, 2)]  # the first tick, its third raw sample


def test_the_live_graphs_and_a_reload_put_a_marker_in_the_same_places(fresh_app, monkeypatch):
    app = fresh_app
    fed = FedSession(app, monkeypatch)
    for i in range(3):
        if i == 1:
            app._controls.mark()
        fed.tick(raw_sample(seed=float(i)), tick_metrics(seed=float(i)))
    reloaded = LiveSessionScreen()
    reloaded.graphs.load_mirror(app._shown.mirror.snapshot())
    assert _markers(app._live_screen) == _markers(reloaded) == [[1], [1], [5]]


def test_the_mirror_keeps_as_many_raw_samples_as_the_raw_graph():
    # A reload's raw marker indices count back from the mirror's buffer: it must hold what the graph holds.
    assert LiveMirror().waveform.maxlen == LiveSessionScreen().graphs.raw._data["eeg"].maxlen == 60 * APP.RAW_RATE_HZ


def _guarded(lock: NotedLock, base: type) -> type:
    """`base` that fails a read or change made while the mirror's lock is not held."""
    class Guarded(base):
        def __iter__(self):
            assert lock.held
            return super().__iter__()

        def append(self, item):
            assert lock.held
            super().append(item)

        def extend(self, items):
            assert lock.held
            super().extend(items)

        def clear(self):
            assert lock.held
            super().clear()
    return Guarded


def test_the_mirror_is_read_and_changed_only_under_its_lock():
    # So a reload's snapshot sees whole ticks: the counts it reads match the buffers it copies.
    mirror = LiveMirror()
    lock = mirror._lock = NotedLock()
    for name in ("metrics", "bands", "waveform"):
        setattr(mirror, name, _guarded(lock, deque)(maxlen=getattr(mirror, name).maxlen))
    mirror.marks = _guarded(lock, list)()
    mirror.record(RecordedTick({"shamatha_score": 1.0}, {"raw_eeg_waveform": [1.0, 2.0]},
                               {"score_target": 50, "score_key": "shamatha_score"}, True))
    mirror.snapshot()
    mirror.clear()
