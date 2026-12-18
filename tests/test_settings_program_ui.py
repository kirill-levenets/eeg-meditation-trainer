from unittest.mock import Mock

import pytest
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

import app.ui.settings_sections.common as common
from app.ui.hooks import wire
from app.ui.settings_screen import SettingsScreen
from app.ui.settings_sections import program_editor
from app.ui.theme import C, S
from tests._views import PROGRAM, _open, settle


def _screen():
    return SettingsScreen()


def _tap_in_picker(monkeypatch, button, label: str) -> list:
    """Tap `button`, then `label` in the list it opens; the list's rows."""
    shown = []
    monkeypatch.setattr(common, "make_scroll_popup", lambda title, rows, **k: shown.extend(rows) or Mock())
    monkeypatch.setattr(program_editor, "make_scroll_popup", lambda title, rows, **k: shown.extend(rows) or Mock())
    button.dispatch("on_release")
    next(b for b in shown if b.text == label).dispatch("on_release")
    return shown


def test_load_program_populates_without_firing_changed():
    s = _screen()
    changed = []
    wire(s.timer.editor, on_change=lambda segs: changed.append(segs))
    segs = [{"minutes": 10, "target": 50, "formula": "shamatha_score"},
            {"minutes": 5, "target": 70, "formula": "meditation_score"}]
    s.timer.editor.show(segs, "Ramp")
    assert changed == []                      # programmatic load must NOT fire changed
    assert s.timer.editor.segments() == segs   # editor round-trips the segments
    assert s.timer.editor._loaded_label.text == "Loaded: Ramp"
    assert s.timer.editor._total_label.text == "Total: 15 min"
    s.timer.editor.show([], "")
    assert (s.timer.editor._loaded_label.text, s.timer.editor._total_label.text) == ("Loaded: (unsaved)", "Total: 0 min")


def test_add_and_remove_segment_fire_changed():
    s = _screen()
    changed = []
    wire(s.timer.editor, on_change=lambda segs: changed.append(segs))
    s.timer.editor.show([], "")
    s.timer.editor.add_segment()
    assert changed == [[{"minutes": 10, "target": 50, "formula": "shamatha_score"}]]
    s.timer.editor.rows[0].delete_button.dispatch("on_release")
    assert changed[-1] == [] and s.timer.editor.rows == []
    assert s.timer.editor._segments_box.children == []


def _texts(layout) -> list[str]:
    return [getattr(w, "text", "") for w in layout.walk(restrict=True) if getattr(w, "text", "")]


def test_with_no_segments_the_editor_says_so_instead_of_naming_cells_over_nothing():
    """Rule 22: the column names, the rows and their total come with the first segment and go with the last; a
    program with none says what adds one, the button just below it."""
    editor = _screen().timer.editor
    editor.show([], "")
    empty = ["No segments yet: add one below."]
    assert [t for t in _texts(editor._rows_area) if t != ""] == empty
    editor.add_segment()
    shown = _texts(editor._rows_area)
    assert {"Min", "Metric", "Target", "End cue", "Feedback", "Total: 10 min"} <= set(shown) and empty[0] not in shown
    editor.rows[0].delete_button.dispatch("on_release")
    assert _texts(editor._rows_area) == empty


@pytest.mark.parametrize("section", ["programs", "formulas"])
def test_an_empty_saved_list_says_what_puts_one_there_and_a_filled_one_does_not(section):
    screen = _screen()
    owner = screen.timer.editor if section == "programs" else screen.formulas
    saved = owner._saved_box
    assert len(saved.children) == 1 and saved.children[0].text.startswith("None yet: ")  # before any is shown too
    entry = {"name": "Ramp", "segments": []} if section == "programs" else {"name": "Ramp", "formula": "alpha1"}
    owner.show_saved([entry])
    assert not any(t.startswith("None yet") for t in _texts(saved)) and len(saved.children) == 1
    owner.show_saved([])
    assert [w.text for w in saved.children] == [saved._none.text]


def test_each_segment_is_one_line_its_values_under_their_column_names(phone):
    """A table: one line of column names, then a line per segment with each value under its name."""
    screen = _screen()
    phone.add_widget(screen)
    editor = screen.timer.editor
    screen.timer.show_mode("program")
    editor.show(PROGRAM, "")
    _open(screen, "Timer / Program")
    settle()
    assert editor._rows_area.width > dp(300)  # laid out across the phone
    names = editor._header.children[-1].children[::-1]
    assert [n.text for n in names] == ["Min", "Metric", "Target", "End cue", "Feedback"]
    for row, values in zip(editor.rows, (["10", "Shamatha", "60", "Warble", "Default"],
                                         ["15", "Alpha calm", "70", "Chime", "Default"]), strict=True):
        assert row.box.height == S.TOUCH
        cells = row._cells.children[::-1]
        assert [c.text for c in cells] == values
        for name, cell in zip(names, cells, strict=True):
            assert name.to_window(*name.center)[0] == cell.to_window(*cell.center)[0]
        pixels = row.box.export_as_image().texture.pixels  # one read: each one copies the texture
        text = [round(255 * v) for v in C.TEXT[:3]]
        rgb = [pixels[i:i + 3] for i in range(0, len(pixels), 4)]
        assert sum(sum(abs(a - b) for a, b in zip(px, text, strict=True)) < 60 for px in rgb) > 50  # drawn over it


def test_a_tap_anywhere_on_a_segments_line_opens_its_dialog_with_its_values(phone, monkeypatch):
    opened = []
    monkeypatch.setattr(program_editor.SegmentDialog, "open", lambda self: opened.append(self))
    screen = _screen()
    phone.add_widget(screen)
    screen.timer.show_mode("program")
    screen.timer.editor.show(PROGRAM, "")
    _open(screen, "Timer / Program")
    settle()
    metric = screen.timer.editor.rows[1]._cells.children[-2]  # a value over the line's button
    touch = UnitTestTouch(*metric.to_window(*metric.center))
    touch.touch_down()
    touch.touch_up()
    [dialog] = opened
    assert dialog.popup.title == "Segment 2"
    assert ([dialog.minutes_input.text, dialog.formula_button.text, dialog.target_input.text,
             dialog.end_cue_button.text, dialog.feedback_button.text] == ["15", "Alpha calm", "70", "Chime", "Default"])


def test_a_segments_dialog_puts_its_values_in_its_line_on_done_and_reports_nothing_before():
    editor = _screen().timer.editor
    editor.show([{"minutes": 10, "target": 50, "formula": "shamatha_score"},
                 {"minutes": 5, "target": 70, "formula": "meditation_score"}], "")
    changed = []
    wire(editor, on_change=changed.append)
    dialog = editor.rows[1].edit()
    closed = []
    dialog.popup.bind(on_dismiss=closed.append)
    dialog.open()
    dialog.minutes_input.text, dialog.target_input.text = "25", "65"
    assert changed == [] and editor._total_label.text == "Total: 15 min"
    dialog.done()
    assert closed == [dialog.popup]
    assert editor._total_label.text == "Total: 35 min"
    assert [(seg["minutes"], seg["target"]) for seg in changed[-1]] == [(10, 50), (25, 65)]
    assert [c.text for c in editor.rows[1]._cells.children[::-1]] == ["25", "Meditation", "65", "Chime", "Default"]
    dialog = editor.rows[1].edit()
    dialog.minutes_input.text = ""  # the total counts it as 0, the program as one minute
    dialog.done()
    assert editor._total_label.text == "Total: 10 min" and changed[-1][1]["minutes"] == 1


def test_a_segments_dialog_closed_without_done_leaves_its_line_as_it_was(monkeypatch):
    editor = _screen().timer.editor
    editor.show(PROGRAM, "")
    before = editor.segments()
    changed = []
    wire(editor, on_change=changed.append)
    dialog = editor.rows[0].edit()
    closed = []
    dialog.popup.bind(on_dismiss=closed.append)
    dialog.open()
    dialog.minutes_input.text = "40"
    _tap_in_picker(monkeypatch, dialog.formula_button, "Meditation")
    _tap_in_picker(monkeypatch, dialog.end_cue_button, "Chime")
    next(w for w in dialog.popup.walk() if getattr(w, "text", "") == "Cancel").dispatch("on_release")
    assert closed == [dialog.popup]
    assert (editor.segments(), changed) == (before, [])
    assert [c.text for c in editor.rows[0]._cells.children[::-1]] == ["10", "Shamatha", "60", "Warble", "Default"]


def test_stored_minutes_and_targets_show_as_a_session_reads_them():
    """A restored or hand-edited program may hold any value: its line shows what a session would run, and the
    editor still opens."""
    editor = _screen().timer.editor
    stored = ((None, None), ("abc", "high"), ("7", "80"), (2.5, 72.5), (float("inf"), float("inf")),
              (float("nan"), ""))
    editor.show([{"minutes": m, "target": t, "formula": "shamatha_score"} for m, t in stored], "")
    shown = [[c.text for c in row._cells.children[::-1]] for row in editor.rows]
    assert [(line[0], line[2]) for line in shown] == [("0", "50"), ("0", "50"), ("7", "80"), ("2", "72"), ("0", "50"),
                                                       ("0", "50")]
    assert editor._total_label.text == "Total: 9 min"


def test_set_program_mode_does_not_fire_callback():
    s = _screen()
    seen = []
    wire(s.timer, on_mode=lambda m: seen.append(m))
    s.timer.show_mode("program")
    assert seen == []                          # programmatic set is silent
    assert s.timer.editor.box.parent is not None and s.timer._simple_box.parent is None


def test_a_mode_tap_swaps_its_controls_and_reports_it():
    s = _screen()
    seen = []
    wire(s.timer, on_mode=lambda m: seen.append(m))
    s.timer._mode_toggle.buttons["program"].dispatch("on_release")
    assert seen == ["program"]
    assert s.timer.editor.box.parent is not None and s.timer._simple_box.parent is None
    s.timer._mode_toggle.buttons["simple"].dispatch("on_release")
    assert seen == ["program", "simple"] and s.timer.editor.box.parent is None


def test_set_saved_programs_populates_list():
    s = _screen()
    loads, deletes = [], []
    wire(s.timer.editor, on_load=loads.append, on_delete=deletes.append)
    s.timer.editor.show_saved([{"name": "Ramp", "segments": []}, {"name": "Steps", "segments": []}])
    rows = s.timer.editor._saved_box.children[::-1]
    assert len(rows) == 2
    rows[1].children[1].dispatch("on_release")  # "Steps"
    rows[0].children[0].dispatch("on_release")  # Ramp's X
    assert (loads, deletes) == ([1], [0])


def test_save_reports_the_typed_name():
    s = _screen()
    saved = []
    wire(s.timer.editor, on_save=saved.append)
    s.timer.editor.show([], "  Ramp ")
    s.timer.editor._save_button.dispatch("on_release")
    assert saved == ["Ramp"]
    s.timer.editor.confirm_saved()  # the flow's cue once the save is written
    assert "Saved" in s.timer.editor._save_button.text


def test_custom_formula_segment_roundtrips():
    s = _screen()
    seg = {"minutes": 8, "target": 120, "formula": {"name": "Foo", "formula": "alpha1"}}
    s.timer.editor.show([seg], "")
    assert s.timer.editor.segments() == [seg]


def test_a_segment_s_metric_picker_offers_the_built_ins_and_the_saved_formulas(monkeypatch):
    s = _screen()
    s.formulas.show_saved([{"name": "Calm", "formula": "theta / (delta + 1)"}, {"name": "", "formula": "alpha1 * 2"}])
    s.timer.editor.show([{"minutes": 5, "target": 60, "formula": "shamatha_score"},
                         {"minutes": 5, "target": 60, "formula": "shamatha_score"}], "")
    changed = []
    wire(s.timer.editor, on_change=lambda segs: changed.append(segs))
    dialog = s.timer.editor.rows[1].edit()
    offered = _tap_in_picker(monkeypatch, dialog.formula_button, "Calm")
    # An unnamed one by its text, as Saved Formulas lists it.
    assert [b.text for b in offered] == ["Shamatha", "Meditation", "NS Attention", "NS Meditation", "Calm", "alpha1 * 2"]
    assert [row.children[1].text for row in s.formulas._saved_box.children[::-1]] == ["Calm", "alpha1 * 2"]
    assert dialog.formula_button.text == "Calm" and changed == []
    dialog.done()
    assert [seg["formula"] for seg in changed[-1]] == ["shamatha_score", {"name": "Calm",
                                                                          "formula": "theta / (delta + 1)"}]
    dialog = s.timer.editor.rows[1].edit()
    _tap_in_picker(monkeypatch, dialog.formula_button, "NS Attention")
    dialog.done()
    assert s.timer.editor.segments()[1]["formula"] == "native_attention"
    assert s.timer.editor.rows[1]._cells.children[-2].text == "NS Attention"


def test_set_feedback_source_does_not_fire_callback(monkeypatch):
    s = _screen()
    fired = []
    wire(s.audio, on_feedback_source_change=lambda src, path: fired.append((src, path)))
    s.audio.feedback.show("custom", "/tmp/x.wav")  # restore -> silent
    assert fired == []
    _tap_in_picker(monkeypatch, s.audio.feedback.button, "Tone")  # user action -> fires, clears stale custom path
    assert fired == [("tone", "")]


def test_a_sound_picker_given_no_source_shows_its_channel_s_default():
    s = _screen()
    s.audio.feedback.show("", "")
    s.audio.reward.show("", "")
    assert (s.audio.feedback.source, s.audio.reward.source) == ("noise", "none")
    assert (s.audio.feedback.button.text, s.audio.reward.button.text) == ("Rain", "Off")


def test_choose_feedback_source_updates_button_label(monkeypatch):
    s = _screen()
    _tap_in_picker(monkeypatch, s.audio.feedback.button, "Tone")
    assert s.audio.feedback.button.text == "Tone"


def test_choose_reward_crickets_fires_and_labels(monkeypatch):
    s = _screen()
    fired = []
    wire(s.audio, on_reward_source_change=lambda src, path: fired.append((src, path)))
    _tap_in_picker(monkeypatch, s.audio.reward.button, "Crickets")
    assert fired == [("heartbeat", "")]
    assert s.audio.reward.button.text == "Crickets"


def test_segment_feedback_sound_roundtrips():
    s = _screen()
    segs = [
        {"minutes": 10, "target": 50, "formula": "shamatha_score", "feedback_sound": "tone"},
        {"minutes": 5, "target": 70, "formula": "meditation_score"},   # default -> omitted
    ]
    s.timer.editor.show(segs, "")
    out = s.timer.editor.segments()
    assert out[0].get("feedback_sound") == "tone"
    assert "feedback_sound" not in out[1]   # Default is not serialized


def test_custom_choice_opens_chooser(monkeypatch):
    calls = []
    monkeypatch.setattr(common, "open_audio_file_chooser", lambda *a, **k: calls.append(k["title"]))
    s = _screen()
    _tap_in_picker(monkeypatch, s.audio.feedback.button, "Custom file...")
    assert calls == ["Feedback sound file"], "choosing Custom file... should open the chooser"


def test_rain_choice_does_not_open_chooser(monkeypatch):
    calls = []
    monkeypatch.setattr(common, "open_audio_file_chooser", lambda *a, **k: calls.append(a))
    s = _screen()
    _tap_in_picker(monkeypatch, s.audio.feedback.button, "Rain")
    assert calls == []


def test_a_segments_sound_pickers_set_its_cue_and_feedback_and_no_other_row_s(monkeypatch):
    s = _screen()
    s.timer.editor.show([{"minutes": 5, "target": 60, "formula": "shamatha_score"},
                         {"minutes": 5, "target": 60, "formula": "shamatha_score"}], "")
    first, second = s.timer.editor.rows
    dialog = second.edit()
    _tap_in_picker(monkeypatch, dialog.end_cue_button, "Warble")
    _tap_in_picker(monkeypatch, dialog.feedback_button, "Tone")
    assert (dialog.end_cue_button.text, dialog.feedback_button.text) == ("Warble", "Tone")
    dialog.done()
    assert [c.text for c in second._cells.children[:2]] == ["Tone", "Warble"]
    assert [c.text for c in first._cells.children[:2]] == ["Default", "Chime"]
    assert s.timer.editor.segments() == [{"minutes": 5, "target": 60, "formula": "shamatha_score"},
                                         {"minutes": 5, "target": 60, "formula": "shamatha_score",
                                          "end_sound": "warble", "feedback_sound": "tone"}]
    dialog = second.edit()
    _tap_in_picker(monkeypatch, dialog.end_cue_button, "Chime")  # back to the defaults: neither is stored
    _tap_in_picker(monkeypatch, dialog.feedback_button, "Default (use global)")
    dialog.done()
    assert s.timer.editor.segments()[1] == {"minutes": 5, "target": 60, "formula": "shamatha_score"}
    assert [c.text for c in second._cells.children[:2]] == ["Default", "Chime"]


def test_a_segment_s_custom_feedback_file_is_kept_as_its_path(monkeypatch):
    s = _screen()
    s.timer.editor.show([{"minutes": 5, "target": 60, "formula": "shamatha_score"}], "")
    monkeypatch.setattr(common, "open_audio_file_chooser", lambda on_select, **_k: on_select("/sounds/bowl.mp3"))
    dialog = s.timer.editor.rows[0].edit()
    _tap_in_picker(monkeypatch, dialog.feedback_button, "Custom file...")
    dialog.done()
    assert s.timer.editor.segments()[0]["feedback_sound"] == "/sounds/bowl.mp3"
    assert s.timer.editor.rows[0]._cells.children[0].text == "bowl.mp3"
