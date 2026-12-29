"""What may close a locked session: battery optimisation and the maker's power manager. The app explains and opens the
screens at the first session's Start and in Settings › Device; the user decides."""
import sys
import types
from unittest.mock import MagicMock

import pytest

import app.android_jni as android_jni
import app.ui.power_exemption as pe
from app.ui.power_exemption import PowerExemption, advice, maker_screen
from app.ui.settings_screen import SettingsScreen
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.user_picker import UserPickerForm
from tests._app import calls_of, frames, frames_until, popup_titles, tap
from tests._app import popups as open_popups
from tests._context import stub_context


class _Db:
    def __init__(self) -> None:
        self.settings: dict[str, str] = {}

    def get_setting(self, key):
        return self.settings.get(key)

    def set_setting(self, key, value):
        self.settings[key] = value


def _android(monkeypatch):
    phone = types.SimpleNamespace(exempt=False, maker="huawei")
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    monkeypatch.setattr(android_jni, "ignores_battery_optimisation", lambda: phone.exempt)
    monkeypatch.setattr(android_jni, "manufacturer", lambda: phone.maker)
    return phone


@pytest.fixture
def android(monkeypatch):
    """An Android phone whose battery state and maker the test sets."""
    return _android(monkeypatch)


@pytest.fixture
def popups(monkeypatch):
    shown = []

    def _popup(title, message, buttons, *, rows=()):
        popup = MagicMock()
        shown.append(types.SimpleNamespace(title=title, message=message, buttons=buttons, rows=rows, popup=popup))
        return popup

    monkeypatch.setattr(pe, "make_message_popup", _popup)
    return shown


def _power(db=None, section=None):
    return PowerExemption(stub_context(db=db or _Db()), section or MagicMock())


@pytest.mark.parametrize(("exempt", "maker", "want"), [
    (False, "huawei", ["Battery", "App launch"]),
    (True, "honor", ["App launch"]),
    (True, "samsung", ["App info"]),
    (False, "google", ["Battery"]),
    (True, "google", []),
])
def test_the_advice_follows_what_the_phone_needs(exempt, maker, want):
    assert [line.split(":")[0] for line in advice(exempt, maker)] == want
    assert maker_screen(maker) == next((w for w in want if w != "Battery"), None)


def test_off_android_a_start_goes_on_at_once(monkeypatch, popups):
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    db, started = _Db(), []
    _power(db).offer_once(lambda: started.append(1))
    assert popups == [] and db.settings == {} and started == [1]


def test_the_first_start_asks_with_what_the_phone_needs_and_goes_on_from_the_alert(android, popups):
    db, started = _Db(), []
    power = _power(db)
    power.offer_once(lambda: started.append(1))
    [shown] = popups
    assert [b.text for b in shown.rows] == ["Battery", "App launch"]
    assert [b.text for b in shown.buttons] == ["Cancel", "Start session"]
    assert "Manage manually" in shown.message and "Settings › Device" in shown.message
    shown.popup.open.assert_called_once()
    assert started == [] and db.settings == {}  # the session waits for the answer
    shown.buttons[1].dispatch("on_release")
    shown.popup.dismiss.assert_called_once()
    assert started == [1] and db.settings[pe.SHOWN_KEY]
    power.offer_once(lambda: started.append(2))
    assert len(popups) == 1 and started == [1, 2]  # once: Settings keeps the same buttons


def test_a_cancel_starts_nothing_and_the_next_start_asks_again(android, popups):
    db, started = _Db(), []
    power = _power(db)
    power.offer_once(lambda: started.append(1))
    popups[0].buttons[0].dispatch("on_release")
    popups[0].popup.dismiss.assert_called_once()
    assert started == [] and db.settings == {}
    power.offer_once(lambda: started.append(1))
    assert len(popups) == 2 and started == []


def test_a_phone_with_nothing_to_allow_gets_no_alert_and_keeps_it_for_later(android, popups):
    android.exempt, android.maker = True, "google"
    db, started = _Db(), []
    _power(db).offer_once(lambda: started.append(1))
    assert popups == [] and pe.SHOWN_KEY not in db.settings  # should the exemption go, the alert is still to come
    assert started == [1]


def test_an_alert_that_cant_be_shown_doesnt_keep_the_session_from_starting(android, monkeypatch):
    def broken(*_a, **_k):
        raise RuntimeError("a widget error")
    monkeypatch.setattr(pe, "make_message_popup", broken)
    db, started = _Db(), []
    _power(db).offer_once(lambda: started.append(1))
    assert started == [1] and db.settings == {}  # not answered: the next Start tries again


def test_the_alerts_buttons_open_the_screens_and_leave_it_open(android, popups, monkeypatch):
    power = _power()
    opened = []
    monkeypatch.setattr(power, "on_battery_settings", lambda: opened.append("battery"))
    monkeypatch.setattr(power, "on_maker_settings", lambda: opened.append("maker"))
    power.offer_once(lambda: opened.append("started"))
    for row in popups[0].rows:
        row.dispatch("on_release")
    assert opened == ["battery", "maker"]
    popups[0].popup.dismiss.assert_not_called()


def test_battery_asks_androids_dialog_then_falls_back_to_the_list(android, monkeypatch):
    tried = []
    monkeypatch.setattr(android_jni, "settings_intent", lambda action, package=True: (action, package))
    monkeypatch.setattr(android_jni, "open_first", lambda intents, done: (tried.extend(intents), done(False)))
    power = _power()
    power.on_battery_settings()
    assert tried == [("android.settings.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS", True),
                     ("android.settings.IGNORE_BATTERY_OPTIMIZATION_SETTINGS", False)]
    # None opened: said so, not silence.
    power._ctx.toast.assert_called_once_with("Couldn't open the phone's settings. Open the Settings app yourself.")


@pytest.mark.parametrize(("maker", "screens"), [
    ("huawei", [*pe._APP_LAUNCH_SCREENS, "android.intent.action.POWER_USAGE_SUMMARY"]),  # EMUI 12 refuses the first two
    ("xiaomi", []),
])
def test_the_makers_screen_is_app_launch_on_huawei_and_app_info_after_it_or_elsewhere(android, monkeypatch, maker,
                                                                                    screens):
    android.maker = maker
    monkeypatch.setattr(android_jni, "component_intent", lambda package, cls: (package, cls))
    monkeypatch.setattr(android_jni, "settings_intent", lambda action, package=True: action)
    tried = []
    monkeypatch.setattr(android_jni, "open_first", lambda intents, done: tried.extend(intents))
    _power().on_maker_settings()
    assert tried == [*screens, "android.settings.APPLICATION_DETAILS_SETTINGS"]


def test_settings_device_shows_the_row_only_on_android_with_the_buttons_it_needs(android):
    screen = SettingsScreen()
    device = screen.device
    assert device._power_box.parent is None  # off Android refresh() never attaches it
    power = _power(section=device)
    power.refresh()
    content = device._diagnostics_btn.parent
    assert device._power_box.parent is content
    assert content.children.index(device._power_box) == content.children.index(device._diagnostics_btn) + 1  # above it
    assert "battery optimisation is on" in device._power_label.text
    assert [b.text for b in reversed(device._power_buttons.children)] == ["Battery", "App launch"]
    android.exempt, android.maker = True, "google"
    power.refresh()
    assert "off for this app" in device._power_label.text
    assert device._power_buttons.parent is None  # nothing to open: no empty row


def test_settings_device_buttons_reach_the_app(android):
    device = SettingsScreen().device
    calls = []
    device.on_battery_settings = lambda: calls.append("battery")
    device.on_maker_settings = lambda: calls.append("maker")
    _power(section=device).refresh()
    for button in device._power_buttons.children:
        assert isinstance(button, StyledButton)
        button.dispatch("on_release")
    assert sorted(calls) == ["battery", "maker"]


def _scheduled_by_on_start(app, monkeypatch) -> list:
    """What the app's on_start queues, unrun; its process-wide parts (the render log, the startup errors) left out."""
    import app.ui.app_manager as am
    scheduled = []
    with monkeypatch.context() as m:
        m.setattr(am, "flush_pre_app_errors", lambda: None)
        m.setattr(am.render_stats, "start", lambda: None)
        m.setattr(am.Clock, "schedule_once", lambda fn, _timeout=0: scheduled.append(fn))
        app.on_start()
    return scheduled


def test_a_first_run_shows_only_the_profile_popup_and_a_picked_profile_opens_nothing(build_app, monkeypatch, popups):
    app = build_app(lambda db: None)  # no profile yet: the gate's popup comes up
    _android(monkeypatch)
    assert _scheduled_by_on_start(app, monkeypatch) == []
    frames_until(app._gate.shown)
    form = next(w for w in app._gate._gate_popup.walk() if isinstance(w, UserPickerForm))
    form._name_input.text = "me"
    form._on_create_pressed()
    frames_until(lambda: not popup_titles())
    assert app._current_user_id is not None and popups == []


def test_an_app_start_fills_the_device_row_and_opens_nothing(fresh_app, monkeypatch, popups):
    app = fresh_app
    _android(monkeypatch)
    assert _scheduled_by_on_start(app, monkeypatch) == []
    assert "battery optimisation is on" in app._settings_screen.device._power_label.text  # the row at every start
    assert popups == [] and popup_titles() == []


def test_the_session_starts_from_the_alert_its_start_opened(fresh_app, monkeypatch):
    """Start on the Session screen: Cancel leaves it idle, Start session starts the one session."""
    app = fresh_app
    _android(monkeypatch)
    starts = calls_of(monkeypatch, app._controls, "start")
    start = app._live_screen.controls.start
    start.dispatch("on_release")
    assert popup_titles() == ["Locked-screen sessions"] and starts == []
    tap(open_popups()[0].content, "Cancel")
    frames_until(lambda: not popup_titles())
    assert starts == []
    start.dispatch("on_release")
    tap(open_popups()[0].content, "Start session")
    frames_until(lambda: not popup_titles())
    assert starts == [()]


def test_every_return_to_the_app_refreshes_the_row(fresh_app, monkeypatch):
    app = fresh_app
    phone = _android(monkeypatch)
    label = app._settings_screen.device._power_label
    app.on_resume()
    assert "battery optimisation is on" in label.text
    phone.exempt = True  # changed in the phone's settings meanwhile
    app.on_resume()
    frames()
    assert "battery optimisation is off" in label.text


def test_the_rows_buttons_fit_their_row_at_the_largest_text_size(android):
    from app.ui.theme import TEXT_SIZES, F
    F.set_scale(max(scale for scale, _name in TEXT_SIZES))
    try:
        device = SettingsScreen().device
        _power(section=device).refresh()
        for button in device._power_buttons.children:
            assert button.height <= device._power_buttons.height  # a taller one runs into the text above it
    finally:
        F.set_scale(1.0)


def _fake_ui_thread(monkeypatch, activity):
    monkeypatch.setitem(sys.modules, "android", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "android.runnable", types.SimpleNamespace(run_on_ui_thread=lambda fn: fn))
    monkeypatch.setattr(android_jni, "activity", lambda: activity)


def test_a_screen_is_tried_by_opening_it_and_a_missing_one_falls_through(monkeypatch):
    # From Android 11 resolveActivity can't see other apps' screens, so only opening one tells.
    opened = []

    def start(intent):
        if intent.name != "app info":
            raise RuntimeError("ActivityNotFoundException")
        opened.append(intent.name)

    _fake_ui_thread(monkeypatch, types.SimpleNamespace(startActivity=start, getPackageManager=lambda: "pm"))

    def intent(name):  # resolveActivity returns null, as it does for another app's screen from Android 11
        return types.SimpleNamespace(name=name, getComponent=lambda: name, getAction=lambda: None,
                                     resolveActivity=lambda _pm: None)

    results = []
    android_jni.open_first([intent("app launch"), intent("app info")], results.append)
    assert opened == ["app info"] and results == [True]
    android_jni.open_first([intent("app launch")], results.append)
    assert results == [True, False]


def test_a_jni_failure_behind_a_button_says_so_instead_of_crashing(android, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("JavaException: no such class")

    monkeypatch.setattr(android_jni, "settings_intent", broken)
    monkeypatch.setattr(android_jni, "component_intent", broken)
    power = _power()
    power.on_battery_settings()
    power.on_maker_settings()
    assert power._ctx.toast.call_count == 2


def test_without_the_activity_a_screen_says_it_couldnt_open(monkeypatch):
    def gone():
        raise RuntimeError("JavaException: no activity")

    monkeypatch.setitem(sys.modules, "android", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "android.runnable", types.SimpleNamespace(run_on_ui_thread=lambda fn: fn))
    monkeypatch.setattr(android_jni, "activity", gone)
    results = []
    android_jni.open_first(["any screen"], results.append)
    assert results == [False]  # so the button's toast still comes
