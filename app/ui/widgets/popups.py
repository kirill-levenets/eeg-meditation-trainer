"""The app's modals: the themed popup and file chooser, the in-screen modal card, and the message, list and confirm
popups built on them."""

from collections.abc import Callable

from kivy.core.window import Window
from kivy.graphics import RoundedRectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView

from app.ui.theme import (
    C,
    Divider,
    F,
    Icons,
    S,
    ThemedColor,
    ThemedLabel,
    ThemedMixin,
    fill_background,
    fit_height_to_children,
    fit_height_to_text,
    outline,
    rounded_outline,
    text_width,
)
from app.ui.widgets.rows import SliderRow
from app.ui.widgets.styled_button import StyledButton, cancel_button, pick_row


def paint_panel(widget) -> None:
    """The modal panel every popup and in-screen modal card is drawn on: the screen colour, rounded, with a border
    edge, following the widget's size, position and theme switches."""
    with widget.canvas.before:
        ThemedColor(C.BG)
        fill = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[S.RADIUS])
        ThemedColor(C.BORDER)
        edge = outline((*widget.pos, *widget.size), S.RADIUS, dp(1))

    def _place(*_a):
        fill.pos, fill.size = widget.pos, widget.size
        edge.points = rounded_outline(widget.x, widget.y, widget.width, widget.height, S.RADIUS)

    widget.bind(pos=_place, size=_place)


_MODAL_PAD = dp(12)  # Popup's frame padding, so in-screen modal cards match it
_KEYBOARD = 0.4  # of the window's height, left free for a phone's on-screen keyboard: 0.39 on a 1080x2344 one


def _middle_above_keyboard() -> float:
    """The middle of the space above a phone's on-screen keyboard, in the window: for a dialog with buttons under a text
    field, as Android keeps only the field itself in sight. The dialog stands there before the keyboard opens: Android
    is told the field's place once, then."""
    return Window.height * (1 + _KEYBOARD) / 2


class ModalScrim(AnchorLayout):
    """The dimmed backdrop of an in-screen modal (session end, connection, loading): centres its ModalPanel and,
    like a popup's overlay, keeps taps from reaching the screen behind. `above_keyboard`, set before it shows, puts the
    panel in the middle of the space above a phone's on-screen keyboard."""

    above_keyboard = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        fill_background(self, C.BG_OVERLAY)

    def do_layout(self, *args) -> None:
        super().do_layout(*args)
        if self.above_keyboard:
            _x, middle = self.to_widget(0, _middle_above_keyboard())
            for child in self.children:  # its top never above the backdrop's
                child.center_y = min(middle, self.top - self.padding[1] - child.height / 2)

    def on_touch_down(self, touch):
        if self.width <= 0 or self.height <= 0:  # collapsed (hidden): collide_point is still true at its origin
            return False
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)


class ModalPanel(BoxLayout):
    """An in-screen modal card (session end, connection, loading): the popup panel, title and separator, so it looks
    like every ThemedPopup. Its height follows its content."""

    def __init__(self, title: str = "", **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", _MODAL_PAD)
        kwargs.setdefault("spacing", S.GAP)
        super().__init__(**kwargs)
        fit_height_to_children(self)
        paint_panel(self)
        self.title_label = None
        if title:
            self.title_label = ThemedLabel(text=title, font_size=F.H3, bold=True, color=C.TEXT, halign="center",
                                           size_hint_y=None)
            fit_height_to_text(self.title_label, extra=dp(8))
            self.add_widget(self.title_label)
            self.add_widget(Divider())


_MESSAGE_WIDTH = 0.85  # a message popup's share of the window's width
POPUP_MAX_HEIGHT = 0.85  # a popup's share of the window at most: past it, its content scrolls
_ROW_H = S.TOUCH  # a list popup's row that brings no height


class ThemedPopup(ThemedMixin, Popup):
    """The app's popup: the modal panel (paint_panel) over the theme's dimmed screen, with a bold centred title.

    `above_keyboard`, set before it opens, puts it in the middle of the space above a phone's on-screen keyboard."""

    above_keyboard = False

    def __init__(self, **kwargs):
        kwargs.setdefault("background", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))  # paint_panel draws the window behind Popup's frame
        kwargs.setdefault("overlay_color", C.BG_OVERLAY)
        kwargs.setdefault("title_color", C.TEXT)
        kwargs.setdefault("title_size", F.H3)
        kwargs.setdefault("title_align", "center")
        kwargs.setdefault("separator_color", C.BORDER)
        kwargs.setdefault("separator_height", dp(1))
        fit = ((kwargs.get("size_hint", (1, 1))[1] is None or ("size_hint_y" in kwargs and kwargs["size_hint_y"] is None))
               and "height" not in kwargs)
        super().__init__(**kwargs)
        frame = self._container.parent  # the title / separator / content grid from Popup's kv rule
        paint_panel(frame)
        self._title_label = next(w for w in frame.children if isinstance(w, Label))
        self._title_label.bold = True
        self._fitted = None  # the content whose minimum_height the height follows
        if fit:  # size_hint=(w, None) and no height: as tall as the content, up to POPUP_MAX_HEIGHT
            self._title_label.bind(height=self._fit_height)
            self.bind(content=self._fit_height)
            self.bind(on_open=lambda *_a: Window.bind(size=self._fit_height),
                      on_dismiss=lambda *_a: Window.unbind(size=self._fit_height))
            self._fit_height()

    def open(self, *args, **kwargs) -> None:
        super().open(*args, **kwargs)
        self._align_center()  # Kivy's open() puts it in the middle itself

    def _align_center(self, *args) -> None:
        """Kivy's, called on each change of its size, its place or the window's."""
        if not (self._is_open and self.above_keyboard):
            super()._align_center(*args)
            return
        self.center = Window.center[0], min(_middle_above_keyboard(), Window.height - self.height / 2)

    def _fit_height(self, *_a) -> None:
        content = self.content
        if content is not self._fitted:
            if self._fitted is not None:
                self._fitted.unbind(minimum_height=self._fit_height)
            self._fitted = content
            if content is not None and "minimum_height" in content.properties():
                content.bind(minimum_height=self._fit_height)
        if content is None or "minimum_height" not in content.properties():
            return
        frame = self._container.parent
        chrome = frame.padding[1] + frame.padding[3] + self._title_label.height + dp(4)  # + the separator row
        self.height = min(content.minimum_height + chrome, Window.height * POPUP_MAX_HEIGHT)


class ThemedFileChooser(FileChooserListView):
    """FileChooserListView with its entries in the theme's text colour (Kivy draws them white, unreadable on a light
    panel)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._paint()
        C.add_listener(self._paint)

    def _paint(self) -> None:
        for w in self.walk(restrict=True):  # the Name / Size column headers; the entries' own colours over them
            if isinstance(w, Label):
                w.color = C.TEXT_SECONDARY
        for node in self._items:
            self._paint_entry(node)

    def on_entry_added(self, node, parent=None):
        self._paint_entry(node)
        super().on_entry_added(node, parent)

    @staticmethod
    def _paint_entry(node) -> None:
        node.color_selected = (*C.SELECTED[:3], 0.3)  # Kivy's fixed grey made a selected name dark on dark
        for w in node.walk(restrict=True):
            if isinstance(w, Label):
                w.color = C.TEXT
                if w.size_hint_x is None:  # the size: Kivy's 100 px wrapped "14 MB" on a dense screen
                    w.width = text_width(w.text, w.font_size, font_name=w.font_name) + S.GAP


def make_scroll_popup(  # noqa: PLR0913 - none follows from another
        title, rows, footer=None, *, width_hint=0.85, auto_dismiss=True, as_tall_as=None):
    """Popup with a vertically-scrolling list of `rows` and an optional pinned `footer`, as tall as they are, up to
    POPUP_MAX_HEIGHT of the window: a longer list scrolls. It follows their heights, so a row its layout sizes later,
    or one that changes while it is open, is shown whole (a widget with no height that isn't a layout, which sizes
    itself, takes _ROW_H). `as_tall_as` gives the rows whose heights it follows in place of `rows`: one that swaps what a
    row holds keeps its size and place. Returns the Popup."""
    inner = BoxLayout(orientation="vertical", spacing=S.GAP, size_hint_y=None)
    fit_height_to_children(inner)
    for w in rows:
        _fix_height(w)
        inner.add_widget(w)
    scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
    scroll.add_widget(inner)
    body = BoxLayout(orientation="vertical", spacing=S.GAP, padding=S.GAP)
    body.add_widget(scroll)
    parts = list(rows if as_tall_as is None else as_tall_as)
    if footer is not None:
        _fix_height(footer)
        body.add_widget(footer)
        parts.append(footer)
    # A height given: ThemedPopup's own fit follows its content's minimum_height, which leaves the scroll view out.
    popup = ThemedPopup(title=title, content=body, size_hint=(width_hint, None), height=0, auto_dismiss=auto_dismiss)

    def fit(*_a) -> None:
        content_h = sum(w.height + S.GAP for w in parts) + dp(90)  # + the title bar and the padding
        popup.height = min(content_h, Window.height * POPUP_MAX_HEIGHT)

    for w in parts:
        w.bind(height=fit)
    fit()
    return popup


def _fix_height(widget) -> None:
    widget.size_hint_y = None
    if not widget.height and "minimum_height" not in widget.properties():  # an empty layout stays empty
        widget.height = _ROW_H


def pick_one_popup(  # noqa: PLR0913 - what it lists, what it says around that
        title: str, options, current, on_choose: Callable, empty: str = "", note: str = "") -> ThemedPopup:
    """Opens a list to pick one of `options`, (label, value) pairs, the value in use ticked: a tap closes it and hands the
    value on, Cancel leaves it. With no options `empty` says so; `note` is a line under them."""
    rows = []
    for label, value in options:
        row = pick_row(label, Icons.CHECK if value == current else "")
        row.bind(on_release=lambda *_a, v=value: (popup.dismiss(), on_choose(v)))
        rows.append(row)
    if line := note if rows else empty:
        label = ThemedLabel(text=line, font_size=F.SMALL, color=C.TEXT_MUTED, size_hint_y=None)
        fit_height_to_text(label)
        rows.append(label)
    cancel = cancel_button()
    popup = make_scroll_popup(title, rows, footer=cancel)
    cancel.bind(on_release=popup.dismiss)
    popup.open()
    return popup


def button_row(dismiss, *actions) -> BoxLayout:
    """A modal's buttons in the one order: its way out on the left, its action on the right, as Android's dialogs."""
    row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
    for button in (dismiss, *actions):
        row.add_widget(button)
    return row


def file_dialog(title: str, chooser, action, *rows, size_hint=(0.9, 0.9)) -> ThemedPopup:
    """A file chooser (or what stands in its place) over `rows` and the buttons, Cancel closing it; its caller binds
    `action` and opens it. With no height in `size_hint` it is as tall as they are."""
    cancel = cancel_button()
    content = BoxLayout(orientation="vertical", spacing=S.GAP, padding=S.GAP)
    for widget in (chooser, *rows, button_row(cancel, action)):
        content.add_widget(widget)
    popup = ThemedPopup(title=title, content=content, size_hint=size_hint)
    cancel.bind(on_release=popup.dismiss)
    return popup


def make_message_popup(title, message, buttons, *, rows=(), auto_dismiss=True):
    """Message modal with a row of `buttons` (button_row's order), and `rows` of its own controls under the text; the
    text wraps and scrolls, so no line is ever silently dropped."""
    label = ThemedLabel(text=message, font_size=F.BODY, halign="center", valign="top",
                        color=C.TEXT, size_hint_y=None)
    # Measure the wrapped text now so the popup sizes to it (capped; beyond that it scrolls).
    label.text_size = (Window.width * _MESSAGE_WIDTH - dp(48), None)
    label.texture_update()
    label.height = label.texture_size[1]
    fit_height_to_text(label)
    return make_scroll_popup(title, [label, *rows], footer=button_row(*buttons), width_hint=_MESSAGE_WIDTH,
                             auto_dismiss=auto_dismiss)


def info_popup(title: str, message: str) -> ThemedPopup:
    """Opens a message to read, closed by its OK or a tap beside it."""
    ok = StyledButton(text="OK", bg_color=C.GO)
    popup = make_message_popup(title, message, [ok])
    ok.bind(on_release=popup.dismiss)
    popup.open()
    return popup


def value_popup(
        title: str, rows: list, slider: SliderRow, *, set_text: Callable[[int], str], on_set: Callable[[int], None]):
    """A number to set: quick picks in `rows`, which set it at once, and `slider` for any other, set by the button that
    names it (`set_text`); Cancel, or any other close, leaves it. Returns the popup, for the quick picks to close."""
    set_button = StyledButton(text=set_text(slider.value), bg_color=C.GO)
    slider.slider.bind(value=lambda *_a: setattr(set_button, "text", set_text(slider.value)))
    cancel = cancel_button()
    popup = make_scroll_popup(title, [*rows, slider], footer=button_row(cancel, set_button))
    cancel.bind(on_release=popup.dismiss)
    set_button.bind(on_release=lambda *_a: (popup.dismiss(), on_set(slider.value)))
    return popup


def confirm_popup(  # noqa: PLR0913 - none follows from another
        title, message, ok_text, on_ok, *, ok_color=None, on_cancel=None):
    """The one confirm: OK runs on_ok; every other close (Cancel, a tap outside, Android back) runs on_cancel."""
    return choice_popup(title, message, [(ok_text, ok_color, on_ok)], on_cancel=on_cancel)


def decide_once(popup, on_cancel=None):
    """What a popup's buttons give their action to: the first one closes the popup and runs, and any other close runs
    on_cancel. Nothing after that does anything, because Kivy still delivers taps to a popup while it fades out."""
    decided = []

    def _chose(action):
        if decided:
            return
        decided.append(action)
        popup.dismiss()
        action()

    def _closed(*_a):
        if not decided:
            decided.append("cancel")
            if on_cancel is not None:
                on_cancel()

    popup.bind(on_dismiss=_closed)
    return _chose


def choice_popup(title, message, choices, *, on_cancel=None, cancel_text="Cancel"):
    """A message with Cancel and a button per (text, colour or None for GO, action): a button runs its action;
    every other close (Cancel, a tap outside, Android back) runs on_cancel. It decides once (`decide_once`)."""
    buttons = [StyledButton(text=text, bg_color=colour or C.GO) for text, colour, _action in choices]
    cancel_btn = cancel_button(cancel_text)
    popup = make_message_popup(title, message, [cancel_btn, *buttons])
    chose = decide_once(popup, on_cancel)
    for button, (_text, _colour, action) in zip(buttons, choices, strict=True):
        button.bind(on_release=lambda *_a, action=action: chose(action))
    cancel_btn.bind(on_release=popup.dismiss)
    popup.open()
    return popup
