"""UserSettings' settle: a continuous input is written once it has stopped changing for the settle window."""
from unittest.mock import MagicMock

import pytest

from app.settings.registry import INT, held
from app.ui.user_settings import UserSettings
from tests._app import KIVY_CLOCK

WINDOW = UserSettings.SETTLE_S


@pytest.fixture
def settings():
    s = UserSettings(MagicMock(), user_id=lambda: 1)
    s.register([held("width", INT, 1, lambda _v: None, settle=True)])
    with KIVY_CLOCK.held():
        yield s


def _written(settings) -> list:
    return [c.args[1:] for c in settings._db.set_user_setting.call_args_list]


def test_a_drag_that_goes_on_past_the_window_is_written_once_after_it_stops(settings):
    settings.change("width", 2)
    KIVY_CLOCK.advance(WINDOW * 2 / 3)
    settings.change("width", 3)  # still moving: the window starts again
    KIVY_CLOCK.advance(WINDOW * 2 / 3)
    assert _written(settings) == []  # longer than one window since the first change, shorter since the last
    KIVY_CLOCK.advance(WINDOW)
    KIVY_CLOCK.advance(WINDOW)  # a second write would show by now
    assert _written(settings) == [("width", "3")]


def test_nothing_is_written_while_a_profile_loads(settings):
    with settings.loading():
        settings.change("width", 4)
    KIVY_CLOCK.advance(WINDOW)
    assert _written(settings) == [] and settings.value("width") == 4  # applied, not written back
