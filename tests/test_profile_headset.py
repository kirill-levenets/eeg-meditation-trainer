"""A profile's headset is its own (#99): a profile load selects the one it saved, or none, closing a link to another
profile's, and a profile without one scans for it. One scan path serves a profile load and Start; a result that
arrives after the profile or its headset changed, or after a session started, does nothing. Only Start opens Settings → Device to pick among several."""

from unittest.mock import MagicMock

import pytest

import app.ui.headset as headset_module
from app.eeg import bt_links
from app.session.session_run import Phase
from app.ui.headset import NOTHING_LISTED
from app.ui.theme import ThemedLabel
from app.ui.widgets.styled_button import StyledButton
from tests._android import fake_permissions
from tests._app import (
    IDLE,
    frames,
    frames_until,
    popups,
    session_buttons,
)
from tests._headset import fake_paired

BLUE = "00:11:22:33:44:01"
GREY = "00:11:22:33:44:02"
SPEAKER = {"name": "JBL Flip", "address": "00:11:22:33:44:09"}


def _mindwave(address: str) -> dict:
    return {"name": "MindWave Mobile", "address": address}


@pytest.fixture
def paired(monkeypatch):
    return fake_paired(monkeypatch)


@pytest.fixture
def app(fresh_app, paired, monkeypatch):
    """The app with the phone's paired devices faked (`paired`) and a reader that starts without Bluetooth, so a
    connect stays in its wait."""
    a = fresh_app

    def reader_started() -> bool:
        a._real_stream._running = True
        return True

    monkeypatch.setattr(a._real_stream, "start", reader_started)
    yield a
    a._db.set_json_setting("bt_device_aliases", {})  # the phone's, not a profile's: gone for the next test
    a._headset.load_aliases()


def _profile(app, name: str, saved: str | None = None) -> int:
    uid = app._db.create_user(name)
    if saved:
        app._db.set_user_setting(uid, "bt_device_address", saved)
        app._db.set_user_setting(uid, "bt_device_name", "MindWave Mobile")
    return uid


def _load(app, uid: int) -> None:
    app._activate_user(uid)


def _saved(app, uid: int) -> str | None:
    return app._db.get_user_setting(uid, "bt_device_address")


def _listed(app) -> set[str]:
    return set(app._settings_screen.device._bt_devices)


def _shown(app) -> str:
    """The headset as the Session screen names it."""
    return app._live_screen.header._device_label.text


def _connecting(app) -> bool:
    """Whether a Start went through to the headset's connect."""
    return app._session.run is not None and app._session.run.phase is Phase.CONNECTING


# ---- a profile load ----


def test_a_profile_without_a_headset_never_shows_another_profiles(app, paired):
    """The issue's example: A has headset X saved, B has none; after a switch to B nothing names X as B's."""
    a, b = _profile(app, "A", saved=BLUE), _profile(app, "B")
    _load(app, a)
    assert app._real_stream._device_address == BLUE
    _load(app, b)
    paired.arrive()  # nothing paired
    assert app._real_stream._device_address is None
    assert app._headset.state() == (None, None)
    assert app._headset.name() == _shown(app) == "No headset"
    assert app._settings_screen.device._device_meta_label.text == "Start looks for a paired MindWave"
    assert _saved(app, b) is None


def test_with_one_mindwave_paired_a_profile_gets_it_saved_and_a_restart_agrees(app, paired):
    paired.devices.append(_mindwave(BLUE))
    b = _profile(app, "B")
    _load(app, b)
    paired.arrive()
    assert app._real_stream._device_address == BLUE
    assert _saved(app, b) == BLUE
    assert _listed(app) == {BLUE}
    app._real_stream.set_device(None)  # the next launch
    _load(app, b)
    assert not paired.queued  # its saved headset: no scan
    assert app._real_stream._device_address == BLUE


def test_with_several_mindwaves_a_load_lists_them_and_leaves_the_pick_to_start(app, paired):
    paired.devices.extend([_mindwave(BLUE), _mindwave(GREY), SPEAKER])
    b = _profile(app, "B")
    _load(app, b)
    paired.arrive()
    assert app._real_stream._device_address is None
    assert _listed(app) == {BLUE, GREY}
    assert app._sm.current == "live_session"
    assert app._settings_screen.device._device_picker_banner.text == ""


def test_with_no_mindwave_a_load_lists_every_paired_device(app, paired):
    paired.devices.append(SPEAKER)
    _load(app, _profile(app, "B"))
    paired.arrive()
    assert app._real_stream._device_address is None
    assert _listed(app) == {SPEAKER["address"]}


def test_a_profile_left_in_the_old_demo_mode_is_a_headsets_now(app, paired):
    """Before #209 a profile could be kept in demo mode: its stored choice changes nothing any more."""
    paired.devices.append(_mindwave(BLUE))
    b = _profile(app, "B")
    app._db.set_user_setting(b, "use_mock", "True")
    _load(app, b)
    paired.arrive()
    assert app._real_stream._device_address == BLUE and _shown(app) == "MindWave Mobile"


def test_the_serial_override_keeps_its_device(app, paired, monkeypatch):
    monkeypatch.setattr(app, "serial_device_override", "/tmp/mindwave_b")
    app._real_stream.set_device("/tmp/mindwave_b", "Splitter (/tmp/mindwave_b)")  # as build() applies it
    _load(app, _profile(app, "B"))
    assert not paired.queued
    assert app._real_stream._device_address == "/tmp/mindwave_b"


def test_re_picking_the_running_sessions_profile_keeps_its_headset(app, paired):
    """Allowed mid-session, and it reloads the profile's settings: the session's link and its label stay."""
    b = _profile(app, "B")
    _load(app, b)
    paired.arrive()  # nothing paired
    app._real_stream.set_device(BLUE, "MindWave Mobile")  # its session's headset, its save to the profile lost
    app._controls.start()
    assert _connecting(app)
    shown = _shown(app)
    _load(app, b)
    assert app._real_stream._device_address == BLUE
    assert not paired.queued and _shown(app) == shown


# ---- a scan result that comes too late ----


def test_a_scan_for_the_last_profile_does_nothing_for_the_next(app, paired):
    paired.devices.append(_mindwave(BLUE))
    b, c = _profile(app, "B"), _profile(app, "C", saved=GREY)
    _load(app, b)
    _load(app, c)  # B's scan still running
    paired.arrive()
    assert app._real_stream._device_address == GREY
    assert _saved(app, b) is None and _saved(app, c) == GREY


def test_a_scan_result_after_a_session_started_does_nothing(app, paired):
    """A Start right after launch: the result neither switches the headset nor refuses with "Session in progress"."""
    paired.devices.append(_mindwave(BLUE))
    _load(app, _profile(app, "New"))  # its scan still running
    app._controls.start_demo()  # runs at once
    assert app._session.live()
    paired.arrive()
    assert app._real_stream._device_address is None
    assert popups() == [] and app._sm.current == "live_session"


def test_a_scan_result_after_a_pick_keeps_the_pick_and_the_list_it_came_from(app, paired):
    brainlink = {"name": "BrainLink Pro", "address": GREY}  # a TGAM headset the MindWave filter doesn't take
    paired.devices.extend([_mindwave(BLUE), brainlink])
    b = _profile(app, "B")
    app._headset.list_devices(list(paired.devices))  # an earlier Scan's list, still on screen
    _load(app, b)
    app._headset.on_select(GREY, "BrainLink Pro")  # picked from it while the load's scan ran
    paired.arrive()
    assert app._real_stream._device_address == GREY
    assert _saved(app, b) == GREY
    assert _listed(app) == {BLUE, GREY}


# ---- a new profile ----


def _new_profile(app, paired) -> int:
    """The first run's: a name typed in the welcome window."""
    app._gate.complete_first_run("New")
    paired.arrive()
    return app._current_user_id


@pytest.mark.parametrize("found", [[BLUE], [BLUE, GREY]])
@pytest.mark.parametrize("answer", ["Continue", "Not now"])
def test_a_new_profile_is_told_why_before_android_asks_for_bluetooth(app, paired, monkeypatch, answer, found):
    monkeypatch.setattr(bt_links, "missing_permissions", lambda: ["android.permission.BLUETOOTH_CONNECT"])
    paired.devices.extend(_mindwave(address) for address in found)
    _new_profile(app, paired)
    [card] = popups()
    assert app._real_stream._device_address is None  # nothing scanned, so nothing asked, before the card is answered
    said = " ".join(w.text for w in card.walk() if isinstance(w, ThemedLabel))
    assert headset_module.WHY_BLUETOOTH in said
    next(w for w in card.walk() if isinstance(w, StyledButton) and w.text == answer).dispatch("on_release")
    paired.arrive()
    assert app._real_stream._device_address == (BLUE if answer == "Continue" and len(found) == 1 else None)
    assert _listed(app) == (set(found) if answer == "Continue" else set())


def test_a_profile_load_never_makes_android_ask(app, paired, monkeypatch):
    """A profile with no headset, after a reinstall: Start and Settings' Scan ask when they are tapped."""
    monkeypatch.setattr(bt_links, "missing_permissions", lambda: ["android.permission.BLUETOOTH_CONNECT"])
    paired.devices.append(_mindwave(BLUE))
    _load(app, _profile(app, "B"))
    paired.arrive()
    assert app._real_stream._device_address is None and popups() == []
    app._controls.start()
    paired.arrive()
    assert app._real_stream._device_address == BLUE


def test_start_asks_for_bluetooth_before_it_connects_to_a_saved_headset(app, paired, monkeypatch):
    """A backup restored on a new phone: asked inside the connect, a slow answer outlasted the connect's own time."""
    missing = ["android.permission.BLUETOOTH_CONNECT"]
    monkeypatch.setattr(bt_links, "missing_permissions", lambda: list(missing))
    b = _profile(app, "B", BLUE)
    _load(app, b)

    def asks_first() -> list[dict]:
        assert not _connecting(app)
        missing.clear()
        return [_mindwave(BLUE), _mindwave(GREY)]
    monkeypatch.setattr(bt_links, "scan_paired", asks_first)
    app._controls.start()
    assert paired.queued and not _connecting(app)
    paired.arrive()
    assert _connecting(app) and app._real_stream._device_address == _saved(app, b) == BLUE


def test_a_refused_bluetooth_question_ends_the_start_on_the_retry_screen(fresh_app, monkeypatch):
    """Not in a connect, which would fail for a reason the user can't see."""
    app, overlay = fresh_app, fresh_app._live_screen.connect_overlay
    _load(app, _profile(app, "B", BLUE))
    asked = fake_permissions(monkeypatch, answer=lambda done: done([], []))
    monkeypatch.setattr(bt_links, "scan_paired", bt_links.AndroidRfcomm.scan_paired)  # the tests' app scans nothing
    app._controls.start()
    assert overlay._status.text != NOTHING_LISTED  # it scans
    frames_until(lambda: overlay._status.text == NOTHING_LISTED)
    assert len(asked) == 1 and not _connecting(app) and overlay.retry_btn.parent is not None
    assert overlay.demo_btn.parent is None  # the profile has a headset: a made-up session is no way on


def test_a_new_profile_takes_the_one_paired_mindwave(app, paired):
    paired.devices.append(_mindwave(BLUE))
    uid = _new_profile(app, paired)
    assert app._real_stream._device_address == BLUE and _saved(app, uid) == BLUE and popups() == []


def test_a_new_profile_with_several_mindwaves_leaves_the_pick_for_start_to_ask(app, paired):
    paired.devices.extend([_mindwave(BLUE), _mindwave(GREY)])
    _new_profile(app, paired)
    assert app._real_stream._device_address is None
    assert _listed(app) == {BLUE, GREY}
    assert app._sm.current == "live_session"


def test_a_new_profile_without_a_mindwave_records_nothing_until_it_asks_for_a_demo(app, paired):
    """#209: its first Start looked for no headset, it ran on a simulated signal that nothing named."""
    uid = _new_profile(app, paired)
    app._controls.start()
    paired.arrive()
    overlay = app._live_screen.connect_overlay
    assert not app._session.live() and app._db.count_sessions(uid) == 0
    assert [w for w in reversed(overlay._panel.children) if isinstance(w, StyledButton)][-2:] \
        == [overlay.demo_btn, overlay.retry_btn]  # the way on last, nearest the thumb
    overlay.demo_btn.dispatch("on_release")
    frames()
    assert app._session.on_demo() and overlay.opacity == 0
    app._controls.stop_and_save()
    frames_until(lambda: app._session.run is None)
    app._shown.on_ok()
    app._controls.start()  # the demo was one session's choice: this one looks for the headset again
    assert paired.queued and not app._session.live()
    paired.arrive()
    assert overlay.demo_btn.parent is not None and not app._session.live()


# ---- Start ----


def test_start_with_several_mindwaves_asks_which_in_settings(app, paired):
    paired.devices.extend([_mindwave(BLUE), _mindwave(GREY)])
    _load(app, _profile(app, "B"))
    paired.arrive()
    app._controls.start()
    paired.arrive()
    assert not _connecting(app) and app._sm.current == "settings"
    assert app._settings_screen.device._device_picker_banner.text.startswith("Found 2 MindWave devices.")
    # Start can be pressed again: its idle controls, the scan's card gone.
    assert session_buttons(app) == IDLE and app._live_screen.connect_overlay.opacity == 0


@pytest.mark.parametrize("answer", ["pick", "another profile"])
def test_starts_pick_one_prompt_goes_once_answered(app, paired, answer):
    paired.devices.extend([_mindwave(BLUE), _mindwave(GREY)])
    _load(app, _profile(app, "B"))
    paired.arrive()
    app._controls.start()
    paired.arrive()
    banner = app._settings_screen.device._device_picker_banner
    assert banner.text
    if answer == "pick":
        app._headset.on_select(GREY, "MindWave Mobile")
    else:
        _load(app, _profile(app, "C", saved=BLUE))
    assert banner.text == ""


def test_start_with_one_mindwave_selects_it_for_the_profile_and_connects(app, paired):
    b = _profile(app, "B")
    _load(app, b)
    paired.arrive()  # nothing paired yet
    paired.devices.append(_mindwave(BLUE))  # paired before Start
    app._controls.start()
    paired.arrive()
    assert _connecting(app)
    assert app._real_stream._device_address == BLUE and _saved(app, b) == BLUE


def test_a_headset_picked_while_start_scans_is_the_one_it_connects_to(app, paired):
    b = _profile(app, "B")
    _load(app, b)
    paired.arrive()
    paired.devices.append(_mindwave(BLUE))
    app._controls.start()
    app._headset.on_select(GREY, "MindWave Mobile")  # picked in Settings while Start scanned
    paired.arrive()
    assert _connecting(app)
    assert app._real_stream._device_address == GREY and _saved(app, b) == GREY


def _raise():
    raise OSError("Bluetooth is off")


@pytest.mark.parametrize("devices, message", [
    ([SPEAKER], "No MindWave among the paired devices."),
    ([], NOTHING_LISTED),
    (_raise, NOTHING_LISTED),  # a listing that fails finds nothing, never a stuck overlay
])
def test_start_with_no_mindwave_paired_says_why(app, paired, monkeypatch, devices, message):
    _load(app, _profile(app, "B"))
    paired.arrive()
    if callable(devices):
        monkeypatch.setattr(bt_links, "scan_paired", devices)
    else:
        paired.devices.extend(devices)
    app._controls.start()
    paired.arrive()
    assert not _connecting(app)
    said = app._live_screen.connect_overlay._status.text
    assert said.startswith(message) and ("Bluetooth is on and allowed" in said) == (devices != [SPEAKER])
    assert app._live_screen.connect_overlay.retry_btn.parent is not None and session_buttons(app) == IDLE


# ---- Settings → Device ----


def test_scan_while_a_profile_scan_runs_lists_every_device_and_keeps_its_pick(app, paired):
    paired.devices.extend([_mindwave(BLUE), SPEAKER])
    b = _profile(app, "B")
    _load(app, b)  # its scan still running
    app._headset.on_scan()
    paired.arrive()
    assert app._real_stream._device_address == BLUE and _saved(app, b) == BLUE
    assert _listed(app) == {BLUE, SPEAKER["address"]}


@pytest.mark.parametrize("devices, hint", [
    ([_mindwave(BLUE), SPEAKER], ""),
    ([SPEAKER], headset_module.NO_MINDWAVE),
    ([], NOTHING_LISTED),  # Bluetooth off or refused looks the same as nothing paired
])
def test_a_list_without_a_mindwave_says_what_to_do(app, paired, devices, hint):
    paired.devices.extend(devices)
    app._settings_screen.device._scan_btn.dispatch("on_release")
    paired.arrive()
    listed = [w.text for w in app._settings_screen.device._bt_device_list.children if isinstance(w, ThemedLabel)]
    assert listed == ([hint] if hint else [])


def test_a_name_being_typed_survives_a_list_that_arrives(app, paired):
    device = app._settings_screen.device
    app._headset.list_devices([_mindwave(BLUE), _mindwave(GREY)])
    device._toggle_device_rename(BLUE)
    device._bt_rename_input.text = "Blue"
    app._headset.list_devices([_mindwave(BLUE), _mindwave(GREY)])  # a scan's result lands
    assert device._bt_renaming == BLUE and device._bt_rename_input.text == "Blue"
    device._save_device_rename()
    assert app._headset.aliases == {BLUE: "Blue"}


def test_diagnostics_list_the_paired_devices_off_the_main_thread(app, paired, monkeypatch):
    report = MagicMock()
    monkeypatch.setattr(headset_module, "report_soft_error", report)
    paired.devices.append(_mindwave(BLUE))
    app._headset.on_show_diagnostics()
    report.assert_not_called()  # the listing runs on its own thread
    paired.arrive()
    label, detail = report.call_args.args
    assert label == "user_diagnostics" and f"Paired BT devices (1):\n  - MindWave Mobile  ({BLUE})" in detail
