"""ThemedCheckBox: Kivy's CheckBox drawn from the palette, a switch on its own and a radio button in a group. Every
stroke reads at rule 2's floor for glyphs (3:1) on what it is drawn on, in all four themes, on and off."""

import pytest
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle

from app.ui.theme import THEMES, C, _contrast, readable_fg
from app.ui.widgets.check_box import ThemedCheckBox
from tests._app import on_window

GLYPH_FLOOR = 3.0


@pytest.fixture(autouse=True)
def theme_put_back():
    start = C.theme_name
    yield
    C.set_theme(start)


def _shapes(box) -> list[tuple[tuple, str]]:
    """(colour, shape) of each shape the box draws, in drawing order."""
    found, colour = [], None
    for item in box.canvas.children:
        if isinstance(item, Color):
            colour = tuple(item.rgba)
        elif isinstance(item, (Ellipse, Line, RoundedRectangle)):
            found.append((colour, type(item).__name__))
    return found


@pytest.mark.parametrize("theme", list(THEMES))
@pytest.mark.parametrize("group", [None, "metric"])
@pytest.mark.parametrize("active", [False, True])
def test_every_stroke_reads_on_what_it_is_drawn_on(theme, group, active):
    C.set_theme(theme)
    shapes = _shapes(ThemedCheckBox(group=group, active=active))
    card = C.resolve(C.BG_CARD)  # an option's row is on a card
    on_track = group is None and active  # a switch that is on draws its knob on its filled track
    track, *rest = shapes
    assert _contrast(track[0], card) >= GLYPH_FLOOR, (theme, group, active, "track or ring")
    for colour, shape in rest:
        under = track[0] if on_track else card
        assert _contrast(colour, under) >= GLYPH_FLOOR, (theme, group, active, shape)


def test_alone_it_is_a_switch_and_in_a_group_a_radio_button():
    switch_on, radio_on = ThemedCheckBox(active=True), ThemedCheckBox(group="metric", active=True)
    assert [shape for _colour, shape in _shapes(switch_on)] == ["RoundedRectangle", "Ellipse"]
    assert [shape for _colour, shape in _shapes(radio_on)] == ["Line", "Ellipse"]
    assert [shape for _colour, shape in _shapes(ThemedCheckBox(group="metric"))] == ["Line"]


def test_a_switch_moves_its_knob_and_fills_its_track_when_turned_on():
    box = ThemedCheckBox()
    off = _shapes(box)
    box.active = True
    on = _shapes(box)
    assert off[0][1] == "Line" and on[0][1] == "RoundedRectangle"
    assert on[0][0][:3] == pytest.approx(C.resolve(C.SELECTED)[:3])


def _knob(box) -> tuple[float, float]:
    """(centre x less the box's, diameter) of the switch's knob."""
    knob = next(item for item in box.canvas.children if isinstance(item, Ellipse))
    return knob.pos[0] + knob.size[0] / 2 - box.center_x, knob.size[0]


def test_a_switchs_knob_says_its_state_without_its_colour():
    """Rule 4: at the right and full size when on, at the left and smaller when off, as Android's switch."""
    box = ThemedCheckBox(size_hint=(None, None), size=(48, 48))
    (off_at, off_size), _ = _knob(box), box.__setattr__("active", True)
    on_at, on_size = _knob(box)
    assert off_at < 0 < on_at and off_size < on_size


def test_a_disabled_switch_or_radio_is_drawn_faded_when_disabled_after_it_is_built():
    for box in (ThemedCheckBox(active=True), ThemedCheckBox(group="metric", active=True)):
        box.disabled = True
        assert all(colour[3] < 0.6 for colour, _shape in _shapes(box)), box.group


@pytest.mark.parametrize("theme", list(THEMES))
def test_it_follows_a_theme_switch(theme):
    """The track's role and the knob's colour on it, which reads on the new track."""
    C.set_theme(next(other for other in THEMES if other != theme))
    box = ThemedCheckBox(active=True)
    with on_window(box):  # off the window, a switch reaches it as it is attached
        C.set_theme(theme)
        (track, _), (knob, _) = _shapes(box)
    assert track[:3] == pytest.approx(C.resolve(C.SELECTED)[:3])
    assert knob[:3] == pytest.approx(readable_fg(C.SELECTED)[:3])


def test_some_two_themes_draw_the_knob_in_another_colour():
    """So the theme-switch test above sees a knob that must be drawn again."""
    assert len({tuple(readable_fg(THEMES[theme]["SELECTED"])[:3]) for theme in THEMES}) > 1


def test_a_radio_in_a_group_keeps_kivys_behaviour():
    first, second = ThemedCheckBox(group="pick", active=True), ThemedCheckBox(group="pick")
    second._do_press()
    assert (first.active, second.active) == (False, True)
