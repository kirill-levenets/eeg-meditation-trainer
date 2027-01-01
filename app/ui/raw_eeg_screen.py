import math
import time as _time
from collections import OrderedDict, deque
from collections.abc import Iterable, Mapping

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import (
    Color,
    InstructionGroup,
    Line,
    Mesh,
    Rectangle,
)
from kivy.metrics import dp
from kivy.uix.widget import Widget

from app.config import APP
from app.metrics.series_names import prettified
from app.session.manager import elapsed_clock
from app.session.scoring import extend_steps
from app.ui import render_stats
from app.ui.graph_gestures import GraphGestures
from app.ui.graph_glyphs import GraphGlyphs
from app.ui.graph_kinds import GraphKind
from app.ui.graph_runs import RunExtremes, run_indices
from app.ui.graph_scale import CentredAxis, LinearAxis, LogAxis
from app.ui.hooks import Hook
from app.ui.line_colours import GRADIENT_TOP, LINE_COLOURS, MONO, gradient_texture
from app.ui.theme import TEXT_FLOOR, F, stroke, with_contrast
from app.ui.theme import C as TC

# Labels by (text, font_size), white: each is drawn in its colour (_paint_text). The CoreLabel is kept since it
# re-renders its texture after a GL context loss.
_LABEL_CACHE: "OrderedDict[tuple, CoreLabel]" = OrderedDict()
_LABEL_CACHE_MAX = 512

# X grid steps (s); the smallest that keeps time labels _MIN_X_LABEL_GAP_DP apart is used.
_X_GRID_STEPS_S = (10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200)
_X_FINE_STEPS_S = (1, 2, 5, *_X_GRID_STEPS_S)  # ... on a graph with no clock, whose window is seconds
_MIN_X_LABEL_GAP_DP = 70
# A demo session's graphs say so across the plot, behind everything: as strong as still leaves the lines in the theme's
# colours, drawn at TEXT_FLOOR on the graph, WCAG's 3:1 for graphics over it. A gradient has no more than 3:1 to begin
# with, so a demo's is made for the word's colour (_gradient_ground).
_DEMO = "DEMO"
_DEMO_CONTRAST = TEXT_FLOOR / 3
_DEMO_SHARE = (0.7, 0.5)  # of the plot's width and height, whichever is reached first
_THRESHOLD_PX = 1.5  # dp, the threshold line's thickness: over a grid line's, under a score line's at its default
# New data waits its last redraw's cost / _REDRAW_BUDGET once a redraw takes _SLOW_REDRAW_S (graphs.md, item 6).
_REDRAW_BUDGET = 0.1
_SLOW_REDRAW_S = 0.025


def _free_label_y(y: float, taken: list[float], low: float, high: float) -> float:
    """The nearest place to `y` for a line-end label, upward first, clear of `taken` and within [low, high]."""
    step = dp(12)
    for k in range(0, 64):
        for cand in ((y,) if k == 0 else (y + k * step, y - k * step)):
            if low <= cand <= high and all(abs(cand - t) >= step for t in taken):
                return cand
    return min(max(y, low), high)


def _x_grid_step(graph_w: float, visible_seconds: float, steps: tuple[int, ...] = _X_GRID_STEPS_S) -> float:
    px_per_s = graph_w / max(visible_seconds, 1e-9)
    return next((s for s in steps if s * px_per_s >= dp(_MIN_X_LABEL_GAP_DP)), steps[-1])


# Kivy caps a Mesh at 65535 indices (GLES2, enforced on Android): 6 per quad, so 10922 quads (43688 vertices).
_MESH_MAX_QUADS = 65535 // 6


class ScrollableGraphWidget(GraphGestures, GraphGlyphs, Widget):
    """Scrollable real-time graph with a 5-minute data buffer.

    Features: Y-axis scale numbers, horizontal grid lines, realtime value
    labels at line endpoints, X-axis timestamps. Text rendered via CoreLabel
    textures on canvas.
    """

    on_series_change = Hook()  # a series shown, hidden or renamed: the owner's legend follows
    on_tap = Hook()  # a tap on the plot, not on a glyph (the marker on Android)

    def __init__(self, kind: GraphKind, graph_id: str = "", max_points: int = 0, **kwargs) -> None:
        """`graph_id` keys the graph's saved series selection (graph_series_<id>); `max_points` caps its data (0:
        GRAPH_POINTS_MAX)."""
        super().__init__(**kwargs)
        self._colors: Mapping[str, tuple] = kind.colors
        self._scales: Mapping[str, float] = kind.scales
        self._graph_id: str = graph_id
        self._names: dict[str, str] = dict(kind.names)  # its own: a rename never reaches another graph
        self._bipolar: bool = kind.bipolar
        self._log: bool = kind.log
        self._clock: bool = kind.clock
        self.line_sets = kind.line_sets
        self._markers: list[int] = []
        self._joins: list[int] = []  # where a set's next session starts: a dashed vertical line
        self._demo: bool = False
        self._drawing_enabled: bool = True
        self._line_width: float = 1.2
        max_points = max_points if max_points > 0 else APP.GRAPH_POINTS_MAX
        self._data: dict[str, deque] = {key: deque(maxlen=max_points) for key in kind.colors}
        self._visible: dict[str, bool] = {key: key in kind.shown if kind.shown else True for key in kind.colors}
        self.first_shown = frozenset(self.visible_keys())  # the lines it starts with, till a profile picks its own
        self._program_keys: frozenset[str] = frozenset()  # a program's set shown: never saved as the selection
        self._appended: dict[str, int] = dict.fromkeys(kind.colors, 0)  # samples ever added: a run's absolute position
        self._run_extremes: dict[str, RunExtremes] = {}
        self._gradient_steps: list[tuple[int, str]] = []  # (first point, series): drawn from there in LINE_COLOURS
        self._show_value_labels: bool = True  # the line-end values and the y scale's numbers
        self._show_timestamps: bool = kind.clock
        self._init_viewport(kind, max_points)
        self._init_gestures()
        self._threshold_value: float | None = None
        self._threshold_steps: list[tuple[int, float]] | None = None
        # Reference line: a thin grey horizontal line at a fixed value. Used on the metrics graph to mark level 100, the
        # per-metric maximum.
        self._reference_value: float | None = None
        self._start_wall_time: float | None = None
        self._init_glyphs()
        self.title: str = kind.shows
        self._pads: tuple[float, float, float, float] = (dp(30), dp(30), dp(20), dp(6))  # left, right, bottom, top
        self._pads_floor: tuple[float, float, float, float] | None = None  # the widest since the data was (re)loaded
        self._fit_restore: tuple[int, int] | None = None  # while the whole data is shown: (width, scroll) to go back to
        self._redraw_cost: float = 0.0  # the last redraw's duration and end (perf_counter): the data redraw budget
        self._redraw_end: float = 0.0
        self._deferred_redraw = None  # the one pending Clock event of a data redraw waiting for its budget
        self._gfx: InstructionGroup = InstructionGroup()
        self.canvas.add(self._gfx)
        self.bind(size=self._redraw, pos=self._redraw)
        TC.add_listener(self._redraw)
        F.add_listener(self._on_text_size)
        LINE_COLOURS.add_listener(self._on_line_colours)
        # Bind Window scroll for zoom (bypasses ScrollView interception)
        Window.bind(on_mouse_down=self._on_window_mouse_down)

    def _init_viewport(self, kind: GraphKind, max_points: int) -> None:
        """What it shows of its data: `kind.viewport_seconds` at first, zoomed between 2 s and all `max_points`,
        scrolled back from the newest point."""
        self._sample_rate: float = kind.sample_rate if kind.sample_rate > 0 else (1.0 / APP.UPDATE_FREQUENCY)
        self._viewport_points: int = int(kind.viewport_seconds * self._sample_rate)
        self._default_viewport: int = self._viewport_points
        self._min_viewport: int = max(4, int(self._sample_rate * 2))  # min 2 seconds
        self._max_viewport: int = max_points  # max = full buffer
        self._zoom_factor: float = 1.3  # each step zooms by 30%
        self._scroll_offset: int = 0
        self._total_points: int = 0
        self._sync_group: list["ScrollableGraphWidget"] = []  # linked graphs zoom together

    def set_threshold(self, value: float | None) -> None:
        """Set a horizontal threshold line."""
        self._threshold_value = value
        self._redraw()

    def set_threshold_steps(self, steps) -> None:
        """Piecewise threshold [(start_tick, value), ...] (sorted by tick).

        Pass None to clear and fall back to the single-value threshold.
        """
        self._threshold_steps = list(steps) if steps else None
        self._redraw()

    @property
    def threshold_steps(self) -> list[tuple[int, float]] | None:
        """The threshold line's steps, or None when it is one value."""
        return list(self._threshold_steps) if self._threshold_steps else None

    @property
    def threshold_place(self) -> tuple[float, float, float, float] | None:
        """Where the threshold in force is drawn, (x, y, width, 0) in the widget's own coordinates; None with none, and
        before a session's second point, where its line starts: short at first, at the right."""
        rect = self._plot_rect()
        axis = self._y_axis({})
        runs = self._threshold_runs(rect, axis, *self._visible_slices()[:2]) if self._total_points and min(rect[2:]) >= 10 else []
        return (runs[-1][0], runs[-1][2], runs[-1][1] - runs[-1][0], 0.0) if runs else None

    def set_demo(self, demo: bool) -> None:
        """What it shows is a demo session's: DEMO across the plot."""
        if demo != self._demo:
            self._demo = demo
            self._redraw()

    def set_reference_line(self, value: float | None) -> None:
        """Set the grey horizontal reference line at `value` (graph units); None clears it."""
        self._reference_value = value
        self._redraw()

    def _on_line_colours(self) -> None:
        if self._gradient_steps:
            self._redraw()

    def set_gradient_series(self, key: str | None) -> None:
        """Draw `key` coloured by its value in the profile's line colours (LINE_COLOURS) over the whole graph; a key that
        is no series of this graph (None, a program session's "program") colours none."""
        self.set_gradient_steps([(0, key)] if key in self._data else None)

    def set_gradient_steps(self, steps) -> None:
        """[(first point, series), ...]: each series in the gradient from its point to the next step's, the series each
        point was scored on (a program's segment by segment), so a later step recolours none drawn before it."""
        steps = [(start, key) for start, key in steps] if steps else []
        if steps != self._gradient_steps:
            self._gradient_steps = steps
            self._redraw()

    @property
    def gradient_steps(self) -> list[tuple[int, str]]:
        return list(self._gradient_steps)


    def set_capacity(self, points: int) -> None:
        """Hold up to `points` points, the data kept (its newest, if it had more); zoomed out, all of them show."""
        if points != self._max_viewport:
            self._data = {key: deque(d, maxlen=points) for key, d in self._data.items()}
            self._max_viewport = points
            self._viewport_points = min(self._viewport_points, points)
            self._total_points = min(self._total_points, points)

    def set_joins(self, joins: list[int]) -> None:
        """Where a set's sessions meet (indices into the data): a dashed vertical line at each."""
        self._joins = list(joins)
        self._redraw()

    @property
    def total_points(self) -> int:
        return self._total_points

    @property
    def viewport_points(self) -> int:
        return self._viewport_points

    @property
    def max_scroll(self) -> int:
        return max(0, self._total_points - self._viewport_points)

    def set_line_width(self, width: float) -> None:
        self._line_width = max(0.5, min(width, 5.0))
        self._redraw()

    @property
    def program_keys(self) -> frozenset[str]:
        return self._program_keys

    def set_program_lines(self, keys: Iterable[str] = ()) -> None:
        """Mark the set shown as a program's; none: the profile's own selection."""
        self._program_keys = frozenset(keys)

    def set_visible(self, metric: str, visible: bool) -> None:
        if metric in self._visible and self._visible[metric] != visible:  # each change redraws the graph and legend
            self._visible[metric] = visible
            self._redraw()
            self.on_series_change()

    def is_visible(self, metric: str) -> bool:
        return self._visible.get(metric, False)

    def visible_keys(self) -> list[str]:
        return [k for k, v in self._visible.items() if v]

    def series_keys(self) -> list[str]:
        """All series this graph can plot (the catalog set at construction)."""
        return list(self._data.keys())

    @property
    def graph_id(self) -> str:
        return self._graph_id

    def series_name(self, key: str) -> str:
        """Friendly label for a series — explicit `names` map, else prettified key."""
        return self._names.get(key) or prettified(key)

    def set_series_name(self, key: str, name: str) -> None:
        """Override a series' friendly label at runtime (custom-formula renames)."""
        if self.series_name(key) == name:  # as set_visible: only a change redraws the graph and its legend
            return
        self._names[key] = name
        self._redraw()
        self.on_series_change()

    def series_color(self, key: str) -> tuple:
        return TC.resolve(self._colors.get(key, (1, 1, 1, 1)))

    def set_scroll_offset(self, offset: int) -> None:
        self._scroll_offset = max(0, min(offset, self.max_scroll))
        self._redraw()

    def set_start_wall_time(self, epoch: float | None) -> None:
        """Set the session start wall-clock time (epoch seconds) for real-time labels."""
        self._start_wall_time = epoch
        self._redraw()

    def add_point(self, values: dict[str, float], threshold: float | None = None, scored: str | None = None) -> None:
        """Append one point; `threshold` is the one in force at it, and a change steps the threshold line there; `scored`
        is the series it was scored on, drawn in the gradient from there."""
        for key in self._data:
            val = values.get(key, 0.0)
            self._data[key].append(val)
            self._appended[key] += 1
        first_key = next(iter(self._data))
        self._total_points = len(self._data[first_key])
        if threshold is not None:
            steps = self._threshold_steps or []
            extend_steps(steps, self._total_points - 1, threshold)
            self._threshold_steps = steps
        if scored is not None:
            extend_steps(self._gradient_steps, self._total_points - 1, scored)
        self._follow_fit()
        self._redraw_for_data()

    def add_points_batch(self, key: str, values: list[float]) -> None:
        """Add multiple points for a single series without per-point redraw."""
        if key not in self._data:
            return
        for val in values:
            self._data[key].append(val)
        self._appended[key] += len(values)
        first_key = next(iter(self._data))
        self._total_points = len(self._data[first_key])
        self._follow_fit()
        self._redraw_for_data()

    def load_static_data(self, series: dict[str, list[float]], new_session: bool = True,
                         markers: list[int] | None = None) -> None:
        """Load pre-recorded data for static display (e.g. diary preview), with its markers (indices into it); a live
        session's reload is the same one."""
        for key in self._data:
            d = self._data[key]
            d.clear()
            # extend() is a C-level bulk copy; a Python `for v: append(v)` loop
            # over 30k raw-EEG samples used to take ~1.5 s on Android and
            # contributed to a post-resume ANR after a screen-lock session.
            d.extend(series.get(key, []))
            self._appended[key] = len(series.get(key, []))
        self._run_extremes.clear()
        first_key = next(iter(self._data))
        self._total_points = len(self._data[first_key])
        self._scroll_offset = 0
        self._markers = list(markers or [])
        if new_session:
            self._new_data()
        else:
            self._follow_fit()
        self._redraw()

    def _make_text_texture(self, text: str, size: float = 10, icon: bool = False, wrap_at: int | None = None,
                           bold: bool = False):
        """Render text to a white texture for canvas drawing; `size` in dp at the normal text size, an icon's at any;
        wrapped at `wrap_at` px."""
        font_size = F.glyph(size) if icon else F.px(size)
        key = (text, font_size, wrap_at, bold)
        cl = _LABEL_CACHE.get(key)
        if cl is None:
            cl = CoreLabel(text=text, font_size=font_size, text_size=(wrap_at, None), bold=bold,
                           **({"font_name": "Icons"} if icon else {}))
            cl.refresh()
            _LABEL_CACHE[key] = cl
            if len(_LABEL_CACHE) > _LABEL_CACHE_MAX:
                _LABEL_CACHE.popitem(last=False)
        else:
            _LABEL_CACHE.move_to_end(key)
        return cl.texture

    def _paint_text(self, colour) -> None:
        """The colour the next text is drawn in: `colour`, or as near it as reads on the graph (ui-design.md, rule 2)."""
        self._gfx.add(Color(*with_contrast(colour, TC.resolve(TC.GRAPH_BG), TEXT_FLOOR), 1))

    def set_drawing_enabled(self, enabled: bool) -> None:
        """Owners that detach a graph pause its drawing; data still accrues and is drawn once it is shown again."""
        self._drawing_enabled = enabled
        if enabled:
            self._redraw()

    def _redraw_for_data(self) -> None:
        """New points: redraw now, or once the last redraw's cost fits the budget (one deferred redraw at most)."""
        if self._redraw_cost < _SLOW_REDRAW_S:
            self._redraw()
            return
        wait = self._redraw_end + self._redraw_cost / _REDRAW_BUDGET - _time.perf_counter()
        if wait <= 0:
            self._redraw()
        elif self._deferred_redraw is None:
            self._deferred_redraw = Clock.schedule_once(self._redraw, wait)

    def _redraw(self, *args) -> None:
        if self._deferred_redraw is not None:  # this redraw shows the data the deferred one waited to draw
            self._deferred_redraw.cancel()
            self._deferred_redraw = None
        if not self._drawing_enabled:
            return
        t0 = _time.perf_counter()
        try:
            self._draw()
        finally:
            self._redraw_end = _time.perf_counter()
            self._redraw_cost = self._redraw_end - t0
            render_stats.STATS.record_redraw(self._graph_id, self._redraw_cost)

    def _draw(self) -> None:
        self._gfx.clear()
        if self.width < 10 or self.height < 10:
            return
        start_idx, end_idx, slices = self._visible_slices()
        axis = self._y_axis(slices)
        pads = self._label_pads(axis, slices)
        if self._pads_floor is not None:  # margins only grow: a label gaining a digit must not shift the plot back
            pads = (*(max(a, b) for a, b in zip(pads[:3], self._pads_floor[:3], strict=True)), pads[3])
        self._pads = self._pads_floor = pads
        rect = self._plot_rect()
        if rect[2] < 10 or rect[3] < 10:
            return
        # Background
        self._gfx.add(Color(*TC.GRAPH_BG))
        self._gfx.add(Rectangle(pos=(self.x, self.y), size=(self.width, self.height)))
        if self._demo:
            self._draw_demo(rect)
        self._draw_y_axis(rect, axis)
        # Border
        self._gfx.add(Color(*TC.GRAPH_BORDER))
        self._gfx.add(Line(rectangle=rect, width=1))
        threshold = self._threshold_runs(rect, axis, start_idx, end_idx)
        self._draw_threshold(rect, axis, threshold)
        taken = self._draw_threshold_value(rect, threshold)
        if end_idx > start_idx:
            if self._clock:
                self._draw_x_axis(rect, start_idx, end_idx)
            else:
                self._draw_seconds(rect)
            self._draw_lines(rect, axis, start_idx, slices, taken)
            self._draw_past_thresholds(threshold)
            self._draw_markers(rect, start_idx, end_idx)
            self._draw_joins(rect, start_idx, end_idx)
        self._draw_glyphs()
        self._draw_title()

    def _draw_demo(self, rect: tuple[float, float, float, float]) -> None:
        """DEMO in the middle of the plot, as big as its shares of it allow at any text size."""
        graph_x, graph_y, graph_w, graph_h = rect
        tex = self._make_text_texture(_DEMO, size=64, bold=True)
        scale = min(graph_w * _DEMO_SHARE[0] / tex.width, graph_h * _DEMO_SHARE[1] / tex.height)
        w, h = tex.width * scale, tex.height * scale
        self._gfx.add(Color(*self._demo_colour(), 1))
        self._gfx.add(Rectangle(texture=tex, pos=(graph_x + (graph_w - w) / 2, graph_y + (graph_h - h) / 2), size=(w, h)))

    @staticmethod
    def _demo_colour() -> tuple[float, float, float]:
        """DEMO's, in the grid's hue: the background's own, darker, would be a vivid green in Light Green."""
        return tuple(with_contrast(TC.resolve(TC.GRAPH_GRID), TC.resolve(TC.GRAPH_BG), _DEMO_CONTRAST))

    def _gradient_ground(self) -> tuple:
        """What a gradient must read on: the graph, and in a demo the word, the nearer of the two to its colours."""
        return self._demo_colour() if self._demo else tuple(TC.GRAPH_BG)

    def _visible_slices(self) -> tuple[int, int, dict[str, list[float]]]:
        """The visible window's start and end sample and each shown series' samples in it."""
        end_idx = self._total_points - self._scroll_offset
        start_idx = max(0, end_idx - self._viewport_points)
        slices = {key: list(data)[start_idx:end_idx] for key, data in self._data.items()
                  if self._visible.get(key, True)}
        return start_idx, end_idx, slices

    def _y_axis(self, slices: dict[str, list[float]]) -> LinearAxis:
        """The y axis: the series' fixed scales, centred on zero or from it, or powers of ten that hold
        what shows."""
        if self._log:
            return LogAxis([max(values) for values in slices.values() if values])
        top = max(100.0, *(self._scales.get(key, 100.0) for key in self._data))
        return CentredAxis(top) if self._bipolar else LinearAxis(top)

    def _draw_y_axis(self, rect: tuple[float, float, float, float], axis: LinearAxis) -> None:
        """The horizontal grid lines and their value labels."""
        graph_x, graph_y, graph_w, graph_h = rect
        for value in axis.grid():
            y_pos = graph_y + graph_h * axis.height(value)
            self._gfx.add(Color(*TC.GRAPH_GRID))
            self._gfx.add(Line(points=[graph_x, y_pos, graph_x + graph_w, y_pos], width=0.5))
            if self._show_value_labels:
                tex = self._make_text_texture(axis.text(value), size=8)
                self._paint_text(TC.TEXT_SECONDARY)
                self._gfx.add(Rectangle(texture=tex, pos=(graph_x - tex.width - dp(4), y_pos - tex.height / 2),
                                        size=tex.size))

    def _threshold_runs(self, rect: tuple[float, float, float, float], axis: LinearAxis, start_idx: int,
                        end_idx: int) -> list[tuple[float, float, float, float]]:
        """(left, right, y, value) of each of the threshold's visible runs, in order: a run per step over its ticks, or
        one across the plot; on the plot's floor and ceiling, as its values are."""
        graph_x, graph_y, graph_w, graph_h = rect
        if self._bipolar or self._log:
            return []

        def y_of(value: float) -> float:
            return graph_y + axis.height(value) * graph_h

        if not self._threshold_steps:
            value = self._threshold_value
            return [] if value is None else [(graph_x, graph_x + graph_w, y_of(value), value)]
        n = max(end_idx - start_idx, 0)
        vp = max(self._viewport_points, n)

        def x_of(tick: float) -> float:
            x = graph_x + ((vp - n + tick - start_idx) / max(vp - 1, 1)) * graph_w
            return min(max(x, graph_x), graph_x + graph_w)

        ends = [tick for tick, _value in self._threshold_steps[1:]] + [end_idx]
        runs = [(x_of(max(tick, start_idx)), x_of(min(end, end_idx)), y_of(value), value)
                for (tick, value), end in zip(self._threshold_steps, ends, strict=True)]
        return [run for run in runs if run[1] > run[0]]  # a step out of view is clipped to nothing

    def _draw_threshold(self, rect: tuple[float, float, float, float], axis: LinearAxis, runs: list) -> None:
        """The threshold's solid line, level by level, and the reference line over it."""
        graph_x, graph_y, graph_w, graph_h = rect
        self._gfx.add(Color(*TC.THRESHOLD_LINE))
        for left, right, y, _value in runs:
            self._gfx.add(Line(points=[left, y, right, y], cap="none", **stroke(dp(_THRESHOLD_PX))))

        # Reference line (solid, drawn after threshold so it's on top).
        # Used to mark level 100 on the metrics graph.
        if self._reference_value is not None and not self._bipolar:
            y_ref = graph_y + axis.height(self._reference_value) * graph_h
            grey = (0.6, 0.6, 0.6)
            self._gfx.add(Color(*with_contrast(grey, self._demo_colour()), 1) if self._demo else Color(*grey, 0.7))
            self._gfx.add(Line(
                points=[graph_x, y_ref, graph_x + graph_w, y_ref], width=1,
            ))

    def _draw_x_axis(self, rect: tuple[float, float, float, float], start_idx: int, end_idx: int) -> None:
        """The vertical grid lines with their elapsed and wall-clock time labels."""
        graph_x, graph_y, graph_w, graph_h = rect
        if self._show_timestamps:
            n_visible = end_idx - start_idx
            vp = max(self._viewport_points, n_visible)
            x_off = vp - n_visible

            t_start = start_idx / self._sample_rate
            t_end = end_idx / self._sample_rate
            grid_sec = _x_grid_step(graph_w, vp / self._sample_rate)
            # First grid line at nearest grid boundary >= t_start
            first_mark = math.ceil(t_start / grid_sec) * grid_sec
            if first_mark == 0.0:
                first_mark = grid_sec
            t_mark = first_mark
            while t_mark <= t_end:
                idx_in_data = t_mark * self._sample_rate - start_idx
                frac = (x_off + idx_in_data) / max(vp - 1, 1)
                if 0.0 <= frac <= 1.0:
                    x_pos = graph_x + frac * graph_w
                    # Vertical grid line
                    self._gfx.add(Color(*TC.GRAPH_GRID))
                    self._gfx.add(Line(points=[x_pos, graph_y, x_pos, graph_y + graph_h], width=0.5))
                    # Relative timestamp label
                    tex = self._make_text_texture(elapsed_clock(t_mark), size=8)
                    self._paint_text(TC.TEXT_SECONDARY)
                    self._gfx.add(Rectangle(
                        texture=tex,
                        pos=(x_pos - tex.width / 2, graph_y - tex.height - dp(2)),
                        size=tex.size,
                    ))
                    # Real wall-clock time label
                    if self._start_wall_time is not None:
                        wall = self._start_wall_time + t_mark
                        lt = _time.localtime(wall)
                        wall_str = f"{lt.tm_hour:02d}:{lt.tm_min:02d}:{lt.tm_sec:02d}"
                        tex2 = self._make_text_texture(wall_str, size=7)
                        self._paint_text(TC.TEXT_MUTED)
                        self._gfx.add(Rectangle(
                            texture=tex2,
                            pos=(x_pos - tex2.width / 2,
                                 graph_y - tex.height - tex2.height - dp(3)),
                            size=tex2.size,
                        ))
                t_mark += grid_sec

    def _draw_seconds(self, rect: tuple[float, float, float, float]) -> None:
        """The vertical grid lines of a graph with no clock, whole seconds back from its right edge."""
        graph_x, graph_y, graph_w, graph_h = rect
        window = self._viewport_points / self._sample_rate
        step = _x_grid_step(graph_w, window, _X_FINE_STEPS_S)
        self._gfx.add(Color(*TC.GRAPH_GRID))
        for k in range(1, math.ceil(window / step)):
            x_pos = graph_x + graph_w * (1 - k * step / window)
            self._gfx.add(Line(points=[x_pos, graph_y, x_pos, graph_y + graph_h], width=0.5))

    def _draw_lines(self, rect: tuple[float, float, float, float], axis: LinearAxis, start_idx: int,
                    slices: dict[str, list[float]], taken: list[float]) -> None:
        """Each series' line and its end value label, clear of those `taken`; the scored parts last, so no series hides
        them."""
        graph_x, graph_y, graph_w, graph_h = rect
        scored_parts: list[tuple[list[float], tuple]] = []
        colour_by_value = not (self._bipolar or self._log) and LINE_COLOURS.name != MONO
        for key, slice_data in slices.items():
            if len(slice_data) < 2:
                continue

            color = self.series_color(key)
            n = len(slice_data)
            vp = max(self._viewport_points, n)
            x_offset = vp - n
            span = max(vp - 1, 1)

            # (x, y) once per drawn point: a run's min and max once runs span part of the stroke, whatever the zoom.
            drawn = self._drawn_indices(key, slice_data, start_idx, span / graph_w)
            xy = [(graph_x + ((x_offset + i) / span) * graph_w, graph_y + height * graph_h)
                  for i, height in zip(drawn, axis.heights([slice_data[i] for i in drawn]))]

            for scored, part in _split_at_spans(drawn, xy, self._gradient_spans(key, start_idx, start_idx + n)):
                points = [coord for x, y in part for coord in (x, y)]
                if scored:
                    scored_parts.append((points, color))
                else:
                    self._add_polyline(points, color)

            if self._show_value_labels and slice_data:
                self._draw_end_label(rect, slice_data[-1], axis, color, taken)
        for points, color in scored_parts:
            if colour_by_value:
                self._add_gradient_line(points, graph_y, graph_h, axis.top)
            else:
                self._add_polyline(points, color)

    def _draw_end_label(self, rect: tuple[float, float, float, float], last_val: float, axis: LinearAxis,
                        color: tuple, taken: list[float]) -> None:
        """A line's latest value at the plot's right edge, in the nearest slot no other end label has taken."""
        graph_x, graph_y, graph_w, graph_h = rect
        last_y = _free_label_y(graph_y + axis.height(last_val) * graph_h, taken, graph_y, self.top - dp(6))
        taken.append(last_y)
        tex = self._make_text_texture(axis.text(last_val), size=9)
        self._paint_text(color)
        self._gfx.add(Rectangle(texture=tex, pos=(graph_x + graph_w + dp(3), last_y - tex.height / 2), size=tex.size))

    def _draw_markers(self, rect: tuple[float, float, float, float], start_idx: int, end_idx: int) -> None:
        """The session markers' vertical lines."""
        graph_y, graph_h = rect[1], rect[3]
        for x_pos in self._index_xs(rect, self._markers, start_idx, end_idx):
            self._gfx.add(Color(*TC.TEXT))
            self._gfx.add(Line(points=[x_pos, graph_y, x_pos, graph_y + graph_h], width=1.5))

    def _draw_joins(self, rect: tuple[float, float, float, float], start_idx: int, end_idx: int) -> None:
        """A dashed vertical line where each of a set's sessions starts, in the secondary text's colour, which reads on
        every theme's graph."""
        graph_y, graph_h = rect[1], rect[3]
        self._gfx.add(Color(*TC.TEXT_SECONDARY))
        for x_pos in self._index_xs(rect, self._joins, start_idx, end_idx):
            self._add_dashed_line(x_pos, graph_y, x_pos, graph_y + graph_h)

    def _index_xs(self, rect: tuple[float, float, float, float], indices: list[int], start_idx: int,
                  end_idx: int) -> list[float]:
        """The x of each of the data indices in the visible window."""
        graph_x, graph_w = rect[0], rect[2]
        n_visible = end_idx - start_idx
        vp = max(self._viewport_points, n_visible)
        x_off = vp - n_visible
        xs = []
        for index in indices:
            if start_idx <= index < end_idx:
                frac = (x_off + index - start_idx) / max(vp - 1, 1)
                if 0.0 <= frac <= 1.0:
                    xs.append(graph_x + frac * graph_w)
        return xs

    def _drawn_indices(self, key: str, values: list[float], start_idx: int, per_px: float) -> range | list[int]:
        """Indices into values to draw: every one, or each run's min and max and the series' two ends."""
        stroke = 2 * dp(self._line_width)  # Kivy Line width is the half-thickness
        return run_indices(values, per_px, stroke,
                           lambda: self._appended[key] - len(self._data[key]) + start_idx,  # values[0]'s index
                           lambda size: self._kept_runs(key, size))

    def _kept_runs(self, key: str, size: int) -> RunExtremes:
        kept = self._run_extremes.get(key)
        if kept is None or kept.size != size:  # one run size per series: a new zoom drops the last one's
            kept = self._run_extremes[key] = RunExtremes(size)
        return kept

    def _gradient_spans(self, key: str, first: int, end: int) -> list[tuple[int, int]]:
        """The [a, b) runs, counted from `first`, of the points first..end that `key` is drawn in the gradient."""
        steps = self._gradient_steps
        spans = []
        for j, (start, k) in enumerate(steps):
            stop = steps[j + 1][0] if j + 1 < len(steps) else end
            a, b = max(start, first), min(stop, end)
            if k == key and a < b:
                spans.append((a - first, b - first))
        return spans

    def _add_polyline(self, points: list[float], color) -> None:
        if color is None or len(points) < 4:
            return
        self._gfx.add(Color(*color))
        width = dp(self._line_width)
        max_coords = 1024  # 512 points × 2 coords each
        for start in range(0, max(len(points) - 2, 1), max_coords - 2):
            chunk = points[start:start + max_coords]
            if len(chunk) >= 4:
                self._gfx.add(Line(points=chunk, width=width))

    def _add_gradient_line(self, points: list[float], graph_y: float, graph_h: float, draw_scale: float) -> None:
        """Color by value in one Mesh (one draw call per frame): each vertex samples the gradient at its height."""
        hw = dp(self._line_width)  # Kivy Line width is the half-thickness of the stroke
        v_scale = (draw_scale / GRADIENT_TOP) / graph_h  # texture v (0 at value 0, 1 at GRADIENT_TOP) per pixel
        v_off = -graph_y * v_scale
        verts: list[float] = []
        ext = verts.extend
        n = len(points) // 2
        for i in range(n):
            x, y = points[2 * i], points[2 * i + 1]
            lo, hi = (y - hw) * v_scale + v_off, (y + hw) * v_scale + v_off
            # Square patch at the vertex: fills the notch two segment quads leave at a turn.
            ext((x - hw, y - hw, 0.5, lo, x + hw, y - hw, 0.5, lo, x + hw, y + hw, 0.5, hi, x - hw, y + hw, 0.5, hi))
            if i + 1 < n:
                x2, y2 = points[2 * i + 2], points[2 * i + 3]
                k = hw / (math.hypot(x2 - x, y2 - y) or 1.0)
                nx, ny = (y - y2) * k, (x2 - x) * k
                ext((x + nx, y + ny, 0.5, (y + ny) * v_scale + v_off, x2 + nx, y2 + ny, 0.5, (y2 + ny) * v_scale + v_off,
                     x2 - nx, y2 - ny, 0.5, (y2 - ny) * v_scale + v_off, x - nx, y - ny, 0.5, (y - ny) * v_scale + v_off))
        self._gfx.add(Color(1, 1, 1, 1))
        quads = len(verts) // 16
        for first in range(0, quads, _MESH_MAX_QUADS):
            count = min(_MESH_MAX_QUADS, quads - first)
            self._gfx.add(Mesh(
                vertices=verts[first * 16:(first + count) * 16],
                indices=[b + o for b in range(0, 4 * count, 4) for o in (0, 1, 2, 2, 3, 0)],
                mode="triangles",
                texture=gradient_texture(LINE_COLOURS.name, self._gradient_ground()),
            ))

    def _draw_threshold_value(self, rect: tuple[float, float, float, float], runs: list) -> list[float]:
        """The value in force at the plot's right edge, beside its line's end; returns where it is, which the lines' own
        values keep clear of."""
        if not runs or not self._show_value_labels:
            return []
        _left, _right, y, value = runs[-1]
        tex = self._make_text_texture(f"{value:.0f}", size=9)
        self._paint_text(TC.THRESHOLD_LINE)  # in its line's colour
        self._gfx.add(Rectangle(texture=tex, pos=(rect[0] + rect[2] + dp(3), y - tex.height / 2), size=tex.size))
        return [y]

    def _draw_past_thresholds(self, runs: list) -> None:
        """Each earlier step's value over its end, on a patch of the graph's own colour: the lines would cover it. A step
        narrower than its value shows none."""
        if not self._show_value_labels:
            return
        for left, right, y, value in runs[:-1]:
            tex = self._make_text_texture(f"{value:.0f}", size=9)
            if right - left < tex.width:
                continue
            above = y + dp(2)
            pos = (right - tex.width, above if above + tex.height <= self.top else y - dp(2) - tex.height)
            self._gfx.add(Color(*TC.GRAPH_BG))
            self._gfx.add(Rectangle(pos=pos, size=tex.size))
            self._paint_text(TC.THRESHOLD_LINE)
            self._gfx.add(Rectangle(texture=tex, pos=pos, size=tex.size))

    def _add_dashed_line(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """A dashed line from (x0, y0) to (x1, y1), 6 dp dashes 4 dp apart, in the colour already set."""
        self._gfx.add(Line(points=[x0, y0, x1, y1], width=1, dash_length=dp(6), dash_offset=dp(4)))

    @staticmethod
    def link_zoom(*graphs: "ScrollableGraphWidget") -> None:
        """Link graphs so zooming one zooms all. Each graph keeps its own
        sample rate but they share the same time-window duration."""
        group = list(graphs)
        for g in group:
            g._sync_group = [other for other in group if other is not g]
        if group:  # one window from the start: each graph's own default would differ until a zoom
            group[0]._set_viewport(group[0]._viewport_points)

    def _apply_viewport(self, points: int) -> None:
        self._viewport_points = max(self._min_viewport, min(points, self._max_viewport))
        self._scroll_offset = max(0, min(self._scroll_offset, self.max_scroll))

    def _set_viewport(self, points: int, _from_sync: bool = False) -> None:
        """Set viewport size (horizontal zoom), clamped to min/max; a zoom ends a fit."""
        self._fit_restore = None
        self._apply_viewport(points)
        self._redraw()
        # Propagate the requested window (each graph clamps it to its own limits: raw EEG holds a minute)
        if not _from_sync and self._sync_group:
            duration = points / self._sample_rate
            for other in self._sync_group:
                other_points = int(duration * other._sample_rate)
                other._set_viewport(other_points, _from_sync=True)

    @property
    def fitted(self) -> bool:
        return self._fit_restore is not None

    @property
    def zoom_points(self) -> int:
        """The zoom window, fitted or not: the one to save."""
        return self._fit_restore[0] if self._fit_restore is not None else self._viewport_points

    def toggle_fit(self) -> None:
        """Fit this graph and the ones linked with it, which keep one time scale, or send them all back to their windows."""
        group = [self, *self._sync_group]
        fitted = not any(g.fitted for g in group)
        for g in group:
            g.set_fitted(fitted)

    @property
    def zoom_seconds(self) -> float:
        return self.zoom_points / self._sample_rate

    def set_zoom_seconds(self, seconds: float) -> None:
        self._set_viewport(int(seconds * self._sample_rate))

    def _on_text_size(self) -> None:
        """Its labels changed size: the margins start from them, or a smaller text kept a larger one's."""
        self._pads_floor = None
        self._redraw()

    def _new_data(self) -> None:
        """Another session's data: the fit (if on) shows it whole and the margins start from its labels."""
        self._follow_fit(new_session=True)
        self._pads_floor = None

    def _follow_fit(self, new_session: bool = False) -> None:
        """While fitted, the window is all the data, at least the default window; back after another session lands at its end."""
        if self._fit_restore is None:
            return
        if new_session:
            self._fit_restore = (self._fit_restore[0], 0)
        self._apply_viewport(max(self._total_points, self._default_viewport))
        self._scroll_offset = 0

    def set_fitted(self, fitted: bool) -> None:
        """Show the whole of the data, or the window shown before it; the linked graphs keep their own."""
        if fitted:
            if self._fit_restore is None:
                self._fit_restore = (self._viewport_points, self._scroll_offset)
            self._follow_fit()
        elif self._fit_restore is not None:
            (width, offset), self._fit_restore = self._fit_restore, None
            self._apply_viewport(width)
            self._scroll_offset = max(0, min(offset, self.max_scroll))
        self._redraw()

    def _zoom_base(self) -> float:
        """The window a zoom starts from: while fitted, the group's widest fitted span, not this graph's own capped one."""
        fitted = [g for g in (self, *self._sync_group) if g.fitted]
        if not fitted:
            return self._viewport_points
        return max(g._viewport_points / g._sample_rate for g in fitted) * self._sample_rate

    def zoom_in(self) -> None:
        """Zoom in (show fewer points = more detail)."""
        self._set_viewport(int(self._zoom_base() / self._zoom_factor))

    def zoom_out(self) -> None:
        """Zoom out (show more points = wider view)."""
        self._set_viewport(int(self._zoom_base() * self._zoom_factor))

    def _plot_rect(self) -> tuple[float, float, float, float]:
        """The plot area (x, y, w, h): the widget less the margins its labels took at the last draw."""
        left, right, bottom, top = self._pads
        return self.x + left, self.y + bottom, self.width - left - right, self.height - bottom - top

    def _label_pads(self, axis: LinearAxis, slices: dict[str, list[float]]) -> tuple[float, float, float, float]:
        """(left, right, bottom, top): what the labels need — the axis, the line ends and threshold, the time rows."""
        gap = dp(4)
        if self._show_value_labels:
            axis_w = max(self._make_text_texture(axis.text(value), size=8).width for value in axis.grid())
            left = axis_w + gap + dp(2)
            ends = [self._make_text_texture(axis.text(v[-1]), size=9).width for v in slices.values() if v]
            if not (self._bipolar or self._log):
                targets = [value for _tick, value in self._threshold_steps or [(0, self._threshold_value)]]
                ends += [self._make_text_texture(f"{value:.0f}", size=9).width for value in targets if value is not None]
            right = max([axis_w, *ends]) + gap + dp(3)
            top = self._make_text_texture("0", size=8).height / 2 + dp(2)
        else:
            left = right = top = gap
        top = max(top, self._tools_height())
        bottom = gap
        if self._show_timestamps:  # a time mark at either edge centres its label on it: half of one past the plot
            half = self._make_text_texture("0:00:00", size=8).width / 2
            left, right = max(left, half), max(right, half)
            bottom += self._make_text_texture("0:00", size=8).height + dp(2)
            if self._start_wall_time is not None:
                bottom += self._make_text_texture("00:00:00", size=7).height + dp(1)
        return left, right, bottom, top

    def add_marker(self, index: int | None = None) -> None:
        """Add a marker at the given data point index (default: current end)."""
        idx = index if index is not None else max(0, self._total_points - 1)
        self._markers.append(idx)
        self._redraw()

    def clear_data(self) -> None:
        for key in self._data:
            self._data[key].clear()
            self._appended[key] = 0
        self._run_extremes.clear()
        self._total_points = 0
        self._scroll_offset = 0
        self._markers = []
        self._joins = []
        self._gradient_steps = []
        self._new_data()
        self._redraw()


def _split_at_spans(indices, xy: list[tuple[float, float]], spans: list[tuple[int, int]]) -> list[tuple[bool, list]]:
    """(in a span, points) runs of the drawn points; each run also takes the next one's first point, so the line is
    unbroken where its colouring changes."""
    if not spans:
        return [(False, xy)]
    runs: list[tuple[bool, list]] = []
    for i, point in zip(indices, xy):
        inside = any(a <= i < b for a, b in spans)
        if runs and runs[-1][0] == inside:
            runs[-1][1].append(point)
            continue
        if runs:
            runs[-1][1].append(point)
        runs.append((inside, [point]))
    return runs
