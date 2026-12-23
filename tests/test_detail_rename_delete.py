"""A session is renamed and deleted on its own page, where it is read: History's row and the page's title follow a rename;
a delete asks first, drops what was typed, and goes back to where the page was opened from."""
import sqlite3

import pytest

import app.ui.history_flow as history_flow
from app.ui.diary_screen import DiaryScreen
from app.ui.hooks import wire
from app.ui.theme import Icons
from app.ui.widgets.styled_button import StyledButton
from tests._app import frames, frames_until, open_detail, popup_titles, popups, saved_session, tap


@pytest.fixture
def opened(fresh_app):
    """The app on the detail of a saved session, `app.sid`, another one, `app.other`, beside it in History."""
    app = fresh_app
    app.other = saved_session(app, name="before it")
    app.sid = saved_session(app, name="a sit")
    open_detail(app, app.sid)
    return app


def _row(app, sid: int) -> dict:
    return next(d for d in app._history_screen.session_list._rv.data if d["key"] == sid)


def _pencil(detail) -> StyledButton:
    return next(w for w in detail._title_row.children if isinstance(w, StyledButton) and w.icon == Icons.PENCIL)


def _rename(detail, name: str) -> None:
    _pencil(detail).dispatch("on_release")
    frames(2)
    assert detail._rename.input.focus  # ready to type
    detail._rename.input.text = name
    detail._rename.input.dispatch("on_text_validate")
    frames()


def test_a_rename_reaches_the_title_history_and_the_database(opened):
    detail = opened._diary_screen
    _rename(detail, "  Evening sit ")
    assert detail._title.text.endswith(" - Evening sit") and detail._rename.parent is None
    assert _row(opened, opened.sid)["name"] == detail._title.text
    assert opened._db.get_session(opened.sid)["session_name"] == "Evening sit"
    assert _row(opened, opened.other)["name"].endswith(" - before it")
    _pencil(detail).dispatch("on_release")
    assert detail._rename.input.text == "Evening sit"  # the editor opens on the new name


def test_a_page_whose_session_history_doesnt_hold_shows_its_new_name_too():
    page, renamed = DiaryScreen(), []
    wire(page, on_rename_session=lambda *args: renamed.append(args))
    page.show_session({"id": 7, "date_time": "2026-09-20T10:00:00", "session_name": "a sit"})
    page._toggle_rename()
    page._rename.input.text = "Evening sit"
    page._rename.input.dispatch("on_text_validate")
    assert renamed == [(7, "Evening sit")] and page._title.text.endswith(" - Evening sit")


def test_the_editor_holds_the_name_without_its_start_time(opened):
    detail = opened._diary_screen
    detail._toggle_rename()
    assert detail._rename.input.text == "a sit"
    assert detail._page.children.index(detail._rename) + 1 == detail._page.children.index(detail._title_row)  # under it
    detail._toggle_rename()  # the pencil again closes it
    assert detail._rename.parent is None


@pytest.mark.parametrize("typed", ["a sit", "   "])
def test_an_unchanged_or_empty_name_writes_nothing(opened, monkeypatch, typed):
    monkeypatch.setattr(opened._db, "rename_session", lambda *_a: pytest.fail("written"))
    _rename(opened._diary_screen, typed)
    assert opened._diary_screen._rename.parent is None
    assert opened._db.get_session(opened.sid)["session_name"] == "a sit"


def test_leaving_or_another_session_closes_the_editor(opened):
    detail = opened._diary_screen
    detail._toggle_rename()
    opened._detail.on_session_select(opened.other)
    assert detail._rename.parent is None
    detail._toggle_rename()
    opened._nav.switch("history")
    assert detail._rename.parent is None


def _delete(app, choice: str) -> None:
    tap(app._diary_screen, "Delete session")
    assert popup_titles() == ["Confirm Delete"]
    tap(popups()[0].content, choice)
    frames_until(lambda: not popups())


def test_a_delete_asks_then_removes_the_session_and_goes_back_with_its_edit_dropped(opened, monkeypatch):
    monkeypatch.setattr(opened._db, "update_session_notes", lambda *_a, **_k: pytest.fail("notes of a deleted session"))
    opened._diary_screen.notes.notes_input.text = "typed before the delete"
    _delete(opened, "Delete")
    frames_until(lambda: opened._sm.current == "history")
    assert opened._db.get_session(opened.sid) is None and opened._db.get_session(opened.other) is not None
    assert [d["key"] for d in opened._history_screen.session_list._rv.data] == [opened.other]


def test_a_cancelled_delete_stays_with_the_edit(opened):
    detail = opened._diary_screen
    detail.notes.notes_input.text = "still here"
    _delete(opened, "Cancel")
    assert opened._sm.current == "diary" and detail.notes.notes_input.text == "still here"
    opened._nav.switch("history")
    assert opened._db.get_session(opened.sid)["notes"] == "still here"


def test_a_failed_delete_stays_on_the_page_and_keeps_the_edit(opened, monkeypatch):
    reported = []
    monkeypatch.setattr(history_flow, "report_soft_error", lambda label, *_a, **_k: reported.append(label))

    def locked(_ids):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(opened._db, "delete_sessions", locked)
    opened._diary_screen.notes.notes_input.text = "still here"
    _delete(opened, "Delete")
    frames_until(lambda: reported)
    assert reported == ["session_delete_failed"] and opened._sm.current == "diary"
    opened._nav.switch("history")
    assert opened._db.get_session(opened.sid)["notes"] == "still here"
