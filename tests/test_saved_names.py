"""A saved formula keeps a name no other has: saving under one that exists asks, then overwrites it in place; a new
name is added without asking. The list of them says what puts one there while it is empty."""

import pytest

from app.storage.database import DatabaseManager
from app.ui.settings_screen import SettingsScreen
from app.ui.theme import C
from tests._formula_settings import make_formula_settings


@pytest.fixture
def db(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    yield db
    db.close()


def test_saving_under_a_name_that_exists_asks_then_overwrites_it_in_place(db):
    uid = db.create_user("A")
    asked = []
    settings = make_formula_settings(db, uid, confirm=lambda title, message, ok_text, on_ok, **kw: asked.append(
        (title, on_ok, kw)))
    settings.on_save(0, "Calm", "alpha1")
    settings.on_save(0, "Deep", "theta")
    assert asked == []  # new names are added without asking
    settings.on_save(0, "Calm", "alpha2")
    assert [title for title, *_ in asked] == ["Overwrite this formula?"]
    assert asked[0][2]["ok_color"] is C.DESTROY  # it replaces what is saved
    assert [entry["name"] for entry in db.get_saved_formulas(uid)] == ["Calm", "Deep"]  # nothing written before the answer
    asked[0][1]()  # Overwrite
    assert [(e["name"], e["formula"]) for e in db.get_saved_formulas(uid)] == [("Calm", "alpha2"), ("Deep", "theta")]


def test_an_overwrite_of_an_entry_gone_meanwhile_writes_nothing_and_claims_nothing(db):
    uid = db.create_user("A")
    asked = []
    settings = make_formula_settings(db, uid, confirm=lambda title, message, ok_text, on_ok, **kw: asked.append(on_ok))
    settings.on_save(0, "Calm", "alpha1")
    settings.on_save(0, "Calm", "alpha2")
    db.remove_saved_formula(uid, 0)
    settings._section.slots[0].reset_mock()
    asked[0]()  # Overwrite, its index now past the list's end
    assert db.get_saved_formulas(uid) == []
    settings._section.slots[0].show_status.assert_not_called()  # no "Formula saved" for a write that didn't happen


def test_an_empty_list_says_what_puts_one_there_and_a_filled_one_does_not():
    formulas = SettingsScreen().formulas
    saved = formulas._saved_box
    assert len(saved.children) == 1 and saved.children[0].text.startswith("None yet: ")  # before any is shown too
    formulas.show_saved([{"name": "Ramp", "formula": "alpha1"}])
    shown = [w.text for w in saved.walk(restrict=True) if getattr(w, "text", "")]
    assert "Ramp" in shown and not any(text.startswith("None yet") for text in shown)
    formulas.show_saved([])
    assert [w.text for w in saved.children] == [saved._none.text]
