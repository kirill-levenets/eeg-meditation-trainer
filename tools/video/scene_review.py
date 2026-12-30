"""Not a video scene: the screenshots a UI review works from (docs/architecture/ui-design.md). Every screen and dialog
in each of the four themes at the Normal and the Larger text size, as OUT/PART_NN_stop__theme__size.png. On the demo
database (demo_db.py) it walks the app; on an empty one it takes the first start's profile popup and ends. Run through
run_scene.sh with NO_RECORD=1. EEG_REVIEW_PARTS names the parts to take (session, history, detail, settings), all of
them by default; EEG_REVIEW_QUICK=1 takes one shot a stop (tools/VIDEO.md)."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import itertools
import os
import sys

import demo_link
import scene

demo_link.install()

from kivy.app import App
from kivy.uix.textinput import TextInput

from app.session.session_watch import LOW_BATTERY_ALERT
from app.ui.app_manager import EEGMeditationApp
from app.ui.graph_scroll import GraphAwareScrollView
from app.ui.help_screen import TITLE as HELP
from app.ui.help_screen import HelpScreen
from app.ui.live_session import LiveSessionScreen
from app.ui.program_screen import ProgramScreen, SegmentCard
from app.ui.session_sections.end_card import EndCard
from app.ui.settings_screen import SettingsScreen
from app.ui.settings_sections.programs import ProgramCard
from app.ui.theme import TEXT_SIZES, THEMES, C, F, Icons
from app.ui.widgets.scroll_jump import rest_at
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.user_picker import UserPickerForm

SIZES = (TEXT_SIZES[0], TEXT_SIZES[-1])  # Normal and Larger: what holds at both holds between
SETTLE = 0.6  # seconds a theme or size change is given to redraw (the graphs redraw on a timer)
VARIANTS = len(THEMES) * len(SIZES)
CONNECTING_HOLD = VARIANTS * (SETTLE + 0.2) + 8  # the simulated headset connects after the connecting card's shots
PAGE_STEP = 0.85  # of a screen: the rest is shown twice, so a row cut at one shot's edge is whole in the next
PAGES = 3  # of a Settings section or the help: what is longer is more of one layout
QUICK = bool(os.environ.get("EEG_REVIEW_QUICK"))  # one shot a stop: the walk itself, checked fast


def page_tops(view, start=None) -> list[float]:
    """How far below its top a scrolled page is shot to show all of it from `start` (a widget in it; its top without
    one) to its end, a screen at a time."""
    content = view.children[0]
    span = max(0.0, content.height - view.height)
    first = 0.0 if start is None else content.to_window(0, content.top)[1] - start.to_window(0, start.top)[1]
    tops = [min(first, span)]
    while tops[-1] < span:
        tops.append(min(tops[-1] + view.height * PAGE_STEP, span))
    return tops


def show_from(view, top: float) -> None:
    span = max(0.0, view.children[0].height - view.height)
    rest_at(view, 1 - top / span if span else 1)


class Shots:
    """A part's shots: OUT/PART_NN_stop__theme__size.png, the stops numbered in the part's order."""

    def __init__(self, d, part: str) -> None:
        self._d, self._part, self._numbers = d, part, itertools.count(1)

    def __call__(self, stop: str, again=None, page=None, start=None, most=None):
        """The screen as it stands, in each theme at each size. `again()` brings back what doesn't last (a toast).
        `page`, a scrolled page taller than the screen, is shot a screen at a time from `start` (page_tops), the
        later ones as ..._p2, _p3: a larger text makes more of them; at most `most` of them."""
        d, name = self._d, f"{self._part}_{next(self._numbers):02d}_{stop}"
        theme, scale = C.theme_name, F.SCALE
        yield d.hide_cursor()
        for size, size_name in SIZES[:1] if QUICK else SIZES:
            F.set_scale(size)
            for look in [theme] if QUICK else THEMES:
                C.set_theme(look)
                yield SETTLE
                if again is not None:
                    yield from again()
                shot = f"{name}__{look.lower().replace(' ', '_')}__{size_name.lower()}"
                if page is None:
                    yield d.shot(shot)
                    continue
                for number, top in enumerate(page_tops(page, start)[:most], 1):
                    show_from(page, top)
                    yield 0.3
                    yield d.shot(shot if number == 1 else f"{shot}_p{number}")
        F.set_scale(scale)
        C.set_theme(theme)
        yield SETTLE
        if page is not None:
            show_from(page, page_tops(page, start)[0])
            yield 0.3


def button(d, text: str):
    return d.need(text=text, cls=StyledButton)


def in_popup(d, text: str):
    """The button with this text in a popup."""
    return d.need(text=text, cls=StyledButton, where=lambda w: d.popup_of(w) is not None)


def tap_on(d, page, widget):
    """A tap on a widget of a scrolled page, brought into view first."""
    page.scroll_to(widget, animate=False)
    yield 0.4
    yield from d.tap(widget)


def rows(d) -> list:
    """History's session rows, the top one first."""
    return sorted(d.each(where=d.is_history_row), key=lambda w: -d.rect(w)[1])


def session(d, shots):
    yield from d.tap(d.nav("Session"))
    yield 1.0
    yield from shots("idle")
    tips = App.get_running_app()._tips
    tips._load(frozenset())
    yield 0.6
    yield from shots("tip")
    d.close_tips(App.get_running_app())
    yield from d.tap(d.need(where=lambda w: type(w).__name__ == "ControlBar").picker.button)
    yield 1.0
    yield from shots("picker_timer")
    yield from d.tap(in_popup(d, "Program"))
    yield 0.6
    yield from shots("picker_program")
    yield from d.tap(in_popup(d, "Timer"))
    yield 0.6
    yield from d.tap(in_popup(d, "10 min"))
    yield 1.0
    yield from d.tap(d.need(where=lambda w: type(w).__name__ == "_TargetSlot"))
    yield 1.0
    yield from shots("target_picker")
    yield from d.tap(in_popup(d, "Cancel"))
    yield 0.8
    demo_link.CONNECT_SECONDS = CONNECTING_HOLD
    yield from d.tap(button(d, "Start"))
    yield from d.wait_for(lambda: d.find(where=d.is_connecting) is not None, 5, "the connecting card")
    yield from shots("connecting")
    yield from d.wait_for(lambda: d.find(where=d.is_connecting) is None, CONNECTING_HOLD + 15, "the headset's data")
    yield from d.wait_for(lambda: d.find(text="Shamatha") is not None, 60, "the Shamatha badge")
    yield from shots("running")
    yield from d.tap(button(d, "Avg"))
    yield 0.6
    yield from shots("stats_avg")
    yield from d.tap(button(d, "Live"))
    yield from d.tap(button(d, "EEG signal"))
    yield 1.5
    yield from shots("eeg_signal")
    yield from d.tap(button(d, "Metrics"))
    yield 1.0
    screen = d.need(cls=LiveSessionScreen)
    screen.show_alert(LOW_BATTERY_ALERT.format(pct=19))  # staged: the simulated headset reports no battery
    yield 0.6
    yield from shots("alert")
    screen.hide_alert()
    yield from d.tap(button(d, "Pause"))
    yield 0.6
    yield from shots("paused")
    yield from d.tap(button(d, "Resume"))
    yield 1.0
    yield from d.tap(button(d, "Stop"))
    yield 1.0
    yield from shots("stop_confirm")
    yield from d.tap(in_popup(d, "Stop"))
    yield 1.5
    card = d.need(cls=EndCard)
    yield from shots("end_card")
    yield from d.tap(card.ok_btn)
    yield 1.5


def history(d, shots):
    yield from d.tap(d.nav("History"))
    yield 1.5
    yield from shots("calendar")
    yield from d.tap(button(d, "Days"))
    yield 1.2
    yield from shots("14_days")
    yield from d.tap(button(d, "Weeks"))
    yield 1.0
    yield from d.tap(d.need(where=lambda w: type(w).__name__ == "CalendarHeatmap"), 0.93, 0.7)
    yield 1.0
    yield from shots("day_picked")
    yield from d.tap(button(d, "Show all"))
    yield 1.0
    yield from d.tap(button(d, "Select"))
    yield 1.0
    first, second = rows(d)[:2]
    yield from d.tap(first)
    yield from d.tap(second)
    yield 0.6
    yield from shots("select_mode")
    yield from labels_and_a_set(d, shots)


def labels_and_a_set(d, shots):
    """From Select mode with two sessions ticked: a label made and put on them, the two combined into a set, then
    what History shows of both."""
    yield from d.tap(button(d, "Label 2"))
    yield 1.0
    yield from shots("label_picker")
    yield from d.type_into(d.need(cls=TextInput, where=lambda w: d.popup_of(w) is not None), "Morning", per_char=0.02)
    yield from d.tap(in_popup(d, "Add"))
    yield 1.0
    yield from d.tap(in_popup(d, "Done"))
    yield 1.0
    yield from d.tap(button(d, "Make a set"))
    yield 4.0  # its toast gone
    yield from shots("a_set_and_labels")
    yield from d.tap(button(d, "Label"))
    yield 1.0
    yield from shots("label_filter")
    yield from d.tap(in_popup(d, "Done"))
    yield 0.8
    yield from d.tap(d.need(where=d.is_set_row))
    yield 2.5
    yield from shots("set_detail")
    yield from tap_on(d, d.need(cls=GraphAwareScrollView), button(d, "Delete set"))
    yield 1.0
    yield from shots("set_delete_choice")
    yield from d.tap(in_popup(d, "Cancel"))
    yield 0.8
    yield from d.tap(button(d, "Back"))
    yield 1.0


def share_toast(d, page):
    """The session shown saved as a file, which answers with a toast."""
    yield from tap_on(d, page, button(d, "Share session"))
    yield 0.8
    yield from d.tap(in_popup(d, "Save"))
    yield d.hide_cursor()
    yield 0.6


def detail(d, shots):
    yield from d.tap(d.nav("History"))
    yield 1.5
    yield from d.tap(rows(d)[0])
    yield 2.5
    page = d.need(cls=GraphAwareScrollView)
    yield from shots("page", page=page)
    pencil = d.need(cls=StyledButton, where=lambda w: w.icon == Icons.PENCIL)
    yield from tap_on(d, page, pencil)
    yield 1.0
    yield from shots("renamed")
    yield from tap_on(d, page, pencil)
    yield 0.6
    yield from tap_on(d, page, button(d, "Delete session"))
    yield 1.0
    yield from shots("delete_confirm")
    yield from d.tap(in_popup(d, "Cancel"))
    yield 0.8
    yield from tap_on(d, page, button(d, "Share session"))
    yield 1.0
    yield from shots("share_dialog")
    yield from d.tap(in_popup(d, "Cancel"))
    yield 0.8
    yield from shots("share_toast", again=lambda: share_toast(d, page))
    yield 3.0


def profile_toast(d):
    """A tap on the profile in use, which answers with a toast; found anew each time: a pick rebuilds the list."""
    yield from d.tap(d.need(cls=StyledButton, where=lambda w: w.text.endswith("sessions)")))
    yield d.hide_cursor()
    yield 0.3


def program_page(d, shots):
    """A program's page and a segment's dialog, then back in Settings."""
    page = d.need(cls=ProgramScreen)
    yield from shots("program_page", page=page._scroll)
    yield from d.tap(d.need(cls=SegmentCard))
    yield 1.0
    yield from shots("segment_dialog")
    yield from d.tap(in_popup(d, "Cancel"))
    yield 0.8
    yield from d.tap(button(d, "Programs"))
    yield 0.8


def program_deleted(d):
    """The first program deleted, the one before brought back: the toast is gone sooner than eight shots take."""
    if (undo := d.find(text="Undo", cls=StyledButton)) is not None:
        yield from d.tap(undo)
        yield 0.6
    yield from d.tap(d.need(cls=ProgramCard))
    yield 0.8
    yield from tap_on(d, d.need(cls=ProgramScreen)._scroll, button(d, "Delete program"))
    yield 0.6


def settings(d, shots):
    yield from d.tap(d.nav("Settings"))
    yield 1.0
    screen = d.need(cls=SettingsScreen)
    page = screen._settings_scroll
    for section in screen._accordion._sections:
        page.scroll_to(section._header, padding=0, animate=False)
        yield 0.3
        if section._collapsed:
            yield from d.tap(section._header)
            yield 1.0
        title = section._header.text
        yield from shots(title.split()[0].lower(), page=page, start=section._header, most=PAGES)
        if title.startswith("User"):
            yield from shots("toast", again=lambda: profile_toast(d))
            yield 3.0
        elif title == "Programs":
            yield from tap_on(d, page, d.need(cls=ProgramCard))
            yield 1.0
            yield from program_page(d, shots)
            yield from shots("undo_toast", again=lambda: program_deleted(d))
            yield from d.tap(button(d, "Undo"))
            yield 0.6
        elif title == "Device":
            yield from tap_on(d, page, button(d, "Show diagnostics"))
            yield 1.0
            yield from shots("diagnostic_dialog")
            yield from d.tap(in_popup(d, "Close"))
            yield 0.8
        elif title.startswith("Data"):
            yield from tap_on(d, page, button(d, "Restore database"))
            yield 1.0
            yield from shots("restore_chooser")
            yield from d.tap(in_popup(d, "Cancel"))
            yield 0.8
        elif title == "Audio":
            yield from tap_on(d, page, button(d, "Rain"))
            yield 1.0
            yield from shots("sound_picker")
            yield from d.tap(in_popup(d, "Cancel"))
            yield 0.8
    yield from tap_on(d, page, button(d, HELP))
    yield 1.0
    topics = d.need(cls=HelpScreen)
    yield from shots("help", page=topics._scroll, most=PAGES)
    topics.show_topic("connect")
    yield 0.6
    yield from shots("help_topic", page=topics._scroll, most=PAGES)


PARTS = {"session": session, "history": history, "detail": detail, "settings": settings}


def steps(d, app):
    yield 2.0
    if d.find(cls=UserPickerForm, where=lambda w: d.popup_of(w) is not None) is not None:
        yield from Shots(d, "0_first_start")("profile")
        return
    wanted = [part for part in os.environ.get("EEG_REVIEW_PARTS", ",".join(PARTS)).split(",") if part]
    unknown = set(wanted) - set(PARTS)
    if unknown:
        raise ValueError(f"no part {sorted(unknown)}; the parts: {', '.join(PARTS)}")
    for index, (part, take) in enumerate(PARTS.items(), 1):
        if part in wanted:
            yield from take(d, Shots(d, f"{index}_{part}"))


if __name__ == "__main__":
    scene.Director(sys.argv[1], timeout=1200).run(EEGMeditationApp(), steps)
