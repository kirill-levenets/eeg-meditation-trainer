"""The active profile's badge on every screen (#121): its letter and colour, a switch and a delete, the text sizes, and
that it takes no touch."""
import pytest
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse
from kivy.tests.common import UnitTestTouch
from kivy.uix.widget import Widget

from app.ui.theme import TEXT_SIZES, THEMES, F, _contrast, readable_fg
from app.ui.widgets.profile_badge import ProfileBadge, initial, profile_colour, title_row
from tests._app import frames, frames_until, last_used, settle, tap_profile

PROFILE_COLOURS = [profile_colour(uid) for uid in range(1, 9)]


def _disc(badge: ProfileBadge) -> tuple[float, ...]:
    """The colour its circle is drawn in."""
    instructions = badge.canvas.before.children
    at = next(i for i, instr in enumerate(instructions) if isinstance(instr, Ellipse))
    rgba = next(instr for instr in reversed(instructions[:at]) if isinstance(instr, Color)).rgba
    return tuple(round(v, 3) for v in rgba)  # stored as 32-bit floats


def _badges(app) -> dict[str, ProfileBadge]:
    """Each screen's badge, by the screen's name: one each."""
    found = {screen.name: [w for w in screen.walk(restrict=True) if isinstance(w, ProfileBadge)] for screen in app._sm.screens}
    assert all(len(badges) == 1 for badges in found.values()), found
    return {name: badges[0] for name, badges in found.items()}


def _shown(app) -> set[tuple[str, tuple[float, ...]]]:
    """What the screens' badges show: a letter and a colour each."""
    return {(badge.text, _disc(badge)) for badge in _badges(app).values()}


def _marks(uid: int, name: str) -> set[tuple[str, tuple[float, ...]]]:
    return {(initial(name), tuple(round(v, 3) for v in (*profile_colour(uid), 1.0)))}


@pytest.mark.parametrize("name, letter", [("anna", "A"), ("élan", "É"), ("олег", "О"), ("7 days", "7"),
                                          ("😀 Bo", "B"), ("--", "?"), ("", "?")])
def test_the_letter_is_the_names_first_letter_or_digit(name, letter):
    assert initial(name) == letter


def test_eight_profiles_get_eight_colours_and_the_ninth_the_firsts_again():
    assert len(set(PROFILE_COLOURS)) == 8 and profile_colour(9) == profile_colour(1)


@pytest.mark.parametrize("colour", PROFILE_COLOURS)
def test_each_colour_carries_its_letter_and_reads_on_every_theme(colour):
    assert _contrast(readable_fg(colour), colour) >= 4.5  # a small text's floor (WCAG AA)
    for theme, palette in THEMES.items():
        assert _contrast(colour, palette["BG"][:3]) >= 3.0, theme  # a graphic's floor


@pytest.fixture
def badge():
    badge = ProfileBadge()
    Window.add_widget(badge)
    yield badge
    Window.remove_widget(badge)


def test_it_grows_with_the_text_and_its_widest_letters_fit_the_circle(badge):
    scale, sides = F.SCALE, []
    try:
        for size, name in TEXT_SIZES:
            F.set_scale(size)
            sides.append(badge.width)
            square = badge.width / 2 ** 0.5  # the square inside the circle
            for letter in ("W", "Ж", "Ш"):
                glyph = CoreLabel(text=letter, font_size=badge.font_size, bold=True)
                glyph.refresh()
                assert max(glyph.texture.size) <= square, (name, letter)
    finally:
        F.set_scale(scale)
    assert sides[0] < sides[1] and badge.height == badge.width


def test_it_takes_no_touch(badge):
    badge.show(1, "Anna")
    settle()
    touch = UnitTestTouch(*badge.to_window(*badge.center))
    assert not badge.on_touch_down(touch)


def test_its_letter_reads_on_its_circle_for_every_profile(badge):
    for uid in range(1, 9):
        badge.show(uid, "Anna")
        assert _contrast(badge.color, _disc(badge)) >= 4.5 and badge.disabled_color == badge.color, uid


def test_its_circle_is_drawn_under_its_letter(badge):
    badge.x = 40
    badge.show(1, "Anna")
    settle()  # the window centres it
    disc = next(instr for instr in badge.canvas.before.children if isinstance(instr, Ellipse))
    assert badge.y > 0 and tuple(disc.pos) == tuple(badge.pos) and tuple(disc.size) == tuple(badge.size)


def test_no_profile_shows_no_circle_and_no_letter(badge):
    badge.show(1, "Anna")
    badge.show(None)
    assert badge.text == "" and _disc(badge)[3] == 0


def test_a_title_row_grows_with_its_title_and_centres_what_sits_beside_it():
    beside = Widget(size_hint=(None, None), size=(30, 30))
    row = title_row(ProfileBadge(), "Settings", beside)
    Window.add_widget(row)
    scale = F.SCALE
    try:
        for size, name in TEXT_SIZES:
            F.set_scale(size)
            settle()
            title = row.children[-1]
            assert title.size == title.texture_size and row.height >= title.height, name  # the title not cut off
            assert beside.center_y == pytest.approx(row.center_y), name
    finally:
        F.set_scale(scale)
        Window.remove_widget(row)


@pytest.fixture
def app(fresh_app):
    """The app on its profile (`app.mine`), with a profile Boris (`app.other`) to switch to."""
    app = fresh_app
    app.mine, app.other = app._current_user_id, app._db.create_user("Boris")
    app._db.set_user_setting(app.other, "use_mock", "True")
    app._profiles.refresh()
    return app


def test_every_screen_marks_the_active_profile_and_a_tap_on_another_marks_it(app):
    assert _shown(app) == _marks(app.mine, app._db.get_user(app.mine)["name"])
    tap_profile(app, "Boris")
    frames()
    assert _shown(app) == _marks(app.other, "Boris")


def test_a_delete_of_the_active_profile_leaves_no_mark_while_the_gate_is_up(app):
    app._profiles.on_delete(app.mine)
    frames_until(app._gate.shown)
    assert _shown(app) == {("", (0, 0, 0, 0))}


def test_the_profile_the_app_starts_on_is_marked(build_app):
    app = build_app(last_used("Zed"))
    assert _shown(app) == _marks(app._current_user_id, "Zed")
