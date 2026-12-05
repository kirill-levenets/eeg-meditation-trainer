"""Text size: one scale for every font in the app, chosen per profile. A change reaches every widget already built, as a
theme switch does."""

import ast
import gc
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from kivy.base import EventLoop
from kivy.core.text import Label as CoreLabel
from kivy.core.text.markup import MarkupLabel
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.config import APP
from app.crash_handler import CrashDialog, _themed_makers
from app.session.level_bands import band_times
from app.session.manager import LiveScore
from app.session.session_watch import LIMIT_ALERT, LOW_BATTERY_ALERT, NOISE_ALERT, STALE_DATA_ALERT
from app.settings.registry import Setting, SettingsStore
from app.storage.database import DatabaseManager
from app.ui.diary_screen import DiaryScreen
from app.ui.graph_kinds import GraphKind
from app.ui.headset import PICK_PROMPT
from app.ui.history_screen import HistoryScreen
from app.ui.hooks import wire
from app.ui.labels_flow import exists_message
from app.ui.live_session import LiveSessionScreen
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.settings_screen import SettingsScreen
from app.ui.startup import startup_text_size, text_size_setting
from app.ui.theme import (
    TEXT_SIZES,
    F,
    Icons,
    S,
    ThemedLabel,
    ThemedTextInput,
    fit_height_to_text,
    fit_row_to_text,
    text_width,
)
from app.ui.toast import show_toast
from app.ui.widgets.band_totals import _BAND_ROW_H, _W_NAME, BandTotalsView
from app.ui.widgets.bottom_nav import BottomNav
from app.ui.widgets.folds import FoldChevron
from app.ui.widgets.label_picker import ALL, SOME, LabelPicker, PickerRow
from app.ui.widgets.popups import ThemedPopup
from app.ui.widgets.rows import PresetRow
from app.ui.widgets.styled_button import StyledButton
from tests._app import drop_dead_widgets, settle

APP_DIR = Path(__file__).resolve().parents[1] / "app"  # the source tree, from wherever pytest runs
ROLES = {"DISPLAY": 48, "H1": 22, "H2": 16, "H3": 14, "BODY": 13, "SMALL": 11, "TINY": 9}
LARGEST = max(scale for scale, _name in TEXT_SIZES)


@pytest.fixture(scope="module", autouse=True)
def young_heap():
    """What was alive before this file, left out of the collector's walks until its end: each test's collection then
    walks what this file made, not every traceback Kivy leaks (conftest.py)."""
    drop_dead_widgets()  # first: a frozen dead widget would stay registered, looked at by every scale change
    gc.freeze()
    yield
    gc.unfreeze()


@pytest.fixture(autouse=True)
def normal_size():
    gc.collect()  # a scale change looks at every themed widget alive, the earlier tests' uncollected ones included
    yield
    F.set_scale(1.0)


@pytest.fixture
def db(tmp_path):
    database = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield database
    database.close()


def test_the_sizes_on_offer_are_normal_large_and_larger():
    assert TEXT_SIZES == ((1.0, "Normal"), (1.25, "Large"), (1.5, "Larger"))


def test_every_font_role_follows_the_scale():
    F.set_scale(1.2)
    assert {role: getattr(F, role) for role in ROLES} == pytest.approx({r: dp(s) * 1.2 for r, s in ROLES.items()})
    assert F.px(8) == pytest.approx(dp(8) * 1.2)
    F.set_scale(1.0)
    assert {role: getattr(F, role) for role in ROLES} == pytest.approx({r: dp(s) for r, s in ROLES.items()})


def test_widgets_built_after_the_scale_take_it_even_by_default():
    F.set_scale(1.2)
    assert StyledButton(text="x").font_size == pytest.approx(dp(13) * 1.2)
    assert ThemedLabel(text="x").font_size == pytest.approx(dp(15) * 1.2)  # Kivy's own default size, 15
    assert ThemedTextInput().font_size == pytest.approx(dp(15) * 1.2)


def test_a_graphs_labels_follow_the_scale():
    graph = ScrollableGraphWidget(GraphKind(colors={"a": (1, 1, 1, 1)}, scales={"a": 100.0}))
    normal = graph._make_text_texture("123", size=8).height
    F.set_scale(1.2)
    assert graph._make_text_texture("123", size=8).height > normal  # not the cached normal-size texture


def test_no_font_size_bypasses_the_scale():
    """A size in dp() or sp(), or Kivy's string units, would stay the same whatever the setting."""
    bypass = re.compile(r"(font_size|title_size)\s*=\s*(dp\(|sp\(|['\"]\d|\d)")
    hits = [f"{p}:{n}" for p in APP_DIR.rglob("*.py")
            for n, line in enumerate(p.read_text().splitlines(), 1) if bypass.search(line)]
    assert hits == []


def test_no_multi_line_label_has_a_fixed_height():
    """A fixed height cuts a larger text off: such a label takes its text's height (fit_height_to_text)."""
    fixed = []
    for path in APP_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "ThemedLabel":
                kw = {k.arg: k.value for k in node.keywords}
                text = kw.get("text")
                literal = "".join(c.value for c in ast.walk(text) if isinstance(c, ast.Constant)
                                  and isinstance(c.value, str)) if text is not None else ""
                if "height" in kw and "\n" in literal:
                    fixed.append(f"{path}:{node.lineno}")
    assert fixed == []


def test_a_label_fitted_to_its_text_grows_with_the_text_size():
    heights = []
    for scale in (1.0, 1.2):
        F.set_scale(scale)
        label = ThemedLabel(text="one\ntwo\nthree", size_hint_y=None)
        fit_height_to_text(label)
        label.width = 200
        label.texture_update()
        heights.append(label.height)
    assert heights[1] > heights[0] > 0


def _fits(text: str, font_size: float, width: float, padding: float, bold: bool = False) -> bool:
    label = CoreLabel(text=text, font_size=font_size, bold=bold)
    label.refresh()
    return label.texture.size[0] <= width - 2 * padding


def test_narrow_buttons_keep_their_text_on_one_line_at_the_largest_size():
    """Their sides narrow to make room (a fixed 12 dp left a 40 dp button 16 dp), and their text grows no further than
    their width allows: History's Cal / 14d (40 dp), a duration preset (eight across a 360 dp phone) and a program
    segment's End cue / Feedback columns."""
    F.set_scale(LARGEST)
    history = HistoryScreen()
    history.chart_area.set_view_mode("bars")  # Cal unselected: drawn regular, and measured so
    preset = PresetRow(items=[("1h30", 90)]).children[0]
    settings = SettingsScreen()
    settings.timer.editor.add_segment({"minutes": 10, "target": 60, "formula": "shamatha_score", "end_sound": "warble"})
    row = settings.timer.editor.rows[-1]
    column = 0.16 * (dp(360) - 2 * S.PAGE_PAD - 5 * S.GAP_SM)
    end_cue = row.end_cue_button
    cal, bars = history.chart_area._toggle_col.buttons["calendar"], history.chart_area._toggle_col.buttons["bars"]
    for btn, width in ((cal, dp(40)), (bars, dp(40)), (preset, dp(38)),
                       (end_cue, column), (row.feedback_button, column)):
        btn.size_hint_x, btn.width = None, width
        assert _fits(btn.text, btn._label.font_size, width, btn.padding[0], btn._label.bold), btn.text


def test_a_button_draws_its_text_bold_as_it_is_set_after_it_is_built():
    btn = StyledButton(text="Cal", bold=True)
    btn.bold = False
    assert btn._label.bold is False
    btn.bold = True
    assert btn._label.bold is True


def test_a_capped_size_grows_with_the_text_size_up_to_its_cap(phone):
    capped = ThemedLabel(text="Cal", font_size=F.capped(F.SMALL))
    free = ThemedLabel(text="Notes", font_size=F.SMALL)
    phone.add_widget(capped)
    phone.add_widget(free)
    F.set_scale(1.1)
    assert capped.font_size == pytest.approx(dp(11) * 1.1)
    F.set_scale(LARGEST)
    assert capped.font_size == pytest.approx(dp(11) * F.CAPPED_MAX)
    assert free.font_size == pytest.approx(dp(11) * LARGEST)
    assert F.capped(F.TINY) == pytest.approx(dp(9) * F.CAPPED_MAX)  # read at the size in use, like a role
    F.set_scale(1.0)
    assert capped.font_size == pytest.approx(dp(11))


def test_an_icon_and_text_button_leaves_room_for_both_and_the_gap_between():
    F.set_scale(max(scale for scale, _name in TEXT_SIZES))
    btn = StyledButton(text="Save", icon=Icons.CHECK, spacing=dp(10), font_size=F.SMALL, size_hint_x=None, width=dp(84))
    text = CoreLabel(text="Save", font_size=F.SMALL, bold=True)
    text.refresh()
    room = btn.width - 2 * btn.padding[0] - btn._icon_label.width - btn.spacing
    assert text.texture.size[0] <= room


def test_a_wide_button_keeps_its_12_dp_sides():
    assert StyledButton(text="Save", size_hint_x=None, width=dp(200)).padding[0] == S.BTN_PAD


def test_an_icon_only_button_leaves_room_for_its_glyph():
    F.set_scale(max(scale for scale, _name in TEXT_SIZES))
    chevron = FoldChevron()
    glyph = CoreLabel(text=chevron.icon, font_name="Icons", font_size=chevron._icon_label.font_size)
    glyph.refresh()
    assert glyph.texture.size[0] <= chevron.width - 2 * chevron.padding[0]


@pytest.mark.parametrize("scale", [1.0, LARGEST])
def test_the_timer_pill_holds_every_timer_on_one_line(scale):
    """Every length the slider sets (1 to 120 min), no timer and a program's P: the pill is as wide as its text."""
    F.set_scale(scale)
    screen = LiveSessionScreen()
    pill, label = screen.controls.duration.button, screen.controls.duration.button._text_label
    for timer in [(False, 20, False), (True, 20, True), *((True, minutes, False) for minutes in range(1, 121))]:
        screen.controls.duration.refresh(*timer)
        assert text_width(label.text, label.font_size, label.bold, label.font_name) <= pill.width - dp(1), label.text


def test_a_swapped_icon_is_measured_for_the_padding():
    swapped = StyledButton(text="", icon=Icons.CHEVRON_DOWN, size_hint_x=None, width=dp(40))
    swapped.set_icon(Icons.CHEVRON_DOWN * 2)
    built = StyledButton(text="", icon=Icons.CHEVRON_DOWN * 2, size_hint_x=None, width=dp(40))
    assert swapped.padding == built.padding


def test_a_row_keeps_its_label_centred_beside_its_controls_and_grows_when_it_wraps(phone):
    rows = []
    for text in ("Use Mock Data", "Use Mock Data (uncheck for real device) " * 3):
        row = BoxLayout(size_hint_y=None, height=dp(36))
        check = Widget(size_hint=(0.15, None), height=dp(36))
        label = ThemedLabel(text=text, size_hint_x=0.85)
        row.add_widget(check)
        row.add_widget(label)
        fit_row_to_text(row, label, dp(36))
        rows.append((row, check, label))
    stack = BoxLayout(orientation="vertical")
    for row, _check, _label in rows:
        stack.add_widget(row)
    phone.add_widget(stack)
    settle()
    (short, short_check, short_label), (long_row, long_check, long_label) = rows
    assert short.height == dp(36)
    assert short_label.center_y == pytest.approx(short.center_y, abs=1)  # level with its checkbox
    assert long_row.height == pytest.approx(long_label.height) and long_row.height > dp(36)
    assert long_check.center_y == pytest.approx(long_row.center_y, abs=1)


def test_a_long_toast_wraps_within_the_window_at_the_largest_size():
    """A label's name at its 40-character cap in the 'already exists' toast, on a 392 dp phone: whole, inside the page
    margins; a short toast stays one line, as wide as its text."""
    EventLoop.ensure_window()
    old = Window.size
    Window.size = (dp(392), dp(820))
    F.set_scale(LARGEST)
    settle()
    shown = []
    try:
        for text in (exists_message("M" * 40, 1, 2), "Notes saved"):
            show_toast(text)
            shown.append(next(w for w in Window.children if getattr(w, "text", None) == text))
        long_toast, short_toast = shown
        assert S.PAGE_PAD - 1 <= long_toast.x and long_toast.right <= Window.width - S.PAGE_PAD + 1
        assert long_toast.texture_size[1] > 2 * long_toast.font_size  # wrapped, so nothing is cut at the sides
        assert short_toast.texture_size[1] < 2 * short_toast.font_size + dp(20) and short_toast.width < Window.width / 2
    finally:
        for toast in shown:
            Window.remove_widget(toast)
        Window.size = old
        settle()


def test_the_empty_lists_longest_message_wraps_whole_at_the_largest_size(phone):
    F.set_scale(LARGEST)
    phone.width = dp(360)
    history = HistoryScreen()
    phone.add_widget(history)
    history.set_label_filter({1: "Spare"})
    history.load_sessions([{"id": 1, "date_time": "2026-10-03T07:30:00", "duration": 600, "avg_shamatha": 60,
                            "session_name": "Mock", "labels": []}], keep_filter=True)
    history._on_day_tap("2026-10-03")
    settle()
    message = history.session_list._empty_label
    assert message.text == "No sessions on this day match the label filter"
    assert message.texture_size[0] <= message.width and message.height >= message.texture_size[1]


def test_the_history_heading_takes_the_rows_room_up_to_the_label_filter(phone):
    """Without a day picked there is no Show All beside it. At the largest size on a 392 dp phone "All sessions
    (242 sessions)" wraps beside Label and Select, whole, and the row grows with it, both buttons centred on it."""
    F.set_scale(LARGEST)
    phone.width = dp(392)
    history = HistoryScreen()
    phone.add_widget(history)
    history.load_sessions([{"id": i, "date_time": "2026-10-03T07:30:00", "duration": 600, "avg_shamatha": 60,
                            "session_name": f"Mock {i}"} for i in range(242)])
    settle()
    label, row = history._date_label, history._date_row
    assert label.text == "All sessions (242 sessions)"
    assert label.right == pytest.approx(history._btn_label.x - row.spacing, abs=1)
    one_line = CoreLabel(text="Ag", font_size=label.font_size)
    one_line.refresh()
    assert label.height == pytest.approx(2 * one_line.texture.size[1], abs=4) == pytest.approx(row.height, abs=1)
    for button in (history._btn_label, history._btn_select):
        assert button.center_y == pytest.approx(label.center_y, abs=1)


def test_applying_the_size_in_use_redoes_nothing():
    calls = []

    class Probe:
        def redraw(self):
            calls.append(F.SCALE)

    probe = Probe()
    F.add_listener(probe.redraw)
    F.set_scale(F.SCALE)  # a profile load applying the size the screens were built at
    assert calls == []
    F.set_scale(1.25)
    assert calls == [1.25]


def test_a_button_can_take_a_narrower_padding():
    assert StyledButton(text="x", padding=[dp(2), 0]).padding == [dp(2), 0, dp(2), 0]
    assert StyledButton(text="x").padding[0] == dp(12)


def test_the_ui_is_built_at_the_startup_profiles_size(db):
    uid = db.create_user("me")
    db.set_setting("last_user_id", str(uid))
    assert startup_text_size(db) == 1.0  # none chosen yet
    db.set_user_setting(uid, "text_size", "1.5")
    assert startup_text_size(db) == 1.5
    db.set_user_setting(uid, "text_size", "3")  # not on offer
    assert startup_text_size(db) == 1.0


def test_the_size_is_saved_per_profile(db):
    me, other = db.create_user("me"), db.create_user("other")
    store = SettingsStore(db, [text_size_setting()])
    F.set_scale(1.25)
    store.save(me)
    store.load(other)
    assert F.SCALE == 1.0  # the other profile's own size, applied as it loads
    store.load(me)
    assert F.SCALE == 1.25
    assert isinstance(store._by_key["text_size"], Setting)


def test_picking_a_size_applies_it_at_once(phone):
    screen = SettingsScreen()
    label = ThemedLabel(text="built before", font_size=F.SMALL)
    phone.add_widget(label)
    picked = []
    wire(screen.display, on_text_size=picked.append)
    screen.display._text_size_presets.children[0].dispatch("on_release")  # Larger (children run right to left)
    assert picked == [LARGEST] and F.SCALE == LARGEST
    assert label.font_size == pytest.approx(dp(11) * LARGEST)


def test_the_picker_shows_the_size_in_use_whoever_set_it():
    screen = SettingsScreen()
    F.set_scale(1.25)  # a profile's settings load
    selected = {btn._preset_value: btn.bold for btn in screen.display._text_size_presets.children}
    assert selected == {1.0: False, 1.25: True, 1.5: False}


# ---- a change reaches what is already built ----


def test_a_change_reaches_every_text_already_built_on_the_window_or_as_it_is_next_shown(phone):
    label = ThemedLabel(text="a", font_size=F.SMALL)
    field = ThemedTextInput(font_size=F.BODY)
    default = ThemedLabel(text="Kivy's size")
    button = StyledButton(text="Save", icon=Icons.CHECK)
    popup = ThemedPopup(title="t")
    phone.add_widget(label)
    F.set_scale(1.2)
    assert label.font_size == pytest.approx(dp(11) * 1.2)
    assert field.font_size == pytest.approx(dp(13))  # off the window: nothing of it re-rendered yet
    for widget in (field, default, button):
        phone.add_widget(widget)
    popup.open(animation=False)
    popup.dismiss(animation=False)
    assert label.font_size == pytest.approx(dp(11) * 1.2)
    assert field.font_size == pytest.approx(dp(13) * 1.2)
    assert default.font_size == pytest.approx(dp(15) * 1.2)
    assert button._label.font_size == pytest.approx(dp(13) * 1.2)
    assert button._icon_label.font_size == pytest.approx(dp(13) * 1.2 + dp(4))
    assert popup.title_size == pytest.approx(dp(14) * 1.2)


def test_a_size_not_from_the_roles_stays_fixed():
    glyph = ThemedLabel(text="x", font_size=F.glyph(20))
    reset = ThemedLabel(text="y", font_size=F.SMALL)
    reset.font_size = dp(12)  # a plain size given later drops the scaled one
    F.set_scale(1.2)
    assert glyph.font_size == dp(20) and reset.font_size == dp(12)


def test_a_size_read_before_a_change_is_used_at_the_size_in_use():
    small = F.SMALL
    F.set_scale(1.2)
    assert ThemedLabel(text="x", font_size=small).font_size == pytest.approx(dp(11) * 1.2)


def test_a_change_redraws_the_graphs(phone):
    redraws = []

    class Graph(ScrollableGraphWidget):
        def _redraw(self, *args):
            redraws.append(1)
            super()._redraw(*args)

    graph = Graph(GraphKind(colors={"a": (1, 1, 1, 1)}, scales={"a": 100.0}))
    phone.add_widget(graph)
    redraws.clear()
    F.set_scale(1.2)
    assert redraws


def test_the_band_table_takes_the_new_size_in_the_rows_it_has(phone):
    view = BandTotalsView()
    phone.add_widget(view)
    rows = dict(view._range_labels)
    F.set_scale(1.2)
    assert all(view._range_labels[key] is label for key, label in rows.items())  # resized, not built again
    name_column = next(iter(view._range_labels.values())).parent
    assert name_column.width == pytest.approx(dp(_W_NAME) * 1.2)
    assert name_column.parent.height == pytest.approx(dp(_BAND_ROW_H) * 1.2)


# ---- every screen ----



# The widest values the stats bar shows: a slot that can't hold one runs it into the next (#113).
WIDE_SCORE = LiveScore(value=188, target=120, streak=3599, average=187.55, segmented=True, time_above=3599,
                       longest_streak=3599)
# Each alert the Session screen shows, at its longest (a battery is warned about below 20 %).
ALERTS = (STALE_DATA_ALERT, LIMIT_ALERT.format(hours=APP.SESSION_MAX_SECONDS // 3600), LOW_BATTERY_ALERT.format(pct=19),
          NOISE_ALERT.format(freq=60))
PICK = PICK_PROMPT.format(count=2)
LONG_NAME = "Mock profile with a long name"


def _session_states(screen):
    yield "", None
    yield " a 105 min timer", lambda: screen.controls.duration.refresh(True, 105)
    yield " a filled stats bar", lambda: (screen.graphs.metrics.set_series_name("custom_formula", "Alpha calm, evening"),
                                          screen.set_training_series("custom_formula"), screen.stats.update(WIDE_SCORE))
    yield " its AVG side", lambda: screen.stats.set_mode("aggregate")
    for k, alert in enumerate(ALERTS):
        yield f" alert {k}", lambda alert=alert: screen.show_alert(alert)
    yield " saved card", lambda: screen.end_card.show(
        1, {"duration": 1500, "threshold_used": 60, "avg_shamatha": 72, "time_above_threshold": 610,
            "longest_streak": 270}, title="2026-10-10 07:30 - Mock with a name too long for one line")


def _history_states(screen):
    yield "", lambda: screen.load_sessions(
        [{"id": i, "date_time": f"2026-10-0{i}T07:30:00", "duration": 1200, "avg_shamatha": 60 + 10 * i,
          "session_name": f"2026-10-0{i} 07:30 - Mock", "notes": "Calm start, drowsy after ten minutes."}
         for i in (1, 2, 3)])
    yield " a day picked", lambda: screen._on_day_tap("2026-10-03")
    yield " 14 days", lambda: screen.chart_area.set_view_mode("bars")
    yield " a long label filtering it", lambda: screen.set_label_filter({1: "After a long walk by the river"})
    yield " select mode", lambda: (screen.set_select_mode(True), screen._update_selection_buttons(12))


def _settings_states(screen):
    yield "", None
    for k, section in enumerate(screen._accordion._sections):
        yield f" section {k}", section.open
    yield " program", lambda: (screen.timer.show_mode("program"), screen.timer.editor.show(PROGRAM, ""),
                               screen._accordion._sections[1].open())
    yield " profiles", lambda: (screen.profile.show_users([{"id": 1, "name": "Mock"}, {"id": 2, "name": "Second mock"}], 1),
                                screen._accordion._sections[0].open())
    yield " locked-screen row", lambda: (  # attached only on Android: shown here by hand
        screen.device.show_power_state("Android's battery optimisation is on: with the screen locked, the phone may "
                                       "close the app and end a session.", battery=True, maker="App launch"),
        screen.device._device_section.open())
    yield " pick prompt", lambda: screen.device.focus_device_section(PICK)
    yield " taken name", lambda: (screen.profile.picker.show_duplicate_error(2, LONG_NAME),
                                  screen._accordion._sections[0].open())


PROGRAM = [{"minutes": 10, "formula": "shamatha_score", "target": 60, "end_sound": "warble"},
           {"minutes": 15, "formula": {"name": "Alpha calm", "formula": "alpha1 / (beta1 + 1)"}, "target": 70}]


def _detail_states(screen):
    yield "", lambda: screen.bands.show_totals(
        {"delta": 4e6, "theta": 2e6, "alpha1": 8e5, "alpha2": 6e5, "beta1": 4e5, "beta2": 3e5, "gamma1": 1e5,
         "gamma2": 6e4})
    # Its widest cells: an hour in one band ("59m 59s", "100%") and every band up to "200 and over".
    yield " time at levels", lambda: screen.levels.show(band_times([50.0] * 7198 + [250.0] * 2))
    yield " labels", lambda: screen.labels.show(["Morning", "After coffee", "A label far too long to fit on one chip line"])


def _only_state(_widget):
    yield "", None


def _crash_dialog(fatal: bool):
    """The crash dialog's content, out of its popup."""
    report = "Traceback (most recent call last):\n  File \"mock.py\", line 1, in <module>\nValueError: mock"
    content = CrashDialog(report, None, fatal, "", _themed_makers()).popup.content
    content.parent.remove_widget(content)
    return content


def _label_list():
    """The label list's content, out of its popup: marks, a long name, the new label's entry."""
    rows = [PickerRow(1, "Morning", "Morning", ALL), PickerRow(2, "After coffee", "After coffee", SOME),
            PickerRow(3, "A label with rather a long name", "A label with rather a long name")]
    content = LabelPicker("Label 12 sessions", rows, new_entry=True).popup.content
    content.parent.remove_widget(content)
    return content


# (where, build, states): each screen, and the states it is checked in, one after another on the same build.
VIEWS = [
    ("session", LiveSessionScreen, _session_states),
    ("history", HistoryScreen, _history_states),
    ("settings", SettingsScreen, _settings_states),
    ("session detail", DiaryScreen, _detail_states),
    ("bottom nav", lambda: BottomNav(tabs=[("Session", "session"), ("History", "history"), ("Settings", "settings")],
                                     callback=lambda *_a: None), _only_state),
    ("crash dialog", lambda: _crash_dialog(True), _only_state),
    ("label list", _label_list, _only_state),
    ("diagnostic dialog", lambda: _crash_dialog(False), _only_state),
]


@pytest.fixture
def phone():
    """A 360 dp wide phone screen to show the views on."""
    EventLoop.ensure_window()
    holder = FloatLayout(size_hint=(None, None), size=(dp(360), dp(740)))
    Window.add_widget(holder)
    yield holder
    Window.remove_widget(holder)


def _check_views(holder, check, switch: str = "", to: float = 1.0) -> list:
    """check(widget, where) on every state of every view. switch="before": each view switches to the size `to` once
    shown, before its states; "after": each state is reached at the size in use, then switched to `to` and back."""
    found = []
    for where, build, states in VIEWS:
        start = F.SCALE
        widget = build()
        holder.clear_widgets()
        holder.add_widget(widget)
        settle()
        if switch == "before":
            F.set_scale(to)
            settle()
        for name, action in states(widget):
            if action:
                action()
                settle()
            if switch == "after":
                F.set_scale(to)
                settle()
            found.append(check(widget, where + name))
            if switch == "after":
                F.set_scale(start)
                settle()
        F.set_scale(start)
    return found


def _text_size_needed(label: Label) -> tuple[float, float]:
    """The size `label`'s text takes, wrapped at its width when it wraps. Its texture won't say: when its text area is
    pinned to its box, the texture is the box, and text too large for it is cut. Pinned, it wraps 1 dp inside: a text
    that fits with nothing to spare wraps on another screen density (a fitted label just takes the extra line)."""
    width, height = label.text_size
    wrap_at = (width - dp(1) if height else width) if width else None
    core = (MarkupLabel if label.markup else CoreLabel)(
        text=label.text, font_size=label.font_size, font_name=label.font_name, bold=label.bold, italic=label.italic,
        padding=label.padding, line_height=label.line_height, shorten=label.shorten, max_lines=label.max_lines,
        text_size=(wrap_at, None))
    core.refresh()
    return core.texture.size


def _outgrown(root, where: str) -> set[tuple[str, str]]:
    """(where, text) of each label whose text its box cuts, or whose box reaches past its parent's (a chart's axis
    label past the chart's edge is cut off). A line's height has room above and below its letters: a box up to 0.3 em
    shorter cuts only that. Sizes are whole pixels: 1.5 px either way is rounding."""
    out = set()
    for w in root.walk():
        if isinstance(w, Label) and w.text.strip() and w.width > 1 and w.height > 1:
            needed_w, needed_h = _text_size_needed(w)
            if needed_h > w.height + 0.3 * w.font_size + 1.5 or needed_w > w.width + 1.5:
                out.add((where, w.text))
            parent = w.parent
            if parent is not None and parent is not root and not isinstance(parent, ScrollView) and (
                    w.top > parent.top + 1.5 or w.y < parent.y - 1.5):
                out.add((where, w.text))
        elif isinstance(w, TextInput) and (w.text or w.hint_text) and w.width > 1 and w.height > 1:
            text = w.text or w.hint_text  # a field shows its hint until it has text
            inner_w, inner_h = w.width - w.padding[0] - w.padding[2], w.height - w.padding[1] - w.padding[3]
            core = CoreLabel(text=text, font_size=w.font_size, font_name=w.font_name,
                             text_size=(inner_w if w.multiline else None, None))
            core.refresh()
            needed_w, needed_h = core.texture.size  # from the top down: what doesn't fit cuts the last line's letters
            if needed_h > inner_h + 1.5 or (not w.multiline and needed_w > inner_w + 1.5):
                out.add((where, text))
    return out


def test_no_text_outgrows_a_box_at_the_largest_size_that_it_fits_at_normal(phone):
    """On a 360 dp phone. A box some text already outgrows at the normal size is a choice of that screen's, not
    something the text size broke."""
    found = {}
    for scale in (1.0, LARGEST):
        F.set_scale(scale)
        found[scale] = set().union(*_check_views(phone, _outgrown))
    assert found[LARGEST] - found[1.0] == set()


def _broken_words(root, where: str) -> set[tuple[str, str]]:
    """(where, word) of each word wider than the width its label wraps at: the label breaks it across two lines."""
    out = set()
    for w in root.walk():
        if isinstance(w, Label) and w.text.strip() and not w.markup and w.text_size[0] and w.width > 1:
            wrap_at = w.text_size[0] - (dp(1) if w.text_size[1] else 0)  # as _text_size_needed wraps it
            for word in w.text.split():
                core = CoreLabel(text=word, font_size=w.font_size, font_name=w.font_name, bold=w.bold)
                core.refresh()
                if core.texture.size[0] - 2 * w.padding_x > wrap_at + 1.5:
                    out.add((where, word))
    return out


def test_no_word_breaks_across_lines_at_the_largest_size_that_is_whole_at_normal(phone):
    """On a 360 dp phone: a label wraps between words; a word wider than its label is broken mid-word ("Combi / ne"),
    which the cut-text check above passes."""
    found = {}
    for scale in (1.0, LARGEST):
        F.set_scale(scale)
        found[scale] = set().union(*_check_views(phone, _broken_words))
    assert found[LARGEST] - found[1.0] == set()


def _cut_and_shown(root, where: str) -> tuple[set, set[str]]:
    """The texts its boxes cut, and the texts it shows at all (a box 0 tall shows none, and `_outgrown` passes it)."""
    return _outgrown(root, where), {w.text for w in root.walk() if isinstance(w, Label) and w.width > 1 and w.height > 1}


@pytest.mark.parametrize("scale", [1.0, LARGEST])
def test_no_message_set_after_its_screen_is_built_is_cut(phone, scale):
    """An alert, Settings › Device's pick prompt and a taken profile name take a box as tall as their text: the check
    above passes a text its box already cuts at the normal size, as it did a wrapping alert (#129)."""
    F.set_scale(scale)
    found = _check_views(phone, _cut_and_shown)
    cut = {text for outgrown, _shown in found for _where, text in outgrown}
    shown = set().union(*(texts for _outgrown, texts in found))
    assert {text for text in cut if text in {*ALERTS, PICK} or LONG_NAME in text} == set()
    assert {*ALERTS, PICK} <= shown and any(LONG_NAME in text for text in shown)


def test_a_message_that_goes_leaves_no_room(phone):
    """Without its message, the Session screen's alert line, Settings › Device's banner and the profile name prompt
    are 0 tall, as they were before it came."""
    session, settings = LiveSessionScreen(), SettingsScreen()
    phone.add_widget(session)
    session.show_alert(ALERTS[0])
    settings.device.focus_device_section(PICK)
    settings.profile.picker.show_duplicate_error(2, LONG_NAME)
    settle()
    boxes = (session._alert_label, settings.device._device_picker_banner, settings.profile.picker._prompt)
    assert all(box.height > 0 for box in boxes)
    session.hide_alert()
    settings.device.clear_picker_banner()
    settings.profile.picker.clear()
    settle()
    assert [box.height for box in boxes] == [0, 0, 0]



def test_the_stats_bars_titles_and_values_keep_to_their_thirds(phone):
    """On a 360 dp phone at the largest size, with its widest values: a title or value wider than its third runs into
    the next one, at any size (#113). The first title, a metric's name, is cut with an ellipsis instead."""
    F.set_scale(LARGEST)
    screen = LiveSessionScreen()
    phone.clear_widgets()
    phone.add_widget(screen)
    screen.stats.update(WIDE_SCORE)
    for mode in ("live", "aggregate"):
        screen.stats.set_mode(mode)
        settle()
        for label in screen.stats._titles[1:] + screen.stats._values:
            assert _text_size_needed(label)[0] <= label.width + 1.5, (mode, label.text, label.width)

def _layout(root, where: str) -> list[tuple]:
    """Each widget's kind, text, font and size, in tree order."""
    return [(where, type(w).__name__, str(getattr(w, "text", "")), round(float(getattr(w, "font_size", 0)), 2),
             round(w.width, 1), round(w.height, 1)) for w in root.walk()]


@pytest.mark.parametrize("switch", ["before", pytest.param("after", marks=pytest.mark.slow)])
def test_a_screen_switched_to_a_size_is_laid_out_as_one_built_at_it(phone, switch):
    """Whether the size changes before a section is opened (its content detached) or while it is shown."""
    F.set_scale(LARGEST)
    built_at = _check_views(phone, _layout)
    F.set_scale(1.0)
    switched = _check_views(phone, _layout, switch=switch, to=LARGEST)
    assert switched == built_at


PHONE_DENSITY = "2.75"  # px per dp on the test phone


@pytest.mark.slow
@pytest.mark.skipif(os.environ.get("KIVY_METRICS_DENSITY") == PHONE_DENSITY, reason="the phone-density run itself")
def test_the_largest_size_also_fits_at_a_phones_pixel_density():
    """Text is drawn in whole pixels: a text that just fits at 1 px per dp can wrap at 2.75 (History's Cal, the 14-day
    chart's 100). The density is fixed when Kivy starts, so the checks run again in a process of their own."""
    checks = [f"{__file__}::{name}" for name in ("test_no_text_outgrows_a_box_at_the_largest_size_that_it_fits_at_normal",
                                                 "test_narrow_buttons_keep_their_text_on_one_line_at_the_largest_size",
                                                 "test_the_timer_pill_holds_every_timer_on_one_line",
                                                 "test_the_stats_bars_titles_and_values_keep_to_their_thirds",
                                                 "test_no_message_set_after_its_screen_is_built_is_cut")]
    # On this run's display (no second Xvfb to start); only the density differs.
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xvfb", *checks],
                         env={**os.environ, "KIVY_METRICS_DENSITY": PHONE_DENSITY}, capture_output=True, text=True,
                         timeout=600)
    assert run.returncode == 0, run.stdout[-4000:]
