"""Every modal window shares one themed style: popups, the session-end card, the connection and loading overlays,
the diagnostic dialog and toasts are drawn on the same panel, in the active theme, with readable text."""

import ast
import gc
import math
import pathlib
import re
from unittest.mock import MagicMock

import pytest
from kivy.base import EventLoop
from kivy.core.window import Window
from kivy.graphics import Line
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app import android_jni
from app.ui.detail_sections.export import show_export_result
from app.ui.diary_screen import DiaryScreen
from app.ui.history_screen import HistoryScreen
from app.ui.live_session import LiveSessionScreen
from app.ui.settings_screen import SettingsScreen
from app.ui.theme import (
    _FG_DARK,
    _FG_LIGHT,
    TEXT_FLOOR,
    TEXT_SIZES,
    THEMES,
    C,
    Card,
    F,
    S,
    ThemedColor,
    ThemedLabel,
    ThemedTextInput,
    _contrast,
    painted_inset,
    readable_fg,
)
from app.ui.widgets.popups import ModalPanel, ThemedPopup, make_message_popup, make_scroll_popup
from app.ui.widgets.styled_button import StyledButton
from tests._app import on_window, settle
from tests._shared_screens import SharedScreens, sections
from tests.test_theme_switch import _own_instructions, stale_colours


@pytest.fixture(autouse=True)
def _restore_theme():
    saved = C.theme_name
    yield
    C.set_theme(saved)


@pytest.fixture(scope="module")
def screens():
    """This module's SharedScreens, released with it."""
    return SharedScreens()


def _pump(n: int = 8) -> None:
    for _ in range(n):
        EventLoop.idle()


def _panel_roles(widget) -> list[str]:
    return [i.role for i in _own_instructions(widget.canvas.before) if isinstance(i, ThemedColor)]


def _frame(popup: Popup):
    return popup._container.parent


def _surface(w, panels) -> tuple:
    """The colour a label is drawn on: its button, card or input, else the modal panel it sits in."""
    node = w
    while node is not None:
        if isinstance(node, StyledButton):
            return tuple(node._get_bg())
        if isinstance(node, Card):
            return tuple(node.bg_color)
        if node in panels:
            return tuple(C.BG)
        node = node.parent
    raise AssertionError(f"{type(w).__name__}({getattr(w, 'text', '')!r}) is not inside a modal panel")


def unreadable_text(root, panels) -> list[str]:
    """Visible labels (and inputs) whose text has under 3:1 contrast with what is behind them."""
    bad = []
    for w in root.walk(restrict=True):
        if isinstance(w, TextInput):
            if _contrast(w.foreground_color, w.background_color) < 3:
                bad.append(f"input {w.text[:20]!r}")
            continue
        if not isinstance(w, Label) or not w.text.strip() or w.opacity == 0:
            continue
        color = w.disabled_color if w.disabled else w.color
        cr = _contrast(color, _surface(w, panels))
        if cr < 3:
            bad.append(f"{w.text[:24]!r} {cr:.1f}:1")
    return bad


def _popups():
    """One of each popup kind the app builds: a message, a list, and plain content."""
    msg = make_message_popup("Delete session", "Delete this session permanently? This can't be undone.",
                             [StyledButton(text="Cancel", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY),
                              StyledButton(text="Delete", bg_color=C.DANGER)])
    rows = [StyledButton(text=f"Series {i}", bg_color=C.BG_CARD, text_color=C.TEXT) for i in range(3)]
    lst = make_scroll_popup("Graph series", rows, footer=StyledButton(text="Done", bg_color=C.ACCENT))
    body = ModalPanel()  # any content: a themed label straight on the popup
    body.add_widget(ThemedLabel(text="Welcome! Create a profile or pick an existing one:", color=C.TEXT,
                                size_hint_y=None, height=dp(40)))
    plain = ThemedPopup(title="Select Profile", content=body, size_hint=(0.9, 0.6))
    return [msg, lst, plain]


@pytest.mark.parametrize("theme", list(THEMES))
def test_every_popup_is_the_themed_panel_with_readable_text(theme):
    C.set_theme(theme)
    for popup in _popups():
        popup.open()
        _pump()
        try:
            assert isinstance(popup, ThemedPopup)
            assert _panel_roles(_frame(popup)) == ["BG", "BORDER"]
            assert tuple(popup.overlay_color) == tuple(C.BG_OVERLAY)
            assert tuple(popup.title_color) == tuple(C.TEXT)
            assert not unreadable_text(popup, {_frame(popup)}), (popup.title, unreadable_text(popup, {_frame(popup)}))
        finally:
            popup.dismiss()
            _pump()


def test_an_open_popup_follows_a_theme_switch():
    C.set_theme("Light Cream")
    popup = _popups()[0]
    popup.open()
    _pump()
    try:
        C.set_theme("Dark Blue")
        _pump()
        assert not stale_colours(popup, "Light Cream", "Dark Blue")
    finally:
        popup.dismiss()
        _pump()


@pytest.mark.parametrize("theme", list(THEMES))
def test_the_in_screen_modals_are_the_same_panel_with_readable_text(theme, screens):
    from app.ui.widgets.loading_overlay import LoadingOverlay
    C.set_theme(theme)
    screen = screens(LiveSessionScreen)
    loading = LoadingOverlay()
    Window.add_widget(screen)
    Window.add_widget(loading)
    try:
        screen.end_card.show(1, {"duration": 600, "avg_shamatha": 55, "avg_meditation": 45})
        screen.connect_overlay.show("Connecting to MindWave…")
        loading.show("Loading history…")
        _pump()
        for overlay in (screen.end_card, screen.connect_overlay, loading):
            panels = [w for w in overlay.walk(restrict=True) if isinstance(w, ModalPanel)]
            assert len(panels) == 1, type(overlay).__name__
            assert _panel_roles(panels[0]) == ["BG", "BORDER"]
            assert not unreadable_text(panels[0], set(panels)), unreadable_text(panels[0], set(panels))
        assert screen.end_card._title.text == "Session saved"
        assert screen.end_card._title.font_size == _frame(_popups()[0]).children[-1].font_size  # the popup title's
    finally:
        loading.hide()
        screen.connect_overlay.hide()
        screen.end_card.hide()
        Window.remove_widget(loading)
        Window.remove_widget(screen)


_SCORED = {"duration": 600, "threshold_used": 100, "score_metric_key": "shamatha_score",
           "score_metric_name": "Shamatha", "avg_score": 70.0}
_NAME = "2026-10-05 07:15 - MindWave Mobile"
_PORTRAIT, _LANDSCAPE = (dp(360), dp(780)), (dp(732), dp(360))


@pytest.fixture
def end_card():
    old = Window.size
    screen = LiveSessionScreen()
    Window.add_widget(screen)

    def show(size, stats=_SCORED, title=_NAME):
        Window.size = size
        _pump()
        screen.end_card.show(1, stats, title=title)
        _pump()
        return screen

    yield show
    screen.end_card.hide()
    Window.remove_widget(screen)
    Window.size = old
    _pump()


@pytest.mark.parametrize("scale", [1.0, max(size for size, _name in TEXT_SIZES)])
def test_the_end_cards_notes_field_shows_two_lines_of_its_text_whole(end_card, scale):
    """Two lines of its text and the padding that sets them inside its painted fill, at any text size: the padding
    grew and the second line was cut."""
    F.set_scale(scale)
    try:
        notes = end_card(_PORTRAIT).end_card._notes
        notes.text = "Calm\nthen sleepy"
        _pump()
        assert len(notes._lines) == 2 and notes.minimum_height <= notes.height
    finally:
        F.set_scale(1.0)


def test_a_card_turned_to_two_columns_at_the_largest_size_gives_the_notes_field_the_room(end_card):
    """One column made Save notes two lines of the field tall; turned, it is a button again under a taller field."""
    F.set_scale(max(size for size, _name in TEXT_SIZES))
    try:
        card = end_card(_PORTRAIT).end_card
        tall = card.save_notes_btn.height
        card = end_card(_LANDSCAPE).end_card
        assert tall > S.TOUCH == card.save_notes_btn.height
        assert card._notes.minimum_height <= card._notes.height
    finally:
        F.set_scale(1.0)


def test_the_session_end_card_fits_a_landscape_phone_above_the_bottom_bar(end_card):
    # A just-saved session always has its metric: Metric and Threshold make it the tallest card. Above the bottom bar
    # a landscape phone has 360 dp less the bar: OK and Save notes show without scrolling.
    screen = end_card(_LANDSCAPE)
    assert len(screen.end_card._stats.rows) == 6
    panel = next(w for w in screen.end_card.walk(restrict=True) if isinstance(w, ModalPanel))
    pad = screen.end_card.padding
    assert panel.height + pad[1] + pad[3] <= dp(360) - S.TOUCH, panel.height


def _win(widget) -> tuple[float, float, float, float]:
    """(left, bottom, right, top) in window coordinates."""
    x, y = widget.to_window(widget.x, widget.y)
    return x, y, x + widget.width, y + widget.height


def _text_width(text: str, label) -> float:
    from kivy.core.text import Label as CoreLabel
    core = CoreLabel(text=text, font_size=label.font_size, bold=label.bold)
    core.refresh()
    return core.texture.size[0]


@pytest.mark.parametrize("size, name, title", [
    (_LANDSCAPE, _NAME, "Session saved \u00b7 " + _NAME),  # one line beside the two columns
    (_PORTRAIT, _NAME, "Session saved\n" + _NAME),  # the name under the title
    (_PORTRAIT, "2026-10-05 07:15 - Mock", "Session saved\n2026-10-05 07:15 - Mock"),  # even when it would fit beside
])
def test_the_end_cards_title_names_the_session(end_card, size, name, title):
    screen = end_card(size, title=name)
    assert screen.end_card._title.text == title
    assert screen.end_card._stats_card.children == [box for (box,), _l, _v in screen.end_card._stats._pool[:6]][::-1]


@pytest.mark.parametrize("size", [_LANDSCAPE, _PORTRAIT])
def test_a_long_name_wraps_whole_in_its_title(end_card, size):
    name = "2026-10-05 07:15 - " + "Evening sit by the lake after a long day at work, " * 3
    screen = end_card(size, title=name)
    title = screen.end_card._title
    assert title.text.endswith(name) and title.text.count("\n") <= 1  # whole, on lines of its own only as it wraps
    width, height = title.texture_size
    assert _text_width(title.text.split("\n")[-1], title) > title.width  # one line wouldn't hold it
    assert width <= title.width + 1 and height > 2 * title.font_size and title.height >= height


def test_the_end_cards_title_follows_the_width_and_the_session(end_card):
    screen = end_card(_LANDSCAPE)
    Window.size = _PORTRAIT
    _pump()
    assert screen.end_card._title.text == "Session saved\n" + _NAME
    screen.end_card.show(2, _SCORED, title="")
    _pump()
    assert screen.end_card._title.text == "Session saved"


def test_a_landscape_phone_shows_the_stats_beside_the_notes(end_card):
    screen = end_card(_LANDSCAPE)
    card, notes, save = screen.end_card._stats_card, screen.end_card._notes, screen.end_card.save_notes_btn
    c, n, s = _win(card), _win(notes), _win(save)
    d, o = _win(screen.end_card.delete_btn), _win(screen.end_card.ok_btn)
    assert c[2] <= n[0]  # the stats on the left, the notes on the right
    assert c[3] == pytest.approx(n[3])  # both columns start under the title
    assert n[1] >= s[3] and s[2] == pytest.approx(n[2])  # Save notes under the field, at its right edge
    assert s[1] == pytest.approx(c[1])  # ...and level with the bottom of the stats
    assert max(d[3], o[3]) <= min(c[1], s[1])  # Delete and OK under both columns
    assert notes.height == pytest.approx(card.height - S.GAP - save.height)  # the rest of the column: a few lines


def test_a_portrait_phone_keeps_one_column(end_card):
    screen = end_card(_PORTRAIT)
    card, notes, save = screen.end_card._stats_card, screen.end_card._notes, screen.end_card.save_notes_btn
    c, n, s = _win(card), _win(notes), _win(save)
    assert n[3] <= c[1]  # the notes under the stats
    assert n[2] <= s[0] and n[1] == pytest.approx(s[1])  # Save notes beside the field
    assert c[2] == pytest.approx(s[2])  # the stats as wide as the card


def test_turning_the_phone_rearranges_the_open_card_and_keeps_the_notes(end_card):
    screen = end_card(_PORTRAIT)
    screen.end_card._notes.text = "calm after ten minutes"
    for size, beside in [(_LANDSCAPE, True), (_PORTRAIT, False), (_LANDSCAPE, True)]:
        Window.size = size
        _pump()
        assert (_win(screen.end_card._stats_card)[2] <= _win(screen.end_card._notes)[0]) is beside, size
        assert ("\n" not in screen.end_card._title.text) is beside
        assert screen.end_card._notes.text == "calm after ten minutes"


def test_the_notes_field_is_as_tall_as_save_notes_next_to_it(end_card):
    screen = end_card(_PORTRAIT)
    assert screen.end_card._notes.height == screen.end_card.save_notes_btn.height


@pytest.mark.parametrize("theme", ["Light Cream", "Dark Blue"])
def test_the_diagnostic_dialog_is_the_themed_panel_with_readable_text(theme):
    from app.crash_handler import CrashDialog
    C.set_theme(theme)
    CrashDialog.show("report body\nline 2", app=None, fatal=False, title="Diagnostic report")
    popup = CrashDialog._shown.popup
    _pump()
    try:
        assert isinstance(popup, ThemedPopup)
        assert not unreadable_text(popup, {_frame(popup)}), unreadable_text(popup, {_frame(popup)})
    finally:
        popup.dismiss()
        _pump()
        CrashDialog._shown = None


def _toast_app(app, monkeypatch):
    """The app, as if on Android, whose native toast is recorded in `app.native`."""
    import app.ui.app_manager as am
    app.native = MagicMock()
    monkeypatch.setattr(am, "android_toast", app.native)
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    return app


@pytest.mark.parametrize("theme", ["Light Cream", "Dark Blue"])
def test_a_toast_is_the_themed_panel_above_any_popup(theme, fresh_app, monkeypatch):
    app = _toast_app(fresh_app, monkeypatch)  # also on Android, while in the app
    C.set_theme(theme)
    popup = _popups()[0]
    popup.open()
    _pump()
    try:
        app._toast("Notes saved")
        toast = Window.children[0]  # the topmost window child: drawn over the open popup
        assert isinstance(toast, ThemedLabel) and toast.text == "Notes saved"
        assert _panel_roles(toast) == ["BG", "BORDER"]
        assert _contrast(toast.color, C.BG) >= 4.5
        app.native.assert_not_called()
    finally:
        Window.remove_widget(Window.children[0])
        popup.dismiss()
        _pump()


def test_a_toast_raised_while_the_app_is_leaving_is_the_native_one(fresh_app, monkeypatch):
    app = _toast_app(fresh_app, monkeypatch)
    before = list(Window.children)
    monkeypatch.setattr(app, "_leaving", True)
    app._toast("Notes saved")
    app.native.assert_called_once_with("Notes saved")
    assert list(Window.children) == before


def _auto_glyph_contrast(fill) -> float:
    """The contrast of the glyph the theme picks for the fill (AUTO)."""
    return _contrast(readable_fg(fill), fill)


@pytest.mark.parametrize("theme", list(THEMES))
def test_a_selected_button_glyph_is_auto_and_readable_on_its_fill(theme):
    # "Selected" is an accent fill with AUTO glyph colour (text_color=None); C.TEXT on a bright fill was 1.5-2:1.
    # AUTO reaches body text's floor on every fill: near-white or near-black, or pure white or black on a mid-tone one.
    C.set_theme(theme)
    btn = StyledButton(text="Metrics", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY)
    for fill in (C.PRIMARY, C.ACCENT, C.PRIMARY_DIM, C.SHAMATHA):
        btn.bg_color = fill
        btn.text_color = None
        assert _contrast(btn.text_color, fill) >= TEXT_FLOOR, fill.role
    btn.bg_color = C.BG_CARD
    assert list(btn.text_color) in (_FG_DARK, _FG_LIGHT)  # still AUTO, the softer glyph where it reads
    btn.text_color = C.TEXT_SECONDARY
    btn.bg_color = C.PRIMARY
    assert tuple(btn.text_color) == tuple(C.TEXT_SECONDARY)  # an explicit colour stays


@pytest.mark.parametrize("theme", list(THEMES))
def test_the_app_selected_states_are_readable(theme, screens):
    C.set_theme(theme)
    live, hist, sett = screens(LiveSessionScreen), screens(HistoryScreen), screens(SettingsScreen)
    live.graphs.show_view("raw")
    live.graphs.show_view("metrics")
    hist.chart_area.set_view_mode("bars")
    for btn in (live.graphs.toggle.buttons["metrics"], hist.chart_area._view_toggle.buttons["bars"], sett.theme._toggle.buttons[theme]):
        assert _contrast(btn.text_color, btn.bg_color) == pytest.approx(_auto_glyph_contrast(btn.bg_color)), btn.text



@pytest.mark.parametrize("theme", list(THEMES))
def test_starts_timer_part_is_a_tint_of_starts_colour_and_greys_with_it(theme, screens):
    """The timer length or "P" beside Start: a dropdown tinted with Start's colour, so Start stays the bar's one fill;
    disabled, both grey alike."""
    C.set_theme(theme)
    live = screens(LiveSessionScreen)
    pill, start = live.controls.duration.button, live.controls.start
    try:
        with on_window(live):  # as the app shows it: a theme change reaches a screen as it is attached
            assert pill.tonal and list(pill.bg_color)[:3] == pytest.approx(list(start.bg_color)[:3])
            pill.disabled = start.disabled = True
            _pump()
            assert list(pill._label.color) == pytest.approx(list(start._label.color))
    finally:
        pill.disabled = start.disabled = False


@pytest.mark.parametrize("theme", list(THEMES))
@pytest.mark.parametrize("role", ["PRIMARY", "DANGER", "ACCENT"])
def test_a_tonal_buttons_text_reads_on_its_tint_pressed_or_not(theme, role):
    """Its text is in its fill's colour (a row's pencil and bin, a profile's X): on that colour's tint over a card or
    the screen, the text reaches the body text's floor."""
    C.set_theme(theme)
    color = getattr(C, role)
    btn = StyledButton(text="Delete", tonal=True, bg_color=color, text_color=color)
    for state in ("normal", "down"):
        btn.state = state
        fill = next(i for i in btn.canvas.before.children if type(i).__name__ in ("Color", "ThemedColor"))
        for surface in (C.BG_CARD, C.BG):
            tint = [c * fill.a + s * (1 - fill.a) for c, s in zip(fill.rgb, surface[:3], strict=True)]
            assert _contrast(btn._label.color, tint) >= TEXT_FLOOR - 0.01, (state, surface)


def test_a_button_is_drawn_40_dp_tall_in_its_touch_box_and_a_tonal_one_deepens_pressed():
    """Rule 3 of ui-design.md: a 48 dp box to touch, a 40 dp shape to see; a row across the screen fills its box. A
    tonal button's tint is 12 % of its colour at rest and 22 % pressed."""
    from kivy.graphics import RoundedRectangle

    from app.ui.theme import S

    def drawn(btn) -> tuple:
        rect = next(i for i in btn.canvas.before.children if isinstance(i, RoundedRectangle))
        return tuple(rect.pos), tuple(rect.size)

    width = dp(100)
    assert drawn(StyledButton(text="Save", size_hint_x=None, width=width, pos=(0, 0))) == (
        (0, dp(4)), (width, S.TOUCH - dp(8)))
    assert drawn(StyledButton(text="Device", fills_box=True, size_hint_x=None, width=width, pos=(0, 0))) == (
        (0, 0), (width, S.TOUCH))
    tonal = StyledButton(text="Delete", tonal=True, bg_color=C.DANGER, text_color=C.DANGER)
    alphas = []
    for state in ("normal", "down"):
        tonal.state = state
        alphas.append(next(i for i in tonal.canvas.before.children if type(i).__name__ in ("Color", "ThemedColor")).a)
    assert alphas == pytest.approx([0.12, 0.22])


def test_the_file_choosers_size_column_is_as_wide_as_its_text(tmp_path):
    """Kivy's fixed 100 px wrapped "14 MB" at the phone's density."""
    from app.ui.theme import S, text_width
    from app.ui.widgets.popups import ThemedFileChooser

    with open(tmp_path / "meditation.db", "wb") as backup:
        backup.truncate(14 * 1024 * 1024)
    chooser = ThemedFileChooser(path=str(tmp_path), filters=["*.db"], size_hint=(None, None), size=(600, 400))
    Window.add_widget(chooser)
    try:
        _pump()
        node = next(n for n in chooser.walk(restrict=True) if getattr(n, "path", "").endswith("meditation.db"))
        size = next(w for w in node.walk(restrict=True) if isinstance(w, Label) and w.size_hint_x is None)
        assert size.text == "14 MB"
        assert size.width == pytest.approx(text_width(size.text, size.font_size, font_name=size.font_name) + S.GAP)
    finally:
        Window.remove_widget(chooser)


def test_a_text_field_is_flat_inside_an_edge_that_marks_the_focus():
    """Its fill is within 1.1:1 of every surface: the edge, 1 dp in the muted text colour, shows where it is, and 2 dp
    in the primary colour that it takes the typing."""
    from app.ui.theme import S, ThemedTextInput

    field = ThemedTextInput()
    assert (field.background_normal, field.background_active) == ("", "")
    assert list(field.padding) == [S.GAP, S.GAP + dp(4)] * 2  # the text S.GAP inside the fill painted 4 dp in

    def edge() -> tuple:
        colour = next(i for i in field._edge.children if isinstance(i, ThemedColor))
        line = next(i for i in field._edge.children if type(i).__name__ == "Line")
        return colour.role, line.width

    assert edge() == ("TEXT_MUTED", dp(1) / 2)  # 1 dp: a Line's stroke is twice its width
    Window.add_widget(field)
    try:
        field.focus = True
        assert edge() == ("PRIMARY", dp(2) / 2)
        field.focus = False
        assert edge() == ("TEXT_MUTED", dp(1) / 2)
    finally:
        Window.remove_widget(field)


def _level_sides(points: list[float]) -> bool:
    """Whether an outline's four sides, from each corner's last point to the next one's first, are exactly level."""
    from app.ui.theme import _ARC_STEPS

    xy = list(zip(points[::2], points[1::2], strict=True))
    per_corner = _ARC_STEPS + 1
    if len(xy) != 4 * per_corner:
        return False
    ends = [(xy[k * per_corner + _ARC_STEPS], xy[((k + 1) % 4) * per_corner]) for k in range(4)]
    return all(abs(b[0] - a[0]) < 1e-9 or abs(b[1] - a[1]) < 1e-9 for a, b in ends)


def test_an_outlines_straight_sides_are_exactly_level_and_its_corners_round():
    """Kivy's own rounded_rectangle left a side 0.015 px out of level on a phone, which shaded the edge in two tones."""
    from app.ui.theme import rounded_outline

    x, y, w, h, r = 45.0, 1000.0, 990.0, 110.16, 8.0
    points = rounded_outline(x, y, w, h, r)
    assert _level_sides(points)
    xy = list(zip(points[::2], points[1::2], strict=True))
    assert {round(py, 6) for _px, py in xy if x + r <= _px <= x + w - r} == {round(y + h, 6), round(y, 6)}
    corners = ((x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r), (x + w - r, y + r))
    assert all(any(math.hypot(px - cx, py - cy) == pytest.approx(r) for cx, cy in corners) for px, py in xy)
    assert rounded_outline(x, y, 0, h, r) == rounded_outline(x, y, w, -5, r) == []  # no area, no stroke
    sources = list((pathlib.Path(__file__).resolve().parents[1] / "app").rglob("*.py"))
    assert len(sources) > 100
    drawn_by_kivy = [str(f) for f in sources if re.search(r"rounded_rectangle\s*=", f.read_text())]
    assert not drawn_by_kivy, f"draw an outline through theme.outline: {drawn_by_kivy}"


def test_every_outline_is_a_closed_level_stroke_of_the_width_it_asks_for():
    """The text field's edge, the modal panel's border (after a resize too), the switch and the press ring."""
    from kivy.graphics import Line

    from app.ui.theme import S, ThemedTextInput
    from app.ui.widgets.check_box import ThemedCheckBox
    from app.ui.widgets.popups import paint_panel

    def lines(canvas) -> list:
        found = []
        for instruction in canvas.children:
            if isinstance(instruction, Line):
                found.append(instruction)
            elif hasattr(instruction, "children"):
                found += lines(instruction)
        return found

    field = ThemedTextInput(size=(dp(200), S.TOUCH))
    panel = Widget(size=(dp(300), dp(200)))
    paint_panel(panel)
    panel.size = (dp(320), dp(240))
    switch = ThemedCheckBox(size=(dp(52), S.TOUCH))
    switch.active = False
    pressed = StyledButton(text="Save", size=(dp(120), S.TOUCH))
    pressed._ring_alpha = 1.0
    pressed._redraw()
    def drawn_by(widget) -> list:
        return lines(widget.canvas.before) + lines(widget.canvas) + lines(widget.canvas.after)

    drawn = {"edge": drawn_by(field), "panel": drawn_by(panel), "switch": drawn_by(switch), "ring": drawn_by(pressed)}
    for where, found in drawn.items():
        assert found, where
        for line in found:
            assert line.close and line.force_custom_drawing_method, where
            assert _level_sides(list(line.points)), where


@pytest.mark.parametrize(("focus", "rows"), [(False, 1), (True, 2)])
def test_a_text_fields_edge_is_drawn_1_dp_and_2_dp_focused_at_this_density(focus, rows):
    """At 1 px per dp the focused edge asks for width 1.0, which Kivy draws as a 1 px line unless told otherwise."""
    assert dp(1) == 1  # the test runner's density: the case that hid the focused edge's second pixel
    holder = FloatLayout(size_hint=(None, None), size=(260, 100), pos=(0, 0))
    field = ThemedTextInput(size_hint=(None, None), size=(200, 48), pos=(20.25, 20.25))  # off the pixel grid's ties
    holder.add_widget(field)
    Window.add_widget(holder)
    try:
        field.focus = focus
        _pump()
        texture = holder.export_as_image().texture
        width, pixels = texture.width, texture.pixels  # RGBA rows, the top one first: its painted bottom at 75.75
        edge = [round(255 * v) for v in (C.PRIMARY if focus else C.TEXT_MUTED)[:3]]

        def edge_coloured(y: int) -> bool:
            start = 4 * (y * width + 120)
            return sum(abs(a - b) for a, b in zip(pixels[start:start + 3], edge, strict=True)) < 30

        assert sum(edge_coloured(y) for y in range(70, 90)) == rows
    finally:
        field.focus = False
        Window.remove_widget(holder)



def test_a_text_field_is_painted_as_tall_as_a_button_beside_it():
    """A row's controls share their painted top and bottom: a field's fill and edge, 40 dp in its 48 dp box."""
    box = {"size_hint": (None, None), "size": (dp(200), dp(48)), "pos": (dp(10), dp(30))}
    field, button = ThemedTextInput(**box), StyledButton(text="Go", **box)
    painted = button.painted()
    assert painted[3] == dp(40)
    assert (*field._fill.pos, *field._fill.size) == pytest.approx(painted)
    edge = next(i for i in field._edge.children if isinstance(i, Line))
    assert (min(edge.points[1::2]), max(edge.points[1::2])) == pytest.approx((painted[1], painted[1] + painted[3]))


def test_only_a_box_at_the_touch_floor_or_taller_is_painted_inside_its_margins():
    """A control holds the floor, but a box under it (its minimum taken off) is painted whole, never inverted."""
    assert [painted_inset(h) for h in (dp(6), S.TOUCH - 1, S.TOUCH, dp(64))] == [0, 0, dp(4), dp(4)]


def test_a_modal_panel_is_as_tall_as_what_it_holds():
    """The end card and the loading overlay take their content's height as it grows: Kivy's 100 px default cut or
    padded them."""
    panel = ModalPanel(title="Saved")
    panel.add_widget(Widget(size_hint_y=None, height=dp(300)))
    settle()
    first = panel.height
    assert first == panel.minimum_height > dp(300)
    panel.add_widget(Widget(size_hint_y=None, height=dp(50)))
    settle()
    assert panel.height == panel.minimum_height >= first + dp(50)


def test_a_text_fields_fill_shows_no_other_widgets_texture():
    """A shape put in a canvas without its texture binding draws with the last texture bound: a button's text drawn
    before the field showed inside its fill."""
    start = C._name
    C.set_theme("Light Green")  # its field fill stands apart from the surface
    holder = FloatLayout(size_hint=(None, None), size=(300, 100), pos=(0, 0))
    holder.add_widget(StyledButton(text="Shamatha", size_hint=(None, None), size=(120, 48), pos=(0, 20)))
    holder.add_widget(ThemedTextInput(size_hint=(None, None), size=(150, 48), pos=(140, 20)))
    Window.add_widget(holder)
    try:
        _pump()
        texture = holder.export_as_image().texture
        width, pixels = texture.width, texture.pixels  # RGBA rows, the top one first: the fill from row 36 to 76
        fill = [round(255 * v) for v in C.BG_INPUT[:3]]

        def filled(rows: range) -> list[bool]:
            return [sum(abs(pixels[4 * (y * width + x) + c] - fill[c]) for c in range(3)) < 6
                    for y in rows for x in range(150, 280)]

        assert all(filled(range(40, 72)))
        assert not any(filled(range(32, 35))) and not any(filled(range(78, 80)))  # its box past the painted fill
    finally:
        Window.remove_widget(holder)
        C.set_theme(start)

def test_a_list_popup_is_as_tall_as_its_rows_capped():
    from app.ui.theme import S
    from app.ui.widgets.popups import POPUP_MAX_HEIGHT
    rows = [ThemedLabel(text="tall", size_hint_y=None, height=dp(100)), StyledButton(text="a"),
            StyledButton(text="b", height=dp(30)), ThemedLabel(text="none", size_hint_y=None, height=0)]
    footer = StyledButton(text="Close")
    popup = make_scroll_popup("List", rows, footer=footer)
    assert rows[3].height == S.TOUCH  # a row that brings no height
    assert rows[2].height == S.TOUCH  # a control under the touch floor is raised to it
    assert popup.height == pytest.approx(dp(100) + rows[1].height + S.TOUCH + S.TOUCH + footer.height + 5 * S.GAP_SM
                                         + dp(90))
    tall = make_scroll_popup("List", [StyledButton(text=str(i)) for i in range(40)])
    assert tall.height == pytest.approx(Window.height * POPUP_MAX_HEIGHT)  # the list scrolls


def test_a_popup_without_a_height_is_as_tall_as_its_content_capped():
    content = BoxLayout(orientation="vertical", size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    content.add_widget(ThemedLabel(text="Welcome", size_hint_y=None, height=dp(48)))
    popup = ThemedPopup(title="Select Profile", content=content, size_hint=(0.9, None))
    popup.open()
    _pump()
    try:
        short = popup.height
        assert dp(48) < short < Window.height * 0.5  # no empty half-screen panel
        for _ in range(40):
            content.add_widget(ThemedLabel(text="row", size_hint_y=None, height=dp(48)))
        _pump()
        assert popup.height == pytest.approx(Window.height * 0.85)  # grows with it, capped
    finally:
        popup.dismiss()
        _pump()


_NEUTRAL = ("BG", "BG_CARD", "BG_INPUT", "BG_DARK")


def _accent_buttons_with_unreadable_text(root) -> list[str]:
    """Enabled filled buttons on a non-neutral fill whose glyph is not the more readable of the two (AUTO)."""
    neutral = {tuple(round(x, 3) for x in getattr(C, r)[:3]) for r in _NEUTRAL}
    bad = []
    for w in root.walk(restrict=True):
        if not isinstance(w, StyledButton) or w.disabled or w.tonal or w.bg_color[3] == 0:
            continue
        fill = w._get_bg()
        if tuple(round(x, 3) for x in fill[:3]) in neutral:
            continue
        if _contrast(w.text_color, fill) < _auto_glyph_contrast(fill) - 0.01:
            bad.append(f"{w.text or w.icon!r} {_contrast(w.text_color, fill):.1f}:1")
    return bad


@pytest.mark.parametrize("theme", list(THEMES))
def test_no_screen_draws_a_fixed_glyph_colour_on_an_accent_fill(theme, screens):
    C.set_theme(theme)
    live, hist, diary, sett = (screens(LiveSessionScreen), screens(HistoryScreen), screens(DiaryScreen),
                               screens(SettingsScreen))
    bad = []
    with on_window(live, hist, diary, sett):
        live.graphs.show_view("raw")
        live.graphs.show_view("metrics")
        hist.chart_area.set_view_mode("bars")
        diary.graphs.show_tab("raw")
        sett.timer.editor.show([{"minutes": 10, "target": 50, "formula": "shamatha_score"}], "")
        sett.timer.show_mode("program")
        for sec in sections(sett):
            sec.open()
            bad += _accent_buttons_with_unreadable_text(sett)
        sett.timer.show_mode("simple")
        for root in (live, hist, diary, sett):
            bad += _accent_buttons_with_unreadable_text(root)
    assert not sorted(set(bad)), sorted(set(bad))


def test_a_selected_file_stays_readable(tmp_path):
    for name in ("a.db", "b.db"):
        (tmp_path / name).write_bytes(b"x")
    from kivy.tests.common import UnitTestTouch

    from app.ui.widgets.popups import ThemedFileChooser
    for theme in THEMES:
        C.set_theme(theme)
        chooser = ThemedFileChooser(path=str(tmp_path), filters=["*.db"], size_hint=(None, None), size=(600, 400))
        Window.add_widget(chooser)
        try:
            _pump()
            node = next(n for n in chooser.walk(restrict=True) if getattr(n, "path", "").endswith("a.db"))
            x, y = node.to_window(*node.center)
            touch = UnitTestTouch(x, y)
            touch.touch_down()
            touch.touch_up()
            _pump()
            assert node.is_selected
            tint = node.color_selected
            behind = [tint[i] * tint[3] + C.BG[i] * (1 - tint[3]) for i in range(3)] + [1]
            label = next(w for w in node.walk(restrict=True) if isinstance(w, Label) and w.text == "a.db")
            assert _contrast(label.color, behind) >= 4.5, theme
        finally:
            Window.remove_widget(chooser)


@pytest.mark.parametrize(("fatal", "close"), [(False, "Close"), (True, "Dismiss & Exit")])
def test_the_diagnostic_dialogs_copy_and_dismiss_work_while_only_it_holds_itself(monkeypatch, fatal, close):
    from kivy.core.clipboard import Clipboard

    from app.crash_handler import _STATE, CrashDialog
    copied, app = [], MagicMock()
    monkeypatch.setattr(Clipboard, "copy", copied.append)
    _STATE["in_dialog"] = True  # as the report that opened it set it
    CrashDialog.show("report body", app=app, fatal=fatal)
    popup = CrashDialog._shown.popup
    _pump()
    buttons = {w.text: w for w in popup.content.walk() if isinstance(w, StyledButton)}
    dismissed = []
    popup.bind(on_dismiss=lambda *_a: dismissed.append(True))
    gc.collect()  # the buttons hold its handlers weakly
    buttons["Copied"].dispatch("on_release")
    buttons[close].dispatch("on_release")
    _pump()
    assert copied == ["report body", "report body"]  # at the open, then by Copy
    assert dismissed and not _STATE["in_dialog"] and CrashDialog._shown is None
    assert app.stop.called is fatal  # only a fatal one stops the app
    assert popup.title == ("Unexpected error" if fatal else "Diagnostic report")  # no title given


def test_the_diagnostic_dialog_falls_back_to_plain_widgets_if_the_themed_one_fails(monkeypatch):
    import app.ui.widgets.popups as popups
    from app.crash_handler import _STATE, CrashDialog

    def broken(*_a, **_k):
        raise RuntimeError("theme broke")

    monkeypatch.setattr(popups, "ThemedPopup", broken)
    CrashDialog.show("report body", app=None, fatal=False, title="Diagnostic report")
    popup = CrashDialog._shown.popup
    _pump()
    try:
        assert isinstance(popup, Popup) and popup.title == "Diagnostic report"
        assert popup.get_root_window() is not None  # it is open
    finally:
        popup.dismiss()
        _pump()
        _STATE["in_dialog"] = False
        CrashDialog._shown = None


def test_the_session_end_card_scrolls_rather_than_clipping_on_a_short_screen():
    from kivy.uix.scrollview import ScrollView

    screen = LiveSessionScreen()
    Window.add_widget(screen)
    try:
        screen.end_card.show(1, {"duration": 600})
        screen.end_card.size_hint_y = None
        screen.end_card.height = dp(280)  # a landscape phone minus the bottom nav, and less
        _pump()
        scroll = next(w for w in screen.end_card.walk(restrict=True) if isinstance(w, ScrollView))
        pad = screen.end_card.padding
        assert scroll.height <= dp(280) - pad[1] - pad[3] + 0.5
        panel = next(w for w in scroll.walk(restrict=True) if isinstance(w, ModalPanel))
        assert screen.end_card.ok_btn in list(panel.walk(restrict=True))  # reachable by scrolling, not cut off
        screen.end_card.height = Window.height
        _pump()
        assert scroll.height == pytest.approx(panel.height)  # room enough: no scrolling, the whole card
    finally:
        screen.end_card.hide()
        Window.remove_widget(screen)


def test_the_connection_card_has_no_blank_slot_for_a_hidden_retry():
    screen = LiveSessionScreen()
    Window.add_widget(screen)
    try:
        screen.connect_overlay.show("Connecting…")
        _pump()
        assert screen.connect_overlay.retry_btn.parent is None  # detached, not an invisible 44 dp slot
        screen.connect_overlay.show_retry("Connection failed")
        _pump()
        assert screen.connect_overlay.retry_btn.get_root_window() is not None
        screen.connect_overlay.show("Connecting…")
        _pump()
        assert screen.connect_overlay.retry_btn.parent is None
    finally:
        screen.connect_overlay.hide()
        Window.remove_widget(screen)


def test_the_in_screen_modals_block_taps_on_the_screen_behind():
    from kivy.tests.common import UnitTestTouch

    screen = LiveSessionScreen()
    Window.add_widget(screen)
    hits = []
    screen.controls.start.bind(on_release=lambda *_a: hits.append("start"))
    try:
        for show, hide in ((lambda: screen.end_card.show(1, {"duration": 60}), screen.end_card.hide),
                           (lambda: screen.connect_overlay.show("Connecting…"), screen.connect_overlay.hide)):
            show()
            _pump()
            x, y = screen.controls.start.to_window(*screen.controls.start.center)
            t = UnitTestTouch(x, y)
            t.touch_down()
            t.touch_up()
            _pump()
            assert hits == [], "a tap on the dim area reached Start"
            hide()
            _pump()
    finally:
        Window.remove_widget(screen)


def test_the_connection_cards_buttons_take_taps_while_it_shows_and_none_once_hidden():
    from kivy.tests.common import UnitTestTouch

    screen = LiveSessionScreen()
    Window.add_widget(screen)
    card, hits = screen.connect_overlay, []
    card.cancel_btn.bind(on_release=lambda *_a: hits.append("cancel"))
    card.retry_btn.bind(on_release=lambda *_a: hits.append("retry"))

    def tap(at: tuple[float, float]) -> None:
        t = UnitTestTouch(*at)
        t.touch_down()
        t.touch_up()
        _pump()

    try:
        card.show("Connecting…")
        _pump()
        tap(card.cancel_btn.to_window(*card.cancel_btn.center))
        card.show_retry("Connection failed")
        _pump()
        cancel_at = card.cancel_btn.to_window(*card.cancel_btn.center)
        retry_at = card.retry_btn.to_window(*card.retry_btn.center)
        tap(retry_at)
        assert hits == ["cancel", "retry"]
        card.hide()
        _pump()
        tap(cancel_at)
        tap(retry_at)
        assert hits == ["cancel", "retry"]
    finally:
        card.hide()
        Window.remove_widget(screen)


def test_a_popup_given_no_size_keeps_kivys_full_size():
    content = ModalPanel()
    popup = ThemedPopup(title="x", content=content)
    assert tuple(popup.size_hint) == (1, 1) and popup._fitted is None


@pytest.mark.parametrize("theme", list(THEMES))
def test_the_export_result_message_is_readable(theme, screens):
    C.set_theme(theme)
    screen = screens(DiaryScreen)
    for success in (True, False):
        popup = show_export_result("Saved to /tmp/session_1.csv" if success else "Export error:\nno space",
                                   success=success)
        _pump()
        try:
            assert not unreadable_text(popup, {_frame(popup)}), unreadable_text(popup, {_frame(popup)})
        finally:
            popup.dismiss()
            _pump()


@pytest.mark.parametrize("theme", list(THEMES))
def test_the_marker_hotkey_capture_state_is_readable(theme, screens):
    C.set_theme(theme)
    s = screens(SettingsScreen)
    btn = s.display._marker_hotkey_btn
    s.display._on_marker_hotkey_pressed()
    try:
        assert _contrast(btn.text_color, btn.bg_color) == pytest.approx(_auto_glyph_contrast(btn.bg_color))
    finally:
        s.display._on_hotkey_capture(Window, 109, 0, "m", [])
    assert tuple(btn.text_color) == tuple(C.PRIMARY)  # back to its resting colour


def test_the_session_end_card_opens_at_its_top():
    screen = LiveSessionScreen()
    Window.add_widget(screen)
    try:
        screen.end_card.show(1, {"duration": 600})
        screen.end_card.size_hint_y = None
        screen.end_card.height = dp(280)
        _pump()
        screen.end_card._scroll.scroll_y = 0  # the user scrolled down to OK
        screen.end_card.hide()
        screen.end_card.show(2, {"duration": 60})
        _pump()
        assert screen.end_card._scroll.scroll_y == 1
    finally:
        screen.end_card.hide()
        Window.remove_widget(screen)


def test_a_hidden_scrim_takes_no_taps():
    from kivy.tests.common import UnitTestTouch

    from app.ui.widgets.popups import ModalScrim
    scrim = ModalScrim(size_hint=(None, None), size=(0, 0), pos=(0, 0))
    assert not scrim.on_touch_down(UnitTestTouch(0, 0))


def test_app_code_builds_popups_and_file_choosers_only_through_theme():
    # A plain Kivy Popup is the always-dark chrome; a plain FileChooserListView draws white names.
    app_dir = pathlib.Path(__file__).resolve().parent.parent / "app"
    plain = []
    for path in sorted(app_dir.rglob("*.py")):
        if path.relative_to(app_dir).as_posix() == "ui/widgets/popups.py":  # where the themed ones are built
            continue
        source = path.read_text()
        lines = source.splitlines()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module in ("kivy.uix.popup", "kivy.uix.filechooser"):
                if "# plain-ok:" in lines[node.lineno - 1]:  # a deliberate, reasoned exception
                    continue
                plain.append(f"{path.relative_to(app_dir)}:{node.lineno} imports from {node.module}")
    assert not plain, "use ThemedPopup / ThemedFileChooser from app.ui.widgets.popups: " + "; ".join(plain)
