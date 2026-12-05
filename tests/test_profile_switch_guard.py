"""A profile switch: refused mid-session, where it would reload timer/threshold/sound settings under the running
session, and otherwise answered by a toast that names the profile (#121)."""
import pytest

import app.ui.app_manager as am
from tests._app import frames, popup_titles, reload_with, tap_profile


@pytest.fixture
def app(fresh_app):
    """The app on its profile (`app.mine`, threshold 60), with a profile B (`app.other`, threshold 85) to switch to."""
    app = fresh_app
    reload_with(app, threshold="60")
    app.mine, app.other = app._current_user_id, app._db.create_user("B")
    app._db.set_user_setting(app.other, "threshold", "85")
    app._db.set_user_setting(app.other, "use_mock", "True")
    app._profiles.refresh()
    return app


@pytest.fixture
def toasts(monkeypatch) -> list[str]:
    shown = []
    monkeypatch.setattr(am, "show_toast", shown.append)
    return shown


def _current(app) -> str:
    return app._settings_screen.profile._current_label.text


def test_switch_is_refused_while_a_session_runs(app, toasts):
    mine = _current(app)
    app._controls.start()
    app._settings_screen.profile._current_label.text = "Current: B"  # what the picker's tap showed
    tap_profile(app, "B")
    frames()
    assert app._current_user_id == app.mine and popup_titles() == ["Session in progress"] and toasts == []
    assert app._settings_screen.threshold.value == 60  # B's settings were not loaded under the running session
    assert _current(app) == mine  # the picker snapped back


def test_switch_proceeds_when_idle(app):
    app._settings_screen.threshold.value = 62  # changed, not yet saved
    app._profiles.on_switch(app.other)
    frames()
    assert app._current_user_id == app.other and popup_titles() == []
    assert app._settings_screen.threshold.value == 85 and _current(app) == "Current: B"
    assert app._db.get_user_setting(app.mine, "threshold") == "62"  # the first profile's settings were saved first


def test_a_tap_on_another_profile_names_it_in_a_toast(app, toasts):
    tap_profile(app, "B")
    frames()
    assert app._current_user_id == app.other and toasts == ["Profile: B"]


def test_a_tap_on_the_active_profile_names_it_too(app, toasts):
    name = app._db.get_user(app.mine)["name"]
    tap_profile(app, name)
    frames()
    assert app._current_user_id == app.mine and toasts == [f"Profile: {name}"]
