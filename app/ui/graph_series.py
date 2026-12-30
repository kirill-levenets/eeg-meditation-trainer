"""Which series each graph shows: the on-graph series picker, and each graph's selection as the profile saves it."""
from collections.abc import Callable
from types import MappingProxyType

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.metrics.formula_slots import FORMULA_KEYS, FormulaSlots
from app.metrics.series_names import SERIES_NAMES
from app.session.session_program import (
    PROGRAM_FORMULA_KEYS,
    RunnablePlan,
    program_line_name,
)
from app.ui.app_context import AppContext
from app.ui.settings_sections.common import saved_formula_label
from app.ui.theme import C, S
from app.ui.widgets.popups import make_scroll_popup, pick_one_popup
from app.ui.widgets.rows import PresetRow
from app.ui.widgets.styled_button import StyledButton, cancel_button

# The live metrics graph's first-run selection, and the fallback of a profile saved before the per-graph selection.
FIRST_RUN_LIVE_SERIES = MappingProxyType({
    "shamatha_score": True,
    "meditation_score": False,
    "distraction": False,
    "sinking": False,
    "subtle_distraction": False,
    "native_attention": False,
    "native_meditation": False,
})


def show_program_series(graph, plan: RunnablePlan) -> None:
    """Set the graph to EXACTLY the program's metric set, label each program custom line and mark the set as the
    program's. Shared by a program session's start, the idle preview and a program session's detail in History."""
    for slot, custom in plan.customs:
        graph.set_series_name(slot, program_line_name(custom))
    for k in graph.series_keys():
        graph.set_visible(k, k in plan.keys)
    graph.set_program_lines(plan.keys)


def _mark_set(row: PresetRow | None, graph) -> None:
    """Which of the graph's sets of lines it shows; none for a pick of the user's own."""
    if row is not None:
        shown = set(graph.visible_keys())
        row.set_selected(next((keys for _name, keys in graph.line_sets if set(keys) == shown), None))


class GraphSeries:
    """The live metrics graph lists a formula slot only while it is valid, and a program line only for the session
    whose program computes it; a session detail lists a program session's lines while it shows them. A program's own
    series set is never saved as the profile's selection, and an ended session's graph keeps the lines it recorded: what is
    chosen meanwhile is saved line by line, for the next timer session. Which lines are a program's, each graph says itself
    (`program_keys`: set by `show_program_series`, cleared by what shows the saved selection again)."""

    def __init__(self, ctx: AppContext, live_graph, formulas: FormulaSlots, formula_settings, *,
                 graphs: Callable[[], tuple]) -> None:
        self._ctx = ctx
        self._live_graph = live_graph
        self._formulas = formulas
        self._formula_settings = formula_settings
        self._graphs = graphs

    def present_picker(self, graph) -> None:
        """Open the shared multi-select series popup for `graph`.

        Reads the graph's own catalog/labels/colors, so one presenter serves
        every graph. Wired to all multi-series graphs by GraphSet.wire_glyphs.
        For the live metrics graph, custom-formula rows also carry a Choose button
        that assigns a saved formula to that slot without leaving the picker.
        """
        is_live = graph is self._live_graph
        # The live graph's program lines are computed only for its session (the idle preview's aren't).
        listed_program_lines = graph.program_keys if not is_live or self._ctx.session.on_graph() else frozenset()
        rows = []
        buttons: dict[str, StyledButton] = {}
        sets = self._line_sets_row(graph, buttons)
        if sets is not None:
            rows.append(sets)
        for key in graph.series_keys():
            if key in PROGRAM_FORMULA_KEYS and key not in listed_program_lines:
                continue  # program-controlled: listed only while its program runs and computes it, or a detail shows it
            btn = buttons[key] = StyledButton(height=S.TOUCH)
            self._show_row(btn, graph, key)
            btn.bind(on_release=lambda b, k=key: (self._toggle(graph, k, b), _mark_set(sets, graph)))
            if is_live and key in FORMULA_KEYS:
                row = BoxLayout(orientation="horizontal", spacing=S.GAP, height=S.TOUCH, size_hint_y=None)
                btn.size_hint_x = 1
                choose_btn = StyledButton(
                    text="Choose…", height=S.TOUCH, size_hint_x=None, width=dp(90),
                    bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY,
                )
                slot_idx = FORMULA_KEYS.index(key)
                choose_btn.bind(on_release=lambda _b, si=slot_idx, tb=btn: self._choose_saved_formula(si, tb))
                row.add_widget(btn)
                row.add_widget(choose_btn)
                rows.append(row)
            else:
                rows.append(btn)
        # Neutral, not a fill: a green Close collided with the green "selected" pills on the green palettes.
        close_btn = cancel_button("Close", height=S.TOUCH)
        popup = make_scroll_popup("Graph series", rows, footer=close_btn)
        close_btn.bind(on_release=lambda *_a: popup.dismiss())
        popup.bind(on_dismiss=lambda *_a: self.persist(graph))
        popup.open()

    def _line_sets_row(self, graph, buttons: dict[str, StyledButton]) -> PresetRow | None:
        """The graph's sets of lines, each shown at a tap in place of the lines on it (the headset's eight bands, or their
        five groups), the one it shows marked; None for a graph with no sets."""
        if not graph.line_sets:
            return None

        def show(keys: tuple[str, ...]) -> None:
            for key, button in buttons.items():
                graph.set_visible(key, key in keys)
                self._show_row(button, graph, key)
            _mark_set(row, graph)

        row = PresetRow(items=[(name, keys) for name, keys in graph.line_sets], callback=show)
        _mark_set(row, graph)
        return row

    def _choose_saved_formula(self, slot_idx: int, toggle_btn) -> None:
        """Open a second popup listing saved formulas; selecting one assigns it to
        slot_idx and refreshes the picker's toggle button to its new name and visible state."""
        uid = self._ctx.require_user("choose a saved formula")
        if uid is None:
            return
        formulas = self._ctx.db.get_saved_formulas(uid)

        key = FORMULA_KEYS[slot_idx]
        slot = self._formulas.for_key(key)

        def choose(entry: dict) -> None:
            self._formula_settings.assign_saved(slot_idx, entry)
            if slot.formula == entry.get("formula") and self._ended(self._live_graph):
                if self._ctx.session.recorded(key) == slot.formula:  # picked in the graph's own list, as a tick on its row
                    self._live_graph.set_visible(key, True)
                else:
                    self._say_waits(key, True)
            self._show_row(toggle_btn, self._live_graph, key)

        current = next((entry for entry in formulas if entry.get("formula") == slot.formula), None)
        pick_one_popup("Choose saved formula", [(saved_formula_label(i, entry), entry) for i, entry in enumerate(formulas)],
                       current, choose, empty="No saved formulas: save one in Settings › Custom formulas.")

    def _show_row(self, btn, graph, key: str) -> None:
        """A picker row's look: the series' current name, filled and bold while it is ticked."""
        ticked = self._ticked(graph, key)
        btn.text = graph.series_name(key)
        btn.bg_color = C.SELECTED if ticked else C.BG_CARD
        btn.text_color = None if ticked else C.TEXT_SECONDARY
        btn.bold = ticked

    def _ticked(self, graph, key: str) -> bool:
        """The line shows; one that waits is ticked for the next timer session."""
        return key in self._saved(graph, self._ctx.user_id()) if self._waits(graph, key) else graph.is_visible(key)

    def _waits(self, graph, key: str) -> bool:
        """A formula in use that the ended session on `graph` didn't record: there is nothing of it to show yet."""
        ev = self._formulas.for_key(key)
        return ev is not None and ev.is_valid and self._ended(graph) and self._ctx.session.recorded(key) is None

    def _toggle(self, graph, key: str, btn) -> None:
        """Flip one series on `graph` (stays in the popup for multi-select). The live graph has nothing to plot of an empty
        slot, unless the ended session on it recorded one since cleared. Its choice is saved here, as the session may end
        while the popup is open."""
        on, ended = not self._ticked(graph, key), self._ended(graph)
        if self._waits(graph, key):
            self._say_waits(key, on)
        else:
            ev = self._formulas.for_key(key) if graph is self._live_graph else None
            if ev is not None and not ev.is_valid and not (ended and self._ctx.session.recorded(key) is not None):
                return
            graph.set_visible(key, on)  # a change fires the legends' refresh, the fullscreen one too
        if ended or (graph is self._live_graph and not graph.program_keys):
            self._save_line(key, on)
        self._show_row(btn, graph, key)

    def _ended(self, graph) -> bool:
        """An ended session is still on it, the live graph."""
        return graph is self._live_graph and self._ctx.session.on_graph() and not self._ctx.session.live()

    def _say_waits(self, key: str, on: bool) -> None:
        """Not from the next Start, which may be a program's: its graph shows the program's own lines."""
        self._ctx.toast(f"{self._formulas.line_name(key)} is {'on' if on else 'off'} the graph from your next timer session")

    def show_formula(self, key: str, on: bool) -> None:
        """A formula slot was applied, be it for its name alone (`on`: you applied a formula, you want to see it), or cleared:
        its line follows, but an ended session's graph keeps what it recorded."""
        self._save_line(key, on)
        if not self._ended(self._live_graph):
            self._live_graph.set_series_name(key, self._formulas.line_name(key))
            self._live_graph.set_visible(key, on)
        elif self._ctx.session.recorded(key) is None:  # the picker lists it by the name it will have
            self._live_graph.set_series_name(key, self._formulas.line_name(key))

    def _save_line(self, key: str, on: bool) -> None:
        """One line of the live graph's saved selection, whatever others the graph shows now."""
        uid = self._ctx.user_id()
        if not uid or key in PROGRAM_FORMULA_KEYS:
            return  # silent-ok: a program's line is never the profile's choice, and with no profile there is none
        chosen = self._saved(self._live_graph, uid)
        chosen = chosen | {key} if on else chosen - {key}
        self._ctx.db.set_user_json_setting(uid, f"graph_series_{self._live_graph.graph_id}",
                                           [k for k in self._live_graph.series_keys() if k in chosen])

    def _pickable(self) -> list:
        """The graphs with a picker: an id to save under and more than one series to choose from."""
        return [g for g in self._graphs() if g.graph_id and len(g.series_keys()) > 1]

    def persist(self, graph) -> None:
        """Persist `graph`'s visible series under its per-graph key (on picker close).

        Skips a graph showing a program's set (the live graph under a running program or the idle preview of the one
        Settings has loaded, a detail showing a program session's): it must not overwrite the user's saved selection.
        Skips one showing an ended session, whose choices are saved as they are made (`_save_line`)."""
        uid = self._ctx.user_id()
        if not (uid and graph.graph_id):
            return
        if graph.program_keys or self._ended(graph):
            return
        self._ctx.db.set_user_json_setting(
            uid, f"graph_series_{graph.graph_id}",
            [k for k in graph.visible_keys() if k not in PROGRAM_FORMULA_KEYS],
        )

    def persist_all(self) -> None:
        for graph in self._pickable():
            self.persist(graph)

    def restore(self, user_id: int) -> None:
        """Apply each graph's persisted series selection (graph_series_<id>).

        set_visible drives each graph's own legend refresh on a change. The live metrics graph
        migrates the pre-F2 toggle_<key> rows when it has no JSON yet; other graphs
        default to the lines they start with."""
        for graph in self._pickable():
            self.apply_saved(graph, user_id)

    def show_next_start(self, user_id: int, plan: RunnablePlan | None) -> None:
        """The live graph, with no session on it, shows the lines the next Start runs: its program's, or for a timer the
        saved selection."""
        if plan is None:
            self.apply_saved(self._live_graph, user_id)
            return
        self._name_formulas()
        show_program_series(self._live_graph, plan)

    def _name_formulas(self) -> None:
        for key in FORMULA_KEYS:
            self._live_graph.set_series_name(key, self._formulas.line_name(key))

    def _saved(self, graph, user_id: int) -> set[str]:
        """A graph's saved selection; for the live metrics graph with none stored its first-run one."""
        series = self._ctx.db.get_user_json_setting(user_id, f"graph_series_{graph.graph_id}")
        if isinstance(series, list) and all(isinstance(key, str) for key in series):  # else none stored, or damaged
            return set(series)
        return self._legacy_live(user_id) if graph is self._live_graph else set(graph.first_shown)

    def apply_saved(self, graph, user_id: int) -> None:
        """Apply one graph's persisted series selection (graph_series_<id>). The live
        metrics graph migrates the pre-F2 toggle_<key> rows when it has no JSON yet and
        gates custom-formula slots on validity; other graphs default to the lines they start with. The live graph keeps the series
        of the session on it, one that has ended too."""
        if graph is self._live_graph and self._ctx.session.on_graph():
            return
        graph.set_program_lines()  # the profile's own selection replaces a program's set
        if graph is self._live_graph:
            self._name_formulas()
        sel = self._saved(graph, user_id)
        for key in graph.series_keys():
            on = key in sel
            if key in PROGRAM_FORMULA_KEYS:  # program-controlled: never restored as a user selection, its label gone with it
                on = False
                graph.set_series_name(key, SERIES_NAMES[key])
            ev = self._formulas.for_key(key)
            if ev is not None and graph is self._live_graph:
                on = on and ev.is_valid
            graph.set_visible(key, on)

    def _legacy_live(self, user_id: int) -> set[str]:
        """Pre-F2 fallback for the live metrics graph: per-metric toggle_<key> rows
        + custom_formula_visible, defaulting to the first-run toggle set."""
        sel: set[str] = set()
        for key in self._live_graph.series_keys():
            if key in FORMULA_KEYS:  # custom slots never had pre-F2 toggle_ rows
                continue
            saved = self._ctx.db.get_user_setting(user_id, f"toggle_{key}")
            active = (saved == "True") if saved is not None else FIRST_RUN_LIVE_SERIES.get(key, True)
            if active:
                sel.add(key)
        if self._ctx.db.get_user_setting(user_id, "custom_formula_visible") == "True":
            sel.add("custom_formula")
        return sel
