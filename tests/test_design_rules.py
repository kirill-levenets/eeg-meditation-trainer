"""The design rules a test can hold (docs/architecture/ui-design.md): text contrast (rule 2), control size (rule 3) and
sentence case (rule 20), on every view of tests/_views.py. Each holds today's violations, #182's inventory: a list a
fix shortens and nothing may lengthen."""

import calendar
import functools
import gc
import re

import pytest
from kivy.core.text.markup import MarkupLabel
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
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.switch import Switch
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.ui.theme import THEMES, C, Card, F, ThemedLabel, _contrast, fill_background
from app.ui.widgets.popups import paint_panel
from app.ui.widgets.styled_button import StyledButton
from tests._app import settle
from tests._design_inventory import LOW_CONTRAST, SMALL_CONTROLS, TITLE_CASE
from tests._views import VIEWS, check_views, opacity, shown, up

BODY_FLOOR, LARGE_FLOOR = 4.5, 3.0  # the HIG's table: up to 17 pt; 18 pt up and bold; glyphs, as WCAG's graphics
LARGE_TEXT = 18  # dp at the Normal text size
MIN_CONTROL = 48  # dp, Android's minimum touch target


@pytest.fixture(autouse=True)
def theme_put_back():
    gc.collect()  # a theme switch looks at every themed widget alive, the earlier tests' uncollected ones included
    start = C.theme_name
    yield
    C.set_theme(start)


@pytest.fixture
def panel(phone):
    """The phone holder painted as a popup's panel: the surface a dialog's content, shown out of its popup, is on."""
    paint_panel(phone)
    return phone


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


def test_text_reaches_its_contrast_floor_on_its_surface_but_for_the_known_pairs(panel):
    """Rule 2, in all four themes: 4.5:1, or 3:1 for text of 18 dp up, bold text and glyphs."""
    assert F.SCALE == 1.0
    assert _merged(check_views(panel, _low_contrast)) == LOW_CONTRAST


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


def test_a_control_is_at_least_48_dp_each_way_but_for_the_known_sizes(phone):
    """Rule 3. Sizes are in dp, which no screen density changes."""
    assert set().union(*check_views(phone, _small_controls)) == SMALL_CONTROLS


# What keeps its capital inside a sentence: product and proper names, months and days. An acronym (EEG) does by its form.
NAMES = {"Android", "Bluetooth", "Hz", "Kivy", "MindWave", "NeuroSky", "Shamatha",
         *calendar.month_name, *calendar.month_abbr, *calendar.day_name, *calendar.day_abbr}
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
    """The words of a one-line text that start with a capital without starting it, a name or an acronym: sentence
    case has none. For the app's own English texts, which is every text it shows."""
    found = []
    for run in _STARTS.split(text):
        words = [word for word in run.split() if any(char.isalnum() for char in word)]
        for word in words[1:]:
            bare = word.rstrip(".,;:!?…)]'\"”’").removesuffix("'s").removesuffix("’s")
            if bare[:1].isupper() and not (len(bare) > 1 and bare.isupper()) and bare not in NAMES:
                found.append(bare)
    return found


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
    return {text for text in texts if not is_prose(text) and capitalised_inside(text)}


def test_every_one_line_text_is_in_sentence_case_but_for_the_known_ones(phone):
    """Rule 20: buttons, titles, section names, field labels and hints."""
    assert set().union(*check_views(phone, _title_case)) == TITLE_CASE


# ── The checks themselves ────────────────────────────────────────────

MUTED_ON_CARD = 2.89  # TEXT_MUTED (0.40, 0.40, 0.46) on BG_CARD (0.12, 0.12, 0.18), Dark Blue: WCAG's formula by hand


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
    muted, plain = ThemedLabel(text="muted", color=C.TEXT_MUTED), ThemedLabel(text="plain", color=C.TEXT)
    card = _on_a_card(phone, muted, plain)
    assert _surface(muted)[1] == "BG_CARD"
    assert _low_contrast(card)[("TEXT_MUTED", "BG_CARD", BODY_FLOOR)]["Dark Blue"] == MUTED_ON_CARD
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
    button, faded = StyledButton(text="Go", bg_color=C.ACCENT), ThemedLabel(text="faded", color=C.TEXT, opacity=0.3)
    card = _on_a_card(phone, button, faded)
    assert _surface(button._label)[1] == "ACCENT"
    low = _low_contrast(card)
    assert [pair for pair in low if pair[1] == "ACCENT"] == []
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
    card = _on_a_card(phone, ThemedLabel(text="off", color=C.TEXT_MUTED, disabled=True),
                      ThemedLabel(text="gone", color=C.TEXT_MUTED, opacity=0))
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
        Color(*C.ACCENT)
        Rectangle(pos=row.pos, size=(row.width / 2 - dp(1), row.height))
    assert _surface(text)[1] == "BG_CARD"


@pytest.mark.parametrize(("fill_alpha", "box_opacity"), [(0.5, 1.0), (1.0, 0.5)])
def test_a_translucent_or_faded_fill_is_seen_over_what_is_under_it(phone, dark_blue, fill_alpha, box_opacity):
    screen, box = BoxLayout(), BoxLayout(opacity=box_opacity)
    fill_background(screen, C.BG)
    with box.canvas.before:
        Color(*C.ACCENT[:3], fill_alpha)
        fill = Rectangle()
    box.bind(pos=lambda w, pos: setattr(fill, "pos", pos), size=lambda w, size: setattr(fill, "size", size))
    text = ThemedLabel(text="on it")
    box.add_widget(text)
    screen.add_widget(box)
    phone.add_widget(screen)
    settle()
    expected = _over((*C.resolve(C.ACCENT)[:3], 0.5), C.resolve(C.BG))
    assert all(abs(a - b) < 0.002 for a, b in zip(_surface(text)[0], expected, strict=True))


def test_a_fields_hint_is_measured_until_it_has_text(phone, dark_blue):
    field = TextInput(hint_text="name", hint_text_color=C.resolve(C.TEXT_MUTED), foreground_color=C.resolve(C.TEXT),
                      background_color=C.resolve(C.BG_CARD))
    card = _on_a_card(phone, field)
    assert ("TEXT_MUTED", "BG_CARD", BODY_FLOOR) in _low_contrast(card)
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
    for width, height in ((100, 48), (100, 40), (40, 48)):
        box.add_widget(StyledButton(text="Go", size_hint=(None, None), width=dp(width), height=dp(height)))
    box.add_widget(ThemedLabel(text="no control", size_hint=(None, None), size=(dp(20), dp(20))))
    phone.add_widget(box)
    settle()
    assert _small_controls(box, "settings section 1") == {("settings", "StyledButton", 40, False),
                                                          ("settings", "StyledButton", 0, True)}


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
    ("Mode: Mock Data", ["Data"]),
    ("Sat 3 Oct (1 session)", []),
    ("Band Power (whole session)", ["Power"]),
    ("Android's battery optimisation", []),
    ("The MindWave's battery", []),
    ("Slot A", ["A"]),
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
