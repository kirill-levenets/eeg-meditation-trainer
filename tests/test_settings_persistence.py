"""Change-callbacks persist through the settings registry; a settings save never touches the live timer."""
import pytest
from kivy.core.window import Window

from app.config import APP
from app.metrics.formula_slots import FORMULA_KEYS
from app.session.session_program import PROGRAM_FORMULA_KEYS
from app.ui.hooks import wire
from app.ui.line_colours import LINE_COLOURS
from app.ui.settings_screen import SettingsScreen
from app.ui.theme import C, F
from tests._app import FedSession, frames, program_mode, reload_with, setting_writes

# --- change-callback -> store.persist wiring -------------------------------------


def test_the_alert_toggles_and_the_rotation_are_applied_and_persist_via_the_store(fresh_app, monkeypatch):
    app = fresh_app
    writes = setting_writes(app, monkeypatch)
    audio = app._settings_screen.audio
    audio.alerts["disconnect_alert"].active = True
    audio.alerts["subtle_alert"].active = True
    app._settings_screen.display.on_rotate_screen(90)
    assert app._audio.disconnect_alert_enabled is True and Window.rotation == 90
    assert writes == [("disconnect_alert", "True"), ("subtle_alert", "True"), ("rotation", "90")]


def test_a_theme_text_size_or_line_colours_pick_writes_that_setting(fresh_app, monkeypatch):
    app = fresh_app
    writes = setting_writes(app, monkeypatch)
    app._settings_screen.theme.on_change(C.theme_name)  # each picker applies its choice, then tells the app
    app._settings_screen.display.on_text_size(F.SCALE)
    app._settings_screen.display.on_line_colours(LINE_COLOURS.name)
    assert [key for key, _ in writes] == ["theme", "text_size", "line_colours"]


def test_the_line_width_reaches_every_graph(fresh_app):
    fresh_app._user_settings.change("line_width", 2.5)
    assert [graph._line_width for graph in fresh_app._graphs.all()] == [2.5] * 6


def test_a_new_profile_plays_rain_below_the_threshold_and_no_reward(fresh_app):
    app, audio = fresh_app, fresh_app._settings_screen.audio
    assert (app._user_settings.value("feedback_source"), app._user_settings.value("reward_source")) == ("noise", "none")
    assert (audio.feedback.source, audio.reward.source) == ("noise", "none")


def test_a_profiles_sound_files_and_stats_view_show_after_its_load(fresh_app):
    app, uid = fresh_app, fresh_app._current_user_id
    for key, value in (("feedback_source", "custom"), ("feedback_sound_path", "/sounds/rain.wav"),
                       ("reward_source", "custom"), ("reward_sound_path", "/sounds/bell.wav"),
                       ("timer_sound", "/sounds/gong.wav"), ("stats_view_mode", "aggregate")):
        app._db.set_user_setting(uid, key, value)
    app._activate_user(uid)
    audio = app._settings_screen.audio
    assert (audio.feedback.path, audio.reward.path) == ("/sounds/rain.wav", "/sounds/bell.wav")
    assert app._settings_screen.timer_sound.path == "/sounds/gong.wav"
    assert app._live_screen.stats.mode == "aggregate"


def test_a_profiles_formulas_show_in_their_slots_after_its_load(fresh_app):
    app = fresh_app
    reload_with(app, {"active_formulas": [{"name": "Calm", "formula": "alpha1 * 2"}, {"name": "", "formula": ""},
                                          {"name": "Busy", "formula": "beta1 +"}]})  # the last one doesn't compile
    slots = app._settings_screen.formulas.slots
    assert [(slot.name, slot.formula) for slot in slots] == [("Calm", "alpha1 * 2"), ("Custom 2", ""), ("Busy", "")]


def test_a_history_view_pick_writes_it_and_a_profile_keeps_its_own(fresh_app, monkeypatch):
    app, screen, uid = fresh_app, fresh_app._history_screen, fresh_app._current_user_id
    writes = setting_writes(app, monkeypatch)
    screen.chart_area._on_toggle_pressed("bars")
    assert writes == [("history_view_mode", "bars")]
    app._activate_user(uid)
    assert screen.chart_area.view_mode == "bars"
    app._db.set_user_setting(uid, "history_view_mode", "weekly")  # no such view: it loads as the calendar
    app._activate_user(uid)
    assert screen.chart_area.view_mode == "calendar"


def test_audio_formula_index_switch_copersists_metric(fresh_app, monkeypatch):
    # Switching the driving slot must persist BOTH audio_metric and audio_formula_index,
    # or a reload (which reconciles the index from audio_metric) reverts it.
    app = fresh_app
    app._user_settings._store.change("audio_metric", "custom_formula")  # a FORMULA_KEY -> this slot drives audio
    writes = setting_writes(app, monkeypatch)
    app._audio_metric.on_formula_index(1)
    assert dict(writes) == {"audio_formula_index": "1", "audio_metric": "custom_formula_2"}


def test_a_program_slot_is_never_saved_as_the_audio_metric(fresh_app, monkeypatch):
    # A program slot outside a program reads 0: constant max noise. Healed on save as well as on load.
    app = fresh_app
    app._user_settings._store.change("audio_metric", PROGRAM_FORMULA_KEYS[0])  # nothing writes one today; the save keeps it so
    writes = setting_writes(app, monkeypatch)
    app._user_settings._store.persist(app._current_user_id, "audio_metric")
    assert writes == [("audio_metric", "shamatha_score")]


# --- a settings save leaves the live timer alone --------------------------------

def test_saving_settings_mid_program_keeps_the_programs_timer(fresh_app):
    """A pause/backup flush mid-program must not reapply the simple-mode timer widgets (that killed auto-stop)."""
    app = fresh_app
    reload_with(app, timer_enabled="False", timer_minutes="20")
    program_mode(app, [{"minutes": 30, "target": 60, "formula": "shamatha_score"},
                       {"minutes": 15, "target": 60, "formula": "meditation_score"}])
    app._controls.start_demo()  # the program force-enables the timer, with the program's total
    assert (app._session.timer.enabled, app._session.timer.duration_minutes) == (True, 45)
    app._save_user_settings()
    assert (app._session.timer.enabled, app._session.timer.duration_minutes) == (True, 45)
    assert app._db.get_user_setting(app._current_user_id, "timer_enabled") == "False"  # the profile's own, as saved


def test_re_picking_the_profile_mid_program_keeps_the_programs_end(fresh_app, monkeypatch):
    # Re-picking the active profile is allowed mid-session and reloads its settings: its timer, stored off, disabled
    # the program's timer, and the program never ended.
    app = fresh_app
    reload_with(app, timer_enabled="False")
    program_mode(app, [{"minutes": 1, "target": 50, "formula": "shamatha_score"}])
    fed = FedSession(app, monkeypatch)
    app._profiles.on_switch(app._current_user_id)
    for _ in range(int(60 / APP.UPDATE_FREQUENCY)):
        fed.tick()
    frames()
    sessions = app._db.get_all_sessions(app._current_user_id)
    assert app._session.run is None and app._live_screen.end_card.session_id == sessions[0]["id"]  # ended at 1 min, end card up


def test_re_picking_the_profile_keeps_a_timed_session_timed_after_the_timer_was_unticked(fresh_app, monkeypatch):
    # An untick during the session is for the next one; the re-pick saves it first, then loads it.
    app = fresh_app
    reload_with(app, timer_enabled="True", timer_minutes="5")
    FedSession(app, monkeypatch)
    app._ctx.change_setting("timer_enabled", False)
    app._profiles.on_switch(app._current_user_id)
    assert (app._session.timer.enabled, app._session.timer.remaining_seconds) == (True, 300.0)


def test_re_picking_the_profile_keeps_a_running_formulas_window(fresh_app, monkeypatch):
    # Its avg() is the session's: the reload sets the formula the slot runs, and a reset scored the next ticks on less.
    app = fresh_app
    reload_with(app, {"active_formulas": [{"name": "W", "formula": "avg(alpha1, 4)"}]}, audio_metric="custom_formula")
    fed = FedSession(app, monkeypatch)
    fed.raw = {**fed.raw, "alpha1": 100.0}
    for _ in range(4):
        fed.tick()
    app._profiles.on_switch(app._current_user_id)
    fed.raw = {**fed.raw, "alpha1": 0.0}
    fed.tick()
    assert app._session.recorder._buffer[-1]["custom_formula"] == pytest.approx(75.0)


def test_the_formula_slot_switch_tells_the_app_and_shows_a_slot_set_elsewhere():
    screen = SettingsScreen()
    picked = []
    wire(screen.metric, on_formula_index=picked.append)
    screen.metric._slot_toggle.buttons[2].dispatch("on_release")
    assert (picked, screen.metric.formula_index, screen.metric._slot_toggle.chosen) == ([2], 2, 2)
    screen.metric.formula_index = 0  # a profile's load
    assert (picked, screen.metric._slot_toggle.chosen) == ([2], 0)


def test_the_metric_picker_reports_a_tapped_metric_and_reads_back_what_its_radios_show():
    screen = SettingsScreen()
    picked = []
    wire(screen.metric, on_metric_change=picked.append)
    screen.metric._radios["native_attention"].active = True  # a tap on its radio
    assert picked == ["native_attention"] and screen.metric.metric == "native_attention"
    screen.metric.metric = "custom_formula"  # a profile's load shows its metric
    assert screen.metric.metric == "custom_formula" and not screen.metric._radios["native_attention"].active
    assert picked == ["native_attention", "custom_formula"]  # shown as tapped: the app's change path sees no change


def test_a_stored_formula_metric_loads_its_slot_and_the_load_writes_nothing(fresh_app, monkeypatch):
    app = fresh_app
    reload_with(app, {"active_formulas": [{"name": "A", "formula": "alpha1"}, {"name": "B", "formula": "beta1"},
                                          {"name": "Custom 3", "formula": ""}]}, audio_metric=FORMULA_KEYS[1])
    store = app._user_settings._store
    assert (store.value("audio_metric"), store.value("audio_formula_index")) == (FORMULA_KEYS[1], 1)
    assert app._settings_screen.metric.formula_index == 1  # Settings shows the slot that drives the sound
    writes = setting_writes(app, monkeypatch)
    app._activate_user(app._current_user_id)  # the load again
    assert writes == [] and store.value("audio_metric") == FORMULA_KEYS[1]  # nothing of the load's own
