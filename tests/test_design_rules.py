"""The design rules a test can hold (docs/architecture/ui-design.md): text contrast (rule 2), control size (rule 3) and
sentence case (rule 20), on every view of tests/_views.py. Each holds today's violations, #182's inventory: a list a
fix shortens and nothing may lengthen."""

import calendar
import functools
import itertools
import math
import pathlib
import re

import pytest
from kivy.core.text.markup import MarkupLabel
from kivy.core.window import Window
from kivy.graphics import (
    Color,
    Ellipse,
    InstructionGroup,
    Rectangle,
    RoundedRectangle,
    StencilPop,
    StencilPush,
    StencilUnUse,
    StencilUse,
)
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.layout import Layout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.switch import Switch
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.ui import raw_eeg_screen
from app.ui import theme as theme_module
from app.ui.graph_kinds import BAND_POWER, METRICS
from app.ui.help_texts import load_help_topics
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.theme import (
    TEXT_FLOOR,
    THEMES,
    C,
    Card,
    F,
    Icons,
    S,
    ThemedLabel,
    _contrast,
    fill_background,
    with_contrast,
)
from app.ui.widgets.accordion import ThemedAccordion, _AccordionSection
from app.ui.widgets.bottom_nav import BottomNav
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.popups import ModalScrim
from app.ui.widgets.profile_badge import ProfileBadge
from app.ui.widgets.rows import PresetRow
from app.ui.widgets.scroll_jump import ScrollJump
from app.ui.widgets.styled_button import StyledButton
from tests._app import settle
from tests._design_inventory import LOW_CONTRAST, SMALL_CONTROLS, TITLE_CASE
from tests._views import VIEWS, check_views, opacity, shown, up

BODY_FLOOR, LARGE_FLOOR = 4.5, 3.0  # the HIG's table: up to 17 pt; 18 pt up and bold; glyphs, as WCAG's graphics
LARGE_TEXT = 18  # dp at the Normal text size
MIN_CONTROL = 48  # dp, Android's minimum touch target
MIN_GAP = 8  # dp between neighbouring controls, Material's spacing for touch targets
LINES_APART = 10  # CIEDE2000 between two lines: on the usual scale, past "perceptible at a glance" (2 to 10)


@pytest.fixture(autouse=True)
def theme_put_back():
    start = C.theme_name
    yield
    C.set_theme(start)


@functools.cache
def _walked() -> dict:
    """What each check finds in every state of every view, from one walk."""
    assert F.SCALE == 1.0
    return check_views(_small_controls, _empty_at_kivys_default, _deletes, _outside_their_row, _crowded, _title_case,
                       _low_contrast, _strong_actions, _red_buttons)


def _found_by(check) -> set:
    return set().union(*_walked()[check])


@pytest.mark.drawn
def test_every_view_draws_in_every_state():
    """The one walk whose frames reach the window (conftest.py): a canvas that can't be drawn raises here."""
    [undrawn] = check_views(lambda _root, where: where if Window.canvas.needs_redraw else "").values()
    assert not any(undrawn), undrawn


@functools.cache
def _plain_texture() -> int:
    """The texture Kivy gives a fill drawn without one."""
    return Rectangle().texture.id


def _fills(widget, child_canvas) -> list[tuple]:
    """(its Color, the shape) of each fill `widget` draws under `child_canvas`, its child's, in drawing order: under
    all its children when None. A shape drawn into a clip mask (a ScrollView's) and one with a texture of its own (a
    label's text) are not fills."""
    found, colour, masking = [], None, False
    siblings = {id(child.canvas) for child in widget.children}

    def walk(group) -> bool:
        nonlocal colour, masking
        for item in group.children:
            if isinstance(item, (StencilPush, StencilUnUse)):
                masking = True
            elif isinstance(item, (StencilUse, StencilPop)):
                masking = False
            if item is child_canvas or item is widget.canvas.after:
                return True
            if id(item) in siblings:
                continue
            if isinstance(item, InstructionGroup):  # canvas.before, or the group a ScrollView draws its child in
                if walk(item):
                    return True
            elif isinstance(item, Color):
                colour = item
            elif isinstance(item, (Rectangle, RoundedRectangle, Ellipse)) and not masking and (
                    item.texture.id == _plain_texture()):
                found.append((colour, item))
        return False

    walk(widget.canvas)
    return found


def _covers(shape, x: float, y: float) -> bool:
    return shape.pos[0] <= x <= shape.pos[0] + shape.size[0] and shape.pos[1] <= y <= shape.pos[1] + shape.size[1]


def _over(top, under) -> tuple:
    """`top` drawn on the opaque `under`."""
    alpha = top[3]
    return (*(top[i] * alpha + under[i] * (1 - alpha) for i in range(3)), 1.0)


def _name(rgba, role: str | None = None) -> str:
    """A colour as the inventory names it: its palette role (each of them, when several hold the value), else hex."""
    if role:
        return role
    names = sorted(name for name, value in THEMES[C.theme_name].items()
                   if all(abs(a - b) < 0.002 for a, b in zip(value, rgba, strict=False)))
    return "/".join(names) if names else "#" + "".join(f"{round(c * 255):02x}" for c in rgba[:3])


def _surface(widget) -> tuple[tuple, str] | None:
    """The colour drawn under the widget's centre and its name; None when nothing opaque is drawn there. A widget
    scrolled out of a box it is in is seen through that box, so it is looked for inside it."""
    wx, wy = widget.to_window(widget.center_x, widget.center_y)
    layers, child_canvas = [], None  # (rgba as drawn, its role) of each fill there, the nearest first
    for at in up(widget):
        if at is not widget:
            left, bottom = at.to_window(at.x, at.y)
            wx, wy = min(max(wx, left), left + at.width), min(max(wy, bottom), bottom + at.height)
        x, y = at.to_widget(wx, wy, relative=isinstance(at, RelativeLayout))
        for colour, shape in reversed(_fills(at, child_canvas)):
            if _covers(shape, x, y):
                rgba = (1.0, 1.0, 1.0, 1.0) if colour is None else tuple(colour.rgba)  # no Color: Kivy draws white
                layers.append(((*rgba[:3], rgba[3] * opacity(at)), getattr(colour, "role", None)))
                if layers[-1][0][3] >= 0.999:
                    break
        if layers and layers[-1][0][3] >= 0.999:
            break
        child_canvas = at.canvas
    else:
        return None
    rgba, role = layers[-1]
    name = _name(rgba, role)
    for above, _role_above in reversed(layers[:-1]):
        rgba = _over(above, rgba)
        name = _name(rgba)
    return rgba, name


def _plain(label) -> str:
    """The label's text without its markup tags."""
    if not getattr(label, "markup", False):
        return label.text
    return "".join(part for part in MarkupLabel(text=label.text).markup if not (part.startswith("[") and part.endswith("]")))


def _all_bold(label) -> bool:
    """Whether every letter is drawn bold: by the label, or by a [b] tag around each run of its text."""
    if label.bold or not label.markup:
        return label.bold
    depth = 0
    for part in MarkupLabel(text=label.text).markup:
        if part in ("[b]", "[/b]"):
            depth += 1 if part == "[b]" else -1
        elif not part.startswith("[") and part.strip() and depth == 0:
            return False
    return True


def _floor(label) -> float:
    large = label.font_name == "Icons" or _all_bold(label) or label.font_size >= dp(LARGE_TEXT)
    return LARGE_FLOOR if large else BODY_FLOOR


def _role(widget, prop: str) -> str | None:
    """The palette role the widget's colour follows, when it follows one."""
    assigned = getattr(widget, "assigned_color", None)
    return getattr(assigned(prop), "role", None) if assigned else None


def _drawn_texts(root):
    """(colour, its name, surface, its name, floor) of each text `root` shows: a label's, a field's text or its hint.
    A disabled text is left out (WCAG holds no inactive control to a ratio)."""
    for w in root.walk():
        if w.disabled or not shown(w):
            continue
        if isinstance(w, Label) and w.text.strip():
            assert "[color=" not in w.text, f"{w.text!r} colours a part of its text: this check reads a label's one colour"
            surface = _surface(w)
            assert surface is not None, f"nothing is drawn under {w.text!r}"
            yield (*w.color[:3], w.color[3] * opacity(w)), _name(w.color, _role(w, "color")), *surface, _floor(w)
        elif isinstance(w, TextInput) and (w.text or w.hint_text):
            prop = "foreground_color" if w.text else "hint_text_color"
            colour, background = tuple(getattr(w, prop)), tuple(w.background_color)
            yield (colour, _name(colour, _role(w, prop)), background, _name(background, _role(w, "background_color")),
                   BODY_FLOOR)


def _low_contrast(root, _where: str = "") -> dict[tuple, dict[str, float]]:
    """{(text colour, surface, floor): {theme: the ratio}} of the texts under their floor, in each theme."""
    low = {}
    start = C.theme_name
    for theme in THEMES:
        C.set_theme(theme)
        settle()
        for colour, name, surface, surface_name, floor in _drawn_texts(root):
            ratio = round(_contrast(_over(colour, surface), surface), 2)
            if ratio < floor:
                pair = low.setdefault((name, surface_name, floor), {})
                pair[theme] = min(ratio, pair.get(theme, ratio))
    C.set_theme(start)
    settle()
    return low


def _merged(found: list[dict]) -> dict[tuple, tuple]:
    """Each view's low pairs as one table: a pair's lowest ratio in each theme, in THEMES' order, None where it holds."""
    table = {}
    for low in found:
        for pair, ratios in low.items():
            for theme, ratio in ratios.items():
                table.setdefault(pair, {})[theme] = min(ratio, table.get(pair, {}).get(theme, ratio))
    return {pair: tuple(ratios.get(theme) for theme in THEMES) for pair, ratios in table.items()}


def test_text_reaches_its_contrast_floor_on_its_surface_but_for_the_known_pairs():
    """Rule 2, in all four themes: 4.5:1, or 3:1 for text of 18 dp up, bold text and glyphs."""
    assert _merged(_walked()[_low_contrast]) == LOW_CONTRAST


def test_a_programs_stepped_threshold_values_are_drawn_in_the_threshold_lines_colour():
    graph = ScrollableGraphWidget(METRICS, graph_id="live_metrics")
    graph.size = (dp(360), dp(300))
    for i in range(600):
        graph.add_point({"shamatha_score": 41.0}, threshold=87 if i < 560 else 93)  # a segment's target, then the next's, in view
    drawn = {}
    for theme in THEMES:
        C.set_theme(theme)
        graph._draw()
        line = with_contrast(C.resolve(C.THRESHOLD_LINE), C.resolve(C.GRAPH_BG), TEXT_FLOOR)
        drawn[theme] = {text: paint[:3] == pytest.approx(line[:3]) for text, paint in _graph_texts(graph)
                        if text in ("87", "93")}
    assert all(seen == {"87": True, "93": True} for seen in drawn.values()), drawn


_DRAWN_ON_SURFACES = (*theme_module._METRICS, "TEXT_MUTED", "ACTION", "GO", "WARNING", "DESTROY", "STATE_NEUTRAL",
                      "SELECTED", "LABEL")


@pytest.mark.parametrize("theme", list(THEMES))
def test_a_role_drawn_on_the_surfaces_reads_on_every_one_of_them(theme):
    """Rule 2 for the palette itself: a role a text or a line is drawn in, on the page, a card, a field and a graph."""
    palette = THEMES[theme]
    low = {(role, surface): round(_contrast(palette[role], palette[surface]), 2)
           for role in _DRAWN_ON_SURFACES for surface in ("BG", "BG_CARD", "BG_INPUT", "GRAPH_BG")
           if _contrast(palette[role], palette[surface]) < TEXT_FLOOR - 0.01}
    assert not low


# Each line's latest value, unlike any other text the graph draws (its axis, the threshold, the times).
_LINE_ENDS = dict(zip(METRICS.colors, (11, 13, 17, 19, 21, 23, 27, 29, 31, 33, 37, 39, 41), strict=True))


def _graph_texts(graph) -> list[tuple[str, tuple]]:
    """(text, colour) of each text the graph drew at its last draw."""
    texts = {cl.texture: key[0] for key, cl in raw_eeg_screen._LABEL_CACHE.items()}
    drawn, paint = [], None
    for instruction in graph._gfx.children:
        if isinstance(instruction, Color):
            paint = tuple(instruction.rgba)
        elif isinstance(instruction, Rectangle) and instruction.texture in texts:
            drawn.append((texts[instruction.texture], paint))
    return drawn


def test_a_graphs_own_text_reaches_its_floor_on_the_graph_in_every_theme():
    """Rule 2 for the text a graph draws on its canvas, with no label: the axis values, the times under the plot, the
    lines' latest values and the threshold's. Each is in a role of the theme in use, as near it as reads: a line's
    value and the threshold's in their line's colour, so each is read as its line's."""
    graph = ScrollableGraphWidget(METRICS, graph_id="live_metrics")
    graph.size = (dp(360), dp(300))
    for key in graph._visible:
        graph._visible[key] = True
    graph.set_threshold(87)  # no axis value
    graph.set_start_wall_time(0.0)
    for key in graph._data:
        graph._data[key].extend([_LINE_ENDS[key]] * 600)
    graph._total_points = 600
    low, seen, off_role, off_line = {}, set(), set(), set()
    for theme in THEMES:
        C.set_theme(theme)
        graph._draw()
        bg = C.resolve(C.GRAPH_BG)
        readable = {role: with_contrast(rgba, bg, TEXT_FLOOR) for role, rgba in THEMES[theme].items()}
        lines = {str(value): readable[METRICS.colors[key].role] for key, value in _LINE_ENDS.items()}
        lines["87"] = readable["THRESHOLD_LINE"]
        for text, paint in _graph_texts(graph):
            seen.add(text)
            if _contrast(paint[:3], bg) < TEXT_FLOOR:
                low[(theme, text)] = round(_contrast(paint[:3], bg), 2)
            if text in lines and paint[:3] != pytest.approx(lines[text][:3]):
                off_line.add((theme, text))
            if not any(paint[:3] == pytest.approx(rgb[:3]) for rgb in readable.values()):
                off_role.add((theme, text))
    assert "87" in seen and len({text for text in seen if ":" in text}) >= 2, seen  # the threshold, both time rows
    assert len(seen & {str(value) for value in _LINE_ENDS.values()}) >= 3, seen
    assert not low and not off_line and not off_role


def _lab(rgb) -> tuple[float, float, float]:
    """CIELAB of an sRGB colour, D65 white."""
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb[:3]]
    xyz = [sum(k * c for k, c in zip(row, linear)) / white for row, white in
           (((0.4124564, 0.3575761, 0.1804375), 0.95047), ((0.2126729, 0.7151522, 0.0721750), 1.0),
            ((0.0193339, 0.1191920, 0.9503041), 1.08883))]
    fx, fy, fz = (t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in xyz)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _delta_e(lab1, lab2) -> float:
    """CIEDE2000 between two CIELAB colours (Sharma, Wu and Dalal, 2005)."""
    (l1, a1, b1), (l2, a2, b2) = lab1, lab2
    c_mean = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(c_mean ** 7 / (c_mean ** 7 + 25 ** 7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1, h2 = (math.degrees(math.atan2(b, a)) % 360 if c else 0.0 for a, b, c in ((a1, b1, c1), (a2, b2, c2)))
    dh = 0.0 if c1 * c2 == 0 else (h2 - h1 + 180) % 360 - 180
    big_dh = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(dh / 2))
    l_mean, c_mean = (l1 + l2) / 2, (c1 + c2) / 2
    if c1 * c2 == 0:
        h_mean = h1 + h2
    elif abs(h1 - h2) <= 180:
        h_mean = (h1 + h2) / 2
    else:
        h_mean = (h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(h_mean - 30)) + 0.24 * math.cos(math.radians(2 * h_mean))
         + 0.32 * math.cos(math.radians(3 * h_mean + 6)) - 0.20 * math.cos(math.radians(4 * h_mean - 63)))
    s_l = 1 + 0.015 * (l_mean - 50) ** 2 / math.sqrt(20 + (l_mean - 50) ** 2)
    s_c, s_h = 1 + 0.045 * c_mean, 1 + 0.015 * c_mean * t
    r_t = (-2 * math.sqrt(c_mean ** 7 / (c_mean ** 7 + 25 ** 7))
           * math.sin(math.radians(60 * math.exp(-(((h_mean - 275) / 25) ** 2)))))
    dl, dc, dhh = (l2 - l1) / s_l, (c2 - c1) / s_c, big_dh / s_h
    return math.sqrt(dl ** 2 + dc ** 2 + dhh ** 2 + r_t * dc * dhh)


@pytest.mark.parametrize(("lab1", "lab2", "expected"), [  # Sharma, Wu and Dalal's test data: pairs 1, 7, 17, 25
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
    ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
])
def test_the_colour_distance_is_ciede2000(lab1, lab2, expected):
    assert _delta_e(lab1, lab2) == pytest.approx(expected, abs=1e-4)
    assert _lab((1.0, 1.0, 1.0)) == pytest.approx((100.0, 0.0, 0.0), abs=0.01)


def test_a_graphs_lines_stay_apart_in_every_theme():
    """Each pair of a graph's lines, as drawn in each theme, at least LINES_APART: a light theme draws them darker to
    read, which brings hues together. The threshold's level line with its value at its end needs no colour to be told."""
    close = {}
    for theme in THEMES:
        C.set_theme(theme)
        for kind in (METRICS, BAND_POWER):
            lines = {key: _lab(C.resolve(colour)) for key, colour in kind.colors.items()}
            for a, b in itertools.combinations(lines, 2):
                if (apart := _delta_e(lines[a], lines[b])) < LINES_APART:
                    close[(theme, a, b)] = round(apart, 1)
    assert not close


def test_a_graphs_tools_are_at_the_touch_floor_and_apart():
    """Rule 3 for the buttons a graph draws over its plot, which are no widgets."""
    graph = ScrollableGraphWidget(METRICS, graph_id="live_metrics")
    graph.size = (dp(360), dp(200))
    for set_callback in (graph.set_series_picker_callback, graph.set_expand_callback, graph.set_fit_callback):
        set_callback(lambda *_a: None)
    graph._draw()
    rects = [rect() for rect in (graph._series_icon_rect, graph._expand_icon_rect, graph._fit_icon_rect)]
    assert all(rect is not None and min(rect[2:]) >= dp(MIN_CONTROL) for rect in rects), rects
    boxes = [(x, y, x + w, y + h) for x, y, w, h in rects]
    assert min(_apart(a, b) for a, b in itertools.combinations(boxes, 2)) >= MIN_GAP


_CONTROLS = (ButtonBehavior, TextInput, Slider, Switch, CheckBox)  # Kivy's own; the app's are found by their handler


def _takes_touches(widget) -> bool:
    """A Kivy control, or a widget whose touch handling is the app's own."""
    if isinstance(widget, _CONTROLS):
        return True
    owner = next(klass for klass in type(widget).__mro__ if "on_touch_down" in vars(klass))
    return owner.__module__.startswith("app.")


def _view(where: str) -> str:
    """The view a state's name starts with."""
    return max((view for view, _build, _states in VIEWS if where.startswith(view)), key=len)


def _small_controls(root, where: str) -> set[tuple]:
    """(view, class, height in dp when under the minimum else 0, whether narrower than it) of each control under the
    minimum in a direction."""
    small = set()
    for w in root.walk():
        if _takes_touches(w) and shown(w):
            width, height = w.width / dp(1), w.height / dp(1)
            if min(width, height) < MIN_CONTROL:
                small.add((_view(where), type(w).__name__, round(height) if height < MIN_CONTROL else 0,
                           width < MIN_CONTROL))
    return small


def test_a_control_is_at_least_48_dp_each_way_but_for_the_known_sizes():
    """Rule 3. Sizes are in dp, which no screen density changes."""
    assert _found_by(_small_controls) == SMALL_CONTROLS


def _strong_actions(root, where: str) -> set[tuple]:
    """(view, their texts) of the filled action buttons within reach, when there is more than one."""
    strong = [w.text for w, _box, _holders in _reachable_controls(root) if isinstance(w, StyledButton) and not w.tonal
              and _role(w, "bg_color") in {"GO", "ACTION"}]
    return {(_view(where), *sorted(strong))} if len(strong) > 1 else set()


def test_a_view_has_one_filled_action_but_for_the_known_ones():
    """Rule 9: the main action is the prominent one, so a second filled button beside it takes its place. A label
    renamed in the list that adds one: each button is its own field's."""
    assert _found_by(_strong_actions) == {("label list", "Add", "Save")}


def _red_buttons(root, _where: str) -> set[str]:
    """What each button in the colour of a delete says; a bin says it by its icon."""
    return {w.text or w.icon for w in root.walk() if isinstance(w, StyledButton) and shown(w)
            and "DESTROY" in {_role(w, "bg_color"), _role(w, "text_color")}}


def test_only_what_deletes_or_replaces_something_saved_is_red():
    """Rule 10: Stop, a Cancel and the crash dialog's exit destroy nothing."""
    said = {re.sub(r" \d+$", "", text) for text in _found_by(_red_buttons)}
    assert said == {"Delete", "Delete program", "Delete segment", "Delete session", "Delete set", "Overwrite", "Restore",
                    "Restore database", Icons.DELETE}


@pytest.mark.parametrize("theme", list(THEMES))
def test_the_main_action_takes_the_themes_own_colour_and_shows_a_press(theme):
    palette = THEMES[theme]
    assert palette["GO"] == palette["ACTION"] != palette["GO_DIM"]
    go, connected, on_target = (_lab(palette[role][:3]) for role in ("GO", "CONNECTED", "SHAMATHA"))
    if "Green" not in theme:  # a green theme's own colour is a status's
        assert min(_delta_e(go, connected), _delta_e(go, on_target)) >= LINES_APART


def _empty_at_kivys_default(root, where: str) -> set[tuple]:
    """(view, class) of each layout with no children at Kivy's default 100 px: one sized to its children that never
    had one."""
    return {(_view(where), type(w).__name__) for w in root.walk()
            if isinstance(w, Layout) and not w.children and w.size_hint_y is None and w.height == 100 and shown(w)}


def test_an_empty_list_takes_no_room():
    """Rule 22's blank: an empty program's segments and Device's unscanned headsets kept 100 px each."""
    assert _found_by(_empty_at_kivys_default) == set()
    sources = [f for f in (pathlib.Path(__file__).resolve().parents[1] / "app" / "ui").rglob("*.py")
               if f.name != "theme.py"]
    assert len(sources) > 50
    by_hand = [str(f) for f in sources if re.search(r"minimum_height\s*=\s*[\w.]+\.setter\(\s*[\"']height", f.read_text())]
    assert not by_hand, f"size a layout to its children through theme.fit_height_to_children: {by_hand}"


def _deletes(root, where: str) -> set[tuple]:
    """(view, its look) of each delete shown: an icon-only bin, or a button that says X."""
    return {(_view(where), (w.text, w.icon, C._roles[w]["bg_color"], C._roles[w]["text_color"], w.tonal, w.width, w.painted()[3]))
            for w in root.walk() if isinstance(w, StyledButton) and shown(w)
            and (w.icon == Icons.DELETE and not w.text or w.text.strip() in {"X", "x", "\u2715", "\u00d7"})}


def test_every_rows_delete_looks_the_same():
    """A row's delete was a bin in the label list, an X on a tint for profiles and an X on a card for saved programs,
    formulas and segments: one control, one look (`delete_button`)."""
    found = _found_by(_deletes)
    assert {where for where, _look in found} == {"settings", "label list", "popup", "history"}
    [(_text, *look)] = {look for _where, look in found}
    assert look == [Icons.DELETE, "DESTROY", "DESTROY", True, S.TOUCH, dp(40)]


def _window_box(widget) -> tuple[float, float, float, float]:
    left, bottom = widget.to_window(widget.x, widget.y)
    return left, bottom, left + widget.width, bottom + widget.height


def _outside_their_row(root, where: str) -> set[tuple]:
    """(view, class, its parent's class) of each control drawn past its parent's box, over what is beside it: what a
    row shorter than its controls' floor does. A scroller's content is meant to run past it, and the profile's circle
    past its badge: what is beside it there is _crowded's."""
    outside = set()
    for w in root.walk():
        parent = w.parent
        if not (_takes_touches(w) and shown(w)) or parent is None or isinstance(parent, (ScrollView, ProfileBadge)):
            continue
        box, room = _window_box(w), _window_box(parent)
        if box[0] < room[0] - dp(1) or box[1] < room[1] - dp(1) or box[2] > room[2] + dp(1) or box[3] > room[3] + dp(1):
            outside.add((_view(where), type(w).__name__, type(parent).__name__))
    return outside


def test_a_control_is_inside_its_row():
    """Rule 3's room between neighbours: a control raised to the floor (TouchTarget) in a row left shorter overlaps
    the next row."""
    assert _found_by(_outside_their_row) == set()


def _seen_box(widget) -> tuple[float, float, float, float] | None:
    """The part of the widget's window box no scroller it is in cuts off, or None when it is scrolled out of view."""
    left, bottom, right, top = _window_box(widget)
    for at in up(widget.parent):
        if isinstance(at, ScrollView):
            v_left, v_bottom, v_right, v_top = _window_box(at)
            left, bottom, right, top = max(left, v_left), max(bottom, v_bottom), min(right, v_right), min(top, v_top)
    return (left, bottom, right, top) if right - left > 1 and top - bottom > 1 else None


def _apart(a, b) -> float:
    """How far apart two boxes are in dp: the larger of the gaps across and along, below 0 where they overlap."""
    across = max(b[0] - a[2], a[0] - b[2])
    along = max(b[1] - a[3], a[1] - b[3])
    return max(across, along) / dp(1)


def _one_choice(a, b) -> bool:
    """Two options of one choice (a toggle's segments, a row of presets, the nav's tabs, the accordion's rows: its
    sections, one of which is open, and its links, a radio group's buttons): they may touch, as Material's segmented
    buttons, navigation bar and lists do, a wrong one undone by the next tap."""
    if a.parent is b.parent and isinstance(a.parent, (ChoiceToggle, PresetRow, BottomNav)):
        return True
    if isinstance(a, ThemedCheckBox) and isinstance(b, ThemedCheckBox) and a.group and a.group == b.group:
        return True
    rows = [w.parent if isinstance(w.parent, _AccordionSection) and w is w.parent._header else w for w in (a, b)]
    return rows[0].parent is rows[1].parent and isinstance(rows[0].parent, ThemedAccordion)


def _reachable_controls(root) -> list[tuple]:
    """(control, its window box, it and what it is in) of each control a finger can reach, at some scroll: shown, not
    under a surface drawn over it (the end card over the session: a widget that takes touches and holds controls). A
    scroller, or the box that holds one with its jump, only passes a tap on. A walk meets a widget drawn over another after it."""
    walked = [w for w in root.walk() if _takes_touches(w) and shown(w) and not isinstance(w, (ScrollView, ScrollJump))]
    holders = {w: set(up(w)) for w in walked}
    surfaces = {w for w in walked if any(w in holders[other] for other in walked if other is not w)}
    reachable = []
    for k, w in enumerate(walked):
        if w in surfaces:
            continue
        box = _window_box(w)
        over = (s for s in walked[k + 1:] if s in surfaces and s not in holders[w])
        if not any(_apart(box, _window_box(s)) < 0 for s in over):
            reachable.append((w, box, holders[w]))
    return reachable


def _scrollers(holders) -> set:
    return {at for at in holders if isinstance(at, ScrollView)}


def _gap(a, box_a, holders_a, b, box_b, holders_b) -> float | None:
    """How far apart two controls are in dp: at any scroll when they scroll together, else as seen now (None when one
    is scrolled out of view)."""
    if _scrollers(holders_a) == _scrollers(holders_b):
        return _apart(box_a, box_b)
    seen_a, seen_b = _seen_box(a), _seen_box(b)
    return None if seen_a is None or seen_b is None else _apart(seen_a, seen_b)


def _floats_over(a, holders_b) -> bool:
    """Whether `a` floats over a scroller `b` is in (the jump to a list's end): the user scrolls what is under it."""
    return any(isinstance(at, ScrollView) and _apart(_window_box(a), _window_box(at)) < 0 for at in holders_b)


def _crowded(root, where: str) -> set[tuple]:
    """(view, the two controls' classes, sorted, and their gap in dp) of each pair of neighbouring controls closer than
    MIN_GAP: a finger meant for one lands on the other. A control inside another is part of it."""
    controls, crowded = _reachable_controls(root), set()
    for i, (a, box_a, holders_a) in enumerate(controls):
        for b, box_b, holders_b in controls[i + 1:]:
            if a in holders_b or b in holders_a or _one_choice(a, b):
                continue
            if _floats_over(a, holders_b - holders_a) or _floats_over(b, holders_a - holders_b):
                continue
            gap = _gap(a, box_a, holders_a, b, box_b, holders_b)
            if gap is not None and gap < MIN_GAP - 0.5:
                crowded.add((_view(where), *sorted((type(a).__name__, type(b).__name__)), round(gap)))
    return crowded


def test_neighbouring_controls_leave_room_for_a_finger():
    """Rule 3's second half."""
    assert _found_by(_crowded) == set()


# What keeps its capital inside a sentence: product and proper names, a metric's (Meditation), a tab's (Settings) and a
# button's (Start) as the app shows it, months and days.
NAMES = {"Android", "Bluetooth", "Hz", "Kivy", "Meditation", "MindWave", "NeuroSky", "Settings", "Shamatha", "Start",
         *calendar.month_name, *calendar.month_abbr, *calendar.day_name, *calendar.day_abbr}
# The words written in capitals: any other in capitals is one that shouts (IDLE), wherever it stands.
ACRONYMS = {"CSV", "EEG", "KB", "MB", "OK", "ZIP"}
# Where a one-line text starts anew: after a colon, at an opening bracket or quote, and on each side of the app's
# separators (Settings › Device, Timer / Program, a date range's dash, a stats line's dots).
_STARTS = re.compile(r":\s+|\s[›/–—·-]\s|[(\[\"“]")
_SENTENCE_END = re.compile(r"[.!?](\s|$)")


def is_prose(text: str) -> bool:
    """Whether the text is sentences or several lines (a message, a help paragraph) and not a label: prose names the
    controls it tells of with their capitals, so its case is left to a review."""
    text = text.strip()
    return "\n" in text or bool(_SENTENCE_END.search(text))


def capitalised_inside(text: str) -> list[str]:
    """The words of a one-line text that start with a capital without starting it, and those in capitals anywhere, but
    for names and acronyms: sentence case has none. For the app's own English texts, which is every text it shows."""
    found = []
    for run in _STARTS.split(text):
        words = [word for word in run.split() if any(char.isalnum() for char in word)]
        for place, word in enumerate(words):
            bare = word.rstrip(".,;:!?…)]'\"”’").removesuffix("'s").removesuffix("’s")
            if bare in NAMES or bare in ACRONYMS:
                continue
            if bare[:1].isupper() if place else len(bare) > 1 and bare.isupper():
                found.append(bare)
    return found


# A help topic's paragraphs and list items, which name the controls they tell of as prose does.
_HELP_TEXTS = {re.sub(r"^(-|\d+\.) ", "", line) for topic in load_help_topics() for line in topic.lines}


def _title_case(root, _where: str) -> set[str]:
    """Each one-line text `root` shows that isn't in sentence case: a label's, a button's, a field's hint."""
    texts = set()
    for w in root.walk():
        if not shown(w):
            continue
        if isinstance(w, Label) and w.font_name != "Icons":
            texts.add(_plain(w))
        elif isinstance(w, TextInput):
            texts.add(w.hint_text)
    return {text for text in texts - _HELP_TEXTS if not is_prose(text) and capitalised_inside(text)}


def test_every_one_line_text_is_in_sentence_case_but_for_the_known_ones():
    """Rule 20: buttons, titles, section names, field labels and hints."""
    assert _found_by(_title_case) == TITLE_CASE


# ── The checks themselves ────────────────────────────────────────────

GREY, GREY_NAME = (0.40, 0.40, 0.46, 1.0), "#666675"  # a colour no role holds: the inventory names it by its hex
GREY_ON_CARD = 2.89  # GREY on BG_CARD (0.12, 0.12, 0.18), Dark Blue: WCAG's formula by hand


@pytest.fixture
def dark_blue():
    C.set_theme("Dark Blue")


def _on_a_card(phone, *labels) -> Card:
    """The labels on a card on a screen-coloured box, on the window."""
    screen, card = BoxLayout(), Card(orientation="vertical")
    fill_background(screen, C.BG)
    for label in labels:
        card.add_widget(label)
    screen.add_widget(card)
    phone.add_widget(screen)
    settle()
    return card


def test_a_text_is_measured_against_the_nearest_fill_under_it(phone, dark_blue):
    grey, plain = ThemedLabel(text="grey", color=GREY), ThemedLabel(text="plain", color=C.TEXT)
    card = _on_a_card(phone, grey, plain)
    assert _surface(grey)[1] == "BG_CARD"
    assert _low_contrast(card)[(GREY_NAME, "BG_CARD", BODY_FLOOR)]["Dark Blue"] == GREY_ON_CARD
    assert not any(pair[0] == "TEXT" for pair in _low_contrast(card))


def test_bold_large_and_glyph_text_is_held_to_the_lower_floor(phone, dark_blue):
    texts = [ThemedLabel(text="body", color=C.TEXT_MUTED), ThemedLabel(text="bold", color=C.TEXT_MUTED, bold=True),
             ThemedLabel(text="[b]tagged[/b]", color=C.TEXT_MUTED, markup=True),
             ThemedLabel(text="[b]partly[/b] tagged", color=C.TEXT_MUTED, markup=True),
             ThemedLabel(text="large", color=C.TEXT_MUTED, font_size=F.px(LARGE_TEXT)),
             ThemedLabel(text="\U000f0140", color=C.TEXT_MUTED, font_name="Icons")]
    _on_a_card(phone, *texts)
    assert [_floor(label) for label in texts] == [BODY_FLOOR, LARGE_FLOOR, LARGE_FLOOR, BODY_FLOOR, LARGE_FLOOR, LARGE_FLOOR]


def test_a_buttons_text_is_measured_against_its_fill_and_a_faded_text_as_it_is_drawn(phone, dark_blue):
    button, faded = StyledButton(text="Delete", bg_color=C.DESTROY), ThemedLabel(text="faded", color=C.TEXT, opacity=0.3)
    card = _on_a_card(phone, button, faded)
    assert _surface(button._label)[1] == "DESTROY"
    low = _low_contrast(card)
    assert [pair for pair in low if pair[1] == "DESTROY"] == []
    assert low[("TEXT", "BG_CARD", BODY_FLOOR)]["Dark Blue"] < BODY_FLOOR


def test_a_text_scrolled_out_of_view_is_measured_on_what_its_scroller_is_on(phone, dark_blue):
    screen, scroller = BoxLayout(), ScrollView()
    fill_background(screen, C.BG)
    content = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(3000))
    last = ThemedLabel(text="last", color=C.TEXT_MUTED)
    for label in (*(ThemedLabel(text=str(k)) for k in range(30)), last):
        content.add_widget(label)
    scroller.add_widget(content)
    screen.add_widget(scroller)
    phone.add_widget(screen)
    settle()
    assert last.to_window(*last.center)[1] < 0
    assert _surface(last)[1] == "BG"


def test_a_disabled_or_hidden_text_is_not_held_to_a_ratio(phone, dark_blue):
    card = _on_a_card(phone, ThemedLabel(text="off", color=GREY, disabled=True),
                      ThemedLabel(text="gone", color=GREY, opacity=0))
    assert _low_contrast(card) == {}


def test_a_fill_beside_the_text_is_not_under_it(phone, dark_blue):
    row = BoxLayout()
    fill_background(row, C.BG_CARD)
    row.add_widget(Widget())
    text = ThemedLabel(text="right", color=C.TEXT)
    row.add_widget(text)
    phone.add_widget(row)
    settle()
    with row.canvas.before:  # a strip over the row's left half only, drawn after its card fill
        Color(*C.GO)
        Rectangle(pos=row.pos, size=(row.width / 2 - dp(1), row.height))
    assert _surface(text)[1] == "BG_CARD"


@pytest.mark.parametrize(("fill_alpha", "box_opacity"), [(0.5, 1.0), (1.0, 0.5)])
def test_a_translucent_or_faded_fill_is_seen_over_what_is_under_it(phone, dark_blue, fill_alpha, box_opacity):
    screen, box = BoxLayout(), BoxLayout(opacity=box_opacity)
    fill_background(screen, C.BG)
    with box.canvas.before:
        Color(*C.GO[:3], fill_alpha)
        fill = Rectangle()
    box.bind(pos=lambda w, pos: setattr(fill, "pos", pos), size=lambda w, size: setattr(fill, "size", size))
    text = ThemedLabel(text="on it")
    box.add_widget(text)
    screen.add_widget(box)
    phone.add_widget(screen)
    settle()
    expected = _over((*C.resolve(C.GO)[:3], 0.5), C.resolve(C.BG))
    assert all(abs(a - b) < 0.002 for a, b in zip(_surface(text)[0], expected, strict=True))


def test_a_fields_hint_is_measured_until_it_has_text(phone, dark_blue):
    field = TextInput(hint_text="name", hint_text_color=GREY, foreground_color=C.resolve(C.TEXT),
                      background_color=C.resolve(C.BG_CARD))
    card = _on_a_card(phone, field)
    assert (GREY_NAME, "BG_CARD", BODY_FLOOR) in _low_contrast(card)
    field.text = "Mock"
    assert _low_contrast(card) == {}


def test_a_text_the_contrast_check_cant_read_stops_it(phone, dark_blue):
    with pytest.raises(AssertionError, match="colours a part"):
        list(_drawn_texts(_on_a_card(phone, ThemedLabel(text="[color=ff0000]red[/color] text", markup=True))))
    bare = ThemedLabel(text="on nothing")
    phone.add_widget(bare)
    settle()
    with pytest.raises(AssertionError, match="nothing is drawn"):
        list(_drawn_texts(bare))


def test_a_control_under_48_dp_is_found_by_its_height_or_its_width(phone):
    box = BoxLayout()
    for width, height in ((100, 48), (100, 40), (40, 48)):  # Kivy's Button: the app's controls hold the floor
        box.add_widget(Button(text="Go", size_hint=(None, None), width=dp(width), height=dp(height)))
    box.add_widget(ThemedLabel(text="no control", size_hint=(None, None), size=(dp(20), dp(20))))
    phone.add_widget(box)
    settle()
    assert _small_controls(box, "settings section 1") == {("settings", "Button", 40, False),
                                                          ("settings", "Button", 0, True)}


@pytest.mark.parametrize(("row_height", "found"), [(30, {("settings", "StyledButton", "BoxLayout")}), (48, set())])
def test_a_control_past_its_row_is_found(phone, row_height, found):
    row = BoxLayout(size_hint_y=None, height=dp(row_height))
    row.add_widget(StyledButton(text="Go"))
    phone.add_widget(row)
    settle()
    assert _outside_their_row(row.parent, "settings section 1") == found


@pytest.mark.parametrize(("gap", "found"), [(4, {("settings", "StyledButton", "StyledButton", 4)}), (8, set())])
def test_neighbouring_controls_closer_than_a_fingers_room_are_found(phone, gap, found):
    row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(gap))
    for text in ("Go", "Stop"):
        row.add_widget(StyledButton(text=text))
    phone.add_widget(row)
    settle()
    assert _crowded(phone, "settings section 1") == found


def test_one_choices_options_and_a_control_under_a_surface_are_not_neighbours(phone):
    toggle = ChoiceToggle([("a", "One"), ("b", "Two")], "a", lambda *_a: None, button={}, size_hint_y=None,
                          height=dp(48))
    covered = StyledButton(text="Under", size_hint=(None, None), size=(dp(100), dp(48)), pos=(0, dp(100)))
    surface = ModalScrim(size_hint=(None, None), size=(dp(200), dp(100)), pos=(0, dp(90)))  # the end card's
    surface.add_widget(StyledButton(text="Over", size_hint=(None, None), size=(dp(100), dp(48))))
    radios = [ThemedCheckBox(group="metric", size_hint=(None, None), size=(dp(48), dp(48)), pos=(dp(250), y))
              for y in (dp(200), dp(248))]  # one radio group, touching
    for widget in (toggle, covered, surface, *radios):
        phone.add_widget(widget)
    settle()
    assert _crowded(phone, "settings section 1") == set()


def test_radios_of_two_groups_are_neighbours(phone):
    for group, y in (("one", dp(200)), ("two", dp(248))):
        phone.add_widget(ThemedCheckBox(group=group, size_hint=(None, None), size=(dp(48), dp(48)), pos=(dp(250), y)))
    settle()
    assert _crowded(phone, "settings section 1") == {("settings", "ThemedCheckBox", "ThemedCheckBox", 0)}


@pytest.mark.parametrize(("text", "capitals"), [
    ("Save notes", []),
    ("Save Notes", ["Notes"]),
    ("+ Add Segment", ["Segment"]),
    ("+ Label", []),
    ("Scan paired MindWave devices", []),
    ("Raw EEG", []),
    ("Settings › Device", []),
    ("Timer / Program", []),
    ("Shamatha 70 · 20m 00s · Streak 4m 30s", []),
    ("Mode: Demo Mode", ["Mode"]),
    ("What Start runs", []),
    ("Sat 3 Oct (1 session)", []),
    ("Band Power (whole session)", ["Power"]),
    ("Android's battery optimisation", []),
    ("The MindWave's battery", []),
    ("Slot A", ["A"]),
    ("IDLE", ["IDLE"]),
    ("Status: LIVE", ["LIVE"]),
    ("EEG, CSV or ZIP", []),
    ("User 'Mock profile' already exists", []),
])
def test_sentence_case_allows_a_capital_only_at_a_start_in_a_name_or_an_acronym(text, capitals):
    assert capitalised_inside(text) == capitals


@pytest.mark.parametrize(("text", "prose"), [
    ("Save Notes", False),
    ("New label…", False),
    ("Timer end sound (optional)", False),
    ("No EEG data. Session stopped.", True),
    ("Tap Start to begin.", True),
    ("Found 2 MindWave devices.\nPick the one you want to use", True),
])
def test_a_text_of_sentences_or_lines_is_prose(text, prose):
    assert is_prose(text) is prose
