"""python-for-android build hooks: fixes to what p4a renders into the dist before Gradle builds it."""
from pathlib import Path

SERVICE = "org.eeg.eegmeditation.SessionForegroundService"
SERVICE_TYPE = "mediaPlayback"
ACTIVITY_THEME = "KivySupportCutout"
ACTIVITY_THEME_PARENT = "@android:style/Theme.NoTitleBar"
APPLICATION = '<application android:label="@string/app_name"'


def _replace_once(path: Path, old: str, new: str) -> None:
    """Fail the build loudly when p4a's template no longer holds the text the fix expects."""
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"p4a_hook: expected one {old!r} in {path.resolve()}; p4a's template changed")
    path.write_text(text.replace(old, new), encoding="utf-8")


def after_apk_build(toolchain) -> None:
    """Run in the dist dir after p4a renders the manifest and resources."""
    # Target 34+ refuses an untyped startForeground, and p4a's --native-service declares no type.
    _replace_once(Path("src/main/AndroidManifest.xml"), f'<service android:name="{SERVICE}" />',
                  f'<service android:name="{SERVICE}" android:foregroundServiceType="{SERVICE_TYPE}" />')
    # p4a's activity theme has no parent, so it falls back to the target SDK's default light theme, and Android 15+
    # then forces dark buttons on a light navigation bar; the app's own theme is dark.
    _replace_once(Path("src/main/res/values/strings.xml"), f'<style name="{ACTIVITY_THEME}">',
                  f'<style name="{ACTIVITY_THEME}" parent="{ACTIVITY_THEME_PARENT}">')
    # From target 36 Android 16+ handles back itself (predictive back) and never sends the app the back key, so one press
    # closed the app; the opt-out keeps the key the app's back chain (Navigation.on_keyboard) runs on.
    _replace_once(Path("src/main/AndroidManifest.xml"), APPLICATION,
                  f'{APPLICATION} android:enableOnBackInvokedCallback="false"')
