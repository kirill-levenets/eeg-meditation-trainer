"""Resolving the user gate must load the resolved user's per-user settings/UI.

Regression: after deleting the active profile the app re-enters the gate; picking or
creating a user went through complete_first_run, which set _current_user_id but never
called _load_user_settings — so the deleted/previous user's saved-programs list (and
other per-user UI) lingered on screen, and delete-by-index silently no-op'd on the
stale rows. First-run masked it (no prior state)."""
import sqlite3

import pytest

import app.ui.profiles as profiles
from tests._app import HEADSET, frames


@pytest.fixture
def gated(build_app, monkeypatch):
    """The app at its gate: profiles exist, none was last used. `app.short` (threshold 85) and `app.existing`
    (threshold 70), with no headset yet, are their ids; `app.scans` holds each headset scan begun."""
    def seed(db):
        db.set_user_setting(db.create_user("M"), "threshold", "85")  # a name too short to type is still pickable
        db.set_user_setting(db.create_user("Existing"), "threshold", "70")
    app = build_app(seed)
    ids = {u["name"]: u["id"] for u in app._db.get_all_users()}
    app.short, app.existing, app.scans = ids["M"], ids["Existing"], []
    monkeypatch.setattr(app._headset, "find_paired", app.scans.append)  # the scan's Bluetooth half
    app._settings_screen.threshold.value = 33  # what the last profile left on screen
    return app


def _names(app) -> list[str]:
    return sorted(u["name"] for u in app._db.get_all_users())


def test_gate_create_loads_new_users_settings(gated):
    gated._gate.complete_first_run("NewUser")
    frames()
    new = next(u["id"] for u in gated._db.get_all_users() if u["name"] == "NewUser")
    assert gated._current_user_id == new and not gated._gate.active()
    assert gated._settings_screen.threshold.value not in (33, 70, 85)  # its own (the default), nobody else's
    assert gated._settings_screen.profile._current_label.text == "Current: NewUser"


def test_gate_adopt_existing_loads_that_users_settings(gated):
    gated._gate.complete_first_run("Existing")
    frames()
    assert gated._current_user_id == gated.existing and gated._settings_screen.threshold.value == 70
    assert _names(gated) == ["Existing", "M"]  # picked, not made again


def test_gate_pick_existing_activates_it_by_id_with_its_own_settings(gated):
    gated._gate.pick_existing(gated.existing)
    frames()
    assert gated._current_user_id == gated.existing and gated._settings_screen.threshold.value == 70
    assert _names(gated) == ["Existing", "M"]


def test_a_new_profile_is_scanned_for_once(gated):
    gated._gate.complete_first_run("NewUser")
    frames()
    assert len(gated.scans) == 1  # its load's, as any profile's without a headset


def test_a_profile_picked_at_the_gate_is_scanned_for_only_by_its_load(gated):
    gated._db.set_user_setting(gated.short, "bt_device_address", HEADSET[0])
    gated._gate.pick_existing(gated.short)
    frames()
    assert gated.scans == []  # it has its headset: no load scans, and the gate adds none
    gated._gate.pick_existing(gated.existing)
    frames()
    assert len(gated.scans) == 1  # a profile without a headset: its load's scan, alone


def test_a_database_error_at_first_run_create_is_reported_not_raised(gated, monkeypatch):
    reported = []
    monkeypatch.setattr(profiles, "report_soft_error", lambda *said, **k: reported.append(said))

    def locked(_name):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(gated._db, "create_user", locked)
    gated._gate.complete_first_run("NewUser")
    assert reported == [("user_create_failed", "The profile 'NewUser' wasn't created: database is locked\nTry again.")]
    assert gated._current_user_id is None and gated._settings_screen.threshold.value == 33  # nothing was loaded
