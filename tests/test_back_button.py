"""Android hardware-back (key 27) handling: overlay close / navigate / double-exit."""
import time

import pytest
from kivy.core.window import Window
from kivy.uix.modalview import ModalView

import app.ui.app_manager as am
from app.crash_handler import CrashDialog, Report
from tests._app import frames_until, open_detail, saved_session


@pytest.fixture
def app(fresh_app, monkeypatch):
    """The app on its Session screen; `app.toasts` and `app.stops` record what a back press said and whether it
    exited."""
    app = fresh_app
    app.toasts, app.stops = [], []
    monkeypatch.setattr(am, "show_toast", app.toasts.append)
    monkeypatch.setattr(app, "stop", lambda: app.stops.append(True))
    return app


def _back(app, key: int = 27) -> bool:
    return app._nav.on_keyboard(Window, key, 0, None, [])


@pytest.fixture
def press_back(app):
    """Back as Android sends it, to every handler; one that none takes would make Kivy leave the app, and fails."""
    left = []

    def leaving(*_args, **_kwargs) -> bool:
        left.append(True)
        return True  # stays open

    def press() -> None:
        Window.dispatch("on_keyboard", 27, 0, None, [])
        assert left == [], "no handler took the key"

    Window.bind(on_request_close=leaving)
    yield press
    Window.unbind(on_request_close=leaving)


def test_non_back_key_ignored(app):
    assert _back(app, key=97) is False  # 'a'
    assert app.toasts == []


@pytest.mark.parametrize("closes", [True, False])
def test_back_over_a_popup_closes_it_or_does_nothing_and_never_leaves_the_app(app, press_back, closes):
    app._nav.switch("history")
    modal, dismissed = ModalView(auto_dismiss=closes), []
    modal.bind(on_dismiss=lambda *_a: dismissed.append(True))
    modal.open(animation=False)
    try:
        press_back()
        assert dismissed == [True] * closes and app._sm.current == "history" and app.stops == []
    finally:
        modal.dismiss(animation=False)


def _report(app, fatal: bool = False) -> CrashDialog:
    """The dialog of a report just shown."""
    CrashDialog.show(Report("Report", (("App", "1.0"),), "Detail", "line 1"), app=app, fatal=fatal)
    return CrashDialog._shown  # held by the test, so only its own unbind gives the key back


def test_back_closes_a_report(app, press_back):
    report = _report(app)
    Window.dispatch("on_keyboard", 97, 0, "a", [])
    assert CrashDialog._shown is report
    press_back()
    frames_until(lambda: report.popup.parent is None)
    assert CrashDialog._shown is None and app._sm.current == "live_session" and app.stops == []
    press_back()
    assert app.toasts == ["Press back again to exit"]


def test_back_leaves_a_crashs_report_open(app, press_back):
    report = _report(app, fatal=True)
    press_back()
    press_back()
    assert CrashDialog._shown is report and app.stops == [] and app.toasts == []
    report._on_dismiss(None)
    frames_until(lambda: report.popup.parent is None)
    assert app.stops == [True]


@pytest.mark.parametrize("picker_on_top", [True, False])
def test_back_at_the_profile_picker_never_closes_a_report_it_covers(app, press_back, picker_on_top):
    # A failed migration's report and the picker come up together, on a new database without a profile.
    first, second = (_report, _gate) if picker_on_top else (_gate, _report)
    opened = [first(app), second(app)]
    press_back()
    if picker_on_top:
        assert CrashDialog._shown is opened[0] and app.toasts == ["Press back again to exit"]
    else:
        assert CrashDialog._shown is None and app.toasts == []
    assert app._gate.shown() and app.stops == []


def _gate(app) -> None:
    app._deactivate_user()
    app._gate.open(0)
    frames_until(app._gate.shown)


def test_fullscreen_overlay_closes(app):
    app._fullscreen.present(app._live_screen.graphs.metrics)
    assert app._fullscreen.is_open
    assert _back(app) is True
    assert not app._fullscreen.is_open and app._sm.current == "live_session" and app.toasts == []


def test_diary_back(app):
    open_detail(app, saved_session(app))
    assert app._sm.current == "diary"
    assert _back(app) is True
    assert app._sm.current == "history"


@pytest.mark.parametrize("screen", ["history", "settings"])
def test_a_tab_navigates_to_session(app, screen):
    app._nav.switch(screen)
    assert _back(app) is True
    assert app._sm.current == "live_session" and app.toasts == [] and app.stops == []


def test_root_first_press_toasts_no_exit(app):
    assert _back(app) is True
    assert app.toasts == ["Press back again to exit"] and app.stops == []
    assert app._nav._last_back > 0.0


def test_root_double_press_exits(app):
    assert _back(app) is True and _back(app) is True
    assert app.stops == [True] and app.toasts == ["Press back again to exit"]


def test_root_slow_second_press_does_not_exit(app):
    app._nav._last_back = time.time() - 5.0  # the first press, more than 2 s ago
    assert _back(app) is True
    assert app.stops == [] and app.toasts == ["Press back again to exit"]


def test_a_switch_from_code_marks_its_screens_tab(app):
    app._nav.switch("settings")  # as a flow does (Start asking for a headset)
    assert app._bottom_nav.active_tab == "settings"
    _back(app)  # off the Session screen: back to it
    assert (app._sm.current, app._bottom_nav.active_tab) == ("live_session", "session")


def test_entering_the_session_screen_shows_the_length_picked(app):
    app._nav.switch("settings")
    app._program_settings.on_duration(45)
    app._nav.on_tab("session")
    assert app._live_screen.controls.duration.button.text == "45m"
