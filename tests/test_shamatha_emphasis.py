import pytest
from kivy.metrics import dp

from app.metrics.mind_state import MindState
from app.session.scoring import shamatha_transition
from app.ui.theme import THEMES, C, readable_fg, text_width
from tests._app import on_window, settle


def test_shamatha_transition_enters_after_sustained_above():
    fn = shamatha_transition
    # Three consecutive above-threshold ticks (1.5s @ 2Hz) flip the zone on.
    a, s = fn(False, True, 0)
    assert (a, s) == (False, 1)
    a, s = fn(a, True, s)
    assert (a, s) == (False, 2)
    a, s = fn(a, True, s)
    assert (a, s) == (True, 0)


def test_shamatha_transition_below_tick_resets_enter_streak():
    fn = shamatha_transition
    # A single below tick zeroes a partial enter streak (no premature flip).
    assert fn(False, False, 2) == (False, 0)


def test_shamatha_transition_exits_after_sustained_below():
    fn = shamatha_transition
    a, s = fn(True, False, 0)
    assert (a, s) == (True, 1)
    a, s = fn(a, False, s)
    assert (a, s) == (True, 2)
    a, s = fn(a, False, s)
    assert (a, s) == (False, 0)


def test_shamatha_transition_above_tick_resets_exit_streak():
    fn = shamatha_transition
    # While active, a single above tick cancels a partial exit streak.
    assert fn(True, True, 2) == (True, 0)


def test_set_shamatha_overrides_status_text_and_chip():
    from app.ui.live_session import LiveSessionScreen
    screen = LiveSessionScreen()
    screen.header.update_state(MindState.FOCUS)
    assert screen.header._state_label.text == MindState.FOCUS
    assert screen.header._shamatha_active is False
    assert screen.header._shamatha_bg.a == 0

    screen.header.set_shamatha(True)
    assert screen.header._state_label.text == "Shamatha"
    assert screen.header._shamatha_active is True
    assert screen.header._shamatha_bg.a > 0

    # While active, classified-state ticks must NOT overwrite the chip.
    screen.header.update_state("Sinking")
    assert screen.header._state_label.text == "Shamatha"

    screen.header.set_shamatha(False)
    assert screen.header._state_label.text == "Sinking"
    assert screen.header._shamatha_active is False
    assert screen.header._shamatha_bg.a == 0


@pytest.fixture
def lit_header():
    from app.ui.live_session import LiveSessionScreen
    screen = LiveSessionScreen()
    screen.size = (dp(360), dp(740))
    start = C.theme_name
    with on_window(screen):
        settle()
        yield screen.header
    C.set_theme(start)


def test_a_lit_signs_word_follows_the_metric_scored_on(lit_header):
    lit_header.set_shamatha(True)
    lit_header.set_scored("native_meditation")
    assert lit_header._state_label.text == "On target"
    lit_header.set_scored("shamatha_score")
    assert lit_header._state_label.text == "Shamatha"


def test_the_pill_hugs_its_text_not_the_labels_third(lit_header):
    label, pill = lit_header._state_label, lit_header._shamatha_rect
    lit_header.set_shamatha(True)
    for scored in ("shamatha_score", "native_meditation"):  # its text changes while it is lit, bold either way
        lit_header.set_scored(scored)
        settle()
        assert pill.size[0] == pytest.approx(text_width(label.text, label.font_size, label.bold) + dp(16)), label.text
        assert pill.size[0] < label.width


@pytest.mark.parametrize("theme", list(THEMES))
def test_a_theme_switch_repaints_the_lit_pill_and_keeps_an_out_one_hidden(lit_header, theme):
    C.set_theme(next(other for other in THEMES if other != theme))
    lit_header.set_shamatha(True)
    C.set_theme(theme)
    label, fill = lit_header._state_label, lit_header._shamatha_bg
    assert tuple(fill.rgba) == pytest.approx((*THEMES[theme]["SHAMATHA"][:3], 1.0))
    assert tuple(label.color[:3]) == pytest.approx(tuple(readable_fg(THEMES[theme]["SHAMATHA"])[:3]))
    lit_header.set_shamatha(False)
    C.set_theme(next(other for other in THEMES if other != theme))
    assert fill.a == 0
