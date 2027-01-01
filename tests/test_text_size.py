"""Text size: one scale for every font in the app, chosen per profile. A change reaches every widget already built, as a
theme switch does."""

import ast
import datetime
import functools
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
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app.metrics.series_names import BUILT_IN_NAMES
from app.settings.registry import Setting, SettingsStore
from app.storage.database import DatabaseManager
from app.ui.diary_screen import DiaryScreen
from app.ui.formatting import format_path
from app.ui.graph_kinds import GraphKind
from app.ui.history_screen import HistoryScreen
from app.ui.history_sections import common
from app.ui.history_sections.charts import CalendarHeatmap
from app.ui.history_sections.session_list import _CURVE_MIN_W, _SessionRow
from app.ui.hooks import wire
from app.ui.labels_flow import exists_message
from app.ui.live_session import LiveSessionScreen
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_sections.start_picker import StartChoice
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
from app.ui.widgets.band_totals import _BAND_ROW_H, _W_NAME, BANDS, BandTotalsView
from app.ui.widgets.folds import FoldChevron
from app.ui.widgets.popups import ThemedPopup
from app.ui.widgets.rows import PresetRow
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.what_if import LOAD_FAILED
from tests._app import on_window, settle
from tests._design_inventory import CUT_AT_LARGEST, OUTGROWN_AT_LARGEST
from tests._views import ALERTS, LONG_NAME, PICK, WIDE_SCORE, check_views

APP_DIR = Path(__file__).resolve().parents[1] / "app"  # the source tree, from wherever pytest runs
ROLES = {"DISPLAY": 48, "H1": 22, "H2": 16, "H3": 14, "BODY": 14, "SMALL": 12, "TINY": 11}
LARGEST = max(scale for scale, _name in TEXT_SIZES)


@pytest.fixture(autouse=True)
def normal_size():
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
    assert StyledButton(text="x").font_size == pytest.approx(dp(ROLES["BODY"]) * 1.2)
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
    their width allows: History's Weeks / Days (the touch floor) and a duration preset (four across a 360 dp phone)."""
    F.set_scale(LARGEST)
    history = HistoryScreen()
    history.chart_area.set_view_mode("bars")  # Weeks unselected: drawn regular, and measured so
    preset = PresetRow(items=[("1h30", 90)]).children[0]
    cal, bars = history.chart_area._view_toggle.buttons["calendar"], history.chart_area._view_toggle.buttons["bars"]
    preset_cell = (dp(360) - 2 * S.PAGE_PAD - 3 * S.GAP_SM) / 4
    for btn, width in ((cal, S.TOUCH), (bars, S.TOUCH), (preset, preset_cell)):
        btn.size_hint_x, btn.width = None, width
        assert _fits(btn.text, btn._label.font_size, width, btn.padding[0], btn._label.bold), btn.text


@pytest.mark.parametrize("mode", ["calendar", "bars"])
def test_the_weeks_and_days_buttons_draw_their_text_at_one_size(mode):
    """The longer word of the two was drawn smaller than the other at the largest size."""
    F.set_scale(LARGEST)
    history = HistoryScreen()
    history.chart_area.set_view_mode(mode)
    settle()
    weeks, days = history.chart_area._view_toggle.buttons.values()
    assert weeks._label.font_size == days._label.font_size


def test_a_button_too_narrow_for_its_text_still_asks_for_the_width_of_its_full_size():
    """What lays buttons out in rows (History's select bar) asks them, whatever width an earlier layout gave them."""
    F.set_scale(LARGEST)
    btn = StyledButton(text="Share 12", size_hint_x=None, width=dp(200))
    asked = btn.natural_width()
    btn.width = dp(70)
    assert btn._label.font_size < btn.font_size
    assert btn.natural_width() == asked and not btn.fits_on_one_line(dp(70))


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
    assert capped.font_size == pytest.approx(dp(ROLES["SMALL"]) * 1.1)
    F.set_scale(LARGEST)
    assert capped.font_size == pytest.approx(dp(ROLES["SMALL"]) * F.CAPPED_MAX)
    assert free.font_size == pytest.approx(dp(ROLES["SMALL"]) * LARGEST)
    assert F.capped(F.TINY) == pytest.approx(dp(ROLES["TINY"]) * F.CAPPED_MAX)  # read at the size in use, like a role
    F.set_scale(1.0)
    assert capped.font_size == pytest.approx(dp(ROLES["SMALL"]))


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
def test_the_picker_beside_start_shows_every_length_whole(scale, phone):
    """Every length the slider sets (1 to 120 min) and no limit, on a 360 dp phone; a program's long name is cut on its
    line, its length whole above it."""
    F.set_scale(scale)
    screen = LiveSessionScreen()
    phone.add_widget(screen)
    settle()
    picker = screen.controls.picker
    for minutes in (None, *range(1, 121)):
        picker.show(StartChoice(minutes))
        for line in (picker.kind, picker.what):
            assert text_width(line.text, line.font_size, line.bold, line.font_name) <= line.width, line.text
    picker.show(StartChoice(program={"id": "a", "name": LONG_NAME, "segments": [{"minutes": 115, "target": 50}]}))
    settle()
    assert text_width(picker.kind.text, picker.kind.font_size) <= picker.kind.width, picker.kind.text
    assert picker.what.texture_size[0] <= picker.what.width + 1.5


def test_a_swapped_icon_is_measured_for_the_padding():
    swapped = StyledButton(text="", icon=Icons.CHEVRON_DOWN, size_hint_x=None, width=dp(40))
    swapped.set_icon(Icons.CHEVRON_DOWN * 2)
    built = StyledButton(text="", icon=Icons.CHEVRON_DOWN * 2, size_hint_x=None, width=dp(40))
    assert swapped.padding == built.padding


def test_a_row_keeps_its_label_centred_beside_its_controls_and_grows_when_it_wraps(phone):
    rows = []
    for text in ("Demo mode", "Demo mode, without a headset " * 3):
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


@pytest.mark.parametrize("name", ["eeg_sessions_Mock_2026-12-23_18-00.zip", "eeg_set_Mock_2026-12-23_18-00.csv", "W" * 60 + ".csv",
                                  "W" * 16 + ".csv", "W" * 8 + "\u00a0" + "W" * 8 + ".csv",  # wider than the folder's
                                  *(f"eeg_backup_{user}_2026-12-23_18-00.db" for user in ("Anna", "Олександра", "J. K."))])
def test_a_toast_keeps_a_files_name_whole_where_it_fits_at_the_normal_size(name):
    EventLoop.ensure_window()
    old = Window.size
    F.set_scale(LARGEST)
    folder = "Documents/EEGMeditation/"
    text = f"Saved to {format_path(folder + name)}"
    longest = max(folder, *name.split(" "), key=lambda word: text_width(word, F.BODY))
    normal = int(F.BODY.base)
    broken = []
    try:
        for width in range(320, 440, 8):
            Window.size = (dp(width), dp(820))
            settle()
            show_toast(text)
            toast = next(w for w in Window.children if getattr(w, "text", None) == text)
            words = {word for line in toast._label._cached_lines for w in line.words for word in w.text.split(" ")}
            size, room = int(toast.font_size), Window.width - 2 * S.PAGE_PAD - 2 * dp(16)
            Window.remove_widget(toast)
            fits = text_width(longest, normal) <= room
            as_large = size == int(F.BODY) or text_width(longest, size + 1) > room
            if (longest in words) is not fits or size < normal or not as_large or (not fits and size != int(F.BODY)):
                broken.append((width, size, words))
        assert broken == []
    finally:
        Window.size = old
        settle()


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
    """Without a day picked there is no Show all beside it. At the largest size on a 392 dp phone "All sessions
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
    assert label.height == pytest.approx(2 * one_line.texture.size[1], abs=4)
    assert row.height == pytest.approx(max(label.height, S.TOUCH), abs=1)
    for button in (history._btn_label, history._btn_select):
        assert button.center_y == pytest.approx(label.center_y, abs=1)


def test_the_history_heading_goes_over_its_buttons_while_a_word_of_it_would_break_beside_them(phone):
    """At the largest size on a 360 dp phone a picked day's "session)" is wider than the room Show all, Label and
    Select leave: the heading goes over them, whole; at the normal size it is back beside them."""
    F.set_scale(LARGEST)
    history = HistoryScreen()
    phone.add_widget(history)
    history.load_sessions([{"id": 1, "date_time": "2026-10-03T07:30:00", "duration": 600, "avg_shamatha": 60,
                            "session_name": "Mock 1"}])
    history._on_day_tap("2026-10-03")
    settle()
    label, row = history._date_label, history._date_row
    assert label.text.endswith("(1 session)") and history._btn_show_all.parent is row
    assert label.parent is not row and label.y >= row.top - 1 and label.width == pytest.approx(row.width)
    assert _broken_words(history, "history") == set()
    F.set_scale(1.0)
    settle()
    assert label.parent is row and label.right <= history._btn_show_all.x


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
    assert label.font_size == pytest.approx(dp(ROLES["SMALL"]) * LARGEST)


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
    assert label.font_size == pytest.approx(dp(ROLES["SMALL"]) * 1.2)
    assert field.font_size == pytest.approx(dp(ROLES["BODY"]))  # off the window: nothing of it re-rendered yet
    for widget in (field, default, button):
        phone.add_widget(widget)
    popup.open(animation=False)
    popup.dismiss(animation=False)
    assert label.font_size == pytest.approx(dp(ROLES["SMALL"]) * 1.2)
    assert field.font_size == pytest.approx(dp(ROLES["BODY"]) * 1.2)
    assert default.font_size == pytest.approx(dp(15) * 1.2)
    assert button._label.font_size == pytest.approx(dp(ROLES["BODY"]) * 1.2)
    assert button._icon_label.font_size == pytest.approx(dp(ROLES["BODY"]) * 1.2 + dp(4))
    assert popup.title_size == pytest.approx(dp(14) * 1.2)


def test_a_sessions_stat_lines_grow_with_the_text_and_the_saved_cards_keep_theirs(phone):
    """The saved card stays within the screen, its text capped; the session's page scrolls."""
    detail, live = DiaryScreen(), LiveSessionScreen()
    live.end_card.show(1, {"duration": 60})
    for stats, normal, largest in ((detail.stats, 20, 30), (live.end_card._stats, 22, 22)):
        stats.show([("Duration", "20m 00s"), ("Metric trained", "Shamatha")])
        for scale, line in ((1.0, normal), (LARGEST, largest), (1.0, normal)):  # shown before each change
            F.set_scale(scale)
            assert {row.height for row in stats.container.children} == {dp(line)}
            assert stats.container.height >= 2 * dp(line)


@pytest.mark.parametrize("month", range(1, 13))
def test_every_month_name_is_whole_over_the_calendar_at_every_size(phone, monkeypatch, month):
    monkeypatch.setattr(common, "today", lambda: datetime.date(2026, month, 28))
    chart = CalendarHeatmap(size_hint_x=None, width=dp(328))
    phone.add_widget(chart)
    chart.set_data({})
    for scale, _name in TEXT_SIZES:
        F.set_scale(scale)
        settle()
        assert _outgrown(phone, "calendar") == set()  # nor past the chart


def test_a_size_not_from_the_roles_stays_fixed():
    glyph = ThemedLabel(text="x", font_size=F.glyph(20))
    reset = ThemedLabel(text="y", font_size=F.SMALL)
    reset.font_size = dp(12)  # a plain size given later drops the scaled one
    F.set_scale(1.2)
    assert glyph.font_size == dp(20) and reset.font_size == dp(12)


def test_a_size_read_before_a_change_is_used_at_the_size_in_use():
    small = F.SMALL
    F.set_scale(1.2)
    assert ThemedLabel(text="x", font_size=small).font_size == pytest.approx(dp(ROLES["SMALL"]) * 1.2)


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


def test_the_band_table_holds_its_widest_names_ranges_and_shares_at_the_largest_size(phone):
    """At the session detail's width on a phone: "Gamma 2", "7.5–11.75 Hz" and a share of "100%" whole, each in
    its column."""
    F.set_scale(LARGEST)
    try:
        view = BandTotalsView(size_hint_x=None, width=dp(360) - 2 * S.PAGE_PAD)
        phone.add_widget(view)
        view.set_totals({**dict.fromkeys(BANDS, 0.0), "delta": 1.0})
        settle()
        assert "100%" in {w.text for w in view.walk() if isinstance(w, Label)}
        assert _outgrown(view, "bands") | _cut(view, "bands") == set()
    finally:
        F.set_scale(1.0)


# ---- every screen ----


@functools.cache
def _walked(scale: float) -> dict:
    """What each check finds in every state of every view built at this text size, from one walk."""
    F.set_scale(scale)
    return check_views(_cut, _outgrown, _broken_words, _texts_with_room, _layout)


def _only_at_the_largest(check) -> set:
    """What the check finds at the largest size and not at the normal one: a screen's own choice is there at both."""
    normal, largest = (set().union(*_walked(scale)[check]) for scale in (1.0, LARGEST))
    return largest - normal


def _drawn_whole(label: Label):
    """`label`'s text on a texture of the size it takes, wrapped at its width when it wraps. Its texture won't say: when its text area is
    pinned to its box, the texture is the box, and text too large for it is cut. Pinned, it wraps 1 dp inside: a text
    that fits with nothing to spare wraps on another screen density (a fitted label just takes the extra line)."""
    width, height = label.text_size
    wrap_at = (width - dp(1) if height else width) if width else None
    core = (MarkupLabel if label.markup else CoreLabel)(
        text=label.text, font_size=label.font_size, font_name=label.font_name, bold=label.bold, italic=label.italic,
        padding=label.padding, line_height=label.line_height, shorten=label.shorten, max_lines=label.max_lines,
        text_size=(wrap_at, None))
    core.refresh()
    return core.texture


def _ink_rows(texture) -> int:
    """How many of its rows have letters: a line's height has room above and below them."""
    (width, height), alpha = texture.size, texture.pixels[3::4]
    return sum(max(alpha[row * width:(row + 1) * width]) > 127 for row in range(height))


def _outgrown(root, where: str) -> set[tuple[str, str]]:
    """(where, text) of each label whose text its box cuts, a button's text past the shape drawn inside its touch box,
    or whose box reaches past its parent's (a chart's axis label past the chart's edge is cut off). A line's height has
    room above and below its letters: a box up to 0.3 em shorter is one its text outgrows when letters are lost, as the
    p of "Sep" was. Sizes are whole pixels: 1.5 px either way is rounding."""
    out = set()
    for w in root.walk():
        if isinstance(w, Label) and w.text.strip() and w.width > 1 and w.height > 1:
            whole = _drawn_whole(w)
            needed_w, needed_h = whole.size
            if needed_h > w.height + 0.3 * w.font_size + 1.5 or needed_w > w.width + 1.5:
                out.add((where, w.text))
            elif needed_h > w.height + 1.5 and w.text_size[1] and _ink_rows(w.texture) < _ink_rows(whole):
                out.add((where, w.text))
            if isinstance(w.parent, StyledButton):  # its text is centred on its label
                _x, shape_y, _w, shape_h = w.parent.painted()
                slack = 0.15 * w.font_size + 1.5
                if (w.center_y - needed_h / 2 < shape_y - slack
                        or w.center_y + needed_h / 2 > shape_y + shape_h + slack):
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


def _cut(root, where: str) -> set[tuple[str, str]]:
    """(where, text) of each label whose text is cut to its width: by Kivy's `shorten` (its text whole, only drawn
    cut) or by `fit_to_width` (its text ends in the ellipsis)."""
    out = set()
    for w in root.walk():
        if isinstance(w, Label) and w.text.strip() and w.width > 1:
            room = w.width - w.padding[0] - w.padding[2]
            if w.text.endswith("\u2026") or (w.shorten and text_width(w.text, w.font_size, w.bold, w.font_name) > room + 1.5):
                out.add((where, w.text))
    return out


def test_no_text_is_cut_at_the_largest_size_that_is_whole_at_normal():
    """Rule 1 of ui-design.md: a larger size wraps a text or grows its box, but for #182's inventory of texts cut by
    design (a list row's one line)."""
    cut = _only_at_the_largest(_cut)
    assert {text for _where, text in cut} == CUT_AT_LARGEST, sorted(cut)


def test_no_text_outgrows_a_box_at_the_largest_size_that_it_fits_at_normal():
    """On a 360 dp phone, but for the texts #182's inventory knows. A box some text already outgrows at the normal size
    is a choice of that screen's, not something the text size broke."""
    grown = _only_at_the_largest(_outgrown)
    assert {text for _where, text in grown} == OUTGROWN_AT_LARGEST, sorted(grown)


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


def test_no_word_breaks_across_lines_at_the_largest_size_that_is_whole_at_normal():
    """On a 360 dp phone: a label wraps between words; a word wider than its label is broken mid-word ("Combi / ne"),
    which the cut-text check above passes."""
    assert _only_at_the_largest(_broken_words) == set()


def _texts_with_room(root, _where: str) -> set[str]:
    """The texts it shows at all: a box 0 tall shows none, and `_outgrown` passes it."""
    return {w.text for w in root.walk() if isinstance(w, Label) and w.width > 1 and w.height > 1}


@pytest.mark.parametrize("scale", [1.0, LARGEST])
def test_no_message_set_after_its_screen_is_built_is_cut(scale):
    """An alert, Settings › Device's pick prompt, a taken profile name and a session's data that can't be read: the check
    above passes a text its box already cuts at the normal size, as it did a wrapping alert (#129)."""
    found = _walked(scale)
    cut = {text for _where, text in set().union(*found[_outgrown])}
    shown = set().union(*found[_texts_with_room])
    assert {text for text in cut if text in {*ALERTS, PICK, LOAD_FAILED} or LONG_NAME in text} == set()
    assert {*ALERTS, PICK, LOAD_FAILED} <= shown and any(LONG_NAME in text for text in shown)


def test_a_message_that_goes_leaves_no_room(phone):
    """Without its message, Settings › Device's banner and the profile name prompt are 0 tall, as they were before it
    came."""
    settings = SettingsScreen()
    phone.add_widget(settings)
    settings.device.focus_device_section(PICK)
    settings.profile.picker.show_duplicate_error(2, LONG_NAME)
    settle()
    boxes = (settings.device._device_picker_banner, settings.profile.picker._prompt)
    assert all(box.height > 0 for box in boxes)
    settings.device.clear_picker_banner()
    settings.profile.picker.clear()
    settle()
    assert [box.height for box in boxes] == [0, 0]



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
            assert _drawn_whole(label).width <= label.width + 1.5, (mode, label.text, label.width)


@pytest.mark.parametrize("scale", [1.0, LARGEST])
def test_the_stats_bars_first_title_shows_every_metrics_name_whole(phone, scale):
    """On two lines at most, over its value: "NeuroSky meditation" was cut under its first line."""
    F.set_scale(scale)
    screen = LiveSessionScreen()
    phone.clear_widgets()
    phone.add_widget(screen)
    title, value = screen.stats._titles[0], screen.stats._values[0]
    for key, name in BUILT_IN_NAMES.items():
        screen.set_training_series(key)
        screen.stats.update(WIDE_SCORE)
        settle()
        assert title.text == name
        for label in (title, value):
            whole = _drawn_whole(label)
            assert whole.height <= label.height + 1.5 and whole.width <= label.width + 1.5, (label.text, label.size)


def test_a_history_row_cuts_the_metrics_name_never_its_length_or_streak(phone):
    """On a 360 dp phone "NeuroSky meditation" left "20..." of the length and nothing of the streak."""
    history = HistoryScreen()
    phone.clear_widgets()
    phone.add_widget(history)
    history.load_sessions([{"id": 1, "date_time": "2026-10-03T07:30:00", "duration": 1200, "avg_score": 71,
                            "score_metric_key": "native_meditation", "longest_streak": 270}])
    settle()
    [row] = [w for w in history.walk() if isinstance(w, _SessionRow)]
    facts, numbers = row._stats_label, "20m 00s · Streak 4m 30s · "
    assert facts.text == numbers + BUILT_IN_NAMES["native_meditation"]
    assert text_width(numbers + "Neuro…", facts.font_size) <= facts.width
    assert row._curve.parent is not None and row._curve.width >= _CURVE_MIN_W


def _layout(root, where: str) -> list[tuple]:
    """Each widget's kind, text, font and size, in tree order."""
    return [(where, type(w).__name__, str(getattr(w, "text", "")), round(float(getattr(w, "font_size", 0)), 2),
             round(w.width, 1), round(w.height, 1)) for w in root.walk()]


@pytest.mark.parametrize("switch", ["before", pytest.param("after", marks=pytest.mark.slow)])
def test_a_screen_switched_to_a_size_is_laid_out_as_one_built_at_it(switch):
    """Whether the size changes before a section is opened (its content detached) or while it is shown."""
    built_at = _walked(LARGEST)[_layout]
    F.set_scale(1.0)
    assert check_views(_layout, switch=switch, to=LARGEST)[_layout] == built_at


def test_an_icon_keeps_its_distance_from_the_text_beside_it_at_any_size():
    """Settings' Help row at Larger: its circle ran into the H."""
    button = StyledButton(text="Help", icon=Icons.HELP_CIRCLE_OUTLINE, font_size=F.H3, halign="left")
    with on_window(button):  # off it a size change waits
        for scale in (1.0, LARGEST, 1.0):
            F.set_scale(scale)
            button._icon_label.texture_update()
            assert button._icon_label.width - button._icon_label.texture_size[0] >= dp(5)


PHONE_DENSITY = "2.75"  # px per dp on the test phone


@pytest.mark.slow
@pytest.mark.skipif(os.environ.get("KIVY_METRICS_DENSITY") == PHONE_DENSITY, reason="the phone-density run itself")
def test_the_largest_size_also_fits_at_a_phones_pixel_density():
    """Text is drawn in whole pixels: a text that just fits at 1 px per dp can wrap at 2.75 (History's Weeks, the Days
    chart's 100). The density is fixed when Kivy starts, so the checks run again in a process of their own."""
    checks = [f"{__file__}::{name}" for name in ("test_no_text_outgrows_a_box_at_the_largest_size_that_it_fits_at_normal",
                                                 "test_narrow_buttons_keep_their_text_on_one_line_at_the_largest_size",
                                                 "test_the_weeks_and_days_buttons_draw_their_text_at_one_size",
                                                 "test_the_stats_bars_titles_and_values_keep_to_their_thirds",
                                                 "test_the_stats_bars_first_title_shows_every_metrics_name_whole",
                                                 "test_a_history_row_cuts_the_metrics_name_never_its_length_or_streak",
                                                 "test_no_message_set_after_its_screen_is_built_is_cut",
                                                 "test_a_toast_keeps_a_files_name_whole_where_it_fits_at_the_normal_size")]
    # On this run's display (no second Xvfb to start); the window is a phone's too, as a popup's height is capped by it.
    window = {"KCFG_GRAPHICS_WIDTH": str(int(360 * float(PHONE_DENSITY))),
              "KCFG_GRAPHICS_HEIGHT": str(int(740 * float(PHONE_DENSITY)))}
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xvfb", *checks],
                         env={**os.environ, **window, "KIVY_METRICS_DENSITY": PHONE_DENSITY}, capture_output=True,
                         text=True, timeout=600)
    assert run.returncode == 0, run.stdout[-4000:]
