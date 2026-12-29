"""Settings › Custom formulas (#102): a formula that doesn't compile isn't saved and doesn't change a slot, Export
reaches the Documents folder and says so in a popup, and Save and Export ask for a profile as Load and Delete do."""
import os
import re
from unittest.mock import MagicMock

import pytest

from app.storage.android_share import SavedFile
from app.storage.database import DatabaseManager
from app.ui import formula_settings
from tests._formula_settings import make_formula_settings


@pytest.fixture
def make(tmp_path):
    """A FormulaSettings on a fresh database, with a profile or without one; the database closes after the test."""
    dbs = []

    def build(*, profile=True):
        db = DatabaseManager(db_path=str(tmp_path / "t.db"))
        dbs.append(db)
        uid = db.create_user("A") if profile else None
        return make_formula_settings(db, uid, require_user=MagicMock(return_value=uid)), db, uid
    yield build
    for db in dbs:
        db.close()


def test_a_formula_that_doesnt_compile_isnt_saved(make, caplog):
    fs, db, uid = make()
    fs.on_save(0, "Broken", "alpha1 +")
    assert "'alpha1 +' can't run" in caplog.text  # logged where the user sees it
    assert db.get_saved_formulas(uid) == []  # a program segment could pick it: constant maximum noise
    status = fs._section.slots[0].show_status.call_args
    assert status.args[0].startswith("Error:") and status.kwargs == {"is_error": True}


def test_a_formula_that_compiles_is_saved(make):
    fs, db, uid = make()
    fs.on_save(0, "Alpha", "alpha1 * 2")
    assert db.get_saved_formulas(uid) == [{"name": "Alpha", "formula": "alpha1 * 2"}]


@pytest.mark.parametrize("via", ["apply", "choose", "library"])
def test_a_formula_that_doesnt_compile_leaves_the_slot_as_it_was(make, via, caplog):
    fs, db, uid = make()
    for slot in range(3):  # all in use: a tap in Saved formulas goes to the first slot
        fs.on_slot_change(slot, f"Mine{slot}", "alpha1")
    saved = db.get_user_json_setting(uid, "active_formulas")
    fs._show_line.reset_mock()
    for slot in fs._section.slots:
        slot.reset_mock()
    if via == "apply":
        assert fs.on_slot_change(0, "Broken", "alpha1 +").startswith("Syntax error")
        status = fs._section.slots[0].show_status.call_args
        assert status.args[0].startswith("Error:") and status.kwargs == {"is_error": True}
    else:  # an entry saved before Save checked, picked far from the slot's status line
        if via == "choose":
            fs.assign_saved(0, {"name": "Broken", "formula": "alpha1 +"})
        else:
            db.add_saved_formula(uid, "Broken", "alpha1 +")
            fs.on_load(0)
        assert fs._ctx.info.call_args.args == (
            "Can't use this formula",
            '"Broken" can\'t run: Syntax error: invalid syntax.\nSave a corrected one under its name to replace it.')
        for slot in fs._section.slots:
            slot.show.assert_not_called()  # a draft typed in its inputs stays
            slot.show_status.assert_not_called()
    assert "'alpha1 +' can't run" in caplog.text
    assert (fs._formulas.names[0], fs._formulas.evaluators[0].formula) == ("Mine0", "alpha1")
    fs._show_line.assert_not_called()  # its line stays as it was
    assert db.get_user_json_setting(uid, "active_formulas") == saved


def test_a_tap_in_saved_formulas_fills_the_first_empty_slot_and_its_inputs(make):
    fs, db, uid = make()
    fs.on_slot_change(0, "Mine", "alpha1")
    db.add_saved_formula(uid, "Calm", "alpha1 * 2")
    fs.on_load(0)
    assert (fs._formulas.names[1], fs._formulas.evaluators[1].formula) == ("Calm", "alpha1 * 2")
    fs._section.slots[1].show.assert_called_with("Calm", "alpha1 * 2")
    fs._ctx.info.assert_not_called()


def test_a_full_library_says_so_under_the_slot(make):
    fs, db, uid = make()
    for n in range(db._MAX_SAVED_FORMULAS):
        db.add_saved_formula(uid, f"F{n}", "alpha1")
    fs.on_save(0, "One more", "alpha1")
    assert fs._section.slots[0].show_status.call_args.args == (f"Not saved: the list is full ({db._MAX_SAVED_FORMULAS} formulas). Delete one below first.",)
    assert len(db.get_saved_formulas(uid)) == db._MAX_SAVED_FORMULAS


@pytest.mark.parametrize("action, call", [("save a formula", lambda fs: fs.on_save(0, "A", "alpha1")),
                                          ("export formulas", lambda fs: fs.on_export())])
def test_save_and_export_without_a_profile_ask_for_one_as_load_and_delete_do(make, action, call):
    fs, _db, _uid = make(profile=False)
    call(fs)
    fs._ctx.require_user.assert_called_once_with(action)
    for slot in fs._section.slots:
        slot.show_status.assert_not_called()  # the popup says it, not a slot's status line


def test_export_delivers_to_documents_and_leaves_no_private_copy(make, tmp_path, monkeypatch):
    fs, db, uid = make()
    db.add_saved_formula(uid, "Alpha", "alpha1 * 2")
    delivered = {}

    def deliver(path, display_name=""):
        delivered[display_name] = open(path, encoding="utf-8").read()
        return SavedFile(f"Documents/EEGMeditation/{display_name}")
    monkeypatch.setattr(formula_settings, "copy_to_documents", deliver)
    fs.on_export()
    (name, text), = delivered.items()
    assert re.fullmatch(r"eeg_formulas_\w+_[-\d]+_\d\d-\d\d\.txt", name) and text == "alpha1 * 2\n"
    assert not os.path.exists(tmp_path / name)  # the private copy is gone once it's delivered
    # A toast, not slot 1's status line: it is far from the button, and clipped at the larger text sizes.
    fs._ctx.toast.assert_called_once_with(f"Exported 1 formula to Documents/EEGMeditation/\n{name}")
    fs._ctx.info.assert_not_called()


def test_an_export_with_nothing_saved_says_so_in_a_popup(make):
    fs, _db, _uid = make()
    fs.on_export()
    assert fs._ctx.info.call_args.args[0] == "Nothing to export"


@pytest.mark.parametrize("failure, why", [("write", "No space left on device"), ("deliver", "couldn't be copied")])
def test_an_export_that_fails_says_so_and_why(make, tmp_path, monkeypatch, failure, why):
    fs, db, uid = make()
    db.add_saved_formula(uid, "Alpha", "alpha1")
    reports = []
    monkeypatch.setattr(formula_settings, "report_soft_error",
                        lambda label, detail, **kw: reports.append((label, detail)))
    if failure == "write":
        def no_space(*_a, **_kw):
            raise OSError(28, "No space left on device")
        monkeypatch.setattr(formula_settings, "open", no_space, raising=False)
    monkeypatch.setattr(formula_settings, "copy_to_documents", lambda *a, **kw: None)
    fs.on_export()  # must not raise out of the button's handler
    assert [label for label, _ in reports] == ["formula_export_failed"]
    assert why in reports[0][1]
    fs._ctx.info.assert_not_called()
    assert not list(tmp_path.glob("eeg_formulas_*"))  # nothing left in app storage either
