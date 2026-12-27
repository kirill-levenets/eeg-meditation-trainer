"""Settings → Custom formulas: the three formulas' names and expressions as the profile edits them, and its saved
formulas."""
import os
from collections.abc import Callable
from datetime import datetime

from app.crash_handler import report_soft_error
from app.logger import logger
from app.metrics.custom_formula import compile_formula
from app.metrics.formula_slots import (
    FORMULA_KEYS,
    FormulaSlots,
    default_name,
    read_active,
)
from app.storage.android_share import copy_to_documents
from app.storage.fileops import discard_file
from app.ui.app_context import AppContext
from app.ui.formatting import format_count, format_path
from app.ui.settings_sections.common import saved_formula_label
from app.ui.theme import C


class FormulaSettings:
    """Edits the profile's FormulaSlots and plots them on the live metrics graph; an edited line also reaches the running
    session, which runs its own copy. The slot the sound is set to is what a running simple session is scored on, so
    `scoring_locked` refuses a change to it until the session ends."""

    def __init__(self, ctx: AppContext, section, formulas: FormulaSlots, *,
                 show_line: Callable[[str, bool], None], scoring_locked: Callable[[str, str], bool]) -> None:
        self._ctx = ctx
        self._section = section  # Settings' FormulaSection
        self._slots = section.slots
        self._formulas = formulas
        self._show_line = show_line  # (slot key, applied or cleared): the live graph follows
        self._scoring_locked = scoring_locked  # (slot key, doing): True, after saying why, while a session scores it

    def persist(self, user_id: int) -> None:
        self._ctx.db.set_user_json_setting(user_id, "active_formulas", self._formulas.active())

    def load(self, user_id: int) -> None:
        """The profile's formulas into the slots and the Settings inputs; the live graph reads them there
        (GraphSeries.restore, right after)."""
        self._formulas.load(read_active(self._ctx.db, user_id))
        for slot, name, ev in zip(self._slots, self._formulas.names, self._formulas.evaluators, strict=True):
            slot.show(name, ev.formula)

    def on_slot_change(self, idx: int, name: str, formula: str) -> str:
        """Apply a slot's name+formula; a valid one shows its line (you typed a formula, you want to see it), and one
        that doesn't compile leaves the slot as it was and returns why. A profile's load goes through `load`, which
        leaves visibility to the saved series selection."""
        ev = self._formulas.evaluators[idx]
        key = FORMULA_KEYS[idx]
        # The slot the sound is set to is what a running session is scored on (or its shamatha fallback, while empty).
        if formula != ev.formula and self._scoring_locked(key, "changing the formula it is scored on"):
            self._slots[idx].show(self._formulas.names[idx], ev.formula)
            return ""  # the refusal says why itself
        error = self._refusal(formula)
        if error:
            self._slots[idx].show_status(f"Error: {error}", is_error=True)
            return error
        self._formulas.names[idx] = name or default_name(idx)
        ev.set_formula(formula)
        self._show_line(key, bool(formula))
        if not formula:
            self._slots[idx].show_status("Formula cleared")
            logger.info(f"Custom formula slot {idx} cleared")
        else:
            self._slots[idx].show_status("Formula applied")
            logger.info(f"Custom formula slot {idx} applied: {formula}")
        if self._ctx.session.live():  # one that has ended keeps the formulas it ran on
            self._ctx.session.set_formula(idx, self._formulas.names[idx], formula)
        uid = self._ctx.user_id()
        if uid:
            self.persist(uid)
        return ""

    def on_save(self, idx: int, name: str, formula: str) -> None:
        """Save a slot's formula to the user's saved library, named by the slot. One that doesn't compile is refused:
        a program segment can pick any saved formula."""
        uid = self._ctx.require_user("save a formula")
        if uid is None:
            return
        if not formula:
            self._slots[idx].show_status("Nothing to save: type a formula first", is_error=True)
            return
        error = self._refusal(formula)
        if error:
            self._slots[idx].show_status(f"Error: {error}", is_error=True)
            return
        # Fall back to a truncated formula as the display name when none is given.
        label = name or (formula[:40] + ("..." if len(formula) > 40 else ""))
        existing = next((i for i, saved in enumerate(self._ctx.db.get_saved_formulas(uid)) if saved.get("name") == label), None)
        if existing is None:
            self._save(idx, None, label, formula)
            return
        self._ctx.confirm("Overwrite this formula?", f"'{label}' is in Saved formulas already. This formula takes its place.",
                          "Overwrite", lambda: self._save(idx, existing, label, formula), ok_color=C.DESTROY)

    @staticmethod
    def _refusal(formula: str) -> str:
        """Why `formula` can't run, logged; "" when it can, or when there is none."""
        if not formula:
            return ""
        _, error = compile_formula(formula)
        if error:
            logger.warning(f"Formula {formula!r} can't run: {error}")
        return error

    def _save(self, idx: int, index: int | None, label: str, formula: str) -> None:
        """Add (index None) or overwrite a saved formula by its name, and say so under the slot."""
        uid = self._ctx.user_id()
        if index is None:
            if not self._ctx.db.add_saved_formula(uid, label, formula):
                most = format_count(self._ctx.db._MAX_SAVED_FORMULAS, "formula")
                self._slots[idx].show_status(f"Not saved: the list is full ({most}). Delete one below first.",
                                             is_error=True)
                return
        elif not self._ctx.db.update_saved_formula(uid, index, label, formula):
            logger.warning(f"Overwrite skipped: formula index {index} out of range")
            return
        self._slots[idx].show_status("Formula saved")
        self.refresh_saved()
        logger.info(f"Formula saved: {label} = {formula}")

    def on_load(self, index: int) -> None:
        """Load a saved formula into the first empty slot and apply it."""
        uid = self._ctx.require_user("load a formula")
        if uid is None:
            return
        formulas = self._ctx.db.get_saved_formulas(uid)
        if 0 <= index < len(formulas):
            self.assign_saved(self._formulas.first_empty(), formulas[index])

    def assign_saved(self, idx: int, entry: dict) -> None:
        """Assign a saved {name, formula} entry to slot idx, show it, and persist. One that doesn't compile (saved
        before Save checked) changes neither the slot nor its inputs, and a popup says why: the list it was picked
        from is far from the slot's status line."""
        formula = entry.get("formula", "") or ""
        error = self._refusal(formula)
        if error:
            self._ctx.info("Can't use this formula", f'"{saved_formula_label(idx, entry)}" can\'t run: {error}.\n'
                                                     "Save a corrected one under its name to replace it.")
            return
        self.on_slot_change(idx, entry.get("name", ""), formula)
        self._slots[idx].show(self._formulas.names[idx], self._formulas.evaluators[idx].formula)

    def on_delete(self, index: int) -> None:
        """Delete a saved formula, after a confirmation under the name its row shows."""
        uid = self._ctx.require_user("delete a formula")
        if uid is None:
            return
        saved = self._ctx.db.get_saved_formulas(uid)
        if 0 <= index < len(saved):  # else the list no longer has it
            self._ctx.confirm("Delete this formula?",
                              f"'{saved_formula_label(index, saved[index])}' leaves Saved formulas. This can't be undone.",
                              "Delete", lambda: self._delete(index), ok_color=C.DESTROY)

    def _delete(self, index: int) -> None:
        self._ctx.db.remove_saved_formula(self._ctx.user_id(), index)
        self.refresh_saved()
        self._slots[0].show_status("Formula deleted")
        logger.info(f"Saved formula #{index} deleted")

    def on_export(self) -> None:
        """Export the saved formulas to a text file where the user can open it, as the bulk session export delivers
        its ZIP: EEGMeditation in the user's Documents, on Android through MediaStore."""
        uid = self._ctx.require_user("export formulas")
        if uid is None:
            return
        formulas = self._ctx.db.get_saved_formulas(uid)
        if not formulas:
            self._ctx.info("Nothing to export",
                           "No formula is saved yet. Save, under a formula, keeps it in the list this exports.")
            return
        name = self._ctx.file_name("formulas", datetime.now(), "txt")
        private = os.path.join(os.path.dirname(self._ctx.db._db_path), name)
        why = "the file couldn't be copied"
        try:
            with open(private, "w", encoding="utf-8") as f:
                for entry in formulas:
                    f.write(f"{entry['formula']}\n")
            shared = copy_to_documents(private, display_name=name)
        except OSError as e:
            logger.exception("Formula export failed")
            shared, why = None, str(e)
        finally:
            discard_file(private)
        if shared is None:
            report_soft_error("formula_export_failed", f"The formulas weren't exported to Documents: {why}.\n"
                              "Try again; they stay in Saved formulas.", force=True)
            return
        self._ctx.toast(f"Exported {format_count(len(formulas), 'formula')} to {format_path(shared)}")
        logger.info(f"Exported {format_count(len(formulas), 'formula')} to {shared}")

    def refresh_saved(self) -> None:
        """Refresh the saved formulas list in settings UI."""
        uid = self._ctx.user_id()
        if not uid:
            self._section.show_saved([])
            return  # silent-ok: renders empty library; no per-user formulas without a user
        self._section.show_saved(self._ctx.db.get_saved_formulas(uid))
