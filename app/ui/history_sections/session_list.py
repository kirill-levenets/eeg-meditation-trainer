"""History's session list: one row per shown session or set (#162) (row widgets only for those on screen), select mode,
and one touch router for the rows."""
import weakref

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.widget import Widget

from app.session.session_set import SessionSet, entry_ids
from app.ui.history_sections import common
from app.ui.history_sections.score_curve import ScoreCurve
from app.ui.history_sections.swipe_rows import SwipeListView, SwipeRow
from app.ui.hooks import Hook
from app.ui.session_labels import (
    given_name,
    row_facts,
    row_metric,
    row_number,
    row_title,
    session_labels_line,
    session_notes_line,
)
from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    Card,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
    one_line_label,
    text_fills_box,
    text_width,
)
from app.ui.widgets.scroll_jump import ScrollJump, rest_at
from app.ui.widgets.styled_button import StyledButton

_ROW_H = dp(56)
_LINE_H = dp(20)  # a name, labels or notes line under the stats
_CURVE_W = dp(104)  # the score curve's width where the title leaves it that much
_CURVE_MIN_W = dp(40)  # ... and the least it says something at: a row with less room has none


def _checkbox_glyph(selected: bool) -> str:
    if ICONS_AVAILABLE:
        return Icons.CHECKBOX_MARKED if selected else Icons.CHECKBOX_BLANK_OUTLINE
    return "[x]" if selected else "[ ]"


class _SessionRow(RecycleDataViewBehavior, SwipeRow):
    """One History row, reused for whichever session or set scrolls into it: every refresh sets everything it shows.
    Its head is the title over the facts, the score curve and the number; the name, labels and notes run under it, and
    Delete is under its card, slid aside."""

    def __init__(self, **kwargs):
        self._card = Card(orientation="horizontal", bg_color=C.BG_CARD, spacing=S.GAP_SM, padding=0)
        super().__init__(self._card, **kwargs)
        self.session_ids: frozenset = frozenset()  # the sessions it stands for
        self._curve_of: tuple[int, ...] = ()  # ... in start order, as their curve runs
        self._metric = ""  # what that curve is of
        self._checkbox = ThemedLabel(font_name="Icons" if ICONS_AVAILABLE else "Roboto", font_size=F.H2,
                                     size_hint_x=None, width=dp(36), halign="center", valign="middle")
        score_bar = Widget(size_hint_x=None, width=dp(4))
        with score_bar.canvas:
            self._score_color = Color(1, 1, 1, 1)
            rect = RoundedRectangle(pos=score_bar.pos, size=score_bar.size, radius=[dp(2)])
        score_bar.bind(pos=lambda w, v: setattr(rect, "pos", v), size=lambda w, v: setattr(rect, "size", v))
        self._title_label = one_line_label(font_size=F.BODY, color=C.TEXT, size_hint_y=0.55)
        self._stats_label = one_line_label(font_size=F.TINY, color=C.TEXT_MUTED, size_hint_y=0.45)
        self._curve = ScoreCurve(size_hint_x=None)
        self._number_label = ThemedLabel(font_size=F.H2, bold=True, color=C.TEXT, halign="right", valign="middle",
                                         size_hint_x=None)
        text_fills_box(self._number_label)
        first_lines = BoxLayout(orientation="vertical")
        first_lines.add_widget(self._title_label)
        first_lines.add_widget(self._stats_label)
        self._head = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP)
        self._head.add_widget(first_lines)
        self._head.add_widget(self._number_label)
        self._head.bind(width=self._fit_curve)
        for label in (self._title_label, self._stats_label, self._number_label):
            label.bind(font_size=self._fit_curve)  # another text size
        under = {"font_size": F.TINY, "size_hint_y": None, "height": _LINE_H}
        self._name_label = one_line_label(color=C.TEXT, **under)
        self._labels_label = one_line_label(color=C.LABEL, **under)
        self._notes_label = one_line_label(color=C.TEXT_MUTED, **under)
        self._body = BoxLayout(orientation="vertical", padding=[dp(6), 0, dp(12), 0])
        self._body.add_widget(self._head)
        self._card.add_widget(score_bar)
        self._card.add_widget(self._body)

    def on_parent(self, _row, parent):
        ref = getattr(self, "_owner", None)
        owner = ref() if ref is not None else None
        if owner is None:
            return
        if parent is not None:
            # Back at the position it last showed, Kivy reuses a row without refresh_view_attrs: it may have
            # missed a select-mode or selection change while it was off screen.
            self.sync(owner)
            swiped = owner.swiped is not None and self.key == owner.swiped
            self.slide_to(self.reach if swiped else 0, at_once=True)  # it may come from another session's row

    def refresh_view_attrs(self, rv, index, data):
        # Size and position come from the layout; nothing else in the data is a view property.
        self._owner = weakref.ref(rv.owner)  # weak: Kivy keeps unused rows in a global cache, which mustn't keep the list
        self.key, self.session_ids = data["key"], frozenset(data["session_ids"])
        self._curve_of, self._metric = data["session_ids"], data["metric"]
        self._title_label.text = data["title"]
        self._stats_label.text = data["stats"]
        self._number_label.text = data["number"]
        self._name_label.text = data["name"]
        self._labels_label.text = data["labels"]
        self._notes_label.text = data["notes"]
        parts = [self._head, *(label for label in (self._name_label, self._labels_label, self._notes_label) if label.text)]
        if list(reversed(self._body.children)) != parts:
            self._body.clear_widgets()
            for part in parts:
                self._body.add_widget(part)
        self._score_color.rgba = data["color"]
        self.sync(rv.owner)
        self._fit_curve()

    def sync(self, owner: "SessionList") -> None:
        """Show the list's state for this row: select mode, its checkbox (a set's ticked when all its sessions are), its
        curve once read."""
        select = owner._select_mode
        if select != (self._checkbox.parent is not None):
            if select:
                self._card.add_widget(self._checkbox, index=len(self._card.children))
            else:
                self._card.remove_widget(self._checkbox)
        selected = bool(self.session_ids) and self.session_ids <= owner._selected_ids
        self._checkbox.text = _checkbox_glyph(selected)
        self._checkbox.color = C.SELECTED if selected else C.TEXT_SECONDARY
        self.show_curve(owner.curve(self._curve_of), self._curve_of)

    def make_under(self) -> StyledButton:
        button = StyledButton(text="Delete", bg_color=C.DESTROY, hugs=True, fills_box=True)
        button.bind(on_release=lambda *_a: self._owner().ask_delete(self.key))
        return button

    def show_curve(self, curve: tuple, session_ids: tuple[int, ...]) -> None:
        """The curve just read, when it is this row's."""
        if session_ids == self._curve_of:
            self._curve.show(curve, self._metric)

    def _fit_curve(self, *_args) -> None:
        """The curve is as wide as the two lines beside it leave room for, up to _CURVE_W; where that is too little, it
        takes _CURVE_MIN_W and the facts are cut for it, never the title: with no such room beside the title the row has
        no curve. The number's column holds "100%" on every row, so the curves end on one line."""
        number = self._number_label
        number.width = max(text_width(text, number.font_size, bold=True) for text in ("100%", number.text))
        title, facts = (text_width(label.text, label.font_size) for label in (self._title_label, self._stats_label))
        free = self._head.width - number.width - 2 * self._head.spacing - dp(1)  # its own width rounded down is a cut text
        room = max(free - max(title, facts), min(free - title, _CURVE_MIN_W))
        if (room >= _CURVE_MIN_W) != (self._curve.parent is not None):
            if room >= _CURVE_MIN_W:
                self._head.add_widget(self._curve, index=1)  # before the number
            else:
                self._head.remove_widget(self._curve)
        self._curve.width = min(room, _CURVE_W)


class _SessionRecycleView(SwipeListView):
    """One data item per shown session or set, row widgets only for the rows on screen."""

    def __init__(self, owner: "SessionList", **kwargs):
        super().__init__(**kwargs)
        self.owner = owner
        rows = RecycleBoxLayout(orientation="vertical", size_hint_y=None, default_size=(None, _ROW_H),
                                default_size_hint=(1, None), spacing=S.GAP, padding=[0, S.GAP_SM])
        fit_height_to_children(rows)
        self.add_widget(rows)
        self.viewclass = _SessionRow  # stored on the layout manager, so only once there is one


class SessionList(BoxLayout):
    """The sessions and sets its screen shows, select mode and its selection (session ids: a set's row stands for its
    sessions); a row's tap opens or (in select mode) selects, and a swipe uncovers its Delete. What else is done with one
    is on its own page."""

    on_open = Hook()  # a session's row tapped: its id
    on_open_set = Hook()  # a set's row tapped: its id
    on_delete = Hook()  # a session's row, swiped, its Delete tapped: its id
    on_delete_set = Hook()  # ... a set's: its id
    on_start = Hook()  # with no session yet: the way to the first one
    on_selection = Hook()  # the selection changed: how many sessions are selected
    on_curve = Hook()  # a row shown for the first time: its sessions' ids, for whoever reads its score curve

    def __init__(self, **kwargs) -> None:
        super().__init__(orientation="vertical", **kwargs)
        self._shown: list[dict | SessionSet] = []
        self._select_mode = False
        self._selected_ids: set[int] = set()
        self._curves: dict[tuple[int, ...], tuple] = {}  # each shown row's, () until read; an ended session's stay
        self._empty = BoxLayout(orientation="vertical", size_hint_y=None)
        fit_height_to_children(self._empty)
        self._empty_label = ThemedLabel(font_size=F.BODY, color=C.TEXT_MUTED, size_hint_y=None, halign="center")
        fit_height_to_text(self._empty_label, extra=dp(16))
        self._empty.add_widget(self._empty_label)
        self._start_btn = StyledButton(text="Open the session screen", bg_color=C.GO, hugs=True,
                                       pos_hint={"center_x": 0.5})
        self._start_btn.bind(on_release=lambda *_a: self.on_start())
        self._rv = _SessionRecycleView(self)
        self._rv.layout_manager.bind(on_touch_down=self._list_touch_down)
        self._jump = ScrollJump(self._rv)
        self.add_widget(self._jump)

    # ── The sessions shown ──

    @property
    def shown(self) -> list[dict | SessionSet]:
        return self._shown

    def show(self, entries: list[dict | SessionSet], empty_text: str, offer_start: bool = False) -> None:
        """A new list, from the top: one data item per session or set, rows built only for what fits on screen; with
        none, `empty_text` says why, over the way to a first session when `offer_start`."""
        self._say_when_empty(empty_text, offer_start)
        self._jump.stop()  # a jump's glide would carry the new list away from its top
        rest_at(self._rv, 1)
        self._shown = entries
        self._show_items()

    def _say_when_empty(self, text: str, offer_start: bool) -> None:
        self._empty_label.text = text
        if offer_start != (self._start_btn.parent is not None):
            if offer_start:
                self._empty.add_widget(self._start_btn)
            else:
                self._empty.remove_widget(self._start_btn)

    def replace(self, entries: list[dict | SessionSet]) -> None:
        """The same list changed in place (sessions deleted, sets combined or ungrouped): the scroll position stays,
        the selection keeps only sessions still listed."""
        self._shown = entries
        self.keep_selected(self._selected_ids & {sid for e in entries for sid in entry_ids(e)})
        self._show_items()

    def update(self, key) -> None:
        """Re-derive the row of a session (its own, or its set's) after its dict changed in place (a rename, notes,
        labels)."""
        for i, entry in enumerate(self._shown):
            if key == _key(entry) or (isinstance(entry, SessionSet) and key in entry.ids):
                self._rv.data[i] = self._item(entry)
                return

    def session_by_id(self, sid) -> dict | None:
        """A session listed on its own row, its dict as History holds it (kept current by in-place updates)."""
        return next((e for e in self._shown if not isinstance(e, SessionSet) and e.get("id") == sid), None)

    def _entry(self, key) -> dict | SessionSet | None:
        return next((e for e in self._shown if _key(e) == key), None)

    def _item(self, entry: dict | SessionSet) -> dict:
        key = _key(entry)
        if isinstance(entry, SessionSet):
            labels = " · ".join(sorted({name for m in entry.members for name in m.get("labels") or []}, key=str.casefold))
            started, name, notes = entry.date_time, entry.name, ""
            colour = common.score_colour(entry.weighted("avg_shamatha") or 0)
        else:
            labels, notes = session_labels_line(entry), session_notes_line(entry)
            started, name = entry.get("date_time") or "", given_name(entry)
            colour = common.score_colour(entry.get("avg_shamatha", 0) or 0)
        return {
            "key": key,
            "session_ids": tuple(entry_ids(entry)),
            "title": row_title(started, common.today()),
            "number": row_number(entry),
            "metric": row_metric(entry),
            "stats": row_facts(entry),
            "name": name,
            "labels": labels,
            "notes": notes,
            "color": colour,
            "height": _ROW_H + _LINE_H * (bool(name) + bool(labels) + bool(notes)),
        }

    def _show_items(self) -> None:
        self.close_swiped(at_once=True)
        self._rv.data = [self._item(s) for s in self._shown]
        empty = not self._shown
        if empty and self._empty.parent is None:
            self.add_widget(self._empty, index=len(self.children))
        elif not empty and self._empty.parent is not None:
            self.remove_widget(self._empty)

    def _views(self) -> list[_SessionRow]:
        return [view for view in self._rv.layout_manager.children if isinstance(view, _SessionRow)]

    def _sync_rows(self) -> None:
        for view in self._views():
            view.sync(self)

    # ── The rows' score curves ──

    def curve(self, session_ids: tuple[int, ...]) -> tuple:
        """The sessions' curve, end to end; () until it is read, which the first row to show it asks for."""
        if session_ids not in self._curves:
            self._curves[session_ids] = ()
            self.on_curve(session_ids)
        return self._curves[session_ids]

    def show_curve(self, session_ids: tuple[int, ...], curve: tuple) -> None:
        self._curves[session_ids] = curve
        for view in self._views():
            view.show_curve(curve, session_ids)

    def state_text(self) -> str:
        """Its rows, heights and scroll state, for a device log of where a list ended up (#56)."""
        rv, ey = self._rv, self._rv.effect_y
        return (f"sessions={len(rv.data)} row_widgets={len(self._views())} list_h={rv.layout_manager.height:.0f} "
                f"viewport_h={rv.height:.0f} scroll_y={rv.scroll_y:.3f} effect={ey.value:.1f} "
                f"bounds=({ey.min:.1f},{ey.max:.1f}) v={ey.velocity:.1f}")

    # ── Select mode ──

    @property
    def select_mode(self) -> bool:
        return self._select_mode

    @property
    def selected_ids(self) -> set:
        return self._selected_ids

    def set_select_mode(self, on: bool) -> None:
        """Enter or leave select mode, where no row swipes; leaving drops the selection. The rows on screen gain or lose
        their checkbox."""
        self._select_mode = bool(on)
        self._rv.swipes = not on
        self.close_swiped()
        self.keep_selected(self._selected_ids if on else set())

    def toggle(self, ids) -> None:
        """Select a row's sessions, or unselect them when all are selected."""
        ids = set(ids)
        self.keep_selected(self._selected_ids - ids if ids <= self._selected_ids else self._selected_ids | ids)

    def select_all(self) -> None:
        self.keep_selected({sid for e in self._shown for sid in entry_ids(e)})

    def keep_selected(self, ids: set) -> None:
        """The one change of the selection: the rows show it, the screen hears its size."""
        self._selected_ids = set(ids)
        self._sync_rows()
        self.on_selection(len(self._selected_ids))

    # ── The swiped row ──

    @property
    def swiped(self):
        """The key of the row slid aside, its Delete in reach; None for none."""
        return self._rv.swiped

    def close_swiped(self, at_once: bool = False) -> None:
        self._rv.close(at_once)

    def ask_delete(self, key) -> None:
        """A swiped row's Delete: the row closes, and the screen asks."""
        self.close_swiped()
        entry = self._entry(key)
        if isinstance(entry, SessionSet):
            self.on_delete_set(entry.id)
        elif entry is not None:
            self.on_delete(key)

    def _list_touch_down(self, _rows, touch) -> bool:
        """The one touch router for the rows, which the list hands a finger as it lifts: the swiped row closes, any other
        is selected or opened."""
        if touch.is_mouse_scrolling:  # a wheel turned with the button held
            return False
        view = next((view for view in self._views() if view.collide_point(*touch.pos)), None)
        if view is None or (view.key == self.swiped and view.under.collide_point(*touch.pos)):
            return False  # its Delete takes its own press
        entry = self._entry(view.key)
        if view.key == self.swiped:
            self.close_swiped()
        elif self._select_mode:
            self.toggle(view.session_ids)
        elif isinstance(entry, SessionSet):
            self.on_open_set(entry.id)
        else:
            self.on_open(view.key)
        return True


def _key(entry: dict | SessionSet):
    """A row's key: a session's id, or ("set", its id), which no session id equals."""
    return ("set", entry.id) if isinstance(entry, SessionSet) else entry.get("id")
