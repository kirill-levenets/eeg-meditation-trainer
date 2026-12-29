"""A finished backup is announced in a toast that names it: the status line alone went unseen, and a popup would ask for
a tap with nothing to decide."""

import re
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.ui.backup_flow as bf
from app import android_jni
from tests._backup_flow import make_flow

_URI = "content://com.android.externalstorage.documents/document/primary%3ADownload%2Fx.db"


@pytest.fixture
def saf(monkeypatch):
    """The document written, its worker's main-thread work run at once."""
    monkeypatch.setattr(bf._backup, "online_backup_to_tempfile", lambda db: "/nonexistent/tmp.db")
    monkeypatch.setattr(bf._saf, "write_file_to_uri", lambda u, p: True)
    monkeypatch.setattr(bf.Clock, "schedule_once", lambda fn, *a: fn(0))
    return monkeypatch


def _said(flow) -> str:
    """What the toast and the status line both say, and no popup."""
    flow._ctx.info.assert_not_called()
    toast = flow._ctx.toast.call_args.args[0]
    assert flow._section.show_status.call_args.args == (toast,)
    return toast


def test_a_desktop_backup_says_where_it_was_saved(monkeypatch, tmp_path):
    flow, target = make_flow(), str(tmp_path / "eeg_backup_carl_2026-09-29_17-49.db")
    monkeypatch.setattr(bf._backup, "make_backup", lambda db, path: None)
    monkeypatch.setattr(bf.Clock, "schedule_once", lambda fn, *a: fn(0))
    monkeypatch.setattr(bf, "threading", SimpleNamespace(Thread=lambda target, daemon: SimpleNamespace(start=target)))
    flow._run_backup_async(target)
    assert _said(flow) == f"Backup saved to {tmp_path}/\neeg_backup_carl_2026-09-29_17-49.db"


def test_a_phones_backup_is_named_as_the_user_saved_it(saf):
    flow = make_flow()
    saf.setattr(bf._saf, "query_display_name", lambda uri: "renamed in the dialog.db" if uri == _URI else None)
    flow._backup_to_uri_worker(_URI)
    assert _said(flow) == "Backup saved: renamed in the dialog.db"


def _no_provider(_uri):
    raise RuntimeError("JavaException: SecurityException")


@pytest.mark.parametrize("ask", [lambda _uri: None, _no_provider])
def test_a_backup_whose_provider_gives_no_name_is_still_announced(saf, ask):
    flow = make_flow()
    saf.setattr(bf._saf, "query_display_name", ask)
    flow._backup_to_uri_worker(_URI)
    assert _said(flow) == "Backup saved"


def test_saf_write_failure_is_reported_not_announced(monkeypatch):
    flow = make_flow()
    reported = []
    monkeypatch.setattr(bf._backup, "online_backup_to_tempfile", lambda db: "/nonexistent/tmp.db")
    monkeypatch.setattr(bf._saf, "write_file_to_uri", lambda u, p: False)
    monkeypatch.setattr(bf.Clock, "schedule_once", lambda fn, *a: fn(0))
    monkeypatch.setattr(bf, "report_soft_error", lambda label, detail, **k: reported.append(label))
    flow._backup_to_uri_worker("content://x")
    assert reported == ["backup_failed"]
    flow._ctx.toast.assert_not_called()


def test_the_backup_is_named_for_the_active_profile_after_its_settings_are_saved(monkeypatch):
    order = []
    db = MagicMock()
    db.get_user.side_effect = lambda uid: order.append("name") or {"id": uid, "name": "carl"}
    flow = make_flow(db, user_id=lambda: 7, save_settings=MagicMock(side_effect=lambda: order.append("save")))
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    flow._open_backup_save_picker = MagicMock()
    flow.on_backup_pressed()
    assert order == ["save", "name"]
    assert re.fullmatch(r"eeg_backup_carl_[-\d]+_\d\d-\d\d\.db", flow._open_backup_save_picker.call_args.args[0])
