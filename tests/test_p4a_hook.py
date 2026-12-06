"""The build hook's edits to what p4a renders: each lands once, and a template that lost its text fails the build."""
import pytest

from android_hooks import p4a_hook

MANIFEST = """<manifest>
    <application android:label="@string/app_name"
                 android:icon="@mipmap/icon" >
        <activity android:name="org.kivy.android.PythonActivity" />
        <service android:name="org.eeg.eegmeditation.SessionForegroundService" />
    </application>
</manifest>
"""
STRINGS = """<resources>
    <style name="KivySupportCutout">
        <item name="android:windowNoTitle">true</item>
    </style>
</resources>
"""


def _dist(root, manifest: str = MANIFEST) -> None:
    """The two files p4a renders into its dist, as the hook finds them from the dist folder."""
    (root / "src/main/res/values").mkdir(parents=True)
    (root / "src/main/AndroidManifest.xml").write_text(manifest, encoding="utf-8")
    (root / "src/main/res/values/strings.xml").write_text(STRINGS, encoding="utf-8")


def test_the_hook_types_the_service_parents_the_theme_and_keeps_the_back_key(tmp_path, monkeypatch):
    _dist(tmp_path)
    monkeypatch.chdir(tmp_path)
    p4a_hook.after_apk_build(toolchain=None)
    manifest = (tmp_path / "src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    strings = (tmp_path / "src/main/res/values/strings.xml").read_text(encoding="utf-8")
    assert ('<service android:name="org.eeg.eegmeditation.SessionForegroundService"'
            ' android:foregroundServiceType="mediaPlayback" />') in manifest
    assert '<application android:label="@string/app_name" android:enableOnBackInvokedCallback="false"' in manifest
    assert '<style name="KivySupportCutout" parent="@android:style/Theme.NoTitleBar">' in strings


def test_a_template_without_the_expected_text_fails_the_build(tmp_path, monkeypatch):
    _dist(tmp_path, MANIFEST.replace("<application", "<application android:debuggable=\"true\""))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError, match="p4a's template changed"):
        p4a_hook.after_apk_build(toolchain=None)
