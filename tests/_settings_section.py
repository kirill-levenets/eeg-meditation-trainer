"""One Settings section built as SettingsScreen builds it, without the other ten (the whole screen is ~390 widgets)."""
from collections.abc import Callable

from kivy.uix.scrollview import ScrollView

from app.ui.widgets.accordion import ThemedAccordion


def settings_section(build: Callable, title: str = "Section"):
    """`build(section)` makes the section object, as SettingsScreen does."""
    scroll = ScrollView()
    accordion = ThemedAccordion()
    scroll.add_widget(accordion)
    return build(accordion.add_section(title, collapsed=True))
