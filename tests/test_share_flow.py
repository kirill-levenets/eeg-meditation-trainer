"""Share through its flow on a real database: a session as its CSV, a set or a selection as a ZIP of theirs, written off
the main thread behind the overlay, saved where it was asked to go and handed to another app when asked; one that can't
be saved or sent says why and what to do."""
import csv
import io
import json
import os
import zipfile
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.ui.share_flow as share_flow
from app.storage import android_share
from app.storage.android_share import SavedFile
from app.storage.database import DatabaseManager
from app.ui.share_dialog import ShareChoice
from app.ui.share_flow import ShareFlow
from tests._context import stub_context
from tests.test_session_detail_open import _session

BEGAN = f"{datetime.fromtimestamp(1_759_648_500):%Y-%m-%d_%H-%M}"  # when each of `_session`'s sessions started


class _Sharing:
    """A ShareFlow on a real database, its worker run in the call and its dialog answered by `answer`; the overlay, the
    toast and the popup are stand-ins."""

    def __init__(self, tmp_path, monkeypatch) -> None:
        self.db = DatabaseManager(db_path=str(tmp_path / "data" / "t.db"))
        self.uid = self.db.create_user("me")
        self.answer: dict = {"folder": str(tmp_path / "picked")}  # the choice's fields; the name offered unless it has one
        self.asked: list[tuple[str, str]] = []
        self.sent: list[SavedFile] = []
        self.sheet_opens = True
        self.loading = MagicMock()
        self.ctx = stub_context(db=self.db, user_id=lambda: self.uid)
        self.flow = ShareFlow(self.ctx, self.loading)
        monkeypatch.setattr(share_flow, "threading", SimpleNamespace(Thread=lambda target, **k: SimpleNamespace(start=target)))
        monkeypatch.setattr(share_flow, "open_share_dialog", self._dialog)
        monkeypatch.setattr(share_flow, "send_to_app", self._send)
        self.over_the_sheet: list[str] = []
        monkeypatch.setattr(share_flow, "android_toast", self.over_the_sheet.append)

    def _dialog(self, title: str, file_name: str, on_choice) -> None:
        self.asked.append((title, file_name))
        on_choice(ShareChoice(**{"name": file_name, **self.answer}))

    def _send(self, saved: SavedFile, done) -> None:
        self.sent.append(saved)
        done(self.sheet_opens)

    def saved(self) -> str:
        """The path the toast names; no popup with it."""
        self.ctx.info.assert_not_called()
        said = self.ctx.toast.call_args.args[0]
        assert said.startswith("Saved to ")
        return said.removeprefix("Saved to ").replace("\n", "")

    def refused(self) -> tuple[str, str]:
        self.ctx.toast.assert_not_called()
        return self.ctx.info.call_args.args


@pytest.fixture
def sharing(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    s = _Sharing(tmp_path, monkeypatch)
    yield s
    s.db.close()


def _parts(data: bytes) -> tuple[dict, list[dict]]:
    lines = data.decode("utf-8-sig").split("\r\n")
    return dict(csv.reader(lines[:10])), list(csv.DictReader(io.StringIO("\r\n".join(lines[11:]))))


def _read(path: str) -> tuple[dict, list[dict]]:
    with open(path, "rb") as f:
        return _parts(f.read())


def test_a_session_is_its_csv_with_what_the_app_knows_of_it(sharing):
    sid = _session(sharing.db, sharing.uid, 4, "Morning sit", 100.0)
    sharing.db.update_session_notes(sid, notes="Тихо", mood_rating=5)
    sharing.db.labels.put(sharing.db.labels.create(sharing.uid, "home"), [sid], True)
    sharing.flow.share_session(sid)
    ((title, name),) = sharing.asked
    assert (title, name) == ("Share session", f"eeg_session_me_{BEGAN}.csv")
    assert os.path.basename(sharing.saved()) == name
    info, ticks = _read(sharing.saved())
    assert (info["Profile"], info["Name"], info["Notes"], info["Mood"], info["Labels"]) == (
        "me", "Morning sit", "Тихо", "5", "home")
    assert [t["Calm ratio"] for t in ticks] == ["100.0"] * 4  # the formula it recorded, under its name
    sharing.loading.show.assert_called_once()
    sharing.loading.hide.assert_called_once()


def test_the_personal_part_stays_home_in_every_file(sharing):
    ids = [_session(sharing.db, sharing.uid, 4, name, 100.0) for name in ("One", "Two")]
    for sid in ids:
        sharing.db.update_session_notes(sid, notes="Secret", mood_rating=5)
    sharing.answer["personal"] = False
    sharing.flow.share_session(ids[0])
    with open(sharing.saved(), "rb") as f:
        assert b"Secret" not in f.read()
    sharing.flow.share_set(ids)
    with zipfile.ZipFile(sharing.saved()) as z:
        assert len(z.namelist()) == 2
        assert {(i["Notes"], i["Mood"]) for i in (_parts(z.read(n))[0] for n in z.namelist())} == {("", "")}


def test_a_set_is_a_zip_named_by_its_first_session(sharing):
    ids = [_session(sharing.db, sharing.uid, 4, name, power) for name, power in (("Loud", 100.0), ("Quiet", 1.0))]
    sharing.flow.share_set(ids)
    ((title, name),) = sharing.asked
    assert (title, name) == ("Share set", f"eeg_set_me_{BEGAN}.zip")
    with zipfile.ZipFile(sharing.saved()) as z:
        # Each as one shared alone is named; these two began in the same minute.
        assert z.namelist() == [f"eeg_session_me_{BEGAN}.csv", f"eeg_session_me_{BEGAN} (1).csv"]
        files = [_parts(z.read(n)) for n in z.namelist()]
    assert [(info["Name"], len(ticks)) for info, ticks in files] == [("Loud", 4), ("Quiet", 4)]


def test_a_selection_is_a_zip_and_ends_the_selecting_once_saved(sharing, monkeypatch):
    monkeypatch.setattr(share_flow, "datetime", SimpleNamespace(now=lambda: datetime(2026, 12, 10, 21, 30)))
    ids = [_session(sharing.db, sharing.uid, 4, "One", 100.0), _session(sharing.db, sharing.uid, 4, "Two", 100.0)]
    done = MagicMock()
    sharing.flow.share_selected(ids, done)
    assert sharing.asked == [("Share 2 sessions", "eeg_sessions_me_2026-12-10_21-30.zip")]
    assert os.path.basename(sharing.saved()) == "eeg_sessions_me_2026-12-10_21-30.zip"
    done.assert_called_once_with()


def test_one_session_selected_is_its_csv_and_none_asks_nothing(sharing):
    sharing.flow.share_selected([], MagicMock())
    assert not sharing.asked
    done = MagicMock()
    sharing.flow.share_selected([_session(sharing.db, sharing.uid, 4, "One", 100.0)], done)
    assert sharing.asked[0][0] == "Share session" and sharing.saved().endswith(".csv")
    done.assert_called_once_with()


def test_a_programs_formula_has_its_column(sharing):
    sid = _session(sharing.db, sharing.uid, 4, "Evening", 100.0)
    sharing.db._conn.execute("UPDATE sessions SET custom_formulas = '', session_program = ? WHERE id = ?", (json.dumps(
        [{"minutes": 5, "target": 60, "formula": {"name": "Deep", "formula": "alpha1 * 2"}}]), sid))
    sharing.flow.share_session(sid)
    info, ticks = _read(sharing.saved())
    assert info["Threshold"] == "5 min Deep at 60" and [t["Program: Deep"] for t in ticks] == ["200.0"] * 4


@pytest.mark.parametrize("send", [False, True, None])  # on a phone sent or saved, or on a computer
def test_a_session_left_out_of_the_zip_is_said(on_phone, tmp_path, send):
    on_phone.answer = {"folder": str(tmp_path / "picked")} if send is None else {"send": send}
    kept = [_session(on_phone.db, on_phone.uid, 4, name, 100.0) for name in ("One", "Two")]
    on_phone.flow.share_set([*kept, _session(on_phone.db, on_phone.uid, 0, "Empty", 0.0)])
    note = "Not in the file: 1 session with nothing recorded."
    if send:
        assert on_phone.over_the_sheet == [note] and on_phone.sent
        on_phone.ctx.toast.assert_not_called()  # the app's own would be under the sheet
    else:
        (said,) = on_phone.ctx.toast.call_args.args
        assert said.startswith("Saved to ") and said.endswith(f"\n{note}") and not on_phone.over_the_sheet


def test_a_file_already_there_keeps_its_name(sharing, tmp_path):
    sid = _session(sharing.db, sharing.uid, 4, "Morning sit", 100.0)
    (tmp_path / "picked").mkdir()
    (tmp_path / "picked" / "morning.csv").write_text("mine")
    sharing.answer["name"] = "morning.csv"
    sharing.flow.share_session(sid)
    assert (tmp_path / "picked" / "morning.csv").read_text() == "mine"
    assert sharing.saved() == str(tmp_path / "picked" / "morning (1).csv") and os.path.exists(sharing.saved())


@pytest.fixture
def on_phone(sharing, monkeypatch):
    """No folder to pick: the file goes on to Documents, or doesn't when `delivers[0]` is False."""
    delivers = [True]
    sharing.answer = {}
    sharing.delivers = delivers
    monkeypatch.setattr(android_share, "copy_to_documents", lambda path, display_name: SavedFile(
        f"Documents/EEGMeditation/{display_name}", "content://media/7") if delivers[0] else None)
    return sharing


def _kept(sharing) -> list[str]:
    folder = os.path.join(os.path.dirname(sharing.db._db_path), "exports")
    return os.listdir(folder) if os.path.isdir(folder) else []


def test_on_a_phone_it_goes_to_documents_and_leaves_no_private_copy(on_phone):
    on_phone.flow.share_session(_session(on_phone.db, on_phone.uid, 4, "Morning sit", 100.0))
    assert on_phone.saved().startswith("Documents/EEGMeditation/eeg_session_me_")
    assert not _kept(on_phone) and not on_phone.sent


def test_sent_the_saved_file_goes_to_the_share_sheet(on_phone):
    on_phone.answer["send"] = True
    done = MagicMock()
    on_phone.flow.share_selected([_session(on_phone.db, on_phone.uid, 4, name, 100.0) for name in "ab"], done)
    (saved,) = on_phone.sent
    assert saved.uri == "content://media/7" and saved.place.endswith(".zip")
    done.assert_called_once_with()
    on_phone.ctx.toast.assert_not_called()  # the sheet is what answers
    assert not on_phone.over_the_sheet
    on_phone.ctx.info.assert_not_called()


def test_a_sheet_that_doesnt_open_says_where_the_file_is(on_phone):
    on_phone.answer["send"], on_phone.sheet_opens = True, False
    on_phone.flow.share_session(_session(on_phone.db, on_phone.uid, 4, "Morning sit", 100.0))
    title, why = on_phone.refused()
    assert title == "The file wasn't sent" and "The file is in Documents/EEGMeditation:" in why


def test_a_file_that_didnt_reach_documents_is_kept_and_not_replaced_by_the_next(on_phone):
    on_phone.delivers[0] = False
    on_phone.answer.update(send=True, name="morning.csv")
    sid, done = _session(on_phone.db, on_phone.uid, 4, "Morning sit", 100.0), MagicMock()
    on_phone.flow.share_selected([sid], done)
    title, why = on_phone.refused()
    assert title == "The file wasn't saved" and why.startswith("It couldn't be copied to Documents.")
    assert why.endswith("/exports/\nmorning.csv")
    on_phone.flow.share_selected([sid], done)
    assert sorted(_kept(on_phone)) == ["morning (1).csv", "morning.csv"]
    assert not on_phone.sent and not done.called  # nothing to send, and the selection stays


def test_a_session_with_nothing_recorded_says_so_and_leaves_no_file(sharing, tmp_path):
    empty = _session(sharing.db, sharing.uid, 0, "Empty", 0.0)
    for share in (lambda: sharing.flow.share_session(empty), lambda: sharing.flow.share_set([empty, 999]),
                  lambda: sharing.flow.share_session(999)):  # and one deleted since
        share()
        assert sharing.refused() == ("The file wasn't saved", "Nothing was recorded, so there is nothing to share.")
        assert os.listdir(tmp_path / "picked") == []


@pytest.mark.parametrize("error, says", [
    (PermissionError(13, "Permission denied"), "The app isn't allowed to write to this folder"),
    (OSError(28, "No space left on device"), "No space left on device")])
def test_a_file_that_cant_be_written_says_why_and_frees_the_screen(sharing, monkeypatch, error, says):
    def fails(*_a, **_k):
        raise error
    monkeypatch.setattr(share_flow, "write_file_atomic", fails)
    sharing.flow.share_session(_session(sharing.db, sharing.uid, 4, "Morning sit", 100.0))
    title, why = sharing.refused()
    assert title == "The file wasn't saved" and says in why
    sharing.loading.hide.assert_called_once()


def test_each_session_averages_only_its_own_rows(sharing):
    formulas = json.dumps([{"slot": 0, "name": "Mean", "formula": "avg(alpha1, 4)"}])
    ids = []
    for power in (100.0, 0.0):
        ids.append(_session(sharing.db, sharing.uid, 4, "Sit", power))
        sharing.db._conn.execute("UPDATE sessions SET custom_formulas = ? WHERE id = ?", (formulas, ids[-1]))
    sharing.flow.share_set(ids)
    with zipfile.ZipFile(sharing.saved()) as z:
        assert [_parts(z.read(n))[1][0]["Mean"] for n in z.namelist()] == ["100.0", "0.0"]
