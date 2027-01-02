"""What Settings shows and in what order, and what follows the build and the platform: Developer tools only in a debug
build, the screen's rotation and the marker hotkey only on a desktop."""
import sys
from types import SimpleNamespace

import pytest

import app.android_jni as android_jni
from app.ui.settings_screen import SettingsScreen
from app.ui.settings_sections.common import setting_heading
from app.ui.theme import F, S, ThemedLabel
from app.ui.widgets.styled_button import StyledButton
from tests._app import on_window, reload_with, settle


def _folds(screen) -> list[str]:
    return [section._header.text for section in screen._accordion._sections]


def _groups(screen) -> dict[str, list[str]]:
    """Each heading's rows, from the top of the page down."""
    groups, rows = {}, []
    for child in reversed(screen._accordion.children):
        if isinstance(child, ThemedLabel):
            rows = groups[child.text] = []
        else:
            rows.append(child.text if isinstance(child, StyledButton) else child._header.text)
    return groups


def _texts(screen) -> list[str]:
    """Every section's, open or folded away."""
    return [getattr(w, "text", "") for section in screen._accordion._sections for w in section._content.walk(restrict=True)]


@pytest.mark.parametrize("debug", [True, False])
def test_the_sections_stand_in_groups_the_most_often_changed_first_and_none_is_open(monkeypatch, debug):
    monkeypatch.setattr(android_jni, "debug_build", lambda: debug)
    screen = SettingsScreen()
    assert list(_groups(screen).items()) == [
        ("Practice", ["Threshold and metric", "Programs", "Audio", "Custom formulas"]),
        ("Headset", ["Device"]),
        ("Appearance", ["Display"]),
        ("Profile and data", ["User profile", "Data backup"]),
        ("Help", ["Help & troubleshooting", *(["Developer tools"] if debug else [])]),
    ]
    assert all(section._collapsed for section in screen._accordion._sections)


@pytest.mark.parametrize("debug", [True, False])
def test_developer_tools_are_only_in_a_debug_build(monkeypatch, debug):
    monkeypatch.setattr(android_jni, "debug_build", lambda: debug)
    screen = SettingsScreen()
    assert ("Developer tools" in _folds(screen)) is debug
    assert any(text.startswith("Crash:") for text in _texts(screen)) is debug


@pytest.mark.parametrize("frozen", [True, False])
def test_a_desktop_run_from_the_source_is_a_debug_build(monkeypatch, frozen):
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    assert android_jni.debug_build() is not frozen


@pytest.mark.parametrize(("flags", "debug"), [(0x2, True), (0x4 | 0x2, True), (0x4, False), (0, False)])
def test_an_apk_is_a_debug_build_by_its_debuggable_flag(monkeypatch, flags, debug):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    monkeypatch.setattr(android_jni, "activity",
                        lambda: SimpleNamespace(getApplicationInfo=lambda: SimpleNamespace(flags=flags)))
    assert android_jni.debug_build() is debug


def test_an_apk_that_cant_be_asked_is_a_release(monkeypatch):
    def gone():
        raise RuntimeError("JavaException: no activity")
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    monkeypatch.setattr(android_jni, "activity", gone)
    assert android_jni.debug_build() is False


@pytest.mark.parametrize("on_android", [True, False])
def test_rotation_and_the_marker_hotkey_are_a_desktops(monkeypatch, on_android):
    monkeypatch.setattr(android_jni, "on_android", lambda: on_android)
    texts = _texts(SettingsScreen())
    for control in ("Rotate screen (0°)", "Marker hotkey"):
        assert (control in texts) is not on_android


@pytest.mark.parametrize("on_android", [True, False])
def test_a_phone_isnt_turned_by_a_desktops_rotation_in_a_restored_database(fresh_app, monkeypatch, on_android):
    """What the profile's settings hold is what a load applies and a save writes: a phone does neither with these two."""
    monkeypatch.setattr(android_jni, "on_android", lambda: on_android)
    held = {setting.key for setting in fresh_app._display_settings()}
    assert held & {"rotation", "marker_hotkey"} == (set() if on_android else {"rotation", "marker_hotkey"})
    assert held >= {"theme", "text_size"}


def test_the_saved_marker_hotkey_comes_back_with_the_profile(fresh_app):
    reload_with(fresh_app, marker_hotkey="k")
    display = fresh_app._settings_screen.display
    assert display.marker_hotkey == "k" and display._marker_hotkey_btn.text == "k"


def test_the_theme_is_the_first_setting_in_display():
    screen = SettingsScreen()
    [display] = [section for section in screen._accordion._sections if section._header.text == "Display"]
    heading, toggle = display._content.children[:-3:-1]
    assert heading.text == "Theme" and toggle is screen.theme._toggle


def test_a_settings_heading_stands_at_the_left_of_its_row_and_grows_with_its_text():
    heading = setting_heading("Metric to train")
    heading.width, heights = 300, []
    try:
        with on_window(heading):  # off it a size change waits
            for scale in (1.0, 1.5):
                F.set_scale(scale)
                settle()
                assert heading.halign == "left" and heading.text_size[0] == heading.width
                heights.append(heading.height)
                assert heading.height == heading.texture_size[1] + S.GAP
    finally:
        F.set_scale(1.0)
    assert heights[0] < heights[1]


def test_the_metrics_to_train_stand_under_their_name():
    """The help sends to Settings › Threshold and metric › Metric to train."""
    screen = SettingsScreen()
    [fold] = [section for section in screen._accordion._sections if section._header.text == "Threshold and metric"]
    rows = fold._content.children[::-1]
    at = [getattr(row, "text", "") for row in rows].index("Metric to train")
    assert next(iter(screen.metric._radios.values())) in rows[at + 1].walk()
