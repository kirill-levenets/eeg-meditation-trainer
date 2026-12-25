"""Android's Java classes and its Bluetooth permission question, faked for the desktop."""
import sys
import threading
import types

from app import android_jni


def fake_jnius(monkeypatch, classes):
    jnius = types.ModuleType("jnius")
    jnius.autoclass = classes.__getitem__
    monkeypatch.setitem(sys.modules, "jnius", jnius)


def fake_permissions(monkeypatch, *, answer, sdk: int = 33, granted: set | None = None) -> list[list[str]]:
    """Android with Bluetooth permissions to give; `answer(done)` runs at each request, which only the main thread can
    make: another one doesn't find the Java class of p4a's callback. Returns what was asked."""
    granted, asked = set() if granted is None else granted, []
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    activity = types.SimpleNamespace(checkSelfPermission=lambda perm: 0 if perm in granted else -1)
    fake_jnius(monkeypatch, {
        "org.kivy.android.PythonActivity": types.SimpleNamespace(mActivity=activity),
        "android.content.pm.PackageManager": types.SimpleNamespace(PERMISSION_GRANTED=0),
        "android.os.Build$VERSION": types.SimpleNamespace(SDK_INT=sdk),
        "android.bluetooth.BluetoothAdapter": types.SimpleNamespace(getDefaultAdapter=lambda: None),
        "java.util.UUID": None,
    })

    def request_permissions(perms, callback):
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError("java.lang.ClassNotFoundException: org.jnius.NativeInvocationHandler")
        asked.append(list(perms))
        answer(callback)
    permissions = types.ModuleType("android.permissions")
    permissions.request_permissions = request_permissions
    monkeypatch.setitem(sys.modules, "android", types.ModuleType("android"))
    monkeypatch.setitem(sys.modules, "android.permissions", permissions)
    return asked
