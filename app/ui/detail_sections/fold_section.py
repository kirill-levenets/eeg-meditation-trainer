"""A session detail's section that loads: its title with a chevron that folds its body away, and its body, or a
placeholder until the body's data arrives (Band Power, Time at levels)."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.hooks import Hook, wire
from app.ui.theme import C, F, S, ThemedLabel, fit_width_to_text
from app.ui.widgets.folds import Fold, FoldChevron, fold_away
from app.ui.widgets.what_if import LOAD_FAILED, LOADING


class FoldSection:
    """Builds the title and the body's holder into `layout`; a fold is reported through `on_collapse`, which the app
    keeps per profile."""

    on_collapse = Hook()  # the user folded the body (True) or opened it

    def __init__(self, layout, title: str, body) -> None:
        self._header = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP_SM)
        self._title = label = ThemedLabel(text=title, font_size=F.SMALL, bold=True, color=C.TEXT_SECONDARY,
                                          size_hint_x=None)  # as the what-if's title: the page's sections alike
        fit_width_to_text(label)
        self.chevron = FoldChevron()
        self._fold = Fold(self.chevron, lambda folded: fold_away(layout, self._holder, self._header, folded))
        wire(self._fold, on_change=lambda folded: self.on_collapse(folded))
        for w in (label, self.chevron, Widget()):
            self._header.add_widget(w)
        layout.add_widget(self._header)
        self._body = body
        self._placeholder = ThemedLabel(text="", font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_y=None,
                                        height=dp(40))
        # Holds the body, or the placeholder until its data arrives; as tall as what it holds.
        self._holder = BoxLayout(size_hint_y=None)
        body.bind(height=self._fit_holder)
        self._placeholder.bind(height=self._fit_holder)
        layout.add_widget(self._holder)
        self._message: str | None = None  # built empty, as a session with no data shows it
        self._show()

    @property
    def collapsed(self) -> bool:
        return self._fold.folded

    @property
    def loading(self) -> bool:
        """Its data is still on its way."""
        return self._message == LOADING

    def set_title(self, title: str) -> None:
        self._title.text = title

    def set_collapsed(self, collapsed: bool) -> None:
        """Fold the body (or its placeholder) away, detached, or bring it back under its title; the title stays."""
        self._fold.set(collapsed)

    def show_loading(self) -> None:
        self._say(LOADING)

    def show_failed(self, message: str = LOAD_FAILED) -> None:
        """Data that hasn't arrived won't: the placeholder says why; a body already filled stays (Band Power's totals
        arrive before the rows whose load may fail)."""
        if self._message is not None:
            self._say(message)

    def _say(self, message: str) -> None:
        self._message = message
        self._show()

    def _show_body(self) -> None:
        self._message = None
        self._show()

    def _show(self) -> None:
        shown = self._placeholder if self._message is not None else self._body
        self._placeholder.text = self._message or ""
        if shown.parent is not self._holder:
            self._holder.clear_widgets()
            self._holder.add_widget(shown)
        self._fit_holder()

    def _fit_holder(self, *_a) -> None:
        if self._holder.children:
            self._holder.height = self._holder.children[0].height
