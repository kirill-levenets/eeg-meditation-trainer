"""From target SDK 35 Android 15+ draws the app under the system bars: the app's build pads it back between them."""
import sys
import types
from unittest.mock import MagicMock

from app import android_jni
from tests._app import last_used


def test_fit_system_bars_hands_the_activity_to_the_java_class(monkeypatch):
    bars = MagicMock()
    activity = object()
    jnius = types.SimpleNamespace(autoclass=lambda name: {
        "org.eeg.eegmeditation.SystemBars": bars,
        "org.kivy.android.PythonActivity": types.SimpleNamespace(mActivity=activity)}[name])
    monkeypatch.setitem(sys.modules, "jnius", jnius)
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    android_jni.fit_system_bars()
    bars.fit.assert_called_once_with(activity)


def test_off_android_fit_system_bars_reaches_for_no_java(monkeypatch):
    monkeypatch.setitem(sys.modules, "jnius", None)  # an import of it raises
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    android_jni.fit_system_bars()


def test_the_app_fits_itself_between_the_bars_as_it_is_built(build_app, monkeypatch):
    calls = []
    monkeypatch.setattr(android_jni, "fit_system_bars", lambda: calls.append("fit"))
    build_app(last_used())
    assert calls == ["fit"]
