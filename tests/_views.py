"""The views the screen-wide checks walk (text size, the design rules): each screen and dialog on a phone-wide holder,
and the states it is checked in."""

import datetime
from collections import Counter
from contextlib import contextmanager
from unittest.mock import patch

from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from app.config import APP
from app.crash_handler import CrashDialog, Report, _themed_makers
from app.metrics.custom_formula import compile_formula
from app.metrics.engine import MetricsEngine
from app.session.level_bands import band_times
from app.session.manager import LiveScore
from app.session.session_set import SessionSet
from app.session.session_watch import LIMIT_ALERT, LOW_BATTERY_ALERT, NOISE_ALERT, STALE_DATA_ALERT
from app.ui.device_labels import DEMO_LABEL, device_row_text
from app.ui.diary_screen import DiaryScreen
from app.ui.headset import NO_MINDWAVE, NOTHING_LISTED, PICK_PROMPT
from app.ui.help_screen import HelpScreen
from app.ui.help_texts import load_help_topics
from app.ui.history_screen import HistoryScreen
from app.ui.history_sections import common
from app.ui.history_sections.session_list import _checkbox_glyph
from app.ui.hooks import wire
from app.ui.live_session import LiveSessionScreen
from app.ui.power_exemption import PowerExemption
from app.ui.program_screen import ProgramScreen
from app.ui.program_sections.segment_dialog import SegmentDialog
from app.ui.session_sections.start_picker import StartChoice, StartPicker
from app.ui.settings_screen import SettingsScreen
from app.ui.theme import F, Icons
from app.ui.widgets.bottom_nav import BottomNav
from app.ui.widgets.label_picker import ALL, SOME, LabelPicker, PickerRow
from app.ui.widgets.profile_badge import ProfileBadge
from app.ui.widgets.tip import TipBubble, TipLayer
from tests._app import settle
from tests._context import stub_context
from tests._popups import POPUPS, SAVED_FORMULAS, opened

# The widest values the stats bar shows: a slot that can't hold one runs it into the next (#113).
WIDE_SCORE = LiveScore(value=188, target=120, streak=3599, average=187.55, segmented=True, time_above=3599,
                       longest_streak=3599)


def _states() -> list[str]:
    """Each state the engine classifies a tick as: its answer on each side of each of its limits."""
    engine, low, high = MetricsEngine(), 0.0, 1e6
    return sorted({engine.classify_state(score, stability, sinking, distraction, 100.0)
                   for score in (low, high) for stability in (low, high) for sinking in (low, high)
                   for distraction in (low, high)})


STATES = _states()
# Each alert the Session screen shows, at its longest (a battery is warned about below 20 %).
ALERTS = (STALE_DATA_ALERT, LIMIT_ALERT.format(hours=APP.SESSION_MAX_SECONDS // 3600), LOW_BATTERY_ALERT.format(pct=19),
          NOISE_ALERT.format(freq=60))
PICK = PICK_PROMPT.format(count=2)
LONG_NAME = "Mock profile with a long name"
HEADSET = "Mock headset"  # a headset's name is its own (Bluetooth's or its user's), not the app's text


def _session_states(screen):
    yield "", None
    header = screen.header
    yield " connecting", lambda: header.update_device_status(False, HEADSET, connecting=True)
    yield " no headset found", lambda: (screen.connect_overlay.show(), screen.connect_overlay.show_retry(NOTHING_LISTED, demo=True))
    yield " a demo session", lambda: (screen.connect_overlay.hide(), header.update_device_status(False, DEMO_LABEL),
                                     screen.graphs.show_demo(True))
    for state in STATES:  # each colours the header's state label its own way
        yield f" {state}", lambda state=state: header.update_state(state)
    yield " in shamatha", lambda: header.set_shamatha(True)
    yield " a 105 min timer", lambda: screen.controls.picker.show(StartChoice(105, 105))
    yield " a program", lambda: screen.controls.picker.show(StartChoice(program=PROGRAMS[1], programs=PROGRAMS))
    yield " running", screen.controls.show_running
    yield " paused", lambda: (screen.controls.show_paused(), header.set_shamatha(False), header.update_state("Paused"))
    yield " a filled stats bar", lambda: (screen.graphs.metrics.set_series_name("custom_formula", "Alpha calm, evening"),
                                          screen.set_training_series("custom_formula"), screen.stats.update(WIDE_SCORE))
    yield " its Avg side", lambda: screen.stats.set_mode("aggregate")
    tips = TipLayer(screen.overlays, screen.page)
    bubble = TipBubble("Too easy or too hard? Tap Target to change the score to hold.", More=lambda: None, Got_it=lambda: None)
    yield " a tip", lambda: tips.put(bubble, screen.stats.target_slot)
    yield " a tip closed", lambda: tips.put(None)
    for k, alert in enumerate(ALERTS):
        yield f" alert {k}", lambda alert=alert: screen.show_alert(alert)
    yield " saved card", lambda: screen.end_card.show(
        1, {"duration": 1500, "threshold_used": 60, "avg_shamatha": 72, "time_above_threshold": 610,
            "longest_streak": 270}, title="2026-10-10 07:30 - Mock with a name too long for one line")


def _history_states(screen):
    yield "", lambda: screen.load_sessions(
        [_member(i, f"2026-10-0{i} 07:30", avg_score=60.0 + 10 * i, avg_shamatha=60.0 + 10 * i) for i in (1, 2, 3)])
    yield " select mode", lambda: (screen.set_select_mode(True), screen._update_selection_buttons(12))
    yield " rows ticked", lambda: screen.session_list.toggle({1, 2})
    yield " a row swiped", lambda: (screen.set_select_mode(False), _swiped(screen.session_list, 2))
    yield " a day picked", lambda: screen._on_day_tap("2026-10-03")
    yield " 14 days", lambda: screen.chart_area.set_view_mode("bars")
    yield " a long label filtering it", lambda: screen.set_label_filter({1: "After a long walk by the river"})
    yield " no sessions yet", lambda: (screen.set_label_filter({}), screen._reset_filter(), screen.load_sessions([]))


def _swiped(session_list, key) -> None:
    """Session `key`'s row slid aside, as a finger leaves it."""
    session_list._rv.swiped = key
    row = session_list._rv.row(key)
    row.slide_to(row.reach, at_once=True)


def _settings_states(screen):
    yield "", None
    for k, section in enumerate(screen._accordion._sections):
        yield f" section {k}", section.open
    yield " no programs", lambda: _open(screen, "Programs")
    yield " programs", lambda: (screen.programs.show(PROGRAMS, PROGRAMS[1]["id"]), _open(screen, "Programs"))
    yield " profiles", lambda: (screen.profile.show_users([{"id": 1, "name": "Mock"}, {"id": 2, "name": "Second mock"}], 1),
                                _open(screen, "User profile"))
    yield " locked-screen row", lambda: (  # attached only on Android: shown here by hand
        screen.device.show_power_state("Android's battery optimisation is on: with the screen locked, the phone may "
                                       "close the app and end a session.", battery=True, maker="App launch"),
        screen.device._device_section.open())
    yield " pick prompt", lambda: screen.device.focus_device_section(PICK)
    yield " no MindWave paired", lambda: (screen.device.populate_bt_devices([], hint=NO_MINDWAVE),
                                          screen.device._device_section.open())
    yield " headsets, one connected", lambda: _headsets(screen.device)
    yield " a headset renamed", lambda: screen.device._toggle_device_rename("00:00:00:00:00:02")
    yield " formula statuses", lambda: (screen.formulas.slots[0].show_status(FORMULA_STATUSES[0]),
                                        screen.formulas.slots[1].show_status(FORMULA_STATUSES[1], is_error=True),
                                        _open(screen, "Custom formulas"))
    yield " saved formulas", lambda: (screen.formulas.show_saved(SAVED_FORMULAS), _open(screen, "Custom formulas"))
    yield " backup status", lambda: (screen.backup.show_status("Backup saved"), _open(screen, "Data backup"))
    yield " taken name", lambda: (screen.profile.picker.show_duplicate_error(2, LONG_NAME), _open(screen, "User profile"))


def _open(screen, title: str) -> None:
    """Settings' section of this title open, which closes the one open."""
    sections = [section for section in screen._accordion._sections if section._header.text == title]
    assert len(sections) == 1, f"Settings has no section {title!r}"
    sections[0].open()


def _headsets(device):
    """The paired headsets listed, the first selected and connected."""
    wire(device, device_state=lambda: ("00:00:00:00:00:01", "00:00:00:00:00:01"))
    device.populate_bt_devices([{"address": "00:00:00:00:00:01", "name": HEADSET},
                                {"address": "00:00:00:00:00:02", "name": HEADSET, "alias": "Spare headset"}])
    device.update_device_status(True, HEADSET, meta="Sessions use the headset")
    device._device_section.open()


PROGRAM = [{"minutes": 10, "formula": "shamatha_score", "target": 60, "end_sound": "warble"},
           {"minutes": 15, "formula": {"name": "alpha over beta", "formula": "alpha1 / (beta1 + 1)"}, "target": 70}]
PROGRAMS = [{"id": "a1", "name": "Morning sit", "segments": [{"minutes": 20, "formula": "meditation_score", "target": 80}]},
            {"id": "b2", "name": "Evening wind-down by the river", "segments": PROGRAM}]


def _member(sid: int, start: str, **fields) -> dict:
    """A recorded session as History lists it, started at `start` ("2026-10-10 07:30")."""
    return {"id": sid, "date_time": f"{start.replace(' ', 'T')}:00", "session_name": f"{start} - Mock",
            "duration": 1200, "time_above_threshold": 610, "longest_streak": 270, "threshold_used": 70,
            "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": 72.0,
            "avg_shamatha": 72.0, "mood_rating": 4, "notes": "Calm start, drowsy after ten minutes.", **fields}


def _detail_states(screen):
    yield "", lambda: screen.show_session(_member(1, "2026-10-10 07:30", labels=["Morning"]))
    yield " renamed", screen._toggle_rename
    yield " not rated", lambda: screen.show_session(_member(2, "2026-10-10 08:10", mood_rating=0))
    yield " band power", lambda: screen.bands.show_totals(
        {"delta": 4e6, "theta": 2e6, "alpha1": 8e5, "alpha2": 6e5, "beta1": 4e5, "beta2": 3e5, "gamma1": 1e5,
         "gamma2": 6e4})
    # Its widest cells: an hour in one band ("59m 59s", "100%") and every band up to "200 and over".
    yield " time at levels", lambda: screen.levels.show(band_times([50.0] * 7198 + [250.0] * 2))
    yield " labels", lambda: screen.labels.show(["Morning", "After coffee", "A label far too long to fit on one chip line"])
    yield " a set", lambda: screen.show_set(SessionSet(1, "", [_member(1, "2026-10-10 07:30"),
                                                               _member(2, "2026-10-10 08:10")]))
    yield " its data not read", screen.show_load_failed


def _only_state(_widget):
    yield "", None


def _on_phone(popup):
    """The popup as a widget of the phone-wide holder, as large as it is on the phone."""
    popup.size_hint_x, popup.width = None, dp(360) * popup.size_hint_x
    if popup.size_hint_y is not None:
        popup.size_hint_y, popup.height = None, dp(740) * popup.size_hint_y
    return popup


def _crash_dialog(fatal: bool):
    """The crash dialog."""
    report = Report("Report", (("App", "1.0"), ("Session", "IDLE")), "Traceback",
                    "Traceback (most recent call last):\n  File \"mock.py\", line 1, in <module>\nValueError: mock")
    return _on_phone(CrashDialog(report, None, fatal, "", _themed_makers()).popup)


def _label_list():
    """The label list: marks, a long name, the new label's entry."""
    rows = [PickerRow(1, "Morning", "Morning", ALL), PickerRow(2, "After coffee", "After coffee", SOME),
            PickerRow(3, "A label with rather a long name", "A label with rather a long name")]
    picker = LabelPicker("Label 12 sessions", rows, new_entry=True)
    popup = _on_phone(picker.popup)
    popup.picker = picker  # its states reach the picker's rename through it
    return popup


def _program_states(screen):
    """Its page: Start's program, a segment with a saved formula's name; a name that can't be kept; mid-session."""
    yield "", lambda: screen.show(PROGRAMS[1], runs=True, live=False)
    yield " a name taken", lambda: setattr(screen.name_error, "text", "Another program has this name.")
    yield " while a session runs", lambda: screen.show(PROGRAMS[0], runs=False, live=True)


def _help_states(screen):
    yield "", lambda: screen.open("Settings")
    for topic in load_help_topics():
        yield f" {topic.key}", lambda key=topic.key: screen.show_topic(key)


def _segment_dialog():
    """A program segment's dialog: a saved formula's name, a place to move it to."""
    dialog = SegmentDialog(PROGRAM[1], 1, 3, saved_formulas=lambda: [], on_done=lambda *_a: None, on_delete=lambda: None)
    popup = _on_phone(dialog.popup)
    popup.dialog = dialog
    return popup


def _segment_dialog_states(popup):
    yield "", None
    yield " of the last segment", lambda: popup.dialog._move(1)


def _start_dialog(choice):
    """What Start runs, on the side that is on."""
    picker = StartPicker()
    picker.show(choice)
    popup = _on_phone(opened(picker.open))
    popup.picker = picker
    return popup


def _start_dialog_states(popup):
    yield "", None
    yield " another length", lambda: setattr(popup.picker._timer.row.slider, "value", 47)
    yield " its programs", lambda: popup.picker._show_side("program")


def _battery_alert():
    """The first Start's alert on the phone with the most to allow."""
    return _on_phone(PowerExemption(stub_context(), None)._alert(False, "huawei", lambda: None))


def _label_list_states(popup):
    yield "", None
    yield " a label renamed", lambda: popup.picker._start_rename(2)


def _popup_states(box):
    """Each of the app's other popups in turn, alone in the box."""
    for k, (title, opens) in enumerate(POPUPS):
        yield f" {k} {title}", lambda opens=opens: box.add_widget(_on_phone(opened(opens)))
        box.clear_widgets()  # before the next one's texts are told from this one's


FORMULA_STATUSES = ("Formula applied", f"Error: {compile_formula('alpah1')[1]}")
# The texts each of these states brings on screen (one more label shows each): a state whose action reaches nothing
# fails the walk where it would pass every check unseen.
SHOWS = {
    "session connecting": (HEADSET,),
    **{f"session {state}": (state,) for state in STATES},
    "session in shamatha": ("Shamatha",),
    "history select mode": (_checkbox_glyph(False),),
    "history rows ticked": (_checkbox_glyph(True),),
    "history a row swiped": (Icons.DELETE,),
    "settings headsets, one connected": (f"Connected: {HEADSET}", device_row_text("Spare headset", "00:00:00:00:00:02"),
                                         "Sessions use the headset"),
    "settings formula statuses": FORMULA_STATUSES,
    "settings backup status": ("Backup saved",),
    "settings saved formulas": ("Alpha calm", "theta1 * 2"),
    "settings no programs": ("+ New program",),
    "settings programs": ("Morning sit", "Evening wind-down by the river", "Start runs this program"),
    "session a program": ("Program, 25 min", "Evening wind-down by the river"),
    "program page": (f"[font=Icons]{Icons.CHECK}[/font] Start runs this program", "Total 25 min", "15 min, alpha over beta", "Target 70"),
    "program page a name taken": ("Another program has this name.",),
    "program page while a session runs": ("A session is running: a change here applies from the next Start.",),
    "segment dialog of the last segment": ("3 of 3",),
    "start dialog another length": ("Set 47 min",),
    "start dialog its programs": ("Morning sit", "Manage programs in Settings ›"),
    "start dialog, no programs": ("Create one in Settings ›",),
    "settings a headset renamed": ("Save",),
    "history no sessions yet": ("No sessions yet", "Open the session screen"),
    "settings no MindWave paired": (NO_MINDWAVE,),
    "session no headset found": (NOTHING_LISTED, "Try a demo session", "Retry", "Close"),
    "session a demo session": (DEMO_LABEL,),
    "label list a label renamed": ("Save",),
    "session detail": ("Average", "Mood: 4"),
    "session detail renamed": ("Save",),
    "help": ("Help & troubleshooting", "Quick start"),
    "session a tip": ("Got it", "More"),
    "help connect": ("Connection troubleshooting", "1."),
    "session detail not rated": ("Mood: Not rated",),
    "session detail a set": ("Band power (whole set)",),
    **{f"popup {k} {title}": (title,) for k, (title, _opens) in enumerate(POPUPS)},
}

# (where, build, states): each screen, and the states it is checked in, one after another on the same build.
VIEWS = [
    ("session", LiveSessionScreen, _session_states),
    ("history", HistoryScreen, _history_states),
    ("settings", SettingsScreen, _settings_states),
    ("session detail", DiaryScreen, _detail_states),
    ("bottom nav", lambda: BottomNav(tabs=[("Session", "session"), ("History", "history"), ("Settings", "settings")],
                                     callback=lambda *_a: None), _only_state),
    ("crash dialog", lambda: _crash_dialog(True), _only_state),
    ("label list", _label_list, _label_list_states),
    ("program page", ProgramScreen, _program_states),
    ("help", HelpScreen, _help_states),
    ("segment dialog", _segment_dialog, _segment_dialog_states),
    ("start dialog", lambda: _start_dialog(StartChoice(20, 20, programs=PROGRAMS)), _start_dialog_states),
    ("start dialog, a program on", lambda: _start_dialog(StartChoice(program=PROGRAMS[1], programs=PROGRAMS)), _only_state),
    ("start dialog, no programs", lambda: _start_dialog(StartChoice()),
     lambda popup: iter([("", lambda: popup.picker._show_side("program"))])),
    ("battery alert", _battery_alert, _only_state),
    ("diagnostic dialog", lambda: _crash_dialog(False), _only_state),
    ("popup", FloatLayout, _popup_states),
]


@contextmanager
def phone_holder():
    """A 360 dp wide phone screen on the window: a walk's, and the `phone` fixture's (conftest.py)."""
    EventLoop.ensure_window()
    holder = FloatLayout(size_hint=(None, None), size=(dp(360), dp(740)))
    Window.add_widget(holder)
    try:
        yield holder
    finally:
        Window.remove_widget(holder)


def check_views(*checks, switch: str = "", to: float = 1.0) -> dict:
    """{check: what check(widget, where) answers for each state of each view}, all in one walk: building the screens
    and bringing their states on is most of its time. switch="before": each view switches to the size `to` once shown,
    before its states; "after": each state is reached at the size in use, then switched to `to` and back."""
    # A day of its own: in a week whose dates wrap in the totals ("28 Sep – 4 Oct") the list under them shows fewer rows.
    with phone_holder() as holder, patch.object(common, "today", lambda: datetime.date(2026, 12, 23)):
        return dict(zip(checks, zip(*_walk(holder, checks, switch, to)), strict=True))


def _walk(holder, checks, switch: str, to: float) -> list[list]:
    """Each state's answers, in the checks' order."""
    found, reached = [], set()
    for where, build, states in VIEWS:
        start = F.SCALE
        widget = build()
        holder.clear_widgets()
        holder.add_widget(widget)
        for badge in [w for w in widget.walk() if isinstance(w, ProfileBadge)]:
            badge.show(1, "Mock")  # with no profile it holds no button
        settle()
        if switch == "before":
            F.set_scale(to)
            settle()
        for name, action in states(widget):
            before = _shown_texts(widget)
            if action:
                action()
                settle()
            after = _shown_texts(widget)
            missing = [text for text in SHOWS.get(where + name, ()) if after[text] <= before[text]]
            assert not missing, f"{where + name} doesn't bring {missing} on screen"
            reached.add(where + name)
            if switch == "after":
                F.set_scale(to)
                settle()
            found.append([check(widget, where + name) for check in checks])
            if switch == "after":
                F.set_scale(start)
                settle()
        F.set_scale(start)
    assert set(SHOWS) <= reached, f"no state {sorted(set(SHOWS) - reached)}"
    return found


def up(widget):
    """The widget, then each widget it is in."""
    while isinstance(widget, Widget):
        yield widget
        widget = widget.parent


def opacity(widget) -> float:
    """How opaque the widget is drawn: its opacity times every one it is in."""
    drawn = 1.0
    for at in up(widget):
        drawn *= at.opacity
    return drawn


def shown(widget) -> bool:
    """Whether the user sees the widget: it has a box and isn't faded out."""
    return widget.width > 1 and widget.height > 1 and opacity(widget) > 0.01


def _shown_texts(root) -> Counter:
    """How many labels on screen in `root` show each text."""
    return Counter(w.text for w in root.walk(restrict=True) if isinstance(w, Label) and shown(w))
