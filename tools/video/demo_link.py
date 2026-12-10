"""A simulated MindWave behind the app's Bluetooth link, for the demo video: one paired headset, and a link that
connects after a moment and streams ThinkGear packets built from the mock generator, in real time. Everything above
the link (the scan, the stream, the parser, the UI) is the app's own code."""
import logging
import random
import struct
import threading
import time

from app.eeg import bt_links
from app.eeg.band_spec import BAND_KEYS
from app.eeg.mock_stream_v2 import BrainStateV2, MockEEGStream, _attention_meditation

log = logging.getLogger("demo_link")

HEADSET = {"name": "MindWave Mobile", "address": "00:00:5E:00:53:01"}  # an address from the documentation range
CONNECT_SECONDS = 2.5
RAW_HZ = 512
RAW_SCALE = 6.0  # the mock waveform's units to ThinkGear raw counts (arbitrary: a trace of plausible height)
SEED = 181  # arbitrary: one fixed noise sequence, so a re-recorded scene shows the same curve
# The headset's state through a session: (state weights, seconds), blends of the mock's states. Medians of the
# Shamatha score with each blend held (measured on the mock, 2026-12-08): distracted 12, focused 45, focused/relaxed 0.4 77, 0.6 95, 0.75 111,
# relaxed 152. A session starts restless, settles above the default threshold (80), lapses, and settles again.
SCRIPT = [({"distracted": 0.5, "focused": 0.5}, 6), ({"focused": 1.0}, 6), ({"focused": 0.4, "relaxed": 0.6}, 12),
          ({"focused": 0.25, "relaxed": 0.75}, 22), ({"focused": 1.0}, 7), ({"focused": 0.4, "relaxed": 0.6}, 600)]
_STATES = {name: mults for name, mults, _dur in BrainStateV2.STATES}


def blend(weights: dict[str, float]) -> dict[str, float]:
    """The band multipliers of a weighted blend of the mock's states."""
    bands = next(iter(_STATES.values())).keys()
    return {band: sum(_STATES[name][band] * w for name, w in weights.items()) for band in bands}


class ScriptedMock(MockEEGStream):
    """The mock generator walking SCRIPT's states in order instead of picking them at random."""

    def __init__(self, script=SCRIPT, virtual_clock: bool = False) -> None:
        self._script = script
        self._step = 0
        self._virtual = virtual_clock  # time from the samples taken (0.5 s each): a session made faster than real time
        super().__init__()

    def read_sample(self) -> dict[str, float]:
        if not self._virtual:
            return super().read_sample()
        t = self._sample_count * 0.5
        self._sample_count += 1
        self._advance_state(0.5)
        sample: dict = {"timestamp": t, **self._band_powers(t)}
        sample["raw_eeg_waveform"] = self._waveform(t, sample)
        sample["attention"], sample["meditation"] = _attention_meditation(sample)
        return sample

    def _init_state(self) -> None:
        self._step = 0
        mults = blend(self._script[0][0])
        self._curr_multipliers, self._prev_multipliers = mults, dict(mults)
        self._state_duration = self._script[0][1]
        self._state_timer = 0.0
        self._transition_progress = 1.0
        self._regenerate_frequencies()

    def _advance_state(self, dt: float) -> None:
        self._state_timer += dt
        if self._transition_progress < 1.0:
            self._transition_progress = min(1.0, self._transition_progress + dt / self._transition_duration)
        if self._state_timer < self._state_duration or self._step == len(self._script) - 1:
            return
        self._state_timer = 0.0
        self._prev_multipliers = self._get_effective_multipliers()
        self._step += 1
        weights, seconds = self._script[self._step]
        self._curr_multipliers = blend(weights)
        self._state_duration = seconds
        self._transition_progress = 0.0
        self._transition_duration = 4.0
        self._regenerate_frequencies()


def packet(payload: bytes) -> bytes:
    """One ThinkGear packet: two sync bytes, the payload's length, the payload, its checksum."""
    return bytes([0xAA, 0xAA, len(payload)]) + payload + bytes([(~sum(payload)) & 0xFF])


def raw_packet(value: int) -> bytes:
    """A raw-wave row (0x80): one signed 16-bit sample, big-endian."""
    return packet(bytes([0x80, 0x02]) + struct.pack(">h", max(-2048, min(2047, value))))


def second_packet(sample: dict) -> bytes:
    """The once-a-second packet: signal quality (good), the eight band powers (0x83), attention, meditation."""
    bands = b"".join(max(0, min(0xFFFFFF, int(sample[key]))).to_bytes(3, "big") for key in BAND_KEYS)
    payload = (bytes([0x02, 0x00, 0x83, len(bands)]) + bands
               + bytes([0x04, int(sample["attention"]) & 0x7F, 0x05, int(sample["meditation"]) & 0x7F]))
    return packet(payload)


class DemoLink(bt_links.Link):
    """The link the app's stream reads: connects after CONNECT_SECONDS, then yields what is due by the clock."""

    def __init__(self, address: str, name: str, stop: threading.Event) -> None:
        super().__init__(address, name, stop)
        random.seed(SEED)
        self._mock = ScriptedMock()
        self._started = 0.0
        self._raw_sent = 0
        self._seconds_sent = 0
        self._second_raw: list[float] = []
        self._open = False

    def connect(self) -> None:
        if self._stop.wait(CONNECT_SECONDS):
            raise bt_links.ConnectAborted()
        self._mock.start()
        self._started = time.monotonic()
        self._open = True
        log.info("demo link connected")

    def read(self, max_bytes: int) -> bytes:
        if not self._open:
            raise OSError("demo link closed")
        elapsed = time.monotonic() - self._started
        out = bytearray()
        while self._seconds_sent <= int(elapsed) and len(out) < max_bytes:
            first, second = self._mock.read_sample(), self._mock.read_sample()  # the mock steps half a second a call
            wave = list(first.get("raw_eeg_waveform") or []) + list(second.get("raw_eeg_waveform") or []) or [0.0]
            self._second_raw = [wave[i * len(wave) // RAW_HZ] for i in range(RAW_HZ)]
            out += second_packet(second)
            self._seconds_sent += 1
        due = int(elapsed * RAW_HZ)
        while self._raw_sent < due and len(out) < max_bytes:
            value = self._second_raw[self._raw_sent % RAW_HZ] if self._second_raw else 0.0
            out += raw_packet(int(value * RAW_SCALE))
            self._raw_sent += 1
        if not out:
            self._stop.wait(0.02)
        return bytes(out)

    def _close_open(self) -> None:
        self._open = False


def install() -> None:
    """Put the simulated headset behind the app's Bluetooth calls."""
    bt_links.scan_paired = lambda: [dict(HEADSET)]
    bt_links.link_for = lambda address, name, stop: DemoLink(address, name, stop)
