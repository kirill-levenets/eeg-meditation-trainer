"""The scored line's colours (#94): its own colour, or a gradient by value from 0 to 200 that stays readable on every
theme's graph background; each point is coloured on the series it was scored on, live, after a reload and in History;
each profile keeps its choice and a change reaches every graph at once."""

import json

import pytest
from kivy.core.window import Window
from kivy.graphics import Color, Line, Mesh

from app.metrics.formula_slots import session_formulas
from app.session.session_program import recorded_plan
from app.settings.registry import SettingsStore
from app.storage.database import DatabaseManager
from app.ui.detail_sections.graphs import detail_graph_data
from app.ui.diary_screen import DiaryScreen
from app.ui.graph_kinds import METRICS_COLORS, METRICS_SCALES, GraphKind
from app.ui.hooks import wire
from app.ui.line_colours import (
    DEFAULT,
    GRADIENT_TOP,
    LINE_COLOURS,
    MONO,
    OPTIONS,
    gradient_colour,
    gradient_rgb,
    gradient_texture,
)
from app.ui.live_session import LiveSessionScreen
from app.ui.raw_eeg_screen import ScrollableGraphWidget, _split_at_spans
from app.ui.settings_screen import SettingsScreen
from app.ui.startup import line_colours_setting
from app.ui.theme import THEMES, C, _contrast
from tests._app import on_window
from tests._graph import bare
from tests.test_settings_scroll import _fold, _frames, _shown

GRADIENTS = [name for name, _label in OPTIONS if name != MONO]
RAMP = [240.0 * i / 299 for i in range(300)]


@pytest.fixture(autouse=True)
def default_colours():
    saved = C.theme_name
    yield
    LINE_COLOURS.set(DEFAULT)
    C.set_theme(saved)


@pytest.fixture
def db(tmp_path):
    database = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield database
    database.close()


def _graph(values=RAMP) -> ScrollableGraphWidget:
    g = bare(ScrollableGraphWidget(GraphKind(colors=METRICS_COLORS, scales=METRICS_SCALES), graph_id="live_metrics",
                                   size_hint=(None, None), size=(600, 360)))
    for k in METRICS_COLORS:
        g._visible[k] = k == "shamatha_score"
    g.set_gradient_series("shamatha_score")
    g._set_viewport(len(values))
    for k in METRICS_COLORS:
        g._data[k].extend(values if k == "shamatha_score" else [0.0] * len(values))
    g._total_points = len(values)
    return g


def _meshes(g: ScrollableGraphWidget) -> list:
    g._draw()
    return [c for c in g._gfx.children if isinstance(c, Mesh)]


def test_mono_and_six_gradients_with_todays_blue_to_red_as_the_default():
    assert [name for name, _label in OPTIONS] == ["mono", "blue_red", "viridis", "plasma", "turbo", "red_green", "mirrored"]
    assert DEFAULT == "blue_red" and LINE_COLOURS.name == DEFAULT


def test_blue_to_red_runs_from_blue_to_red():
    low, high = gradient_rgb("blue_red", 0.0), gradient_rgb("blue_red", 1.0)
    assert low[2] > 0.9 and low[0] < 0.2 and high[0] > 0.9 and high[2] < 0.2


def test_mirrored_is_violet_at_both_ends_red_at_100_and_the_same_either_side_of_it():
    violet, red = gradient_rgb("mirrored", 0.0), gradient_rgb("mirrored", 0.5)
    assert violet == pytest.approx(gradient_rgb("mirrored", 1.0))
    assert violet[2] > 0.9 and violet[0] > violet[1] and red[0] > 0.9 and red[1] < 0.2 and red[2] < 0.2
    for x in (0.1, 0.25, 0.4):
        assert gradient_rgb("mirrored", 0.5 - x) == pytest.approx(gradient_rgb("mirrored", 0.5 + x))
    assert gradient_rgb("mirrored", 0.25) != pytest.approx(red)  # it moves through the rainbow on the way


def test_the_drawn_gradient_has_a_texel_at_100_where_mirrored_is_red():
    # The graphs and the swatch sample a texture; with an even texel count none sat at 100 and red came out orange.
    bg = tuple(THEMES["Dark Blue"]["GRAPH_BG"])
    pixels = gradient_texture("mirrored", bg).pixels
    texels = len(pixels) // 4
    middle = pixels[(texels // 2) * 4:(texels // 2) * 4 + 3]
    assert texels % 2 == 1
    assert tuple(c / 255 for c in middle) == pytest.approx(gradient_colour("mirrored", 0.5, bg[:3]), abs=1 / 255)


def test_the_options_sit_in_a_grid_of_three_mirrored_in_the_middle_cell_of_the_last_row():
    holder, screen = _shown(360, 640)
    try:
        _fold(screen, "Display").open()
        _frames()
        rows = screen.display._line_colour_rows
        assert [list(row.buttons()) for row in rows] == [["mono", "blue_red", "viridis"],
                                                        ["plasma", "turbo", "red_green"], ["mirrored"]]
        mirrored, turbo = rows[2].buttons()["mirrored"], rows[1].buttons()["turbo"]
        assert mirrored.text == "Mirrored" and mirrored.width == pytest.approx(turbo.width)
        assert mirrored.to_window(*mirrored.center)[0] == pytest.approx(turbo.to_window(*turbo.center)[0])
    finally:
        Window.remove_widget(holder)


def test_every_gradient_colour_reads_at_least_3_to_1_on_every_theme():
    for name in GRADIENTS:
        for theme in THEMES:
            bg = THEMES[theme]["GRAPH_BG"][:3]
            worst = min(_contrast(gradient_colour(name, i / 63, bg), bg) for i in range(64))
            assert worst >= 2.99, (name, theme, worst)


def test_a_colour_already_readable_is_left_as_published():
    bg = THEMES["Dark Blue"]["GRAPH_BG"][:3]
    assert gradient_colour("viridis", 0.5, bg) == pytest.approx(gradient_rgb("viridis", 0.5))


def test_the_gradient_spans_0_to_200():
    g = _graph()
    g.size = (600, 360)
    verts = _meshes(g)[0].vertices
    # (x, y, u, v) per vertex; v is where on the gradient a vertex samples: value / 200.
    assert GRADIENT_TOP == 200.0
    _x, graph_y, _w, graph_h = g._plot_rect()
    for i in range(0, len(verts), 4):
        value = (verts[i + 1] - graph_y) / graph_h * 200.0  # the metrics graph's axis is 0 to 200
        assert verts[i + 3] == pytest.approx(value / GRADIENT_TOP, abs=1e-6)


def test_mono_draws_the_scored_line_in_its_own_colour():
    g = _graph()
    LINE_COLOURS.set(MONO)
    assert _meshes(g) == []
    assert any(isinstance(c, Line) for c in g._gfx.children)


def _last_colour(children, rgba) -> int:
    return max(i for i, c in enumerate(children) if isinstance(c, Color) and tuple(c.rgba) == pytest.approx(tuple(rgba)))


@pytest.mark.parametrize("colours", [DEFAULT, MONO])
def test_the_scored_line_is_drawn_over_every_other_line(colours):
    """Shamatha is the meditation score itself, drawn first: shown together, Meditation must not hide the scored line."""
    g = _graph()
    g._visible["meditation_score"] = True
    g._data["meditation_score"].clear()
    g._data["meditation_score"].extend(RAMP)
    LINE_COLOURS.set(colours)
    g._draw()
    children = g._gfx.children
    other = _last_colour(children, g.series_color("meditation_score"))
    if colours == MONO:
        assert _last_colour(children, g.series_color("shamatha_score")) > other
    else:
        assert min(i for i, c in enumerate(children) if isinstance(c, Mesh)) > other


def test_every_scored_run_of_a_program_is_drawn_after_every_plain_line():
    g = _graph()
    lines = ("shamatha_score", "program_formula", "meditation_score")
    for key in lines[1:]:
        g._visible[key] = True
        g._data[key].clear()
        g._data[key].extend(RAMP)
    third = len(RAMP) // 3
    g.set_gradient_steps([(0, lines[0]), (third, lines[1]), (2 * third, lines[2])])
    g._draw()
    children = g._gfx.children
    meshes = [i for i, c in enumerate(children) if isinstance(c, Mesh)]
    assert len(meshes) == 3 and min(meshes) > max(_last_colour(children, g.series_color(k)) for k in lines)


def test_a_change_reaches_a_graph_already_drawn():
    g = _graph()
    g.size = (600, 360)
    assert _meshes(g)[0].texture is gradient_texture("blue_red", tuple(C.GRAPH_BG))
    with on_window(g):
        LINE_COLOURS.set("viridis")
        assert [c for c in g._gfx.children if isinstance(c, Mesh)][0].texture is gradient_texture("viridis",
                                                                                                   tuple(C.GRAPH_BG))


def test_a_theme_switch_makes_the_gradient_readable_on_the_new_background():
    g = _graph()
    g.size = (600, 360)
    C.set_theme("Light Cream")
    assert _meshes(g)[0].texture is gradient_texture(DEFAULT, tuple(C.GRAPH_BG))


def _tick(graph, scored: str) -> None:
    graph.add_point({"shamatha_score": 60, "custom_formula": 40}, threshold=50, scored=scored)


def test_each_point_keeps_the_colour_of_the_series_it_was_scored_on():
    """A program's next segment moves the legend's mark and colours the new series from there; nothing drawn before is
    recoloured (#113)."""
    screen = LiveSessionScreen()
    graph = screen.graphs.metrics
    for _ in range(3):
        _tick(graph, "shamatha_score")
    screen.set_training_series("custom_formula")
    assert graph.gradient_steps == [(0, "shamatha_score")]
    for _ in range(2):
        _tick(graph, "custom_formula")
    assert graph.gradient_steps == [(0, "shamatha_score"), (3, "custom_formula")]
    assert graph._gradient_spans("shamatha_score", 0, 5) == [(0, 3)]
    assert graph._gradient_spans("custom_formula", 0, 5) == [(3, 5)]
    graph.clear_data()  # the next session starts uncoloured
    assert graph.gradient_steps == []


def test_a_line_coloured_part_of_the_way_is_drawn_unbroken_in_two_runs():
    runs = _split_at_spans(range(6), [(i, i) for i in range(6)], [(2, 4)])
    assert runs == [(False, [(0, 0), (1, 1), (2, 2)]), (True, [(2, 2), (3, 3), (4, 4)]), (False, [(4, 4), (5, 5)])]
    assert _split_at_spans(range(3), [(0, 0), (1, 1), (2, 2)], []) == [(False, [(0, 0), (1, 1), (2, 2)])]


def test_a_segment_boundary_splits_the_two_lines_colouring_where_it_was_crossed():
    g = _graph()
    g._visible["custom_formula"] = True
    g._data["custom_formula"].clear()
    g._data["custom_formula"].extend(RAMP)
    g.set_gradient_steps([(0, "shamatha_score"), (150, "custom_formula")])
    meshes = _meshes(g)
    assert len(meshes) == 2  # each series in the gradient over its own segment
    x_mid = g.x + g.width / 2  # the boundary, half way along the 300 points shown
    spans = sorted((min(m.vertices[0::4]), max(m.vertices[0::4])) for m in meshes)
    assert spans[0][1] < x_mid + 5 and spans[1][0] > x_mid - 5  # one before the boundary, one after


def test_history_colours_the_metric_a_session_was_scored_on():
    detail = DiaryScreen()
    detail.show_session({"id": 1, "date_time": "2026-10-10T07:30:00", "duration": 600,
                                "score_metric_key": "custom_formula", "score_metric_name": "Calm"})
    assert detail.graphs.metrics.gradient_steps == [(0, "custom_formula")]
    detail.show_session({"id": 2, "date_time": "2026-10-10T08:30:00", "duration": 600,
                                "score_metric_key": "program", "score_metric_name": "Deep"})
    assert detail.graphs.metrics.gradient_steps == []  # until its ticks say what each segment was scored on


def test_a_programs_detail_colours_each_segment_as_it_was_scored():
    rows = [{"timestamp": float(i), "score_target": 50, "score_key": key}
            for i, key in enumerate(["shamatha_score"] * 3 + ["custom_formula"] * 2)]
    data = detail_graph_data(rows, {})
    assert data["gradient_steps"] == [(0, "shamatha_score"), (3, "custom_formula")]
    assert detail_graph_data([{**r, "score_key": None} for r in rows], {})["gradient_steps"] is None  # before #51
    detail = DiaryScreen()
    detail.show_session({"id": 2, "date_time": "2026-10-10T08:30:00", "duration": 600,
                                "score_metric_key": "program", "score_metric_name": "Deep"})
    detail.graphs.fill("metrics", data)
    assert detail.graphs.metrics.gradient_steps == [(0, "shamatha_score"), (3, "custom_formula")]


def test_a_program_sessions_detail_draws_its_formula_line_as_the_session_did():
    """A segment that trained a program formula: History draws that line, named as the Session screen named it, in the
    gradient over its own segment (#113)."""
    program = [{"minutes": 1, "target": 50, "formula": "shamatha_score"},
               {"minutes": 1, "target": 60, "formula": {"name": "Calm", "formula": "alpha1"}}]
    session = {"id": 3, "date_time": "2026-10-10T09:30:00", "duration": 2, "score_metric_key": "program",
               "score_metric_name": "Deep", "session_program": json.dumps(program)}
    evaluators, names = session_formulas(session)
    assert "program_formula" in evaluators and names["program_formula"] == "Program: Calm"
    rows = [{"timestamp": float(i), "score_target": 50, "score_key": key}
            for i, key in enumerate(["shamatha_score"] * 2 + ["program_formula"] * 2)]
    replayed = {"program_formula": [10.0, 20.0, 30.0, 40.0]}
    detail = DiaryScreen()
    detail.show_session(session)
    detail.graphs.set_formula_names(names)
    detail.graphs.fill("metrics", detail_graph_data(rows, replayed))
    detail.graphs.show_program_lines(recorded_plan(session["session_program"]))
    graph = detail.graphs.metrics
    assert graph.is_visible("program_formula") and graph.series_name("program_formula") == "Program: Calm"
    assert list(graph._data["program_formula"]) == [10.0, 20.0, 30.0, 40.0]
    assert graph._gradient_spans("program_formula", 0, 4) == [(2, 4)]
    assert graph._gradient_spans("shamatha_score", 0, 4) == [(0, 2)]
    detail.graphs.show_program_lines(None)  # a simple session next
    assert graph.program_keys == frozenset()


def test_picking_line_colours_applies_them_at_once():
    screen = SettingsScreen()
    picked = []
    wire(screen.display, on_line_colours=picked.append)
    plasma = next(row.buttons()["plasma"] for row in screen.display._line_colour_rows if "plasma" in row.buttons())
    plasma.dispatch("on_release")
    assert picked == ["plasma"] and LINE_COLOURS.name == "plasma"
    selected = [name for row in screen.display._line_colour_rows for name, btn in row.buttons().items() if btn.bold]
    assert selected == ["plasma"]  # one choice across the rows


def test_the_line_colours_are_saved_per_profile(db):
    me, other = db.create_user("me"), db.create_user("other")
    store = SettingsStore(db, [line_colours_setting()])
    LINE_COLOURS.set("turbo")
    store.save(me)
    store.load(other)
    assert LINE_COLOURS.name == DEFAULT  # the other profile's own, applied as it loads
    store.load(me)
    assert LINE_COLOURS.name == "turbo"


def test_a_strip_shows_its_gradient_low_to_high_from_left_to_right():
    screen = SettingsScreen()
    viridis = next(row.buttons()["viridis"] for row in screen.display._line_colour_rows if "viridis" in row.buttons())
    coords = viridis._gradient_strip._rect.tex_coords  # (u, v) at bottom-left, bottom-right, top-right, top-left
    assert coords[1::2] == (0.0, 1.0, 1.0, 0.0)
    C.set_theme("Light Cream")  # a theme switch repaints it
    assert viridis._gradient_strip._rect.tex_coords[1::2] == (0.0, 1.0, 1.0, 0.0)
