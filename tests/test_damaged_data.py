"""What the user typed and a damaged record holds (#198): what can be read of it is kept, the whole value is moved aside
before the next save would write over it, and one report says so."""
import json

import pytest

import app.crash_handler as crash_handler
import app.ui.app_manager as app_manager
from app.eeg import bt_links
from app.metrics.formula_slots import read_active
from app.storage.database import DatabaseManager
from app.storage.programs import new_program
from app.ui.device_labels import device_label
from tests._app import frames, frames_until, reload_with, start_ticked_by_hand

CALM, DEEP = {"name": "Calm", "formula": "alpha1 * 2"}, {"name": "Глибина", "formula": "theta / beta1"}
SIT = [{"minutes": 10, "target": 50, "formula": "shamatha_score"}]
BLUE, GREY = "00:11:22:33:44:01", "00:11:22:33:44:02"
UNREADABLE = ["{", '"text"', "5", "null", pytest.param("[" * 100_000, id="nested")]


@pytest.fixture
def db(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield db
    db.close()


@pytest.fixture
def uid(db):
    return db.create_user("me")


@pytest.mark.parametrize("raw", [*UNREADABLE, '{"a": 1}'])
def test_saved_formulas_that_cant_be_read_are_moved_aside_not_written_over(db, uid, raw):
    db.set_user_setting(uid, "saved_formulas", raw)
    assert db.get_saved_formulas(uid) == []
    assert db.set_damaged_aside(uid) == ["saved_formulas"] and db.set_damaged_aside(uid) == []
    db.add_saved_formula(uid, **CALM)
    assert db.get_saved_formulas(uid) == [CALM]
    assert db.get_user_setting(uid, "unreadable_saved_formulas") == raw


def test_one_damaged_formula_costs_no_other(db, uid):
    """A formula with a damaged name is still a formula; one with no text to run is none."""
    raw = json.dumps([CALM, 5, None, {"name": "Beta \ud83d", "formula": "beta1"}, {"name": "No text"},
                      {"name": "N", "formula": ["x"]}, DEEP, {"name": "Half a character", "formula": "alpha1 \ud83d"}])
    db.set_user_setting(uid, "saved_formulas", raw)
    kept = [CALM, {"name": "", "formula": "beta1"}, DEEP]
    assert db.get_saved_formulas(uid) == kept
    assert db.set_damaged_aside(uid) == ["saved_formulas"]
    db.remove_saved_formula(uid, 0)  # by its place in what is listed
    assert db.get_saved_formulas(uid) == kept[1:] and db.get_user_setting(uid, "unreadable_saved_formulas") == raw


@pytest.mark.parametrize("raw, slots", [
    ("{", []), (json.dumps([CALM, 5, DEEP]), [CALM, {"name": "", "formula": ""}, DEEP]),
    (json.dumps([{"name": 7, "formula": "beta1"}, {"name": "Calm", "formula": {"a": 1}}, DEEP]),
     [{"name": "", "formula": "beta1"}, {"name": "Calm", "formula": ""}, DEEP]),
    (json.dumps([CALM, {"name": "Ratio", "formula": "alpha1 / (beta1"}]), [CALM, {"name": "Ratio", "formula": ""}]),
    (json.dumps([{"name": "Глибина \ud83d", "formula": "beta1"}]), [{"name": "", "formula": "beta1"}])])
def test_the_formulas_in_use_keep_their_slots(db, uid, raw, slots):
    db.set_user_setting(uid, "active_formulas", raw)
    assert db.get_slot_formulas(uid) == slots
    assert db.set_damaged_aside(uid) == ["active_formulas"] and db.set_damaged_aside(uid) == []
    assert db.get_slot_formulas(uid) == slots and db.get_user_setting(uid, "unreadable_active_formulas") == raw


@pytest.mark.parametrize("raw, names", [("[1, 2", {}), ('["Blue"]', {}), ("null", {}),
                                        (json.dumps({BLUE: "Blue", GREY: 5}), {BLUE: "Blue"}),
                                        (json.dumps({BLUE: "Синя", GREY: "\ud83d"}), {BLUE: "Синя"})])
def test_headset_names_that_cant_be_read_are_moved_aside(db, uid, raw, names):
    db.set_setting("bt_device_aliases", raw)
    assert db.get_headset_names() == names
    assert db.set_damaged_aside(uid) == ["bt_device_aliases"] and db.set_damaged_aside(uid) == []
    assert db.get_headset_names() == names and db.get_setting("unreadable_bt_device_aliases") == raw


def test_a_damaged_program_in_the_list_is_moved_aside_too(db, uid):
    ramp = new_program("Ramp", SIT)
    raw = json.dumps([5, ramp])
    db.set_user_setting(uid, "saved_programs", raw)
    assert db.programs.convert(uid) == ["saved_programs"] and db.programs.convert(uid) == []
    assert db.programs.all(uid) == [ramp] and db.get_user_setting(uid, "unreadable_saved_programs") == raw


@pytest.mark.parametrize("damage", [{"name": 7}, {"name": "\ud83d"}, {"segments": "10 min"}, {"segments": [*SIT, "10 min"]}])
def test_a_program_repaired_as_it_is_read_is_kept_whole_aside(db, uid, damage):
    raw = json.dumps([{**new_program("Ramp", SIT), **damage}])
    db.set_user_setting(uid, "saved_programs", raw)
    assert db.programs.convert(uid) == ["saved_programs"] and db.programs.convert(uid) == []
    assert db.get_user_setting(uid, "unreadable_saved_programs") == raw


@pytest.mark.parametrize("damage, kept", [
    ({"formula": {"name": "Deep \ud83d", "formula": "theta"}}, {"formula": {"name": "", "formula": "theta"}}),
    ({"formula": {"name": 7, "formula": "theta"}}, {"formula": {"name": "", "formula": "theta"}}),
    ({"formula": {"name": "Глибина", "formula": "theta \ud83d"}}, {}), ({"formula": "theta \ud83d"}, {}), ({"formula": 5}, {}),
    ({"formula": "theta", "feedback_sound": "/music/\ud83d.mp3"}, {"formula": "theta"}),
    ({"formula": "theta", "end_sound": ["chime"]}, {"formula": "theta"})])
@pytest.mark.parametrize("key", ["saved_programs", "session_program"])
def test_a_segments_damaged_text_costs_nothing_else_of_it(db, uid, key, damage, kept):
    """In a program, and in the copy of one a profile from before #195 may hold."""
    segments = [*SIT, {"minutes": 5, "target": 60, **damage}]
    raw = json.dumps([new_program("Ramp", segments)] if key == "saved_programs" else segments)
    db.set_user_setting(uid, key, raw)
    assert db.programs.convert(uid) == [key] and db.programs.convert(uid) == []
    [program] = db.programs.all(uid)
    assert program["segments"] == [*SIT, {"minutes": 5, "target": 60, **kept}]
    assert db.get_user_setting(uid, f"unreadable_{key}") == raw


@pytest.mark.parametrize("length", [{}, *({"minutes": m} for m in ("abc", None, [5], float("nan"), float("inf")))])
@pytest.mark.parametrize("key", ["saved_programs", "session_program"])
def test_a_segment_whose_length_cant_be_read_is_kept_aside(db, uid, key, length):
    segments = [*SIT, {**length, "target": 60, "formula": "theta"}]
    raw = json.dumps([new_program("Ramp", segments)] if key == "saved_programs" else segments)
    db.set_user_setting(uid, key, raw)
    assert db.programs.convert(uid) == [key] and [program["segments"] for program in db.programs.all(uid)] == [SIT]
    assert db.get_user_setting(uid, f"unreadable_{key}") == raw


def test_a_segment_with_no_length_is_dropped_as_no_segment(db, uid):
    """It can be read: nothing of it runs."""
    db.set_user_json_setting(uid, "saved_programs", [new_program("Ramp", [*SIT, {**SIT[0], "minutes": 0}])])
    assert db.programs.convert(uid) == [] and [program["segments"] for program in db.programs.all(uid)] == [SIT]


def test_a_formula_with_half_a_character_in_its_name_opens_the_profile_and_the_programs_page(fresh_app, monkeypatch):
    app, reports = fresh_app, _reports(monkeypatch)
    program = new_program("Ramp", [{"minutes": 5, "target": 60, "formula": {"name": "Deep \ud83d", "formula": "theta"}}])
    reload_with(app, saved_programs=json.dumps([program]))
    frames()
    app._program_editing.open(program["id"])
    frames()
    assert len(reports) == 1 and [kept["name"] for kept in app._program_settings.programs()] == ["Ramp"]


def test_none_stored_is_not_damaged(db, uid):
    """Nor is a list emptied by hand: the one formula from before there were three doesn't come back over it."""
    for key in ("saved_formulas", "active_formulas", "saved_programs"):
        db.set_user_setting(uid, key, "")
    assert db.set_damaged_aside(uid) == [] and db.programs.convert(uid) == []
    db.set_user_setting(uid, "custom_formula", "alpha1")
    assert read_active(db, uid) == [{"name": "Custom 1", "formula": "alpha1"}]
    db.set_user_json_setting(uid, "active_formulas", [])
    assert read_active(db, uid) == []


def test_what_can_be_read_whole_is_left_alone(db, uid, monkeypatch):
    db.add_saved_formula(uid, **CALM)
    db.set_user_json_setting(uid, "active_formulas", [CALM, {"name": "Custom 2", "formula": ""}, DEEP])
    db.set_json_setting("bt_device_aliases", {BLUE: "Blue"})
    ramp = {"name": "Ramp", "segments": [{**SIT[0], "feedback_sound": None, "end_sound": None}]}  # from before programs had ids: converted, with nothing set aside
    db.set_user_json_setting(uid, "saved_programs", [ramp])
    assert db.programs.convert(uid) == []
    monkeypatch.setattr(db, "set_settings", lambda *_a, **_kw: pytest.fail("nothing is damaged"))
    assert db.set_damaged_aside(uid) == []


def _reports(monkeypatch) -> list[tuple]:
    reports: list = []
    monkeypatch.setattr(app_manager, "report_soft_error", lambda label, detail, **_kw: reports.append((label, detail)))
    return reports


def test_a_profile_with_damaged_lists_opens_and_one_report_names_them_all(fresh_app, monkeypatch):
    """One report: a second in the same load would be dropped, as its dialog is still open."""
    app, reports = fresh_app, _reports(monkeypatch)
    app._db.set_setting("bt_device_aliases", "{")
    reload_with(app, {"saved_formulas": [CALM, 5, {"name": 7, "formula": "beta1"}],
                      "active_formulas": [{"name": 7, "formula": "beta1"}, 5, DEEP]},
                saved_programs="{", session_program="{")
    [(label, detail)] = reports
    assert label == "data_unreadable"
    assert "read: programs, saved formulas, formulas in use, headset names." in detail  # two damaged values of programs
    assert "Settings shows what could be read: type what is missing there again." in detail
    assert app._formulas.names == ["Custom 1", "Custom 2", DEEP["name"]]
    assert [ev.formula for ev in app._formulas.evaluators] == ["beta1", "", DEEP["formula"]]
    rows = app._settings_screen.formulas.saved
    assert [(row["name"], row["formula"]) for row in rows] == [("Calm", "alpha1 * 2"), ("", "beta1")]
    app._activate_user(app._current_user_id)  # said once: moved aside by now
    assert len(reports) == 1


def test_a_second_profiles_damaged_list_is_said_too(fresh_app, monkeypatch):
    """Its data is moved aside once, so its report can't be the one dropped for repeating the first profile's."""
    app, dialogs = fresh_app, []
    monkeypatch.setattr(crash_handler, "_schedule_dialog", lambda *args, **_kw: dialogs.append(args))
    other = app._db.create_user("Second")
    for uid in (app._current_user_id, other):
        monkeypatch.setitem(crash_handler._STATE, "in_dialog", False)  # the first one closed
        app._db.set_user_setting(uid, "saved_formulas", "{")
        app._activate_user(uid)
    assert len(dialogs) == 2


def test_a_rename_keeps_the_names_that_can_be_read(fresh_app, monkeypatch):
    app = fresh_app
    _reports(monkeypatch)
    monkeypatch.setattr(bt_links, "scan_paired", lambda: [])
    app._db.set_setting("bt_device_aliases", json.dumps({BLUE: "Blue", "x": 5}))
    try:
        app._headset.load_aliases()
        app._activate_user(app._current_user_id)
        frames()
        app._headset.on_rename(GREY, "MindWave Mobile", "Grey")
        names = app._db.get_headset_names()
        assert names == {BLUE: "Blue", GREY: "Grey"} and device_label(BLUE, "MindWave Mobile", names) == "Blue"
    finally:
        app._db.set_json_setting("bt_device_aliases", {})  # the phone's, not a profile's: gone for the next test
        app._headset.load_aliases()


@pytest.mark.parametrize("raw", ["5", "{", '{"a": 1}', '[["a"]]', pytest.param("[" * 100_000, id="nested")])
def test_a_damaged_choice_of_lines_opens_the_profile_on_the_first_run_ones(fresh_app, raw):
    """Ticks in a list, nothing typed: made again in the graph's picker, so nothing is kept of it."""
    reload_with(fresh_app, graph_series_live_metrics=raw)
    assert fresh_app._live_screen.graphs.metrics.visible_keys() == ["shamatha_score"]


@pytest.mark.parametrize("raw", ["5", "{", "[1]", '"text"'])
def test_a_damaged_band_view_opens_the_sessions_page_on_its_first_view(fresh_app, raw):
    app = fresh_app
    start_ticked_by_hand(app, ticks=2)
    app._controls.stop_and_save()
    app._db.set_user_setting(app._current_user_id, "band_breakdown_view", raw)
    app._nav.switch("history")
    frames_until(lambda: app._history_screen.session_list._shown)
    app._detail.on_session_select(app._session.recorder.session_id)
    assert app._sm.current == "diary" and app._diary_screen.bands.totals._mode == "detailed"
