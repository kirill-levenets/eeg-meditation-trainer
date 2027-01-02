"""The Settings screen's accordion: one section open at a time, each a header over its content, and rows that open a page,
in groups."""

from functools import partial

from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from app.ui.theme import C, F, Icons, S, ThemedLabel, fit_height_to_children, fit_height_to_text
from app.ui.widgets.rows import row_chevron
from app.ui.widgets.styled_button import StyledButton


def _heading(title: str, icon: str) -> StyledButton:
    """A row across the screen: the headings touch, one surface, each after its icon, as Android's settings start theirs."""
    return StyledButton(text=title, icon=icon, halign="left", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY,
                        font_size=F.H3, height=S.TOUCH, fills_box=True, bold=True)


class ThemedAccordion(BoxLayout):
    """Custom accordion container — only one section open at a time.

    Usage:
        acc = ThemedAccordion()
        sec = acc.add_section("Device", collapsed=False)
        sec.add_widget(my_widget)
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self._sections = []
        fit_height_to_children(self)

    def add_section(self, title, collapsed=True, icon=""):
        section = _AccordionSection(title=title, collapsed=collapsed, icon=icon,
                                    accordion=self)
        super().add_widget(section)
        self._sections.append(section)
        return section

    def add_group(self, title: str) -> None:
        """What is added next is a group of its own, under its heading: a text, no control."""
        heading = ThemedLabel(text=title, font_size=F.SMALL, bold=True, color=C.TEXT_SECONDARY, halign="left",
                              size_hint_y=None, padding=[S.PAGE_PAD, 2 * S.GAP if self.children else 0, S.PAGE_PAD, S.GAP_SM])
        fit_height_to_text(heading)
        super().add_widget(heading)

    def add_link(self, title: str, icon: str) -> StyledButton:
        """A row among the headings that opens a page: its chevron at the right end, where a fold's is at the left."""
        row = _heading(title, icon)
        row.add_widget(row_chevron())
        super().add_widget(row)
        return row

    def _on_section_open(self, opened_section):
        """Close all other sections when one opens."""
        for sec in self._sections:
            if sec is not opened_section and not sec._collapsed:
                sec._set_collapsed(True, notify=False)

    def scroll_view(self) -> ScrollView | None:
        """The scroll view the accordion is laid out in, as Settings' is."""
        return self.parent if isinstance(self.parent, ScrollView) else None

    def below_top(self, section) -> float:
        """How far the section's top, its header's, is below the top of the scroll view, in px."""
        view = self.scroll_view()
        return self.top - section.top - (1 - view.scroll_y) * (self.height - view.height)

    def keep_in_view(self, section, before: float, _dt=None, frames_left: int = 10, show_content: bool = True) -> None:
        """Once laid out: the header `before` px below the top, an open section moved up as its content needs
        (`show_content`: after a tap on the header)."""
        # Heights settle a frame or more before places do; up to 10 frames (an arbitrary cap).
        if frames_left and any(w._trigger_layout.is_triggered for w in (self, *self._sections, section._content)):
            Clock.schedule_once(partial(self.keep_in_view, section, before, frames_left=frames_left - 1,
                                        show_content=show_content), 0)
            return
        view = self.scroll_view()
        scrollable = self.height - view.height if view is not None else 0
        if scrollable <= 0:
            return
        moved_up = show_content and not section._collapsed
        target = min(before, max(0.0, view.height - section.height)) if moved_up else before
        to = min(1.0, max(0.0, 1 - (self.top - section.top - target) / scrollable))
        view.effect_y.reset(-to * scrollable)  # through the effect: its spring-back would undo a scroll_y set beside it


class _AccordionSection(BoxLayout):
    """One fold of ThemedAccordion: its header over its content, laid out at full height in the page's scroll view."""

    def __init__(self, title="", collapsed=True, icon="", accordion=None, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        fit_height_to_children(self)
        self._collapsed = collapsed
        self._accordion = accordion

        # Header button
        self._header = _heading(title, icon or (Icons.CHEVRON_RIGHT if collapsed else Icons.CHEVRON_DOWN))
        self._header.bind(on_release=self._toggle)
        self._header_icon_text = icon  # user icon (empty = use chevron)
        super().add_widget(self._header)

        # No scroll view of its own: Kivy gives the innermost one the swipe, and one its content's height keeps it.
        self._content = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=S.GAP,
            padding=[S.PAGE_PAD, S.GAP],  # the screen's margin; a finger's room from the headings (ui-design.md, rule 3)
        )
        fit_height_to_children(self._content)
        if not collapsed:
            super().add_widget(self._content)

    def add_widget(self, widget, *args, **kwargs):
        if hasattr(self, "_content"):
            self._content.add_widget(widget, *args, **kwargs)
        else:
            super().add_widget(widget, *args, **kwargs)

    def _toggle(self, *args):
        acc = self._accordion
        view = acc.scroll_view() if acc else None
        before = min(max(acc.below_top(self), 0.0), view.height) if view is not None else 0.0
        if self._collapsed:
            if acc:
                acc._on_section_open(self)
            self._set_collapsed(False)
        else:
            self._set_collapsed(True)
        if view is not None:  # Kivy keeps the scroll fraction, which threw the header off a page that grew or shrank
            Clock.schedule_once(partial(acc.keep_in_view, self, before), 0)

    def open(self):
        """Programmatically expand this section and collapse siblings."""
        if self._accordion:
            self._accordion._on_section_open(self)
        if self._collapsed:
            self._set_collapsed(False)

    def open_at_top(self) -> None:
        """Expanded, its header at the top of the page: for one opened from another screen."""
        self.open()
        Clock.schedule_once(partial(self._accordion.keep_in_view, self, 0.0), 0)

    def keep_place(self) -> None:
        """Called when its content was changed, before that is laid out: open, it stays where it is on the page."""
        accordion = self._accordion
        if not self._collapsed and accordion.scroll_view() is not None:
            Clock.schedule_once(partial(accordion.keep_in_view, self, accordion.below_top(self), show_content=False), 0)

    def _set_collapsed(self, collapsed, notify=True):
        self._collapsed = collapsed
        if collapsed:
            # Detached, not hidden: a hidden widget still takes the taps aimed at the sections beneath.
            if self._content.parent is self:
                self.remove_widget(self._content)
            if not self._header_icon_text:
                self._header.set_icon(Icons.CHEVRON_RIGHT)
        else:
            if self._content.parent is not self:
                super().add_widget(self._content)
            if not self._header_icon_text:
                self._header.set_icon(Icons.CHEVRON_DOWN)
