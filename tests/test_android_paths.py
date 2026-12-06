"""The Android-only branches the desktop never runs, reached through android_jni with a fake jnius: the session's wake
lock, the native toast, the Bluetooth permissions and thread priority, the crash report's platform and the Bluetooth
backend (#108)."""
import sys
import threading
import types
from unittest.mock import MagicMock

import pytest

from app import android_jni, crash_handler
from app.eeg import bt_links
from app.eeg.neurosky_stream import NeuroSkyStream
from app.keep_awake import KeepAwake
from app.ui.toast import android_toast


def _fake_jnius(monkeypatch, classes):
    jnius = types.ModuleType("jnius")
    jnius.autoclass = classes.__getitem__
    monkeypatch.setitem(sys.modules, "jnius", jnius)


def _fake_run_on_ui_thread(monkeypatch):
    android = types.ModuleType("android")
    runnable = types.ModuleType("android.runnable")
    runnable.run_on_ui_thread = lambda fn: fn
    android.runnable = runnable
    monkeypatch.setitem(sys.modules, "android", android)
    monkeypatch.setitem(sys.modules, "android.runnable", runnable)


def _off_android(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    monkeypatch.setattr(android_jni, "activity", lambda: pytest.fail("looked up the Activity off Android"))


def _fake_android(monkeypatch) -> types.SimpleNamespace:
    """Android's Activity, its window, the power manager's wake lock and the session's service, as fakes."""
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    _fake_run_on_ui_thread(monkeypatch)
    fake = types.SimpleNamespace(window=MagicMock(), lock=MagicMock(), power=MagicMock(), service=MagicMock())
    fake.power.newWakeLock.return_value = fake.lock
    fake.activity = types.SimpleNamespace(getWindow=lambda: fake.window,
                                          getSystemService=lambda name: fake.power if name == "power" else None)
    _fake_jnius(monkeypatch, {
        "org.kivy.android.PythonActivity": types.SimpleNamespace(mActivity=fake.activity),
        "android.view.WindowManager$LayoutParams": types.SimpleNamespace(FLAG_KEEP_SCREEN_ON=128),
        "android.content.Context": types.SimpleNamespace(POWER_SERVICE="power"),
        "android.os.PowerManager": types.SimpleNamespace(PARTIAL_WAKE_LOCK=1),
        "org.eeg.eegmeditation.SessionForegroundService": fake.service,
    })
    return fake


def test_the_wake_lock_is_taken_and_given_back_through_the_activity(monkeypatch):
    fake = _fake_android(monkeypatch)
    window, lock, power = fake.window, fake.lock, fake.power
    keep_awake = KeepAwake()
    keep_awake._acquire_wake_lock()
    window.addFlags.assert_called_once_with(128)
    power.newWakeLock.assert_called_once_with(1, "eegmeditation:session")
    lock.acquire.assert_called_once_with()
    keep_awake._release_wake_lock()
    lock.release.assert_called_once_with()
    window.clearFlags.assert_called_once_with(128)
    assert keep_awake._wake_lock is None


def test_a_session_holds_the_phone_awake_and_lets_it_go(monkeypatch):
    # hold(): the screen-on flag, the partial wake lock and the foreground service; release() undoes all three.
    fake = _fake_android(monkeypatch)
    window, lock, service, activity = fake.window, fake.lock, fake.service, fake.activity
    keep_awake = KeepAwake()
    keep_awake.hold()
    window.addFlags.assert_called_once_with(128)
    lock.acquire.assert_called_once_with()
    service.start.assert_called_once_with(activity, "EEG Meditation", "Meditation session in progress")
    keep_awake.release()
    lock.release.assert_called_once_with()
    window.clearFlags.assert_called_once_with(128)
    service.stop.assert_called_once_with(activity)


def test_off_android_the_wake_lock_does_nothing(monkeypatch):
    _off_android(monkeypatch)
    keep_awake = KeepAwake()
    keep_awake.hold()
    keep_awake.release()
    assert keep_awake._wake_lock is None


def test_the_native_toast_gets_the_activity_and_a_java_string(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    _fake_run_on_ui_thread(monkeypatch)
    shown = []

    class _Toast:
        LENGTH_SHORT = 0

        @staticmethod
        def makeText(activity, text, length):
            shown.append((activity, text, length))
            return types.SimpleNamespace(show=lambda: shown.append("show"))

    activity = object()
    _fake_jnius(monkeypatch, {
        "org.kivy.android.PythonActivity": types.SimpleNamespace(mActivity=activity),
        "android.widget.Toast": _Toast,
        "java.lang.String": lambda text: ("JString", text),
    })
    android_toast("Saved")
    assert shown == [(activity, ("JString", "Saved"), 0), "show"]


def test_off_android_the_native_toast_is_a_logged_no_op(monkeypatch):
    _off_android(monkeypatch)
    android_toast("Saved")


@pytest.mark.parametrize(("sdk", "expected"), [
    (33, ["android.permission.BLUETOOTH_CONNECT", "android.permission.BLUETOOTH_SCAN"]),
    (30, None),  # BLUETOOTH and BLUETOOTH_ADMIN come at install; the app never discovers, so no location either
])
def test_bluetooth_permissions_are_asked_through_the_activity_only_on_android_12_up(monkeypatch, sdk, expected):
    monkeypatch.setattr("app.eeg.bt_links.time.sleep", lambda _s: None)
    asked = []
    activity = types.SimpleNamespace(checkSelfPermission=lambda perm: -1,
                                     requestPermissions=lambda perms, code: asked.append((list(perms), code)))
    _fake_jnius(monkeypatch, {
        "org.kivy.android.PythonActivity": types.SimpleNamespace(mActivity=activity),
        "android.content.pm.PackageManager": types.SimpleNamespace(PERMISSION_GRANTED=0),
        "android.os.Build$VERSION": types.SimpleNamespace(SDK_INT=sdk),
    })
    bt_links.request_bt_permissions()
    assert asked == ([(expected, 1)] if expected else [])


def test_the_reader_thread_is_raised_only_on_android(monkeypatch):
    calls = []
    _fake_jnius(monkeypatch, {"android.os.Process": types.SimpleNamespace(setThreadPriority=calls.append)})
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    NeuroSkyStream._boost_thread_priority()
    assert calls == []
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    NeuroSkyStream._boost_thread_priority()
    assert calls == [-8]


def test_the_crash_report_names_android_when_android_jni_says_so(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    assert crash_handler._platform_string().startswith("Android (")
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    assert not crash_handler._platform_string().startswith("Android (")


def test_the_scan_and_the_link_take_the_android_backend(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    monkeypatch.setattr(bt_links.AndroidRfcomm, "scan_paired",
                        staticmethod(lambda: [{"name": "MindWave", "address": "AA"}]))
    assert bt_links.scan_paired() == [{"name": "MindWave", "address": "AA"}]
    assert type(bt_links.link_for("AA:BB", "MindWave", threading.Event())) is bt_links.AndroidRfcomm
    assert type(bt_links.link_for("/tmp/mindwave_b", "splitter", threading.Event())) is bt_links.SerialDevice
