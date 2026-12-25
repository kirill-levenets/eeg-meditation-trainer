"""ChoiceToggle: every position shown, the chosen one filled; a tap on another chooses it, `show` only marks it."""

import pytest
from kivy.metrics import dp

from app.ui.theme import C, S
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.styled_button import BARE


def _toggle(chosen: list):
    return ChoiceToggle([("live", "LIVE"), ("aggregate", "AVG")], "live", chosen.append, button={})


def _filled(toggle) -> list[str]:
    return [k for k, btn in toggle.buttons.items() if list(btn.bg_color) == list(C.SELECTED) and btn.bold]


def test_both_positions_are_shown_with_the_chosen_one_filled():
    toggle = _toggle([])
    assert [b.text for b in reversed(toggle.children)] == ["LIVE", "AVG"]
    assert _filled(toggle) == ["live"]
    other = toggle.buttons["aggregate"]
    assert list(other.bg_color) == BARE and list(other.text_color) == list(C.TEXT) and not other.bold


def test_a_tap_on_the_other_position_chooses_it():
    chosen = []
    toggle = _toggle(chosen)
    toggle.buttons["aggregate"].dispatch("on_release")
    assert (chosen, toggle.chosen, _filled(toggle)) == (["aggregate"], "aggregate", ["aggregate"])


def test_a_tap_on_the_chosen_position_does_nothing():
    chosen = []
    _toggle(chosen).buttons["live"].dispatch("on_release")
    assert chosen == []


def test_show_marks_a_choice_made_elsewhere_without_calling_back():
    chosen = []
    toggle = _toggle(chosen)
    toggle.show("aggregate")
    assert (chosen, _filled(toggle)) == ([], ["aggregate"])


def test_the_options_sit_on_one_tinted_track_as_tall_as_their_drawn_shapes():
    """The unchosen options are bare: the track, the muted text's colour at 12 %, shows the switch is one control."""
    toggle = _toggle([])
    toggle.size, toggle.pos = (dp(200), S.TOUCH), (0, 0)
    tint = next(i for i in toggle.canvas.before.children if type(i).__name__ == "ThemedColor")
    assert (tint.role, tint.a) == ("TEXT_SECONDARY", pytest.approx(0.12))
    assert (tuple(toggle._track.pos), tuple(toggle._track.size)) == ((0, dp(4)), (dp(200), S.TOUCH - dp(8)))
