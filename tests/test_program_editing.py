"""Settings › Programs and a program's page: every edit is stored as it is made, so what Start runs is what the page
shows; names, places, copies and deletes. Their Undo: test_program_undo.py."""
import sqlite3
from contextlib import ExitStack

import pytest
from kivy.core.window import Window
from kivy.graphics import Color
from kivy.metrics import dp

import app.ui.app_manager as app_manager
import app.ui.program_editing as program_editing
from app.storage.programs import MAX_PROGRAMS
from app.ui.graph_kinds import METRICS_COLORS
from app.ui.program_sections.segment_dialog import formula_label, metric_options, sound_label
from app.ui.settings_sections.programs import STARTS_THIS
from app.ui.theme import C, F
from app.ui.widgets.program_graphic import ProgramGraphic
from app.ui.widgets.scroll_jump import rest_at
from tests._app import (
    KIVY_CLOCK,
    frames,
    frames_until,
    on_window,
    popup_titles,
    popups,
    reload_with,
    settle,
    start_ticked_by_hand,
    tap,
)

EASY = {"minutes": 5, "target": 50, "formula": "shamatha_score"}
HARDER = {"minutes": 15, "target": 70, "formula": "meditation_score", "end_sound": "warble"}
PROGRAMS = [{"id": "a1", "name": "Morning", "segments": [EASY]}, {"id": "b2", "name": "Evening", "segments": [EASY, HARDER]}]


@pytest.fixture
def app(fresh_app):
    """Two programs, Start running a 20 min timer, Settings on screen."""
    reload_with(fresh_app, {"saved_programs": PROGRAMS}, timer_enabled="True", timer_minutes="20")
    fresh_app._nav.switch("settings")
    yield fresh_app
    fresh_app._nav.switch("live_session")


def _texts(widget) -> list[str]:
    return [w.text for w in widget.walk(restrict=True) if getattr(w, "text", "")]


def _stored(app) -> list[dict]:
    return app._db.programs.all(app._current_user_id)


def _names(app) -> list[str]:
    return [p["name"] for p in _stored(app)]


def _page(app, name: str):
    """The program's page, opened by its row in Settings."""
    row = next(row for row in app._settings_screen.programs.rows.children if name in _texts(row))
    row.dispatch("on_release")
    assert app._sm.current == "program"
    return app._program_screen


def _toasts() -> list[str]:
    """The toasts on screen, by their first text: they sit on the window with no popup of their own."""
    return [text for w in Window.children if type(w).__name__ in ("_UndoToast", "ThemedLabel") for text in _texts(w)[:1]]


def _undo() -> None:
    toast = next(w for w in Window.children if "Undo" in _texts(w))
    tap(toast, "Undo")


def _fold(app):
    return next(s for s in app._settings_screen._accordion._sections if s._header.text == "Programs")


@pytest.fixture
def shown(app):
    """Shows the app in a phone's window of this size, in dp."""
    root, size, scale = app._sm, Window.size, F.SCALE
    while root.parent is not None:
        root = root.parent
    with ExitStack() as stack:

        def show(width: int, height: int):
            Window.size = (dp(width), dp(height))
            stack.enter_context(on_window(root))
            settle()
            return app

        yield show
    F.set_scale(scale)
    Window.size = size
    settle()


def _rows(page) -> list[list[str]]:
    return [_texts(card)[:4] for card in page.cards.children[::-1]]


# --- the list, and a page opened from it --------------------------------------------------------------------------

def test_the_list_says_how_long_each_is_and_which_start_runs(app):
    app._program_settings.on_program("b2")
    rows = app._settings_screen.programs.rows.children[::-1]
    assert [_texts(row)[:-1] for row in rows] == [["Morning", "5 min, 1 segment"],
                                                  ["Evening", "20 min, 2 segments", "Start runs this program"]]
    assert all(any(isinstance(w, ProgramGraphic) for w in row.walk()) for row in rows)


def test_the_end_sound_of_a_timer_and_a_program_is_in_settings_audio(app):
    (audio,) = [s for s in app._settings_screen._accordion._sections if s._header.text == "Audio"]
    assert app._settings_screen.timer_sound.button in audio._content.walk()


def test_the_page_shows_its_program_and_back_returns_to_the_list(app):
    app._program_settings.on_program("b2")
    _fold(app).open()
    page = _page(app, "Evening")
    assert page.name_input.text == "Evening" and "Start runs this program" in page.runs_line.text
    assert page._total.text == "Total 20 min" and page.live_line.text == ""
    assert _rows(page) == [["1", "5 min, Shamatha", "Usual sound, then chime", "Target 50"],
                           ["2", "15 min, Meditation", "Usual sound, then the session's end sound", "Target 70"]]
    tap(page, "Programs")
    assert app._sm.current == "settings" and not _fold(app)._collapsed
    assert _page(app, "Morning").runs_line.text == ""


def test_the_pickers_way_to_settings_opens_the_programs(app):
    _fold(app)._set_collapsed(True)
    app._nav.switch("live_session")
    app._live_screen.controls.picker.open()
    popup = app._live_screen.controls.picker.popup
    tap(popup, "Program")
    tap(popup, "Manage programs in Settings ›")
    frames_until(lambda: not popups())
    assert app._sm.current == "settings" and not _fold(app)._collapsed


MANY = [{"id": f"p{i}", "name": f"P{i}", "segments": [EASY]} for i in range(12)]


@pytest.mark.parametrize("programs", [PROGRAMS, MANY])  # fewer than fill the screen, and more
def test_the_pickers_way_to_settings_shows_the_programs_heading_wherever_settings_was_left(shown, programs):
    app = shown(360, 640)
    reload_with(app, {"saved_programs": programs})
    settings = app._settings_screen
    app._nav.switch("settings")
    _fold(app).open()
    settle()
    rest_at(settings._settings_scroll, 0)
    app._nav.switch("live_session")
    settle()
    app._live_screen.controls.picker.on_manage()
    settle()
    assert settings._accordion.below_top(_fold(app)) == pytest.approx(0, abs=1)


@pytest.mark.parametrize("back", [lambda app: tap(app._program_screen, "Programs"),
                                  lambda app: app._nav.on_keyboard(Window, 27, 0, None, [])])  # Android's
def test_back_from_a_page_finds_the_list_where_it_was(shown, back):
    app = shown(360, 640)
    reload_with(app, {"saved_programs": MANY})
    settings = app._settings_screen
    app._nav.switch("settings")
    _fold(app).open()
    settle()
    rest_at(settings._settings_scroll, 0.2)
    settle()
    left_at = settings._accordion.below_top(_fold(app))
    assert left_at < -dp(200)  # its heading far above the screen
    _page(app, "P9")
    settle()
    back(app)
    settle()
    assert app._sm.current == "settings" and not _fold(app)._collapsed
    assert settings._accordion.below_top(_fold(app)) == pytest.approx(left_at, abs=1)


@pytest.mark.parametrize("scrolled_to", [1, 0.4])  # the heading under the profile's, and far above the screen
@pytest.mark.parametrize("button", ["Duplicate program", "Delete program", "+ Add segment"])
def test_the_list_stands_where_it_was_after_an_edit(shown, button, scrolled_to):
    app = shown(360, 640)
    reload_with(app, {"saved_programs": MANY})
    settings = app._settings_screen
    app._nav.switch("settings")
    _fold(app).open()
    settle()
    rest_at(settings._settings_scroll, scrolled_to)
    settle()
    left_at = settings._accordion.below_top(_fold(app))
    assert left_at > 0 if scrolled_to == 1 else left_at < -dp(200)
    tap(_page(app, "P9"), button)
    if button == "+ Add segment":
        tap(popups()[0], "Done")
    assert _stored(app) != MANY
    settle()
    app._nav.switch("settings")
    settle()
    assert settings._accordion.below_top(_fold(app)) == pytest.approx(left_at, abs=1)
    if button == "Delete program":
        _undo()
        settle()
        assert settings._accordion.below_top(_fold(app)) == pytest.approx(left_at, abs=1)


@pytest.mark.parametrize("minutes", [0, -5, None, "x"])
def test_a_program_shows_only_the_segments_that_run(app, minutes):
    empty = {**EASY, "minutes": minutes}  # from a damaged record: the dialog's least is 1
    reload_with(app, {"saved_programs": [{"id": "a", "name": "Ramp", "segments": [empty, HARDER, empty]}]})
    app._nav.switch("settings")
    page = _page(app, "Ramp")
    assert [row[1:3] for row in _rows(page)] == [["15 min, Meditation", "Usual sound, then the session's end sound"]]
    assert "Delete segment" not in _texts(page.edit_segment(0).popup)  # its only one


def test_a_program_with_nothing_to_run_isnt_said_to_run_until_it_has_a_segment(app):
    reload_with(app, {"saved_programs": [{"id": "a", "name": "Ramp", "segments": []}]}, start_program="a")
    app._nav.switch("settings")
    (row,) = app._settings_screen.programs.rows.children
    page = _page(app, "Ramp")
    assert STARTS_THIS not in _texts(row) and page.runs_line.text == ""
    page.add_segment().done()
    (row,) = app._settings_screen.programs.rows.children
    assert STARTS_THIS in _texts(row) and STARTS_THIS in page.runs_line.text and app._program_settings.name == "Ramp"


def test_a_segments_colour_is_its_metrics_on_the_graph(app):
    page = _page(app, "Evening")
    drawn = [next(i.rgba for w in card.walk() if type(w).__name__ == "_Swatch" for i in w.canvas.children if isinstance(i, Color))
             for card in page.cards.children[::-1]]
    assert drawn == [pytest.approx(C.resolve(METRICS_COLORS[s["formula"]])) for s in (EASY, HARDER)] and drawn[0] != drawn[1]


def test_programs_that_cant_be_read_are_reported(app, monkeypatch):
    reports = []
    monkeypatch.setattr(app_manager, "report_soft_error", lambda label, *_a, **_k: reports.append(label))
    app._load_user_settings(app._current_user_id)
    assert reports == []
    app._db.set_user_setting(app._current_user_id, "saved_programs", "{")
    for _load in range(2):
        app._load_user_settings(app._current_user_id)
        assert reports == ["data_unreadable"] and _names(app) == []


# --- the six problems -----------------------------------------------------------------------------------------------

def test_start_runs_the_program_as_its_page_shows_it(app):
    """An edit needs no Save: there is no copy that Start could run and the list not hold."""
    app._program_settings.on_program("b2")
    dialog = _page(app, "Evening").edit_segment(0)
    dialog.minutes.input.text = "10"
    dialog.done()
    assert _stored(app)[1]["segments"] == [{**EASY, "minutes": 10}, HARDER]
    assert app._program_screen._total.text == "Total 25 min"
    app._nav.switch("live_session")
    assert app._live_screen.controls.picker.kind.text == "Program, 25 min"
    start_ticked_by_hand(app)
    assert app._session.timer.duration_minutes == 25


def test_a_program_is_renamed_in_place_everywhere(app):
    app._program_settings.on_program("b2")
    page = _page(app, "Evening")
    page.name_input.text = "Evening sit"
    KIVY_CLOCK.advance(2)
    assert _names(app) == ["Morning", "Evening sit"]
    assert app._live_screen.controls.picker.what.text == "Evening sit" and app._program_settings.name == "Evening sit"


def test_a_deleted_program_no_longer_runs(app):
    app._program_settings.on_program("b2")
    tap(_page(app, "Evening"), "Delete program")
    assert _names(app) == ["Morning"] and app._sm.current == "settings"
    assert app._program_settings.for_session() is None
    assert app._live_screen.controls.picker.what.text == "20 min"
    assert "Evening deleted. Start now runs the 20 min timer." in _toasts()


def test_the_last_segments_cue_isnt_offered_as_it_never_plays(app):
    """The session's end sound plays there: the dialog says so, and offers the cue once the segment isn't the last."""
    page = _page(app, "Evening")
    last, first = page.edit_segment(1), page.edit_segment(0)
    said = "The session's end sound: this segment is the last"
    assert said in _texts(last.popup) and last.end_cue_button.text not in _texts(last.popup)
    assert said not in _texts(first.popup) and first.end_cue_button.parent is not None
    last.earlier.dispatch("on_release")
    assert said not in _texts(last.popup) and "Warble" in _texts(last.popup)


def test_segments_are_reordered_from_their_dialog(app):
    page = _page(app, "Evening")
    dialog = page.edit_segment(1)
    assert "2 of 2" in _texts(dialog.popup) and dialog.later.disabled and not dialog.earlier.disabled
    dialog.earlier.dispatch("on_release")
    assert "1 of 2" in _texts(dialog.popup) and dialog.earlier.disabled
    assert _stored(app)[1]["segments"] == [EASY, HARDER]  # nothing before Done
    dialog.done()
    assert _stored(app)[1]["segments"] == [HARDER, EASY] and _rows(page)[0][1] == "15 min, Meditation"


# --- names ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("typed, says", [("", "A program needs a name."), ("   ", "A program needs a name."),
                                         ("Morning", "Another program has this name."),
                                         (" Morning ", "Another program has this name.")])
def test_a_name_that_cant_be_kept_says_why_under_its_field_and_on_leaving(app, typed, says):
    page = _page(app, "Evening")
    page.name_input.text = typed
    assert page.name_error.text == says
    KIVY_CLOCK.advance(2)
    assert _names(app) == ["Morning", "Evening"]
    tap(page, "Programs")
    assert f"{says} It is still Evening." in _toasts() and _names(app) == ["Morning", "Evening"]


def test_a_name_corrected_is_kept_and_its_error_goes(app):
    page = _page(app, "Evening")
    page.name_input.text = "Morning"
    page.name_input.text = "Evening"  # its own name isn't another's
    assert page.name_error.text == ""
    page.name_input.text = "Morning walk"
    assert page.name_error.text == ""
    tap(page, "Programs")  # before the typing settled: leaving keeps it
    assert _names(app) == ["Morning", "Morning walk"] and _toasts() == []


def test_a_name_typed_then_a_tab_tapped_is_kept(app):
    _page(app, "Evening").name_input.text = "Late"
    app._nav.on_tab("history")
    assert _names(app) == ["Morning", "Late"]


def test_a_name_typed_as_the_app_is_left_is_kept(app):
    _page(app, "Evening").name_input.text = "Late"
    app.on_pause()  # Android may close the app any time after
    assert _names(app) == ["Morning", "Late"]


def test_a_name_the_database_refuses_as_the_app_is_left_is_reported_and_tried_again(app, monkeypatch):
    """The pause saves the rest all the same: Android may close the app any time after."""
    reported, saved = [], []
    monkeypatch.setattr(program_editing, "report_soft_error", lambda *said: reported.append(said))
    monkeypatch.setattr(app, "_save_user_settings", lambda: saved.append(True))

    def full(*_args, **_kwargs):
        raise sqlite3.OperationalError("database or disk is full")

    _page(app, "Evening").name_input.text = "Late"
    with monkeypatch.context() as refusing:
        refusing.setattr(app._db.programs, "_write", full)
        assert app.on_pause() is True
    assert reported == [("program_save_failed", "The program's name wasn't saved: database or disk is full\n"
                                                "Type it again to save it.")]
    assert saved == [True] and _names(app) == ["Morning", "Evening"]
    app.on_pause()
    assert _names(app) == ["Morning", "Late"]


def test_a_name_refused_as_its_page_is_left_stops_no_later_pause(app, monkeypatch):
    monkeypatch.setattr(program_editing, "report_soft_error", lambda *_a: None)
    monkeypatch.setattr(app._db.programs, "change", lambda *_a: (_ for _ in ()).throw(sqlite3.OperationalError("full")))
    page = _page(app, "Evening")
    page.name_input.text = "Late"
    tap(page, "Programs")
    assert app.on_pause() is True and _names(app) == ["Morning", "Evening"]


# --- segments -------------------------------------------------------------------------------------------------------

def test_a_segment_added_starts_as_the_last_one_and_goes_after_it(app):
    page = _page(app, "Evening")
    dialog = page.add_segment()
    assert dialog.popup.title == "New segment" and "3 of 3" in _texts(dialog.popup)
    assert "Delete segment" not in _texts(dialog.popup)
    dialog.done()
    assert _stored(app)[1]["segments"] == [EASY, HARDER, {**HARDER, "minutes": 5}]
    cancelled = page.add_segment()
    tap(cancelled.popup, "Cancel")
    assert len(_stored(app)[1]["segments"]) == 3


@pytest.mark.parametrize("button", ["Done", "Cancel", "Delete segment"])
def test_a_segments_dialog_closes_on_each_of_its_answers(app, button):
    [popup] = [_page(app, "Evening").edit_segment(0).popup]
    assert popups() == [popup]
    tap(popup, button)
    frames_until(lambda: not popups())
    assert popups() == []


def test_a_segments_formula_no_longer_saved_stays_in_its_list():
    """A segment keeps the copy it was given, apart from a saved one that took its name."""
    calm, other = {"name": "Calm", "formula": "alpha"}, {"name": "Calm", "formula": "theta"}
    assert metric_options(calm, [calm])[4:] == [("Calm", calm)]
    assert metric_options(calm, [])[4:] == [("Calm", calm)]
    assert metric_options(calm, [other])[4:] == [("Calm", other), ("Calm (this segment's own)", calm)]


@pytest.mark.parametrize("formula, says", [("native_attention", "NeuroSky attention"), ({"name": "Calm", "formula": "alpha"}, "Calm"),
                                           ({"formula": "alpha"}, "alpha"), ({}, "Custom"), ({"name": 5}, "5"),
                                           (["x"], "['x']")])  # the last ones from a damaged record
def test_a_segments_metric_always_has_a_name_to_show(formula, says):
    assert formula_label(formula) == says


@pytest.mark.parametrize("sound, says", [(None, "Usual sound"), ("noise", "Rain"), ("/music/Дощ у лісі.mp3", "Дощ у лісі.mp3")])
def test_a_segments_sound_is_named_by_its_source_or_file(sound, says):
    assert sound_label(sound) == says


def test_a_programs_only_segment_cant_be_deleted(app):
    assert "Delete segment" not in _texts(_page(app, "Morning").edit_segment(0).popup)


def test_a_running_session_keeps_the_program_it_started_with(app):
    app._program_settings.on_program("b2")
    start_ticked_by_hand(app)
    app._nav.switch("settings")
    page = _page(app, "Evening")
    assert page.live_line.text == "A session is running: a change here applies from the next Start."
    dialog = page.edit_segment(0)
    dialog.minutes.input.text = "40"
    dialog.done()
    assert app._session.timer.duration_minutes == 20 and _stored(app)[1]["segments"][0]["minutes"] == 40
    app._controls.stop_and_save(reason="timer")  # with the page still open
    frames()
    assert page.live_line.text == ""
    start_ticked_by_hand(app)  # as after a scan the page was opened during
    assert page.live_line.text != ""


# --- new, duplicate, delete -----------------------------------------------------------------------------------------

def test_a_new_program_is_kept_with_its_first_edit(app):
    tap(app._settings_screen.programs._section, "+ New program")
    page = app._program_screen
    assert app._sm.current == "program" and page.name_input.text == "New program" and len(page.cards.children) == 1
    assert _names(app) == ["Morning", "Evening"]
    page.edit_segment(0).done()
    assert _names(app) == ["Morning", "Evening", "New program"]
    tap(page, "Programs")
    assert _toasts() == []
    tap(app._settings_screen.programs._section, "+ New program")
    assert page.name_input.text == "New program 2"


@pytest.mark.parametrize("typed", [(), ("Late", "New program")])  # a name typed and taken back
def test_a_new_program_left_as_it_came_isnt_kept_and_says_so(app, typed):
    app._program_editing.new()
    for name in typed:
        app._program_screen.name_input.text = name
    tap(app._program_screen, "Programs")
    assert _names(app) == ["Morning", "Evening"]
    assert "New program was left as it came, so it isn't kept." in _toasts()


def test_a_duplicate_opens_in_its_place(app):
    app._program_settings.on_program("b2")
    page = _page(app, "Evening")
    tap(page, "Duplicate program")
    assert _names(app) == ["Morning", "Evening", "Evening copy"]
    assert page.name_input.text == "Evening copy" and page.runs_line.text == ""
    assert "You are now in the copy, Evening copy." in _toasts()
    page.edit_segment(0).done()
    dialog = page.edit_segment(0)
    dialog.target.input.text = "90"
    dialog.done()
    first, copy = _stored(app)[1:]
    assert (first["segments"][0]["target"], copy["segments"][0]["target"]) == (50, 90) and first["id"] != copy["id"]


@pytest.mark.parametrize("button, names, says", [
    ("Duplicate program", ["Morning", "Late", "Late copy"], "You are now in the copy, Late copy."),
    ("Delete program", ["Morning"], "Late deleted.")])
def test_a_name_still_being_typed_is_the_one_copied_or_deleted(app, button, names, says):
    page = _page(app, "Evening")
    page.name_input.text = "Late"
    tap(page, button)
    assert _names(app) == names and says in _toasts()


def test_a_full_library_refuses_a_new_one_and_a_copy_and_says_so(app):
    programs = [{"id": str(i), "name": f"P{i}", "segments": [EASY]} for i in range(MAX_PROGRAMS)]
    reload_with(app, {"saved_programs": programs})
    app._program_editing.new()
    assert popup_titles() == ["Program library full"] and app._sm.current == "settings"
    popups()[0].dismiss(animation=False)
    page = _page(app, "P0")
    tap(page, "Duplicate program")
    assert popup_titles() == ["Program library full"] and len(_stored(app)) == MAX_PROGRAMS
    assert page.name_input.text == "P0"
