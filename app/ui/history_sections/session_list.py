"""History's session list: one row per shown session or set (#162) (row widgets only for those on screen), select mode,
the inline rename, and one touch router for the rows."""
import weakref

from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from app.session.session_set import SessionSet, entry_ids
from app.ui.history_sections.common import score_colour
from app.ui.hooks import Hook
from app.ui.session_labels import (
    session_label,
    session_labels_line,
    session_notes_line,
    session_stats_line,
    session_title,
    set_label,
    set_stats_line,
    set_title,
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
    text_fills_box,
)
from app.ui.widgets.rows import RenameRow
from app.ui.widgets.scroll_jump import ScrollJump, rest_at
from app.ui.widgets.styled_button import StyledButton, delete_button


class _StableScrollView(ScrollView):
    """A ScrollView whose content height changes while it may be scrolled: a change keeps the pixel offset from the top."""

    def _update_effect_y_bounds(self, *args):
        # Kivy 2.3 rescales the fraction (max * scroll_y): past an edge the overscroll grew with every height change
        # until the list ran out of view (#56). Keep the offset from the top, where the list starts.
        effect = self.effect_y
        if not self._viewport or not effect:
            return
        new_max = self.height - self.viewport_size[1]
        if new_max == effect.max:  # the touch start/stop resync: keep Kivy's own overscroll bounce
            super()._update_effect_y_bounds(*args)
            return
        from_top = effect.max * (self.scroll_y - 1)
        effect.min = 0 if new_max < 0 else new_max
        effect.max = new_max
        effect.value = new_max + from_top


_ROW_H = dp(56)
_LINE_H = dp(20)  # a labels or notes line under the stats
_ACTIONS_GAP = S.GAP  # a finger's room between rename and delete (ui-design.md, rule 3)
_ACTIONS_W = 2 * S.TOUCH + _ACTIONS_GAP  # rename and delete, at the touch floor each


def _checkbox_glyph(selected: bool) -> str:
    if ICONS_AVAILABLE:
        return Icons.CHECKBOX_MARKED if selected else Icons.CHECKBOX_BLANK_OUTLINE
    return "[x]" if selected else "[ ]"


class _SessionRow(RecycleDataViewBehavior, BoxLayout):
    """One History row, reused for whichever session or set scrolls into it: every refresh sets everything it shows."""

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.key = None  # a session's id, or ("set", its id)
        self.session_ids: frozenset = frozenset()  # the sessions it stands for
        self._card = Card(orientation="horizontal", size_hint_y=None, height=_ROW_H, bg_color=C.BG_CARD,
                          spacing=S.GAP_SM, padding=0)
        self._checkbox = ThemedLabel(font_name="Icons" if ICONS_AVAILABLE else "Roboto", font_size=F.H2,
                                     size_hint_x=None, width=dp(36), halign="center", valign="middle")
        score_bar = Widget(size_hint_x=None, width=dp(4))
        with score_bar.canvas:
            self._score_color = Color(1, 1, 1, 1)
            rect = RoundedRectangle(pos=score_bar.pos, size=score_bar.size, radius=[dp(2)])
        score_bar.bind(pos=lambda w, v: setattr(rect, "pos", v), size=lambda w, v: setattr(rect, "size", v))
        self._info = info = BoxLayout(orientation="vertical", padding=[dp(6), 0])
        # One line each, cut with an ellipsis: a long name or note never wraps out of its row.
        self._name_label = ThemedLabel(font_size=F.BODY, color=C.TEXT, halign="left", valign="middle",
                                       size_hint_y=0.55, shorten=True, shorten_from="right")
        self._stats_label = ThemedLabel(font_size=F.TINY, color=C.TEXT_MUTED, halign="left", valign="middle",
                                        size_hint_y=0.45, shorten=True, shorten_from="right")
        self._labels_label = ThemedLabel(font_size=F.TINY, color=C.PRIMARY, halign="left", valign="middle",
                                         size_hint_y=0.45, shorten=True, shorten_from="right")
        self._notes_label = ThemedLabel(font_size=F.TINY, color=C.TEXT_MUTED, halign="left", valign="middle",
                                        size_hint_y=0.45, shorten=True, shorten_from="right")
        for label in (self._name_label, self._stats_label, self._labels_label, self._notes_label):
            text_fills_box(label)
        info.add_widget(self._name_label)
        info.add_widget(self._stats_label)
        # Rename + delete are drawn only: the list's router hit-tests the strip (see SessionList._list_touch_down).
        self._actions = BoxLayout(orientation="horizontal", size_hint_x=None, width=_ACTIONS_W, spacing=_ACTIONS_GAP)
        self._actions.add_widget(StyledButton(text="", icon=Icons.PENCIL, bg_color=C.PRIMARY, text_color=C.PRIMARY,
                                              font_size=F.SMALL, size_hint_y=1, bold=False, tonal=True))
        self._actions.add_widget(delete_button(size_hint_y=1))
        for w in (score_bar, info, self._actions):
            self._card.add_widget(w)
        self.add_widget(self._card)

    def on_parent(self, _row, parent):
        ref = getattr(self, "_owner", None)
        owner = ref() if ref is not None else None
        if owner is None:
            return
        if parent is not None:
            # Back at the position it last showed, Kivy reuses a row without refresh_view_attrs: it may have
            # missed a select-mode, selection or rename change while it was off screen.
            self.sync(owner)
        elif owner._rename_row.parent is self:
            # Scrolled off, a row keeps its widgets until it is reused: it mustn't keep the editor. A relayout also
            # removes and re-adds every row, so the focus (the keyboard) is dropped only if no row takes it back.
            self.remove_widget(owner._rename_row)
            owner._rename_focus_check()

    def refresh_view_attrs(self, rv, index, data):
        # Size and position come from the layout; nothing else in the data is a view property.
        self._owner = weakref.ref(rv.owner)  # weak: Kivy keeps unused rows in a global cache, which mustn't keep the list
        self.key, self.session_ids = data["key"], data["session_ids"]
        self._name_label.text = data["name"]
        self._stats_label.text = data["stats"]
        self._labels_label.text = data["labels"]
        self._notes_label.text = data["notes"]
        lines = [self._name_label, self._stats_label, *(label for label in (self._labels_label, self._notes_label)
                                                         if label.text)]
        if list(reversed(self._info.children)) != lines:
            self._info.clear_widgets()
            for line in lines:
                self._info.add_widget(line)
        self._card.height = data["card_h"]
        self._score_color.rgba = data["color"]
        self.sync(rv.owner)

    def sync(self, owner: "SessionList") -> None:
        """Show the list's state for this row: select mode, its checkbox (a set's ticked when all its sessions are), the
        rename editor."""
        select = owner._select_mode
        if select != (self._checkbox.parent is not None):
            if select:
                self._card.add_widget(self._checkbox, index=len(self._card.children))
                self._card.remove_widget(self._actions)
            else:
                self._card.remove_widget(self._checkbox)
                self._card.add_widget(self._actions)
        selected = bool(self.session_ids) and self.session_ids <= owner._selected_ids
        self._checkbox.text = _checkbox_glyph(selected)
        self._checkbox.color = C.ACCENT if selected else C.TEXT_SECONDARY
        editor = owner._rename_row
        if owner._renaming == self.key and self.key is not None:
            if editor.parent is not self:
                if editor.parent is not None:
                    editor.parent.remove_widget(editor)
                self.add_widget(editor)
        elif editor.parent is self:
            self.remove_widget(editor)


class _SessionRecycleView(_StableScrollView, RecycleView):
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
    sessions), and the one rename editor under the row being renamed; a row's tap opens, renames, deletes or (in select
    mode) selects."""

    on_open = Hook()  # a session's row tapped: its id
    on_open_set = Hook()  # a set's row tapped: its id
    on_rename = Hook()  # (session id, name): a rename saved, already in the session's dict
    on_rename_set = Hook()  # (set id, name): a rename saved, already in the set
    on_delete = Hook()  # [session id]: a session's row's delete, to confirm
    on_delete_set = Hook()  # a set's row's delete: its id
    on_selection = Hook()  # the selection changed: how many sessions are selected

    def __init__(self, **kwargs) -> None:
        super().__init__(orientation="vertical", **kwargs)
        self._shown: list[dict | SessionSet] = []
        self._select_mode = False
        self._selected_ids: set[int] = set()
        self._renaming = None  # the key of the row being renamed
        self._build_rename_row()
        self._empty_label = ThemedLabel(font_size=F.BODY, color=C.TEXT_MUTED, size_hint_y=None, halign="center")
        fit_height_to_text(self._empty_label, extra=dp(16))
        self._rv = _SessionRecycleView(self)
        self._rv.layout_manager.bind(on_touch_down=self._list_touch_down)
        self._jump = ScrollJump(self._rv, self._rv.layout_manager)
        self.add_widget(self._jump)

    # ── The sessions shown ──

    @property
    def shown(self) -> list[dict | SessionSet]:
        return self._shown

    def show(self, entries: list[dict | SessionSet], empty_text: str) -> None:
        """A new list, from the top: one data item per session or set, rows built only for what fits on screen; with
        none, `empty_text` says why."""
        self._empty_label.text = empty_text
        self._jump.stop()  # a jump's glide would carry the new list away from its top
        rest_at(self._rv, 1)
        self.close_rename()
        self._shown = entries
        self._show_items()

    def replace(self, entries: list[dict | SessionSet]) -> None:
        """The same list changed in place (sessions deleted, sets combined or ungrouped): the scroll position stays,
        the selection keeps only sessions still listed."""
        if self._renaming is not None and self._renaming not in {_key(e) for e in entries}:
            self.close_rename()
        self._shown = entries
        self.keep_selected(self._selected_ids & {sid for e in entries for sid in entry_ids(e)})
        self._show_items()

    def update(self, key) -> None:
        """Re-derive the row of a session (its own, or its set's) after its dict changed in place (a rename, notes,
        labels), or a row's (its key) after its editor opened or closed."""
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
            name, stats, notes = set_title(entry), set_stats_line(entry), ""
            colour = score_colour(entry.weighted("avg_shamatha") or 0)
        else:
            labels, notes = session_labels_line(entry), session_notes_line(entry)
            name, stats = session_title(entry), session_stats_line(entry)
            colour = score_colour(entry.get("avg_shamatha", 0) or 0)
        card_h = _ROW_H + _LINE_H * (bool(labels) + bool(notes))
        return {
            "key": key,
            "session_ids": frozenset(entry_ids(entry)),
            "name": name,
            "stats": stats,
            "labels": labels,
            "notes": notes,
            "color": colour,
            "card_h": card_h,
            "height": card_h + (RenameRow.HEIGHT if key == self._renaming else 0),
        }

    def _show_items(self) -> None:
        self._rv.data = [self._item(s) for s in self._shown]
        empty = not self._shown
        if empty and self._empty_label.parent is None:
            self.add_widget(self._empty_label, index=len(self.children))
        elif not empty and self._empty_label.parent is not None:
            self.remove_widget(self._empty_label)

    def _sync_rows(self) -> None:
        for view in self._rv.layout_manager.children:
            if isinstance(view, _SessionRow):
                view.sync(self)

    def state_text(self) -> str:
        """Its rows, heights and scroll state, for a device log of where a list ended up (#56)."""
        rv, ey = self._rv, self._rv.effect_y
        views = sum(1 for w in rv.layout_manager.children if isinstance(w, _SessionRow))
        return (f"sessions={len(rv.data)} row_widgets={views} list_h={rv.layout_manager.height:.0f} "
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
        """Enter or leave select mode; leaving drops the selection. The rows on screen gain or lose their checkbox."""
        self._select_mode = bool(on)
        self.close_rename()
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

    # ── Inline rename: one editor, shown under the row being renamed ──

    def _build_rename_row(self) -> None:
        self._rename_row = RenameRow(self._do_rename, padding=[dp(10), S.GAP, dp(10), S.GAP_SM])
        self._rename_input = self._rename_row.input
        self._rename_focus_check = Clock.create_trigger(self._drop_rename_focus_if_hidden)

    def _drop_rename_focus_if_hidden(self, _dt) -> None:
        if self._rename_row.parent is None:
            self._rename_input.focus = False

    def _toggle_rename(self, key) -> None:
        """Open the editor on this row (a session's or a set's), or close it if it is already open there."""
        reopen = self._renaming != key
        self.close_rename()
        entry = self._entry(key)
        if not reopen or entry is None:
            return
        self._renaming = key
        self._rename_input.text = set_label(entry) if isinstance(entry, SessionSet) else session_label(entry)
        self.update(key)
        self._sync_rows()
        self._rename_row.focus_soon()

    def close_rename(self) -> None:
        key, self._renaming = self._renaming, None
        if key is None:
            return
        self._rename_row.close()
        self.update(key)

    def _do_rename(self) -> None:
        key = self._renaming
        entry = self._entry(key)
        txt = self._rename_input.text.strip()
        if isinstance(entry, SessionSet):
            if txt and txt != set_label(entry):  # unchanged: the stored name stays
                entry.name = txt  # the set this list shows
                self.on_rename_set(entry.id, txt)
        elif txt and entry is not None and txt != session_label(entry):
            entry["session_name"] = txt  # the model row this list shows
            self.on_rename(key, txt)
        self.close_rename()

    def _list_touch_down(self, rows, touch) -> bool:
        """The one touch router for the rows.

        Bypasses Kivy's flaky nested dispatch for row actions: find the visible row the tap landed in and route to
        select / rename / delete / open by position.
        """
        if not rows.collide_point(*touch.pos):
            return False
        for view in rows.children:
            if not isinstance(view, _SessionRow) or not view.collide_point(*touch.pos):
                continue
            if self._select_mode:
                self.toggle(view.session_ids)
                return True
            # The open editor (its input and Save) gets the touch the normal way.
            if self._rename_row.parent is view and self._rename_row.collide_point(*touch.pos):
                return False
            entry = self._entry(view.key)
            set_id = entry.id if isinstance(entry, SessionSet) else None
            actions_left = view.right - _ACTIONS_W
            if touch.x >= actions_left:
                if touch.x < actions_left + S.TOUCH + _ACTIONS_GAP / 2:
                    self._toggle_rename(view.key)
                elif set_id is not None:
                    self.on_delete_set(set_id)
                else:
                    self.on_delete([view.key])
                return True
            if set_id is not None:
                self.on_open_set(set_id)
            else:
                self.on_open(view.key)
            return True
        return False


def _key(entry: dict | SessionSet):
    """A row's key: a session's id, or ("set", its id), which no session id equals."""
    return ("set", entry.id) if isinstance(entry, SessionSet) else entry.get("id")
