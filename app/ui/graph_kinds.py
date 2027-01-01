"""What a graph plots (`GraphKind`), and the app's kinds, which the Session screen and the session detail both draw: the
metrics, the EEG signal (a session's is rebuilt from its bands) and the band power."""
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from app.config import APP
from app.eeg.band_spec import BAND_KEYS, BANDS, GROUP_KEYS, GROUP_NAMES
from app.metrics.series_names import SERIES_NAMES
from app.ui.theme import C


@dataclass(frozen=True)
class GraphKind:
    """What a graph plots and over what: its lines (colour role, scale, name), what it `shows`, in its title's
    words, the seconds it shows at first, its sample rate (0: one point per tick), whether it is centred on zero or
    logarithmic, and whether it says when: a window of seconds has no `clock`. `shown` are the lines it starts with (none:
    all), `line_sets` the sets its picker offers at a tap."""

    colors: Mapping[str, tuple]
    scales: Mapping[str, float] = field(default_factory=dict)
    names: Mapping[str, str] = field(default_factory=dict)
    shows: str = ""
    viewport_seconds: int = 60
    sample_rate: float = 0.0
    bipolar: bool = False
    log: bool = False
    clock: bool = True
    shown: tuple[str, ...] = ()
    line_sets: tuple[tuple[str, tuple[str, ...]], ...] = ()


METRICS_COLORS = {
    "shamatha_score": C.SHAMATHA,
    "meditation_score": C.MED_SCORE,
    "distraction": C.DISTRACTION,
    "sinking": C.SINKING,
    "subtle_distraction": C.SUBTLE,
    "native_attention": C.ATTENTION,
    "native_meditation": C.MEDITATION,
    "custom_formula": C.CUSTOM,
    "custom_formula_2": C.CUSTOM2,
    "custom_formula_3": C.CUSTOM3,
    # Live lines for a program's custom-formula segments (hidden until a program
    # with custom segments runs); one per distinct custom formula, labels track them.
    "program_formula": C.PROGRAM,
    "program_formula_2": C.PROGRAM2,
    "program_formula_3": C.PROGRAM3,
}

METRICS_SCALES = {
    "shamatha_score": 100.0,
    "meditation_score": 100.0,
    "distraction": 100.0,
    "sinking": 100.0,
    "subtle_distraction": 100.0,
    "native_attention": 100.0,
    "native_meditation": 100.0,
    "custom_formula": 200.0,
    "custom_formula_2": 200.0,
    "custom_formula_3": 200.0,
    "program_formula": 200.0,
    "program_formula_2": 200.0,
    "program_formula_3": 200.0,
}

BAND_COLORS = {
    "delta": C.BAND_DELTA,
    "theta": C.BAND_THETA,
    "alpha": C.BAND_ALPHA,
    "beta": C.BAND_BETA,
    "gamma": C.BAND_GAMMA,
    # The headset's own bands inside the groups.
    "alpha1": C.BAND_ALPHA1,
    "alpha2": C.BAND_ALPHA2,
    "beta1": C.BAND_BETA1,
    "beta2": C.BAND_BETA2,
    "gamma1": C.BAND_GAMMA1,
    "gamma2": C.BAND_GAMMA2,
}

METRICS = GraphKind(METRICS_COLORS, METRICS_SCALES, SERIES_NAMES, shows="Scores")
# To check the headset's signal: two seconds, about a sample per pixel of a phone, so single waves and blinks show.
EEG_SIGNAL = GraphKind({"eeg": C.MEDITATION}, {"eeg": 500.0}, {"eeg": "EEG"}, shows="EEG signal", viewport_seconds=2,
                       sample_rate=APP.RAW_RATE_HZ, bipolar=True, clock=False)
REBUILT_SIGNAL = replace(EEG_SIGNAL, shows="Signal rebuilt from bands")  # a session keeps no signal, only its bands' powers
BAND_POWER = GraphKind(BAND_COLORS, names={**GROUP_NAMES, **{band.key: band.name for band in BANDS}},
                       shows="Band power", log=True, shown=GROUP_KEYS,
                       line_sets=(("Detailed", BAND_KEYS), ("Grouped", GROUP_KEYS)))
