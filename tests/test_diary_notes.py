"""Session detail notes are never lost: every way out of the detail saves an edit, and says so; nothing else writes (#40).
A mood is a rating only once the user gave one."""

import pytest
from kivy.core.window import Window
from kivy.tests.common import UnitTestTouch
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager

import app.ui.app_manager as am
import app.ui.history_flow as history_flow
from app.ui.diary_screen import DiaryScreen
from app.ui.hooks import wire
from tests._app import open_detail, open_history, saved_session, settle

SESSION = {"id": 7, "date_time": "2026-09-20T10:00:00", "duration": 600, "avg_shamatha": 55,
           "notes": "calm start", "mood_rating": 4}


def _detail(session: dict = SESSION, saved: bool = True):
    """The diary on screen in a ScreenManager, showing `session`; returns (manager, diary, saves)."""
    sm = ScreenManager(transition=NoTransition())
    diary = DiaryScreen()
    sm.add_widget(Screen(name="history"))
    sm.add_widget(diary)
    saves = []

    def save(sid, notes=None, mood=None):
        saves.append((sid, notes, mood))
        return saved

    wire(diary, on_save_notes=save)
    diary.show_session(dict(session))
    sm.current = "diary"
    return sm, diary, saves


# ---- the screen ----


def test_leaving_the_detail_saves_an_edit():
    sm, diary, saves = _detail()
    diary.notes.notes_input.text = "calm start, then drowsy"
    sm.current = "history"  # Back, a bottom-nav tab and Android back all leave the screen this way
    assert saves == [(7, "calm start, then drowsy", None)]  # only what changed


@pytest.mark.parametrize("mood_rating", [4, 0])  # 0: unrated
def test_leaving_without_an_edit_writes_nothing(mood_rating):
    sm, _diary, saves = _detail(dict(SESSION, mood_rating=mood_rating))
    sm.current = "history"
    assert saves == []


def test_a_mood_edit_alone_is_saved_on_leave():
    sm, diary, saves = _detail()
    diary.notes.mood.slider.value = 2
    sm.current = "history"
    assert saves == [(7, None, 2)]


def test_a_failed_save_stays_pending_and_is_tried_again():
    _sm, diary, saves = _detail(saved=False)
    diary.notes.notes_input.text = "edited"
    diary.notes.flush()
    diary.notes.flush()
    assert [s[1] for s in saves] == ["edited", "edited"]


@pytest.mark.parametrize("stored", [0, None])  # 0, or none in an old row
def test_an_unrated_session_reads_as_unrated(stored):
    _sm, diary, _saves = _detail(dict(SESSION, mood_rating=stored))
    assert ("Mood", "Not rated") in [(t.text, v.text) for t, v in diary.stats.rows]
    assert _mood_line(diary) == "Mood: Not rated"
    assert tuple(diary.notes.mood.slider.cursor_size) == (0, 0)  # no knob on a value nobody chose


def _mood_line(diary) -> str:
    return next(w.text for w in diary.walk(restrict=True) if getattr(w, "text", "").startswith("Mood:"))


@pytest.fixture
def rating():
    """An unrated session's detail laid out on the window; `tap(mood)` touches the slider there."""
    sm, diary, saves = _detail(dict(SESSION, mood_rating=0))
    Window.add_widget(sm)
    settle()
    slider = diary.notes.mood.slider

    def tap(mood: int) -> None:
        inside = slider.width - 2 * slider.padding
        t = UnitTestTouch(*slider.to_window(slider.x + slider.padding + inside * (mood - 1) / 4, slider.center_y))
        t.touch_down()
        t.touch_up()

    diary._scroll.scroll_to(slider, animate=False)
    settle()
    yield sm, diary, saves, tap
    Window.remove_widget(sm)


@pytest.mark.parametrize("mood", [1, 3, 5])  # 3: where Kivy's slider stands unrated, so it reports no change
def test_a_touch_rates_an_unrated_session_wherever_it_lands(rating, mood):
    sm, diary, saves, tap = rating
    tap(mood)
    assert _mood_line(diary) == f"Mood: {mood}" and diary.notes.mood.slider.cursor_width > 0
    sm.current = "history"
    assert saves == [(7, None, mood)]


def test_a_touch_beside_the_slider_rates_nothing(rating):
    sm, diary, saves, _tap = rating
    beside = diary.notes.mood.children[-1]  # "1 low", on the slider's own row
    t = UnitTestTouch(*beside.to_window(*beside.center))
    t.touch_down()
    t.touch_up()
    sm.current = "history"
    assert _mood_line(diary) == "Mood: Not rated" and saves == []


def test_the_next_session_shown_is_not_rated_by_the_last_one(rating):
    sm, diary, saves, tap = rating
    tap(5)
    diary.show_session(dict(SESSION, id=8, mood_rating=0))
    assert _mood_line(diary) == "Mood: Not rated"
    saves.clear()
    sm.current = "history"
    assert saves == []


def test_flush_saves_an_edit_once():
    _sm, diary, saves = _detail()
    diary.notes.notes_input.text = "edited"
    diary.notes.flush()
    diary.notes.flush()
    assert len(saves) == 1


# ---- the app ----


@pytest.fixture
def app(fresh_app, monkeypatch):
    """The app; `app.toasts` records what it acknowledged."""
    fresh_app.toasts = []
    monkeypatch.setattr(am, "show_toast", fresh_app.toasts.append)
    return fresh_app


def _noted_session(app, mood: int = 4) -> int:
    """A saved session with notes and a mood (0: unrated)."""
    sid = saved_session(app)
    app._db.update_session_notes(sid, notes="calm start", mood_rating=mood)
    return sid


def _stored(app, sid: int) -> tuple:
    row = app._db.get_session(sid)
    return row["notes"], row["mood_rating"]


def test_an_unrated_session_stays_unrated_when_only_its_notes_change(app):
    sid = _noted_session(app, mood=0)
    open_detail(app, sid)
    app._diary_screen.notes.notes_input.text = "notes only"
    app._diary_screen.notes.flush()
    assert _stored(app, sid) == ("notes only", 0)


def test_a_failed_save_on_leave_is_not_retried_when_the_app_pauses_later(app, monkeypatch):
    # Leaving already tried and reported it; retrying on every pause repeated the error, e.g. for a deleted session.
    reported, tries = [], []
    monkeypatch.setattr(history_flow, "report_soft_error", lambda *said, **k: reported.append(said))
    open_detail(app, _noted_session(app))
    monkeypatch.setattr(app._db, "update_session_notes", lambda *a, **k: tries.append(k) or False)
    app._diary_screen.notes.notes_input.text = "edited"
    app._nav.switch("history")
    assert len(tries) == 1
    app.on_pause()
    assert len(tries) == 1
    assert reported == [("notes_save_failed", "The notes weren't saved: their session was deleted.")]


def test_app_pause_on_the_detail_saves_an_edit_and_acknowledges_it(app):
    sid = _noted_session(app)
    open_detail(app, sid)
    app._diary_screen.notes.notes_input.text = "typed before the phone locked"
    assert app.on_pause() is True
    assert _stored(app, sid) == ("typed before the phone locked", 4)
    assert app.toasts == ["Notes saved"]


def _listed(app, sid: int) -> tuple:
    row = app._history_screen.session_list.session_by_id(sid)
    return row["notes"], row["mood_rating"]


def test_a_notes_save_updates_history_in_place_without_a_reload(app):
    first, second = _noted_session(app), _noted_session(app)
    open_history(app, second)
    assert app._history._history_dirty is False
    assert app._history.save_notes(first, notes="new notes", mood=2) is True
    assert app._history._history_dirty is False  # a reload would start the list from the top
    assert _listed(app, first) == ("new notes", 2)
    assert _listed(app, second) == ("calm start", 4)


def test_a_notes_only_save_keeps_the_sessions_mood_in_history(app):
    sid = _noted_session(app)
    open_history(app, sid)
    assert app._history.save_notes(sid, notes="from the session-end card") is True
    assert _listed(app, sid) == ("from the session-end card", 4)


def test_a_notes_save_for_a_session_history_has_not_loaded_is_harmless(app):
    listed = _noted_session(app)
    open_history(app, listed)
    later = app._db.checkpoint_session(None, {"duration": 2, "user_id": app._current_user_id, "session_name": "later"},
                                       [])
    assert app._history.save_notes(later, notes="x") is True
    assert [s["id"] for s in app._history_screen._sessions] == [listed]
    assert app._db.get_session(later)["notes"] == "x"
