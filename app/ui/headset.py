"""The headset the app talks to: which paired MindWave, what its user calls it, Settings → Device's choices, the scan
for a profile's headset and the diagnostics report."""
import threading
from collections.abc import Callable, Mapping
from types import MappingProxyType

from kivy.clock import Clock

from app.config import APP
from app.crash_handler import report_soft_error
from app.eeg import bt_links
from app.logger import logger
from app.ui.app_context import AppContext
from app.ui.device_labels import DEMO_LABEL, MAX_DEVICE_ALIAS, NO_HEADSET, device_label
from app.ui.widgets.popups import choice_popup

# Over Settings › Device's list with no MindWave in it.
NO_MINDWAVE = ("No MindWave among the paired devices. Turn it on and pair it in the system's Bluetooth settings, then "
               "scan again.")
# There, and on Start's retry screen. The scan can't tell its causes apart: none paired, Bluetooth off or not allowed.
NOTHING_LISTED = ("No paired devices found. Check that Bluetooth is on and allowed for this app. If the MindWave isn't "
                  "paired yet, pair it in the system's Bluetooth settings, then try again.")
# Before Android's own question, which names "nearby devices" and no reason.
WHY_BLUETOOTH = ("The app reads your MindWave over Bluetooth, so Android will ask to let it connect to nearby devices. It "
                 "looks only at devices already paired with this phone.\n\nNot now puts it off until you press Start.")
# Settings › Device's banner when a Start's scan finds several MindWaves and none is the profile's.
PICK_PROMPT = "Found {count} MindWave devices.\nPick the one you want to use, then press Start again."


def filter_mindwave(devices: list) -> list:
    """Subset of `devices` whose name looks like a NeuroSky MindWave."""
    out = []
    for dev in devices:
        name = (dev.get("name") or "").lower()
        if "mindwave" in name or "neurosky" in name:
            out.append(dev)
    return out


class Headset:
    """The Bluetooth link is always to the selected headset (NeuroSkyStream.set_device closes another), a switch is
    refused while a session runs, and the selected headset is the active profile's own or none. A headset's alias is
    the same for every profile: it is the same headset whoever uses it."""

    def __init__(self, ctx: AppContext, stream, device_section, session_header, *,
                 serial_override: Callable[[], str | None]) -> None:
        self._ctx = ctx
        self.stream = stream  # the link to the selected headset: it outlives sessions
        self._device_section = device_section
        self._session_header = session_header  # the Session screen's
        self._serial_override = serial_override
        # address -> the name its user gave the headset; replaced, never changed in place (the session's runner reads it)
        self.aliases: Mapping[str, str] = MappingProxyType({})
        # Moved by a profile load, a pick and each profile scan: a profile scan applies while current.
        self._scan_seq = 0
        self._shown_link: bool | None = None  # the link the labels show; None: none shown yet
        Clock.schedule_interval(self._watch_link, 1.0)

    def load_aliases(self) -> None:
        self.aliases = MappingProxyType(self._ctx.db.get_headset_names())

    def name(self) -> str:
        """The selected headset as its user calls it, or that there is none."""
        stream = self.stream
        return device_label(stream._device_address or "", stream._device_name, self.aliases) or NO_HEADSET

    def with_aliases(self, devices: list[dict]) -> list[dict]:
        return [{**dev, "alias": self.aliases.get(dev["address"], "")} for dev in devices]

    def list_devices(self, devices: list[dict]) -> None:
        """Settings › Device's list; with no MindWave in it, what to do about it."""
        hint = "" if filter_mindwave(devices) else NO_MINDWAVE if devices else NOTHING_LISTED
        self._device_section.populate_bt_devices(self.with_aliases(devices), hint=hint)

    def state(self) -> tuple[str | None, str | None]:
        """(selected, connected) headset addresses: the stream's link is always to the selected one."""
        stream = self.stream
        return stream._device_address, stream._device_address if stream.is_connected else None

    def ready(self) -> bool:
        """A connect can begin: a headset is selected and Android lets the app reach it. Without the permission a scan
        goes first, which asks for it and waits: a connect gives up while the question is still open."""
        return bool(self.stream._device_address) and not bt_links.missing_permissions()

    def show_selected(self) -> None:
        """The selected headset's name and link on the Session screen and in Settings, a live session's lost link as
        connecting (the reader reconnects). In a demo session the Session screen says Demo, connected to nothing."""
        label, selected = self.name(), self.stream._device_address
        connected = self.stream.is_connected
        self._shown_link = connected
        if self._ctx.session.on_demo():
            self._session_header.update_device_status(False, device_name=DEMO_LABEL)
        else:
            self._session_header.update_device_status(connected, device_name=label,
                                                      connecting=self._ctx.session.live() and not connected)
        if connected:
            self._device_section.update_device_status(True, name=label, meta="Sessions use the headset")
        else:
            self._device_section.update_device_status(
                False, meta=f"Selected: {label}" if selected else "Start looks for a paired MindWave")

    def _watch_link(self, _dt: float) -> None:
        """The labels follow the link, which outlives sessions and whose reader reconnects or gives up on its own; while
        a session runs on it, its ticks do (SessionWatch.follow_link)."""
        if self._ctx.session.live() and not self._ctx.session.on_demo():
            return
        if self.stream.is_connected != self._shown_link:
            self.show_selected()

    def load(self, uid: int) -> None:
        """Select the profile's own headset, or none (closing a link to another profile's) and scan for one. The --serial
        override keeps its device, and a running session (its own profile re-picked) its headset."""
        self._scan_seq += 1
        if self._ctx.session.live():
            return
        if not self._serial_override():
            address = self._ctx.db.get_user_setting(uid, "bt_device_address") or None
            self.stream.set_device(address, self._ctx.db.get_user_setting(uid, "bt_device_name") or "")
        self._device_section.clear_picker_banner()  # it asked the last profile
        self.show_selected()
        if not self.stream._device_address and not bt_links.missing_permissions():
            self.scan()  # without the permission Android would ask, unexplained: Start and Settings' Scan ask when tapped

    def on_scan(self) -> None:
        """Settings → Device's Scan: every paired device, listed; a profile scan still running makes its pick."""
        self.find_paired(self.list_devices)

    def on_select(self, address: str, name: str) -> None:
        """A headset picked in the list, or the one a scan found: the profile's."""
        if address != self.stream._device_address and self._ctx.session.refused("switching headsets"):
            return
        self._scan_seq += 1
        self.stream.set_device(address, name)
        self._device_section.clear_picker_banner()
        self.show_selected()
        logger.info(f"BT device selected: {name} ({address})")
        uid = self._ctx.user_id()
        if uid:
            self._ctx.db.set_user_setting(uid, "bt_device_address", address)
            self._ctx.db.set_user_setting(uid, "bt_device_name", name)

    def on_rename(self, address: str, name: str, text: str) -> None:
        """Name a headset (`name` is its Bluetooth one) for every profile: it is the same headset whoever uses it.
        Blank, or its Bluetooth name, drops the alias."""
        alias = text.strip()[:MAX_DEVICE_ALIAS]
        aliases = {k: v for k, v in self.aliases.items() if k != address}
        if alias and alias != name:
            aliases[address] = alias
        self._ctx.db.set_json_setting("bt_device_aliases", aliases)
        self.aliases = MappingProxyType(aliases)
        self._device_section.relabel_bt_device(address, aliases.get(address, ""))
        logger.info(f"BT device {address} named {aliases.get(address)!r}")
        if address == self.state()[0]:
            self.show_selected()

    def find_paired(self, then: Callable[[list[dict]], None]) -> None:
        """The paired devices, listed off the main thread, to `then` on the main thread ([] when listing fails)."""
        def run():
            try:
                devices = bt_links.scan_paired()
            except Exception as e:  # noqa: BLE001 - a failed scan finds nothing: the headset is picked by hand; logged
                logger.warning(f"BT scan failed: {e}")
                devices = []
            logger.info(f"BT scan found {len(devices)} paired devices")
            Clock.schedule_once(lambda _dt: then(devices))

        threading.Thread(target=run, daemon=True).start()

    def ask_to_pick(self, mindwaves: list[dict]) -> None:
        """A Start's scan found several MindWaves and none is the profile's: Settings › Device asks which."""
        self._ctx.switch_screen("settings")
        self._device_section.focus_device_section(PICK_PROMPT.format(count=len(mindwaves)))

    def adopt(self, devices: list[dict]) -> list[dict]:
        """A scan's paired devices: a single MindWave becomes the profile's headset unless it has one, and Settings →
        Device lists the MindWaves, or every paired device when none is one. Returns the MindWaves."""
        mindwaves = filter_mindwave(devices)
        if len(mindwaves) == 1 and not self.stream._device_address:
            self.on_select(mindwaves[0]["address"], mindwaves[0]["name"])
            logger.info(f"Auto-selected BT device: {mindwaves[0]['name']}")
        self.list_devices(mindwaves or devices)
        return mindwaves

    def scan(self) -> None:
        """Find the profile's headset (`adopt`); nothing comes of a result when another profile
        loaded, a headset was picked, another scan began or a session started meanwhile."""
        self._scan_seq += 1
        seq = self._scan_seq

        def done(devices: list[dict]) -> None:
            if seq != self._scan_seq or self._ctx.session.live():
                logger.info("BT scan result dropped: the headset choice or a session changed while it ran")
                return
            self.adopt(devices)

        self.find_paired(done)

    def explain_bluetooth(self) -> None:
        """A new profile's load scanned for its headset unless Android has yet to allow Bluetooth: a card says why before
        Android asks, and the scan asks."""
        if bt_links.missing_permissions():
            choice_popup("Connect your headset", WHY_BLUETOOTH, [("Continue", None, self.scan)], cancel_text="Not now")

    def on_show_diagnostics(self) -> None:
        """Build a diagnostic report, with the paired devices listed off the main thread, and show it via the
        soft-error dialog; user-initiated, so it bypasses the per-label cooldown."""
        self.find_paired(self._report_diagnostics)

    def _report_diagnostics(self, paired: list[dict]) -> None:
        try:
            paired_summary = "\n".join(
                f"  - {d.get('name') or 'Unknown'}  ({d.get('address')})"
                for d in paired
            ) or "  (none)"
        except Exception:  # noqa: BLE001 - the report says it couldn't list them
            paired_summary = "  (failed to enumerate)"

        current_addr = self.stream._device_address or "(none)"
        current_name = self.stream._device_name or "(none)"
        last_err = self.stream._last_connect_error or "(none)"
        last_packet = self.stream.seconds_since_last_packet
        signal = self.stream._latest_signal_quality
        battery = self.stream._battery_level
        sample_rate = APP.WHITE_NOISE_SAMPLE_RATE
        max_volume = APP.MAX_VOLUME

        detail = (
            f"Demo session running: {self._ctx.session.on_demo()}\n"
            f"Selected device: {current_name} ({current_addr})\n"
            f"Last connect error: {last_err}\n"
            f"Seconds since last packet: {last_packet:.1f}\n"
            f"Latest signal quality: {signal}\n"
            f"Battery level (raw): {battery}\n"
            f"Audio sample rate: {sample_rate} Hz\n"
            f"Max volume: {max_volume}\n"
            f"Paired BT devices ({len(paired)}):\n{paired_summary}\n"
        )

        report_soft_error("user_diagnostics", detail, force=True)
