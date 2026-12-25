"""A program's bars, and the marks of a row or an option picked beside others."""
import pytest
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp

from app.session.session_program import SessionProgram
from app.ui.theme import TEXT_SIZES, C, F
from app.ui.widgets.program_graphic import ProgramGraphic, highest_target
from app.ui.widgets.rows import NumberRow
from app.ui.widgets.styled_button import RowButton, StyledButton
from tests._app import on_window, settle


def _program(*segments: tuple[int, int, object]) -> SessionProgram:
    return SessionProgram([{"minutes": minutes, "target": target, "formula": formula}
                           for minutes, target, formula in segments])


def _bars(program: SessionProgram, highest: int) -> list[tuple]:
    """(x, width, height, colour) of each bar drawn, left to right."""
    graphic = ProgramGraphic(size_hint=(None, None), width=dp(204), height=dp(20), pos=(dp(10), dp(5)))
    graphic.show(program, highest)
    bars, colour = [], None
    for item in graphic.canvas.children:
        if isinstance(item, Color):
            colour = tuple(item.rgb)
        elif isinstance(item, Rectangle):
            assert item.pos[1] == dp(5)  # all on one floor
            bars.append((item.pos[0], item.size[0], item.size[1], colour))
    return bars


def test_a_bar_is_as_wide_as_its_time_as_high_as_its_target_and_in_its_metrics_colour():
    formula = {"name": "Calm", "formula": "alpha"}
    bars = _bars(_program((5, 50, "shamatha_score"), (10, 100, "meditation_score"), (5, 75, formula)), 100)
    assert [(round(x, 1), round(w, 1), round(h, 1)) for x, w, h, _colour in bars] == [
        (dp(10), dp(50), dp(10)), (dp(62), dp(100), dp(20)), (dp(164), dp(50), dp(15))]  # 2 dp between them
    assert [colour for *_place, colour in bars] == [pytest.approx(tuple(c[:3])) for c in (C.SHAMATHA, C.MED_SCORE, C.PROGRAM)]


def test_a_list_has_one_scale_and_a_target_past_it_or_at_nothing_still_shows():
    low, high = _program((5, 60, "shamatha_score")), _program((5, 90, "shamatha_score"), (5, 120, "shamatha_score"))
    assert highest_target([low, high]) == 120 and highest_target([]) == 1
    assert [bar[2] for bar in _bars(low, 120)] == [dp(10)]
    assert [bar[2] for bar in _bars(_program((5, 500, "shamatha_score"), (5, 0, "shamatha_score")), 120)] == [dp(20), dp(3)]


@pytest.mark.parametrize("make", [lambda: StyledButton(text="5 min"), RowButton])
def test_the_choice_in_force_is_ringed_and_ticked_in_its_corner(make):
    button = make()
    button.size_hint, button.pos, button.size = (None, None), (0, 0), (dp(100), dp(48))

    def lines() -> list[Line]:
        return [item for item in button.canvas.before.children if isinstance(item, Line)]

    assert lines() == []
    button.chosen = True
    ring, tick = lines()
    assert min(ring.points[::2]) == pytest.approx(0) and max(ring.points[::2]) == pytest.approx(dp(100))
    assert min(tick.points[::2]) > dp(75) and min(tick.points[1::2]) > dp(24)  # the top right corner
    colours = [tuple(item.rgb) for item in button.canvas.before.children if isinstance(item, Color)]
    assert colours[-1] == pytest.approx(tuple(C.SELECTED[:3]))
    button.chosen = False
    assert lines() == []


@pytest.fixture(params=[scale for scale, _name in TEXT_SIZES])
def every_size(request):
    before = F.SCALE
    F.set_scale(request.param)
    yield
    F.set_scale(before)


@pytest.mark.parametrize("text", ["No limit", "1 h 30 min", "20 min"])
def test_the_tick_stands_clear_of_the_text_at_every_size(every_size, text):
    button = StyledButton(text=text, bold=True, chosen=True, size_hint=(None, None), size=(dp(87), dp(48)))
    with on_window(button):
        settle()
    label, tick = button._label, [i for i in button.canvas.before.children if isinstance(i, Line)][1]
    (width, height), alpha = label.texture.size, label.texture.pixels[3::4]  # rows from the top
    left, top = label.center_x - width / 2, label.center_y + height / 2
    beside, under = min(tick.points[::2]) - dp(1), min(tick.points[1::2]) - dp(1)
    touching = [(x, y) for y in range(height) for x in range(width)
                if alpha[y * width + x] > 60 and left + x + 1 > beside and top - y > under]
    assert touching == []


@pytest.mark.parametrize("typed, value", [("12", 12), ("", 5), ("0", 5), ("5", 5)])
def test_a_number_typed_is_never_under_its_least(typed, value):
    row = NumberRow(20, 10, 5)
    row.input.text = typed
    assert row.value == value


def test_a_numbers_steps_stop_at_its_least():
    row = NumberRow(20, 10, 5)
    minus, _input, plus = row.children[::-1]
    minus.dispatch("on_release")
    minus.dispatch("on_release")
    assert row.input.text == "5"
    plus.dispatch("on_release")
    assert row.input.text == "15"
