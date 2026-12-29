"""History's exports through the flow on a real database: one session's CSV, to a folder or on to Documents, and a
selection as one ZIP off the main thread behind the overlay, said where it went; a copy delivered to Documents leaves no
private one behind, one that failed stays and is named; an export with no data says so."""
import csv
import io
import os
import zipfile
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.ui.history_flow as history_flow
from app.metrics.formula_slots import FormulaSlots
from app.storage import android_share
from app.storage.database import DatabaseManager
from app.ui.history_flow import HistoryFlow
from tests._context import stub_context
from tests.test_session_detail_open import _session


@pytest.fixture
def exporting(tmp_path, monkeypatch):
    """(flow, db, uid, reported): a HistoryFlow on a real database, its worker run in the call; the History screen, the
    overlay and the popup are stand-ins (`flow._history_screen`, `flow._loading`, `flow._ctx.info`)."""
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    uid = db.create_user("me")
    monkeypatch.setattr(history_flow, "threading", SimpleNamespace(Thread=lambda target, **k: SimpleNamespace(
        start=target)))  # the worker runs in the call
    monkeypatch.setattr(android_share, "copy_to_documents", lambda path, display_name: None)  # stays beside the DB
    reported = []
    monkeypatch.setattr(history_flow, "report_soft_error", lambda label, detail="", **_k: reported.append(label))
    flow = HistoryFlow(stub_context(db=db, user_id=lambda: uid, info=MagicMock()), MagicMock(), FormulaSlots(),
                       MagicMock(), on_sessions_deleted=MagicMock(), on_notes_saved=MagicMock())
    try:
        yield flow, db, uid, reported
    finally:
        db.close()


def _export(flow, sid: int, folder) -> str:
    """The CSV the session's export wrote into `folder`, under its default name."""
    path = os.path.join(folder, f"session_{sid}.csv")
    flow.on_export_csv([sid], str(folder), f"session_{sid}.csv")
    assert _said(flow) == f"Exported to {folder}/\nsession_{sid}.csv"
    return path


def _said(flow) -> str:
    """The toast of an export that went well: no popup with it."""
    flow._ctx.info.assert_not_called()
    return flow._ctx.toast.call_args.args[0]


def _refused(flow) -> str:
    """Why the popup says the export failed."""
    flow._ctx.toast.assert_not_called()
    title, why = flow._ctx.info.call_args.args
    assert title == "Export failed"
    return why


def test_a_sessions_csv_goes_to_the_folder_picked_under_the_name_typed(exporting, tmp_path):
    flow, db, uid, _reported = exporting
    sid = _session(db, uid, 4, "Morning sit", 100.0)
    folder = tmp_path / "picked" / "new"  # made if it isn't there
    flow.on_export_csv([sid], str(folder), "  morning ")
    assert _said(flow) == f"Exported to {folder}/\nmorning.csv"
    with open(folder / "morning.csv") as f:
        assert len(f.read().splitlines()) > 4  # a header and the ticks


def test_a_file_already_in_the_folder_is_kept(exporting, tmp_path):
    flow, db, uid, _reported = exporting
    sid = _session(db, uid, 4, "Morning sit", 100.0)
    (tmp_path / "morning.csv").write_text("mine")
    flow.on_export_csv([sid], str(tmp_path), "morning.csv")
    assert (tmp_path / "morning.csv").read_text() == "mine"
    assert _said(flow) == f"Exported to {tmp_path}/\nmorning (1).csv" and (tmp_path / "morning (1).csv").exists()


def test_a_zip_kept_in_the_app_is_not_replaced_by_the_next(exporting, monkeypatch):
    """One that couldn't be copied to Documents is the only copy: another export in the same minute leaves it."""
    flow, db, uid, _reported = exporting
    monkeypatch.setattr(history_flow, "_dt", SimpleNamespace(now=lambda: datetime(2026, 12, 10, 21, 30)))
    sid = _session(db, uid, 4, "Morning sit", 100.0)
    for _ in range(2):
        flow.on_export_sessions_csv([sid])
    kept = {f for f in os.listdir(os.path.dirname(db._db_path)) if f.endswith(".zip")}
    assert kept == {"eeg_sessions_me_2026-12-10_21-30.zip", "eeg_sessions_me_2026-12-10_21-30 (1).zip"}


@pytest.mark.parametrize("delivered", [True, False])
def test_with_no_folder_it_goes_on_to_documents_and_leaves_no_private_copy(exporting, monkeypatch, delivered):
    flow, db, uid, _reported = exporting
    sid = _session(db, uid, 4, "Morning sit", 100.0)
    copied = {}

    def copy(path, display_name):
        copied[display_name] = open(path).read()
        return f"Documents/EEGMeditation/{display_name}" if delivered else None
    monkeypatch.setattr(android_share, "copy_to_documents", copy)
    flow.on_export_csv([sid], None, "morning.csv")
    private = os.path.join(os.path.dirname(db._db_path), "exports", "morning.csv")
    assert len(copied["morning.csv"].splitlines()) > 4
    if delivered:
        assert _said(flow) == "Exported to Documents/EEGMeditation/\nmorning.csv"
        assert not os.path.exists(private)
    else:  # kept, and named: no Share button to point to
        kept = f"{os.path.dirname(private)}/\nmorning.csv"
        assert _refused(flow).startswith("The file couldn't be copied to Documents.") and _refused(flow).endswith(f":\n{kept}")
        assert os.path.exists(private)


def test_an_export_that_fails_says_why(exporting, tmp_path, monkeypatch):
    flow, db, uid, _reported = exporting
    sid = _session(db, uid, 4, "Morning sit", 100.0)
    flow.on_export_csv([sid + 1], str(tmp_path), "x")
    assert _refused(flow) == "Nothing was recorded, so there is nothing to export."

    def denied(*_a, **_k):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(history_flow, "write_file_atomic", denied)
    flow.on_export_csv([sid], str(tmp_path), "x")
    assert _refused(flow) == f"The app isn't allowed to write to this folder:\n{tmp_path}\n\nPick another one."


def test_an_export_leaves_the_running_formulas_averages(exporting, tmp_path):
    # Slot 1's avg() is the running session's: an export computed its column through it, and the session went on
    # averaging the exported rows (a selection's export does it from its worker thread).
    flow, db, uid, _reported = exporting
    ev = flow._formulas.evaluators[0]
    ev.set_formula("avg(alpha1, 4)")
    for _ in range(4):
        ev.push_variables({"alpha1": 100.0})  # the running session's ticks
    flow.on_export_csv([_session(db, uid, 4, "Quiet sit", 0.0)], str(tmp_path), "quiet")
    ev.push_variables({"alpha1": 0.0})
    assert ev.evaluate({"alpha1": 0.0}) == pytest.approx(75.0)


def test_each_exported_session_averages_only_its_own_rows(exporting, tmp_path):
    flow, db, uid, _reported = exporting
    flow._formulas.evaluators[0].set_formula("avg(alpha1, 4)")
    _export(flow, _session(db, uid, 4, "Loud sit", 100.0), tmp_path)
    with open(_export(flow, _session(db, uid, 4, "Quiet sit", 0.0), tmp_path)) as f:
        first = next(csv.DictReader(f))
    assert float(first["custom_formula"]) == 0.0


def test_a_selection_is_exported_as_one_zip_and_one_kept_in_the_app_says_where(exporting):
    flow, db, uid, reported = exporting
    flow._formulas.evaluators[0].set_formula("avg(alpha1, 4)")
    ids = [_session(db, uid, 4, name, power) for name, power in (("Loud sit", 100.0), ("Quiet sit", 0.0))]
    flow.on_export_sessions_csv(ids)
    flow._loading.show.assert_called_once()
    flow._loading.hide.assert_called_once()
    flow._history_screen.set_select_mode.assert_called_once_with(False)
    why = _refused(flow)  # not in Documents (the fixture's), so the user can't open it: named, not announced
    dest = why.split("storage:\n")[1].replace("\n", "")  # its name is on a line of its own
    assert "couldn't be copied to Documents" in why and not reported
    with zipfile.ZipFile(dest) as z:
        assert all(name.startswith("eeg_session_me_") for name in z.namelist())  # as one exported alone is named
        firsts = [next(csv.DictReader(io.StringIO(z.read(name).decode()))) for name in z.namelist()]
    assert [int(row["session_id"]) for row in firsts] == ids
    assert [float(row["custom_formula"]) for row in firsts] == [100.0, 0.0]  # each session averages its own rows


def test_a_selection_with_no_data_says_so(exporting, monkeypatch):
    flow, db, _uid, reported = exporting
    monkeypatch.setattr(db, "export_csv", lambda ids, formula="": "")
    flow.on_export_sessions_csv([7])
    assert reported == ["export_empty"]
    flow._loading.hide.assert_called_once()
    flow._ctx.info.assert_not_called()
    flow.on_export_sessions_csv([])  # nothing selected: nothing happens
    flow._loading.show.assert_called_once()


def test_a_selection_whose_export_fails_says_so_and_frees_the_screen(exporting, monkeypatch):
    flow, db, _uid, reported = exporting

    def full(*_a, **_k):
        raise OSError("No space left on device")
    monkeypatch.setattr(db, "export_csv", full)
    flow.on_export_sessions_csv([7])
    assert reported == ["export_failed"]
    flow._loading.hide.assert_called_once()
    flow._ctx.toast.assert_not_called()


def test_a_selection_delivered_to_documents_leaves_no_zip_in_app_storage(exporting, monkeypatch):
    flow, db, uid, reported = exporting
    monkeypatch.setattr(android_share, "copy_to_documents",
                        lambda path, display_name: f"Documents/EEGMeditation/{display_name}")
    flow.on_export_sessions_csv([_session(db, uid, 4, "Morning sit", 100.0)])
    assert _said(flow).startswith("Exported 1 session to Documents/EEGMeditation/\neeg_sessions_me_") and not reported
    assert not [f for f in os.listdir(os.path.dirname(db._db_path)) if f.endswith(".zip")]
