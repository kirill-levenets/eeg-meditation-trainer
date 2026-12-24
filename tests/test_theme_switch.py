"""A runtime theme switch repaints everything, what is on the window at once and the rest as it is next shown: no widget
or canvas keeps a colour from the old palette (#38)."""

import ast
import gc
import pathlib
import weakref
from contextlib import ExitStack

import pytest
from kivy.base import EventLoop
from kivy.graphics import Canvas, Color, InstructionGroup, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.detail_sections.graphs import detail_graph_data
from app.ui.theme import (
    THEMES,
    C,
    Card,
    CenteredTextInput,
    Divider,
    F,
    FontSize,
    ThemedColor,
    ThemedLabel,
    ThemedTextInput,
)
from app.ui.widgets.band_totals import BandTotalsView
from app.ui.widgets.bottom_nav import BottomNav
from app.ui.widgets.rows import PresetRow
from app.ui.widgets.styled_button import BARE, StyledButton
from tests import _app
from tests._app import drop_dead_widgets
from tests._shared_screens import SharedScreens, sections

PAIRS = [("Light Cream", "Dark Blue"), ("Dark Blue", "Light Cream"), ("Dark Green", "Light Green")]


@pytest.fixture(autouse=True)
def _restore_theme():
    saved = C.theme_name
    yield
    C.set_theme(saved)


def _pump(n: int = 6) -> None:
    for _ in range(n):
        EventLoop.idle()


def _rgb(value) -> tuple | None:
    try:
        if len(value) in (3, 4) and all(isinstance(x, (int, float)) for x in value):
            return tuple(round(float(x), 3) for x in value[:3])
    except TypeError:
        pass
    return None


def _stale_rgbs(old: str, new: str) -> dict:
    """rgb -> roles, for old-palette colours the switch changes (a value the new palette also uses can't be told apart)."""
    new_rgbs = {_rgb(v) for v in THEMES[new].values()}
    stale: dict = {}
    for role, value in THEMES[old].items():
        rgb = _rgb(value)
        if rgb != _rgb(THEMES[new][role]) and rgb not in new_rgbs:
            stale.setdefault(rgb, []).append(role)
    return stale


def _own_instructions(group):
    """The widget's own canvas instructions (before/after included), not its children's canvases."""
    for instr in getattr(group, "children", []):
        if isinstance(instr, Canvas):
            continue
        yield instr
        if isinstance(instr, InstructionGroup):
            yield from _own_instructions(instr)


def _describe(w: Widget) -> str:
    text = getattr(w, "text", "")
    return f"{type(w).__name__}({text[:24]!r})" if isinstance(text, str) and text else type(w).__name__


def stale_colours(root: Widget, old: str, new: str) -> list[str]:
    """Every colour property or canvas Color under root still holding a colour the switch from old to new changed."""
    stale = _stale_rgbs(old, new)
    found = []
    for w in root.walk():
        for name in w.properties():
            if "color" in name or name == "bg_pressed":
                rgb = _rgb(getattr(w, name))
                if rgb in stale:
                    found.append(f"{_describe(w)}.{name} = old {'/'.join(stale[rgb])}")
        for instr in _own_instructions(w.canvas):
            if isinstance(instr, Color) and _rgb(instr.rgba) in stale:
                found.append(f"{_describe(w)} canvas Color = old {'/'.join(stale[_rgb(instr.rgba)])}")
    return found


def _assert_repainted(root: Widget, old: str, new: str, state: str) -> None:
    _pump()
    found = stale_colours(root, old, new)
    assert not found, f"{old} -> {new}, {state}: {len(found)} stale: " + "; ".join(sorted(set(found))[:25])


@pytest.fixture
def on_window():
    """put(widget): the widget on the window (`tests._app.on_window`), no frame run, until the test ends. A switch
    repaints what is on the window at once; a widget off it waits until it is attached."""
    with ExitStack() as stack:

        def put(widget: Widget) -> Widget:
            stack.enter_context(_app.on_window(widget))
            return widget

        yield put


@pytest.fixture(scope="module")
def screens():
    """This module's SharedScreens, released with it."""
    return SharedScreens()


@pytest.fixture(scope="module", autouse=True)
def _no_dead_widgets():
    """A switch repaints every themed widget alive, so earlier modules' dead ones are freed first."""
    drop_dead_widgets()


# ---- the mechanism ----


def test_a_palette_colour_carries_its_role_and_list_makes_a_fixed_copy():
    C.set_theme("Dark Blue")
    assert C.BG_CARD == THEMES["Dark Blue"]["BG_CARD"]
    assert C.BG_CARD.role == "BG_CARD"
    assert not hasattr(list(C.BG_CARD), "role")


@pytest.mark.parametrize("make, prop, role", [
    (lambda: Card(bg_color=C.BG_CARD), "bg_color", "BG_CARD"),
    (lambda: Card(), "bg_color", "BG_CARD"),
    (lambda: Divider(), "color", "BORDER"),
    (lambda: ThemedLabel(text="l", color=C.TEXT_SECONDARY), "color", "TEXT_SECONDARY"),
    (lambda: ThemedTextInput(background_color=C.BG_INPUT), "background_color", "BG_INPUT"),
    (lambda: CenteredTextInput(foreground_color=C.TEXT), "foreground_color", "TEXT"),
    (lambda: StyledButton(text="b", bg_color=C.BG_CARD), "bg_color", "BG_CARD"),
    (lambda: StyledButton(text="b"), "bg_color", "PRIMARY"),
    (lambda: StyledButton(text="b", bg_color=C.BG_CARD, text_color=C.TEXT_MUTED), "text_color", "TEXT_MUTED"),
])
def test_a_widget_given_a_palette_colour_follows_the_switch(make, prop, role, on_window):
    C.set_theme("Light Cream")
    w = on_window(make())
    assert _rgb(getattr(w, prop)) == _rgb(THEMES["Light Cream"][role])
    C.set_theme("Dark Blue")
    assert _rgb(getattr(w, prop)) == _rgb(THEMES["Dark Blue"][role])


def test_a_literal_colour_stays_and_replacing_a_role_with_a_literal_drops_the_role(on_window):
    C.set_theme("Light Cream")
    fixed = on_window(ThemedLabel(text="x", color=(0.9, 0.1, 0.1, 1)))
    later = on_window(ThemedLabel(text="y", color=C.TEXT))
    later.color = (0.2, 0.7, 0.2, 1)
    C.set_theme("Dark Blue")
    assert list(fixed.color) == [0.9, 0.1, 0.1, 1]
    assert list(later.color) == [0.2, 0.7, 0.2, 1]


def test_a_palette_colour_kept_from_before_a_switch_paints_the_current_palette():
    C.set_theme("Light Cream")
    kept = C.ACCENT  # e.g. a widget's stored "selected" colour, assigned on a later tap
    C.set_theme("Dark Blue")
    w = Card(bg_color=kept)
    assert _rgb(w.bg_color) == _rgb(THEMES["Dark Blue"]["ACCENT"])


def test_preset_row_buttons_follow_the_switch_selected_or_not(on_window):
    C.set_theme("Light Cream")
    row = on_window(PresetRow(values=[1, 2]))
    row.set_selected(1)
    C.set_theme("Dark Blue")
    row.set_selected(2)
    assert _rgb(row._buttons[1].bg_color) == _rgb(THEMES["Dark Blue"]["BG_CARD"])
    assert _rgb(row._buttons[2].bg_color) == _rgb(THEMES["Dark Blue"]["ACCENT"])
    assert _rgb(row._buttons[1].text_color) == _rgb(THEMES["Dark Blue"]["TEXT_MUTED"])


def test_a_button_still_follows_the_switch_after_its_saved_flash(on_window):
    C.set_theme("Light Cream")
    btn = on_window(StyledButton(text="Save", bg_color=C.ACCENT))
    btn.flash_confirm("Saved", confirm_color=C.SHAMATHA)
    btn._end_confirm()
    C.set_theme("Dark Blue")
    assert _rgb(btn.bg_color) == _rgb(THEMES["Dark Blue"]["ACCENT"])


def test_an_auto_button_given_a_palette_text_colour_keeps_it_across_a_switch(on_window):
    C.set_theme("Dark Blue")
    btn = on_window(StyledButton(text="Metrics", bg_color=C.BG_CARD))  # AUTO glyph colour
    btn.text_color = C.TEXT_SECONDARY  # e.g. the inactive view toggle
    C.set_theme("Light Cream")
    assert _rgb(btn.text_color) == _rgb(THEMES["Light Cream"]["TEXT_SECONDARY"])
    assert _rgb(btn._label.color) == _rgb(THEMES["Light Cream"]["TEXT_SECONDARY"])


def test_a_button_with_a_fixed_fill_still_repaints_its_disabled_fill(on_window):
    C.set_theme("Light Cream")
    btn = on_window(StyledButton(text="x", bg_color=(0.5, 0.5, 0.5, 1), disabled=True))  # disabled fill is C.BG_CARD
    C.set_theme("Dark Blue")
    assert not stale_colours(btn, "Light Cream", "Dark Blue")


def test_a_graph_draws_a_series_colour_read_before_the_switch_in_the_current_palette():
    # Series colour dicts are module constants, read once at import in the default palette.
    from app.ui.graph_kinds import GraphKind
    from app.ui.raw_eeg_screen import ScrollableGraphWidget
    C.set_theme("Dark Blue")
    colors = {"warm": C.WARM}
    C.set_theme("Light Cream")
    g = ScrollableGraphWidget(GraphKind(colors=colors, scales={"warm": 100}), size=(400, 300), size_hint=(None, None))
    for i in range(5):
        g.add_point({"warm": 10.0 * i})
    g._redraw()
    want = _rgb(THEMES["Light Cream"]["WARM"])
    assert _rgb(g.series_color("warm")) == want
    assert want in {_rgb(i.rgba) for i in _own_instructions(g.canvas) if isinstance(i, Color)}
    assert _rgb(THEMES["Dark Blue"]["WARM"]) not in {_rgb(i.rgba) for i in _own_instructions(g.canvas)
                                                     if isinstance(i, Color)}


def test_a_canvas_colour_follows_the_switch_and_keeps_its_alpha():
    C.set_theme("Light Cream")
    w = Widget()
    with w.canvas.before:
        bg = ThemedColor(C.BG)
        overlay = ThemedColor(C.BG, alpha=0.4)
    C.set_theme("Dark Blue")
    assert _rgb(bg.rgba) == _rgb(THEMES["Dark Blue"]["BG"])
    assert _rgb(overlay.rgba) == _rgb(THEMES["Dark Blue"]["BG"])
    assert overlay.a == pytest.approx(0.4)


def test_applying_the_active_theme_again_repaints_nothing():
    # Every profile activation applies the profile's stored theme, usually the one already showing.
    calls = []

    class Spy:
        def fire(self):
            calls.append(C.theme_name)

    C.set_theme("Light Cream")
    spy = Spy()
    C.add_listener(spy.fire)
    C.set_theme("Light Cream")
    assert calls == []
    C.set_theme("Dark Blue")
    assert calls == ["Dark Blue"]


def test_theme_listeners_do_not_keep_widgets_alive():
    btn = StyledButton(text="gone")
    ref = weakref.ref(btn)
    del btn
    gc.collect()
    assert ref() is None


def test_a_plain_function_listener_is_registered_once_and_any_callable_is_accepted():
    calls = []

    def on_switch():
        calls.append(C.theme_name)

    C.set_theme("Dark Blue")
    C.add_listener(on_switch)
    C.add_listener(on_switch)
    C.add_listener("abc".upper)  # a builtin bound method can't be weakly referenced
    try:
        C.set_theme("Light Cream")
    finally:
        C._listeners.pop(on_switch, None)
        C._listeners.pop("abc".upper, None)
    assert calls == ["Light Cream"]


def test_dropped_widgets_leave_no_listeners_behind():
    gc.collect()
    before = len(C._listeners)
    for _ in range(50):
        StyledButton(text="row")
    gc.collect()
    assert len(C._listeners) <= before + 1


def test_a_widget_whose_repaint_raises_is_logged_and_the_rest_still_repaint(caplog, on_window):
    def boom(*_a):
        raise RuntimeError("binding broke")

    C.set_theme("Light Cream")
    broken = on_window(ThemedLabel(text="broken", color=C.TEXT))
    broken.bind(color=boom)
    fine = on_window(Card())
    try:
        C.set_theme("Dark Blue")
    finally:
        broken.unbind(color=boom)  # a failed assertion must not leave a widget that breaks every later switch
    assert "binding broke" in caplog.text
    assert _rgb(fine.bg_color) == _rgb(THEMES["Dark Blue"]["BG_CARD"])


def test_a_failing_listener_is_logged_and_the_rest_still_run(caplog):
    calls = []

    class Boom:
        def fire(self):
            raise RuntimeError("listener broke")

    class Ok:
        def fire(self):
            calls.append(C.theme_name)

    boom, ok = Boom(), Ok()
    C.add_listener(boom.fire)
    C.add_listener(ok.fire)
    try:
        C.set_theme("Light Green")
    finally:
        # The log record keeps the failing method (and so Boom) alive; drop it so later switches don't call it.
        for key in [k for k, get in C._listeners.items() if get() == boom.fire]:
            C._listeners.pop(key)
    assert calls == ["Light Green"]
    assert "listener broke" in caplog.text


# ---- off the window ----


class _Redrawn(Widget):
    """A widget that redraws itself on a theme switch and on a text size change, as the band table does."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = []
        C.add_listener(self.redraw)
        F.add_listener(self.redraw)

    def redraw(self):
        self.calls.append((C.theme_name, F.SCALE))


def test_a_widget_off_the_window_takes_the_switch_as_its_tree_is_attached(on_window):
    """Another screen, a folded section or a closed popup is repainted as it is next shown, before that frame."""
    C.set_theme("Light Cream")
    label = ThemedLabel(text="off", color=C.TEXT)
    C.set_theme("Dark Blue")
    assert _rgb(label.color) == _rgb(THEMES["Light Cream"]["TEXT"])
    box = BoxLayout()
    box.add_widget(label)  # into a tree still off the window
    assert _rgb(label.color) == _rgb(THEMES["Light Cream"]["TEXT"])
    on_window(box)
    assert _rgb(label.color) == _rgb(THEMES["Dark Blue"]["TEXT"])


@pytest.mark.parametrize("moves_its_box", [False, True])
def test_a_widget_moved_to_another_tree_off_the_window_takes_the_switch_with_that_tree(on_window, moves_its_box):
    """A row of buttons laid out again between the switch and its showing: the tree they left may never be shown."""
    C.set_theme("Light Cream")
    label, box, left, joined = ThemedLabel(text="off", color=C.TEXT, font_size=F.BODY), BoxLayout(), BoxLayout(), BoxLayout()
    box.add_widget(label)
    left.add_widget(box)
    before = label.font_size
    C.set_theme("Dark Blue")
    try:
        F.set_scale(1.5)
        moved, holder = (box, left) if moves_its_box else (label, box)
        holder.remove_widget(moved)
        page = BoxLayout()
        joined.add_widget(moved)
        page.add_widget(joined)  # what is above it changes too, still off the window
        assert (_rgb(label.color), label.font_size) == (_rgb(THEMES["Light Cream"]["TEXT"]), before)
        on_window(page)
        assert _rgb(label.color) == _rgb(THEMES["Dark Blue"]["TEXT"])
        assert label.font_size == pytest.approx(before * 1.5)
    finally:
        F.set_scale(1.0)


def test_a_switch_renders_no_text_off_the_window(on_window):
    C.set_theme("Light Cream")
    on, off = on_window(ThemedLabel(text="on", color=C.TEXT)), ThemedLabel(text="off", color=C.TEXT)
    _pump()
    renders = []
    for label in (on, off):
        label.bind(texture=lambda w, _t: renders.append(w.text))
    C.set_theme("Dark Blue")
    _pump()
    assert set(renders) == {"on"}
    renders.clear()
    on_window(off)
    _pump()
    assert set(renders) == {"off"}


def test_a_widgets_redraw_waits_until_it_is_on_the_window_and_runs_once_for_a_switch_and_a_size_change(on_window):
    C.set_theme("Light Cream")
    widget = _Redrawn()
    try:
        C.set_theme("Dark Blue")
        F.set_scale(1.25)
        assert widget.calls == []
        on_window(widget)
        assert widget.calls == [("Dark Blue", 1.25)]
        C.set_theme("Light Green")  # on the window: at once
        assert widget.calls[-1] == ("Light Green", 1.25)
    finally:
        F.set_scale(1.0)


def test_a_widget_taken_out_of_its_tree_before_the_tree_is_shown_waits_until_it_is_shown_itself(on_window):
    C.set_theme("Light Cream")
    box = BoxLayout()
    row = ThemedLabel(text="row", color=C.TEXT)
    box.add_widget(row)
    C.set_theme("Dark Blue")
    box.remove_widget(row)  # e.g. a list's row put back in its cache
    on_window(box)
    assert _rgb(row.color) == _rgb(THEMES["Light Cream"]["TEXT"])
    box.add_widget(row)
    assert _rgb(row.color) == _rgb(THEMES["Dark Blue"]["TEXT"])


def test_the_band_table_follows_a_switch_without_being_built_again(on_window):
    C.set_theme("Light Cream")
    view = on_window(BandTotalsView())
    rows = dict(view._range_labels)
    C.set_theme("Dark Blue")
    assert all(view._range_labels[key] is label for key, label in rows.items())
    assert not stale_colours(view, "Light Cream", "Dark Blue")


def _shown_stale(app, old: str, new: str) -> list[str]:
    """What the window shows in the old theme's colours or not at the text size in use."""
    _app.settle()
    sizes = [f"{_describe(w)}.{prop}" for w in app._float_root.walk() for prop, (base, cap) in F._sized.get(w, {}).items()
             if getattr(w, prop) != pytest.approx(float(FontSize(base, cap)))]
    return stale_colours(app._float_root, old, new) + sizes


def test_a_profile_pick_with_another_theme_and_text_size_reaches_each_screen_as_it_is_opened(fresh_app):
    app, me = fresh_app, fresh_app._current_user_id
    first, second = C.theme_name, next(name for name in THEMES if name != C.theme_name)
    other = app._db.create_user("other")
    for key, value in {"use_mock": "True", "theme": second, "text_size": "1.5"}.items():
        app._db.set_user_setting(other, key, value)
    sid = app._db.checkpoint_session(None, {"duration": 2, "threshold_used": 70, "user_id": other,
                                            "session_name": "a sit"}, [{"timestamp": 0.0, "shamatha_score": 60.0}])
    with _app.on_window(app._float_root):
        _app.settle()  # every screen drawn in the first profile's theme and size
        for uid, old, new in ((other, first, second), (me, second, first)):
            app._profiles.on_switch(uid)
            assert (C.theme_name, F.SCALE) == (new, 1.5 if uid == other else 1.0)
            for screen in ("settings", "history", "live_session"):
                app._nav.switch(screen)
                assert not _shown_stale(app, old, new), f"{screen} after the pick of {new}"
        app._profiles.on_switch(other)
        _app.open_detail(app, sid)  # its screen drawn in the first theme and size when built, never shown since
        assert app._diary_screen.get_root_window() is not None and app._diary_screen.session_id == sid
        assert not _shown_stale(app, first, second), "the session detail"


# The modules that build themed widgets out of Kivy's plain Label: the rest of the app takes them from these.
THEMED_LABEL_MODULES = frozenset({"ui/theme.py", "ui/widgets/styled_button.py", "ui/widgets/popups.py"})


def test_app_ui_takes_label_and_textinput_from_theme():
    # A plain Kivy Label/TextInput given C.X keeps that palette's RGBA after a switch.
    app_dir = pathlib.Path(__file__).resolve().parent.parent / "app"
    plain = []
    for path in sorted((app_dir / "ui").rglob("*.py")):
        if path.relative_to(app_dir).as_posix() in THEMED_LABEL_MODULES:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module in ("kivy.uix.label", "kivy.uix.textinput"):
                plain.append(f"{path.relative_to(app_dir)}:{node.lineno} imports from {node.module}")
    assert not plain, "use ThemedLabel / ThemedTextInput from app.ui.theme: " + "; ".join(plain)


# ---- the screens ----


def _history_sessions(n: int) -> list[dict]:
    return [
        {"id": i, "date_time": f"2026-09-{28 - i // 2:02d}T{10 + i % 2}:00:00", "duration": 1800,
         "avg_shamatha": 40 + i, "session_name": f"Session {i}"}
        for i in range(n)
    ]


def _drain_history(h) -> None:
    _pump()  # the list lays out its rows over the next frames


@pytest.mark.parametrize("old, new", PAIRS)
def test_live_session_screen_repaints(old, new, screens):
    from app.ui.live_session import LiveSessionScreen
    C.set_theme(old)
    screen = screens(LiveSessionScreen)
    with _app.on_window(screen):
        _pump()
        C.set_theme(new)
        _assert_repainted(screen, old, new, "idle")
        screen.stats.set_mode("aggregate")
        _assert_repainted(screen, old, new, "stats card in the other mode")
        screen.connect_overlay.show("Connecting...")
        _assert_repainted(screen, old, new, "connection overlay")
        screen.connect_overlay.hide()
        screen.end_card.show(1, {"duration": 60, "avg_shamatha": 50, "avg_meditation": 40})
        _assert_repainted(screen, old, new, "session-end card")
        screen.end_card.hide()
        screen.graphs.show_view("raw")
        _assert_repainted(screen, old, new, "raw view")


@pytest.mark.parametrize("old, new", PAIRS)
def test_history_screen_repaints_in_both_views_and_select_mode(old, new, screens):
    from app.ui.history_screen import HistoryScreen
    C.set_theme(old)
    h = screens(HistoryScreen)
    with _app.on_window(h):
        _pump()
        h.load_sessions(_history_sessions(8))
        _drain_history(h)
        C.set_theme(new)
        _assert_repainted(h, old, new, "calendar")
        h.chart_area.set_view_mode("bars")
        _assert_repainted(h, old, new, "14-day bars")
        h.set_select_mode(True)
        _drain_history(h)
        _assert_repainted(h, old, new, "select mode")


@pytest.mark.parametrize("old, new", PAIRS)
def test_session_detail_repaints(old, new, screens):
    from app.ui.diary_screen import DiaryScreen
    C.set_theme(old)
    screen = screens(DiaryScreen)
    with _app.on_window(screen):
        _pump()
        screen.show_session({"id": 1, "date_time": "2026-09-20T10:00:00", "duration": 600,
                                    "avg_shamatha": 55, "avg_meditation": 45, "session_name": "Morning",
                                    "notes": "calm"})
        data = detail_graph_data([
            {"meditation_score": 50, "shamatha_score": 30 + i, "distraction": 20, "sinking": 10,
             "delta_raw": 300, "theta_raw": 200, "alpha1_raw": 400, "alpha2_raw": 350,
             "beta1_raw": 100, "beta2_raw": 80, "gamma1_raw": 30, "gamma2_raw": 20}
            for i in range(10)
        ], {})
        for section in screen.graphs.fill_order():
            screen.graphs.fill(section, data)
        screen.bands.show_totals({"delta": 3.0, "theta": 2.0, "alpha1": 4.0, "alpha2": 3.5,
                                "beta1": 1.0, "beta2": 0.8, "gamma1": 0.3, "gamma2": 0.2})
        _pump()
        C.set_theme(new)
        _assert_repainted(screen, old, new, "metrics tab")
        for tab in ("raw", "freq"):
            screen.graphs.show_tab(tab)
            _assert_repainted(screen, old, new, f"{tab} tab")


@pytest.mark.parametrize("old, new", PAIRS)
def test_settings_screen_repaints_every_section(old, new, screens):
    from app.ui.settings_screen import SettingsScreen
    C.set_theme(old)
    s = screens(SettingsScreen)
    with _app.on_window(s):
        _pump()
        segments = [{"minutes": 10, "target": 50, "formula": "shamatha_score"},
                    {"minutes": 5, "target": 60, "formula": "meditation_score"}]
        s.timer.editor.show(segments, "Ramp")
        s.timer.editor.show_saved([{"name": "Ramp", "segments": segments}])
        s.timer.show_mode("simple")  # the program editor is built, then detached
        C.set_theme(new)
        _assert_repainted(s, old, new, "sections as built")
        secs = sections(s)
        assert secs
        for sec in secs:
            sec.open()
            _assert_repainted(s, old, new, f"{sec._header.text} open")
        timer = next(sec for sec in secs if sec._header.text.startswith("Timer"))
        timer.open()
        s.timer.show_mode("program")
        _assert_repainted(s, old, new, "Timer in Program mode, built before the switch")


@pytest.mark.parametrize("old, new", PAIRS)
def test_bottom_nav_repaint(old, new):
    C.set_theme(old)
    nav = BottomNav(tabs=[("Session", "session"), ("History", "history"), ("Settings", "settings")])
    with _app.on_window(nav):
        _pump()
        C.set_theme(new)
        _assert_repainted(nav, old, new, "bottom nav")
        nav.active_tab = "history"
        _assert_repainted(nav, old, new, "bottom nav, another tab")


def test_only_the_active_tab_draws_its_marker_and_the_marker_follows_its_tab():
    nav = BottomNav(tabs=[("Session", "session"), ("History", "history"), ("Settings", "settings")],
                    size_hint_x=None, width=600)  # tabs 200 wide

    def marker(key: str) -> list:
        return [i for i in nav._tab_widgets[key]._indicator.canvas.before.children if isinstance(i, RoundedRectangle)]

    def on_its_tab(key: str) -> bool:
        [bar], indicator = marker(key), nav._tab_widgets[key]._indicator
        return [*bar.pos, *bar.size] == pytest.approx([*indicator.pos, *indicator.size])  # the canvas keeps float32

    with _app.on_window(nav):
        _pump()
        nav.active_tab = "history"
        _pump()
        assert marker("session") == [] and marker("settings") == [] and on_its_tab("history")
        nav.width = 900  # the tabs widen to 300: the marker with its tab
        _pump()
        assert nav._tab_widgets["history"]._indicator.width == pytest.approx(300) and on_its_tab("history")
        nav.active_tab = "session"
        _pump()
        assert marker("history") == [] and on_its_tab("session")


def test_the_theme_selector_shows_the_active_theme_however_it_was_applied():
    # A profile switch applies the profile's theme through the settings registry, not through the selector.
    from app.ui.settings_screen import SettingsScreen
    C.set_theme("Dark Blue")
    s = SettingsScreen()
    C.set_theme("Light Cream")
    selected = {name for name, btn in s.theme._toggle.buttons.items() if btn.bold}
    assert selected == {"Light Cream"}
    assert _rgb(s.theme._toggle.buttons["Light Cream"].bg_color) == _rgb(THEMES["Light Cream"]["PRIMARY"])
    unchosen = s.theme._toggle.buttons["Dark Blue"]
    assert list(unchosen.bg_color) == BARE and _rgb(unchosen.text_color) == _rgb(THEMES["Light Cream"]["TEXT"])
