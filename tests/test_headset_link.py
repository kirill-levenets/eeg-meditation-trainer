"""The headset's label on the Session screen and its status line in Settings show the stream's link, also outside a
session: the link outlives sessions, and its reader reconnects or gives up on its own. The label's marker tells the
link and whether a session records on it."""
import pytest
from kivy.clock import Clock

from app.eeg.neurosky_stream import NeuroSkyStream
from app.ui.theme import THEMES, C, with_contrast
from app.ui.theme import _contrast as contrast
from tests._app import (
    HEADSET,
    HeadsetSession,
    calls_of,
    frames,
    on_window,
    start_connecting,
    start_ticked_by_hand,
)


class Link:
    """The real stream's link as the test sets it (`up`), outside a session."""

    def __init__(self, monkeypatch, up: bool = False) -> None:
        self.up = up
        monkeypatch.setattr(NeuroSkyStream, "is_connected", property(lambda _stream: self.up))


def _shown(app) -> tuple[str, tuple[str, str], str, str]:
    """(the Session screen's headset label, its marker, Settings › Device's status line, the line under it)."""
    device, label = app._settings_screen.device, app._live_screen.header._device_label
    return label.text, label.marker, device._device_status_label.text, device._device_meta_label.text


def _watch(app) -> None:
    """One run of the headset's link watch, as its 1 s Clock interval runs it."""
    app._headset._watch_link(1.0)


NAME = HEADSET[1]
CONNECTED = (NAME, ("dot", "CONNECTED"), f"Connected: {NAME}", "Sessions use the headset")
RECORDING = (NAME, ("dot", "RECORDING"), f"Connected: {NAME}", "Sessions use the headset")
NOT_CONNECTED = (NAME, ("ring", "TEXT_SECONDARY"), "Not connected", f"Selected: {NAME}")
CONNECTING = ("ring", "CONNECTING")
ON_DEMO = ("Demo", ("ring", "TEXT_SECONDARY"))  # the label and its marker, whatever the headset's link is


def test_a_session_that_ended_with_its_link_up_shows_the_headset_connected(fresh_app, monkeypatch):
    session = HeadsetSession(fresh_app, monkeypatch)
    session.tick()
    assert _shown(fresh_app) == RECORDING
    fresh_app._session.timer.set_enabled(True)
    fresh_app._session.timer.remaining_seconds = 0.1
    session.tick()
    frames()
    assert not fresh_app._session.live()
    assert _shown(fresh_app) == CONNECTED  # the link is kept: the next Start begins at once


def test_after_a_session_the_labels_follow_the_link_dropping_and_coming_back(fresh_app, monkeypatch):
    session = HeadsetSession(fresh_app, monkeypatch)
    session.tick()
    fresh_app._session.timer.set_enabled(True)
    fresh_app._session.timer.remaining_seconds = 0.1
    session.tick()
    frames()
    session.connected = False  # the headset switched off: its reader gives up
    _watch(fresh_app)
    assert _shown(fresh_app) == NOT_CONNECTED
    session.connected = True  # the reader reconnected
    _watch(fresh_app)
    assert _shown(fresh_app) == CONNECTED


def test_a_link_that_comes_up_outside_a_session_shows(fresh_app, monkeypatch):
    link = Link(monkeypatch)
    fresh_app._real_stream.set_device(*HEADSET)
    fresh_app._headset.show_selected()
    assert _shown(fresh_app) == NOT_CONNECTED
    link.up = True
    _watch(fresh_app)
    assert _shown(fresh_app) == CONNECTED


def test_a_cancelled_start_shows_the_headset_as_it_is_not_disconnected(fresh_app, monkeypatch):
    Link(monkeypatch)
    start_connecting(fresh_app, monkeypatch)
    frames()
    assert fresh_app._live_screen.header._device_label.marker == CONNECTING
    fresh_app._controls.cancel()
    frames()
    assert _shown(fresh_app) == NOT_CONNECTED


def test_while_a_start_waits_for_the_headset_the_watch_leaves_its_label_to_the_session(fresh_app, monkeypatch):
    link = Link(monkeypatch)
    start_connecting(fresh_app, monkeypatch)
    frames()
    link.up = True  # connected, its first data not in yet: the session's wait shows it
    _watch(fresh_app)
    assert fresh_app._live_screen.header._device_label.marker == CONNECTING
    fresh_app._controls.cancel()
    frames()


def test_a_profile_picked_with_its_headset_still_linked_shows_it_connected(fresh_app, monkeypatch):
    Link(monkeypatch, up=True)
    uid = fresh_app._db.create_user("Linked")
    fresh_app._db.set_user_setting(uid, "bt_device_address", HEADSET[0])
    fresh_app._db.set_user_setting(uid, "bt_device_name", NAME)
    fresh_app._activate_user(uid)
    assert _shown(fresh_app) == CONNECTED


@pytest.mark.parametrize("up", [False, True])
def test_a_demo_session_shows_demo_and_no_link_and_its_end_the_headset_again(fresh_app, monkeypatch, up):
    """A link kept from a session on the headset is none of the demo's: Settings alone tells of it."""
    link = Link(monkeypatch, up=up)
    fresh_app._real_stream.set_device(*HEADSET)
    start_ticked_by_hand(fresh_app, ticks=2)
    shown = CONNECTED if up else NOT_CONNECTED
    assert _shown(fresh_app) == (*ON_DEMO, *shown[2:])
    fresh_app._controls.toggle_pause()
    frames()
    assert _shown(fresh_app)[:2] == ON_DEMO
    link.up = not up  # the headset switched on or off meanwhile
    _watch(fresh_app)
    shown = NOT_CONNECTED if up else CONNECTED
    assert _shown(fresh_app) == (*ON_DEMO, *shown[2:])
    fresh_app._controls.stop_and_save()
    frames()
    assert _shown(fresh_app) == shown


def test_with_no_headset_yet_the_labels_say_so(fresh_app):
    fresh_app._headset.show_selected()
    assert _shown(fresh_app) == ("No headset", ("ring", "TEXT_SECONDARY"), "Not connected",
                                 "Start looks for a paired MindWave")


def test_the_watch_runs_every_second_on_the_clock(fresh_app):
    watches = [e for e in Clock.get_events() if e.get_callback() == fresh_app._headset._watch_link]
    assert len(watches) == 1 and watches[0].timeout == 1.0


def test_the_watch_repaints_nothing_while_the_link_stays_as_shown(fresh_app, monkeypatch):
    Link(monkeypatch, up=True)
    fresh_app._real_stream.set_device(*HEADSET)
    fresh_app._headset.show_selected()
    repaints = calls_of(monkeypatch, fresh_app._settings_screen.device, "update_device_status")
    _watch(fresh_app)
    assert repaints == []


def test_a_paused_session_shows_the_headset_connected_and_a_resumed_one_recording(fresh_app, monkeypatch):
    session = HeadsetSession(fresh_app, monkeypatch)
    session.tick()
    fresh_app._controls.toggle_pause()
    frames()
    assert _shown(fresh_app) == CONNECTED  # nothing is recorded while paused
    fresh_app._controls.toggle_pause()
    frames()
    assert _shown(fresh_app) == RECORDING
    fresh_app._controls.stop_and_save()
    frames()


@pytest.mark.parametrize(("link", "recording", "shape", "role"), [
    ("off", False, "ring", "TEXT_SECONDARY"),
    ("off", True, "ring", "TEXT_SECONDARY"),  # never recording without a link
    ("connecting", True, "ring", "CONNECTING"),
    ("connected", False, "dot", "CONNECTED"),
    ("connected", True, "dot", "RECORDING"),
])
def test_the_marker_is_drawn_before_the_name_in_its_colour_on_the_screen(fresh_app, link, recording, shape, role):
    with on_window(fresh_app._float_root):  # laid out: the header's third, wider than the name
        _marker_before_the_name(fresh_app._live_screen.header._device_label, link, recording, shape, role)


def _marker_before_the_name(label, link, recording, shape, role):
    label.set_recording(recording)
    label.show(NAME, link)
    frames()
    assert label.width > 2 * label.texture_size[1], label.size  # one line, with room to spare beside it
    rgb = with_contrast(C.resolve(getattr(C, role)), C.resolve(C.BG))
    assert tuple(label._paint.rgba) == pytest.approx((*rgb, 1))
    (x, y), (diameter, _height) = label._disc.pos, label._disc.size
    cx, cy, radius = x + diameter / 2, y + diameter / 2, diameter / 2
    assert 0 < label._hole.size[0] < diameter
    hole = (*rgb, 1) if shape == "dot" else C.resolve(C.BG)  # filled, or the screen showing through
    assert tuple(label._hole_paint.rgba) == pytest.approx(tuple(hole))
    text_left = label.center_x - label.texture_size[0] / 2  # the padded text's left edge: the marker's slot
    # Before the name, within the pixel Kivy rounds the texture's place to.
    assert text_left <= cx - radius + 1 and cx + radius <= text_left + label.padding[0] + 1
    assert cy == pytest.approx(label.center_y)
    _diameter, gap = label._marker_size()
    assert cx + radius <= _inked_left(label) <= cx + radius + gap + 2  # the name right after it, however wide the label
    label.set_recording(False)


def _inked_left(label) -> float:
    """The window x of the label's leftmost drawn pixel of text."""
    texture = label.texture
    pixels, width = texture.pixels, texture.width
    columns = [x for x in range(width) if any(pixels[(y * width + x) * 4 + 3] for y in range(texture.height))]
    return label.center_x - width / 2 + min(columns)


@pytest.mark.parametrize("role", ["TEXT_SECONDARY", "CONNECTING", "CONNECTED", "RECORDING"])
def test_the_marker_takes_each_theme_s_colour_and_reads_on_its_background(fresh_app, role):
    label = fresh_app._live_screen.header._device_label
    link, recording = {"TEXT_SECONDARY": ("off", False), "CONNECTING": ("connecting", False),
                       "CONNECTED": ("connected", False), "RECORDING": ("connected", True)}[role]
    label.set_recording(recording)
    label.show(NAME, link)
    saved = C.theme_name
    try:
        with on_window(fresh_app._float_root):
            for theme in THEMES:
                C.set_theme(theme)
                bg = C.resolve(C.BG)
                assert tuple(label._paint.rgba) == pytest.approx((*with_contrast(C.resolve(getattr(C, role)), bg), 1))
                assert contrast(label._paint.rgba, bg) >= 2.99
    finally:
        C.set_theme(saved)
        label.set_recording(False)
