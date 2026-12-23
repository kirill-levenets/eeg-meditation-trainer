"""The on-screen keyboard (#167): Android slides the window so the field being typed in stays above the keyboard."""
from kivy.core.window import Window


def test_the_app_keeps_the_focused_field_above_the_keyboard(fresh_app):
    assert Window.softinput_mode == "below_target"

