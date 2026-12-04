"""The on-screen keyboard (#167): Android slides the window so the field being typed in stays above the keyboard."""
from kivy.core.window import Window


def test_the_app_keeps_the_focused_field_above_the_keyboard(fresh_app):
    assert Window.rotation == 0 and Window.softinput_mode == "below_target"


def test_a_rotated_screen_leaves_the_window_where_it_is(fresh_app):
    """Kivy places the field on the unrotated screen, so Android would slide a rotated window the wrong way."""
    for rotation, mode in ((180, ""), (90, ""), (0, "below_target")):
        fresh_app._user_settings.change("rotation", rotation)
        assert Window.rotation == rotation and Window.softinput_mode == mode
