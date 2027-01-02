"""The active profile's badge on every screen (#121): its letter and colour, a switch and a delete, the text sizes, and
that a tap on it opens the profiles (#211)."""
import pytest
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.widget import Widget

from app.session.manager import SessionState
from app.ui.hooks import wire
from app.ui.theme import TEXT_SIZES, THEMES, F, S, _contrast, readable_fg
from app.ui.widgets.profile_badge import ProfileBadge, initial, profile_colour, title_row
from tests._app import frames, frames_until, last_used, on_window, settle, start_ticked_by_hand, tap_profile

PROFILE_COLOURS = [profile_colour(uid) for uid in range(1, 9)]


def _circle(badge: ProfileBadge) -> RoundedRectangle:
    [circle] = [instr for instr in badge.button.canvas.before.children if isinstance(instr, RoundedRectangle)]
    return circle


def _disc(badge: ProfileBadge) -> tuple[float, ...]:
    """The colour its circle is drawn in."""
    instructions = badge.button.canvas.before.children
    at = instructions.index(_circle(badge))
    rgba = next(instr for instr in reversed(instructions[:at]) if isinstance(instr, Color)).rgba
    return tuple(round(v, 3) for v in rgba)  # stored as 32-bit floats


def _badges(app) -> dict[str, ProfileBadge]:
    """Each screen's badge, by the screen's name: one each."""
    found = {screen.name: [w for w in screen.walk(restrict=True) if isinstance(w, ProfileBadge)] for screen in app._sm.screens}
    assert all(len(badges) == 1 for badges in found.values()), found
    return {name: badges[0] for name, badges in found.items()}


def _shown(app) -> set[tuple]:
    """What the screens' badges show: a letter and a colour each, or nothing."""
    return {(badge.button.text, _disc(badge)) if badge.children else () for badge in _badges(app).values()}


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


def test_its_widest_letters_fit_the_circle_at_every_text_size(badge):
    badge.show(1, "Anna")
    scale = F.SCALE
    try:
        for size, name in TEXT_SIZES:
            F.set_scale(size)
            square = _circle(badge).size[0] / 2 ** 0.5  # the square inside the circle
            for letter in ("W", "Ж", "Ш"):
                glyph = CoreLabel(text=letter, font_size=badge.button.font_size, bold=True)
                glyph.refresh()
                assert max(glyph.texture.size) <= square, (name, letter)
    finally:
        F.set_scale(scale)


def test_its_letter_reads_on_its_circle_for_every_profile(badge):
    for uid in range(1, 9):
        badge.show(uid, "Anna")
        assert _contrast(badge.button._label.color, _disc(badge)) >= 4.5, uid


def test_the_circle_stands_in_the_middle_of_a_full_touch_box_and_takes_only_its_own_width_in_a_row(badge):
    """So its right edge is the page's margin, where the controls under it end, and the texts beside it lose no width."""
    badge.pos = (40, 40)
    badge.show(1, "Anna")
    settle()
    circle, button = _circle(badge), badge.button
    assert button.size == [S.TOUCH, S.TOUCH] and circle.radius[0] == (dp(16), dp(16))
    assert tuple(circle.pos) == (badge.x, badge.center_y - dp(16)) and tuple(circle.size) == (badge.width, dp(32))
    assert button.center == badge.center and button._label.center == pytest.approx(badge.center)


@pytest.mark.parametrize("move", [{"x": 200}, {"y": 300}, {"pos": (90, 120)}])
def test_the_circle_goes_where_its_letter_goes_at_each_single_move(move):
    """A screen laid out for the first time moves it once, and nothing draws it again after that."""
    badge = ProfileBadge()
    badge.show(1, "Anna")
    for name, value in move.items():
        setattr(badge, name, value)
    circle = _circle(badge)
    assert (circle.pos[0] + dp(16), circle.pos[1] + dp(16)) == tuple(badge.center) == tuple(badge.button.center)


def test_its_letter_is_under_half_of_its_circle_at_every_text_size(badge):
    badge.show(1, "Anna")
    scale = F.SCALE
    try:
        for size, name in TEXT_SIZES:
            F.set_scale(size)
            assert badge.button.font_size < 0.5 * _circle(badge).size[0], name
    finally:
        F.set_scale(scale)


def test_no_profile_shows_no_circle_and_takes_no_tap(badge):
    opened = []
    wire(badge, on_open=lambda: opened.append(True))
    badge.show(1, "Anna")
    badge.show(None)
    settle()
    touch = UnitTestTouch(*badge.to_window(*badge.center))
    assert badge.children == [] and not touch.touch_down() and not badge.on_touch_down(touch)
    badge.show(1, "Anna")
    settle()
    touch = UnitTestTouch(*badge.to_window(*badge.center))
    touch.touch_down()
    touch.touch_up()
    assert opened == [True]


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
    assert _shown(app) == {()}


def test_the_profile_the_app_starts_on_is_marked(build_app):
    app = build_app(last_used("Zed"))
    assert _shown(app) == _marks(app._current_user_id, "Zed")


def _tap(app, badge: ProfileBadge, across: float = 0.0) -> None:
    """A finger on it, `across` px off its middle."""
    frames_until(lambda: not app._sm.transition.is_active)  # a screen still coming in takes no touch
    touch = UnitTestTouch(*badge.to_window(badge.center_x + across, badge.center_y))
    touch.touch_down()
    touch.touch_up()
    frames()


def _open_folds(app) -> list[str]:
    return [fold._header.text for fold in app._settings_screen._accordion._sections if not fold._collapsed]


def test_a_tap_on_it_opens_the_profiles_from_every_screen(app):
    """On Settings too, whatever fold is open there and however far down the page is."""
    with on_window(app._float_root):
        for name, badge in _badges(app).items():
            app._settings_screen.show_programs()
            app._nav.switch(name)
            frames()
            _tap(app, badge)
            assert app._sm.current == "settings" and app._bottom_nav.active_tab == "settings", name
            assert _open_folds(app) == ["User profile"], name


@pytest.mark.parametrize("across", [-dp(23), dp(23)])
def test_a_tap_beside_the_circle_within_its_touch_box_counts(app, across):
    """Over the row's gap and in the page's margin, outside the row itself."""
    with on_window(app._float_root):
        for name, badge in _badges(app).items():
            app._nav.switch(name)
            app._settings_screen.show_programs()
            frames()
            _tap(app, badge, across)
            assert _open_folds(app) == ["User profile"], name


def test_during_a_session_it_opens_the_profiles_and_the_switch_is_what_is_refused(app):
    with on_window(app._float_root):
        start_ticked_by_hand(app, ticks=2)
        _tap(app, app._live_screen.header.profile_badge)
        assert _open_folds(app) == ["User profile"] and app._sm.current == "settings"
        tap_profile(app, "Boris")
        frames()
        assert app._current_user_id == app.mine and app._session.manager.state is SessionState.RUNNING
