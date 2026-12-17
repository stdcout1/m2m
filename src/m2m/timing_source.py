"""Which signal fixes an event's `sample`: the stem, the mixture, or both (track S).

Stems decide identity; this module is about time. Every source uses the same refinement
rule as the lattice (m2m.lattice: SuperFlux-style flux, n_fft 512, 1 ms hop, the envelope
maximum within +-30 ms, parabolic interpolation), so a comparison between sources measures
the signal and nothing else. Sources:

| name         | envelope refined against                                        |
|--------------|-----------------------------------------------------------------|
| mixture_full | the mixture, full band (what the lattice does without stems)    |
| mixture      | the mixture, band-limited to the event's instrument (BANDS_HZ)  |
| stem         | the event's stem, full band (what the lattice does with stems)  |
| stem_band    | the event's stem, band-limited to the instrument                |
| hybrid       | `mixture` when it agrees with `stem` within agree_ms, else `stem` |
| substem      | a drum event's own drum sub-stem (DrumSep: kick, snare, hh, ...); |
|              | other events as `stem`. Harness only (m2m.sepeval): the chart has  |
|              | no sub-stems, so the lattice cannot be given them.                 |

The band of an event comes from its class when the class has one, else from its stem
(a generic drum onset uses the full band). Each (source, class) envelope peaks at its own
distance from the attack; `BiasTable` holds those distances, measured on Tier A with true
stems (m2m.sepeval calibrate), and `refine` subtracts them, so `hybrid` compares two
bias-corrected times.

**Band guard** (`band_floor_db`, off by default). A separator can leave an instrument out of
the stem that names it: in 808-heavy songs the kick's sub-bass goes to the bass stem, and on
user song 1 the drum stem's kick band holds bleed 27 to 93 dB under the mixture's
(docs/tracks/S.md, "Version 2: kick timing on 808s"). The envelope maximum of an empty band
is noise, so `stem` and `stem_band` first compare the stem's power in the event's band with
the mixture's, in the refinement window around the detector time; below `band_floor_db` the
event keeps the detector's time (source "detector"). `hybrid` and `substem` are not guarded.

**Level gate** (`level_gate_db`, off by default). A separator can also smear a hit backwards:
where a kick lands on an 808 in another stem, BS-RoFormer's drum stem ramps up in the kick
band over about 20 ms before the kick, from silence (docs/tracks/S.md, "Version 2: a kick
layered on an 808"). The envelope is a log flux, so that quiet ramp's first rise from silence
outweighs the attack, and the maximum lands up to 16 ms early. The gate only accepts a frame
as the peak when the band is loud just after it: the level of the frame half an FFT later
(the window that starts at the candidate frame, so it holds the attack) must be within
`level_gate_db` of the loudest frame in the refinement window; the maximum is taken over the
frames that pass. On true stems no peak fails a 15 dB gate (Tier A, the structured songs, the
808 set), so the biases measured without it still hold. Applies to `stem` and `stem_band`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import maximum_filter1d

from m2m import dsp

SOURCES = ("mixture_full", "mixture", "stem", "stem_band", "hybrid")
BANDS_HZ: dict[str, tuple[float, float] | None] = {
    # by class
    "kick": (20.0, 250.0),
    "snare": (300.0, 8000.0),
    "hihat": (6000.0, 22050.0),
    "cymbal": (4000.0, 22050.0),
    "tom": (60.0, 1000.0),
    "click": None,
    # by stem, for classes without a band of their own ("onset", "note", ...)
    "stem:drums": None,
    "stem:bass": (30.0, 400.0),
    "stem:other": (200.0, 5000.0),
    "stem:vocals": (200.0, 5000.0),
    "stem:guitar": (80.0, 5000.0),
    "stem:piano": (30.0, 5000.0),
    "stem:mix": None,
}
DEFAULTS = {"n_fft": 512, "hop_ms": 1.0, "window_ms": 30.0, "agree_ms": 3.0}
# Drum class -> the drum sub-stem that times it (source `substem`). "cymbals" is ride + crash.
SUBSTEM_OF = {"kick": "kick", "snare": "snare", "hihat": "hh", "tom": "toms", "cymbal": "cymbals"}


def substem_key(stem: str, cls: str) -> str | None:
    """The stem_banks key of a drum event's sub-stem, e.g. "drums:kick"."""
    return f"drums:{SUBSTEM_OF[cls]}" if stem == "drums" and cls in SUBSTEM_OF else None


def bias_label(stem: str, cls: str) -> str:
    """The key a (stem, class) has in a BiasTable: drum classes by name, pitched sounds by
    stem (a bass note and a lead note attack differently): kick, snare, bass_note, other_pad."""
    return cls if stem == "drums" else f"{stem}_{cls}"


def band_key(stem: str, cls: str) -> str:
    """The BANDS_HZ key an event's band comes from."""
    if cls in BANDS_HZ:
        return cls
    return f"stem:{stem}" if f"stem:{stem}" in BANDS_HZ else "stem:mix"


def band_bins(
    band: tuple[float, float] | None, n_fft: int, sample_rate: int
) -> tuple[int, int] | None:
    if band is None:
        return None
    n_bins = n_fft // 2 + 1
    lo = max(0, int(np.floor(band[0] * n_fft / sample_rate)))
    hi = min(n_bins, int(np.ceil(band[1] * n_fft / sample_rate)) + 1)
    return (lo, max(hi, lo + 1))


class EnvelopeBank:
    """Flux envelopes of one signal for several bands, from one STFT.

    Identical to dsp.spectral_flux(x, n_fft, hop, band=...) for each band."""

    def __init__(self, x: np.ndarray, sample_rate: int, cfg: dict):
        self.sr = sample_rate
        self.n_fft = int(cfg["n_fft"])
        self.hop = max(1, round(sample_rate * cfg["hop_ms"] / 1000.0))
        self._logmag = np.log1p(100.0 * dsp.stft_mag(x, self.n_fft, self.hop)).astype(np.float32)
        self._cache: dict[tuple[int, int] | None, dsp.Envelope] = {}
        self._levels: dict[tuple[int, int] | None, np.ndarray] = {}

    def band_power(self, band: tuple[float, float] | None, center: float, radius: float) -> float:
        """Power of the signal in `band`, summed over the frames centred within +-radius
        samples of `center` (the magnitude is recovered from the stored log; same STFT as
        the envelopes)."""
        bins = band_bins(band, self.n_fft, self.sr)
        lo = max(0, int(np.floor((center - radius) / self.hop)))
        hi = min(self._logmag.shape[0], int(np.ceil((center + radius) / self.hop)) + 1)
        s = self._logmag[lo:hi] if bins is None else self._logmag[lo:hi, bins[0] : bins[1]]
        mag = np.expm1(s.astype(np.float64)) / 100.0
        return float(np.sum(mag * mag))

    def level_db(self, band: tuple[float, float] | None) -> np.ndarray:
        """Power of the signal in `band` per frame, in dB (-200 for silence); same frames as
        the envelopes."""
        bins = band_bins(band, self.n_fft, self.sr)
        if bins not in self._levels:
            s = self._logmag if bins is None else self._logmag[:, bins[0] : bins[1]]
            mag = np.expm1(s.astype(np.float64)) / 100.0
            self._levels[bins] = 10.0 * np.log10(np.maximum((mag * mag).sum(axis=1), 1e-20))
        return self._levels[bins]

    def envelope(self, band: tuple[float, float] | None) -> dsp.Envelope:
        bins = band_bins(band, self.n_fft, self.sr)
        if bins not in self._cache:
            s = self._logmag if bins is None else self._logmag[:, bins[0] : bins[1]]
            ref = maximum_filter1d(s, size=3, axis=1)
            diff = np.zeros_like(s)
            diff[1:] = s[1:] - ref[:-1]
            flux = np.maximum(diff, 0.0).sum(axis=1).astype(np.float64)
            self._cache[bins] = dsp.Envelope(flux, self.hop, 0)
        return self._cache[bins]


@dataclass
class BiasTable:
    """Peak-to-attack distance (ms, positive: the peak is late) per (source, class).

    Lookup falls back to (source, "*"), then to `default_ms`."""

    ms: dict[str, dict[str, float]] = field(default_factory=dict)
    default_ms: float = 0.0

    def get(self, source: str, cls: str) -> float:
        table = self.ms.get(source, {})
        return float(table.get(cls, table.get("*", self.default_ms)))

    def to_json(self) -> dict:
        return {"ms": self.ms, "default_ms": self.default_ms}

    @classmethod
    def from_json(cls, d: dict | None) -> BiasTable:
        if not d:
            return cls()
        return cls(
            {k: dict(v) for k, v in d.get("ms", {}).items()}, float(d.get("default_ms", 0.0))
        )


CALIBRATION_FILE = "timing_source.json"


def load_biases() -> BiasTable:
    """The per-(source, class) biases measured by `m2m sepeval sources` (empty if missing)."""
    from m2m.jsonio import read_json
    from m2m.paths import calibration_dir

    p = calibration_dir() / CALIBRATION_FILE
    return BiasTable.from_json(read_json(p)["biases"]) if p.exists() else BiasTable()


def stem_offsets(stems_model_id: str | None) -> dict[str, float]:
    """A separator's measured shift per stem (separated minus true stem, ms), from its
    calibration file calibration/<stems model id>.json; empty when there is none."""
    from m2m.jsonio import read_json
    from m2m.stages import calibration_path

    if not stems_model_id:
        return {}
    p = calibration_path(stems_model_id)
    if not p.exists():
        return {}
    per = read_json(p).get("per_stem", {})
    return {s: float(v["median_ms"]) for s, v in per.items() if v.get("median_ms") is not None}


@dataclass
class Refined:
    sample: int
    source: str  # mixture_full | mixture | stem | stem_band | substem | detector
    prominence: float | None
    agreement_ms: float | None = None  # hybrid only: |mixture - stem| after bias removal
    band_rel_db: float | None = None  # band guard: stem power in the band relative to the mix
    guarded: bool = False  # the band guard kept the detector's time
    level_gated: bool = False  # the level gate rejected the envelope maximum (another peak won)


def band_rel_db(
    stem_bank: EnvelopeBank,
    mix_bank: EnvelopeBank,
    band: tuple[float, float] | None,
    center: float,
    radius: float,
) -> float:
    """The stem's power in `band` relative to the mixture's, in dB, within +-radius of
    `center` (-200 when the stem is silent there, +200 when only the mixture is)."""
    ps = stem_bank.band_power(band, center, radius)
    pm = mix_bank.band_power(band, center, radius)
    if ps <= 0.0:
        return -200.0
    if pm <= 0.0:
        return 200.0
    return float(10.0 * np.log10(ps / pm))


def _peak(env: dsp.Envelope, start: float, radius: float, bias_samples: float):
    hit = dsp.refine_peak(env, start + bias_samples, radius)
    if hit is None:
        return None
    return hit[0] - bias_samples, hit[1]


def gated_peak(
    env: dsp.Envelope,
    level: np.ndarray,
    sample: float,
    radius: float,
    lag: int,
    gate_db: float,
) -> tuple[float, float, bool] | None:
    """dsp.refine_peak with the level gate (module docstring): the envelope maximum within
    +-radius of `sample` among the frames f whose band level at f + lag is within gate_db
    of the loudest frame in the window (frames lo .. hi + lag). Returns (refined_sample,
    prominence, moved: the gate rejected the plain maximum), or None as refine_peak does.
    Where the gate rejects nothing, the result is refine_peak's exactly."""
    v = env.values
    lo = max(int(np.floor(env.frame_of(sample - radius))), 0)
    hi = min(int(np.ceil(env.frame_of(sample + radius))), len(v) - 1)
    if hi - lo < 2:
        return None
    last = len(level) - 1
    loudest = level[lo : min(hi + lag, last) + 1].max()
    after = level[np.minimum(np.arange(lo, hi + 1) + lag, last)]
    plain = v[lo : hi + 1]
    window = np.where(after >= loudest - gate_db, plain, 0.0)
    k = int(np.argmax(window))
    i = lo + k
    if window[k] <= 0 or k == 0 or k == len(window) - 1:
        return None
    a, b, c = v[i - 1], v[i], v[i + 1]
    denom = a - 2 * b + c
    frame = i + (0.5 * (a - c) / denom if denom < 0 else 0.0)
    prominence = float((b - plain.min()) / b) if b > 0 else 0.0
    return float(env.sample_of(frame)), prominence, k != int(np.argmax(plain))


def refine(
    start: int,
    stem: str,
    cls: str,
    source: str,
    mix_bank: EnvelopeBank,
    stem_banks: dict[str, EnvelopeBank],
    biases: BiasTable,
    cfg: dict,
    stem_offset_ms: dict[str, float] | None = None,
    band_floor_db: float | None = None,
    level_gate_db: float | None = None,
) -> Refined:
    """Refine one event that a detector placed at `start` (its own bias already removed).

    `stem_offset_ms`: a separator's measured shift per stem (separated minus true stem),
    removed from stem-derived times in addition to the envelope's own bias.
    `band_floor_db`: the band guard (module docstring) for `stem` and `stem_band`; None: off.
    `level_gate_db`: the level gate (module docstring) for `stem` and `stem_band`; None: off."""
    sr = mix_bank.sr
    radius = cfg["window_ms"] * sr / 1000.0
    to_s = sr / 1000.0
    band = BANDS_HZ.get(band_key(stem, cls))
    lab = bias_label(stem, cls)
    off = (stem_offset_ms or {}).get(stem, 0.0) * to_s

    def mixture(full: bool):
        name = "mixture_full" if full else "mixture"
        b = biases.get(name, lab) * to_s
        return _peak(mix_bank.envelope(None if full else band), start, radius, b)

    def from_stem(banded: bool, gate_db: float | None = None):
        if stem not in stem_banks:
            return None
        name = "stem_band" if banded else "stem"
        b = biases.get(name, lab) * to_s + off
        bank = stem_banks[stem]
        env_band = band if banded else None
        if gate_db is None:
            return _peak(bank.envelope(env_band), start, radius, b)
        lag = max(1, round(bank.n_fft / 2 / bank.hop))
        hit = gated_peak(
            bank.envelope(env_band), bank.level_db(env_band), start + b, radius, lag, gate_db
        )
        return None if hit is None else (hit[0] - b, hit[1], hit[2])

    def done(hit, name, agreement=None):
        if hit is None:
            return Refined(int(start), "detector", None, agreement)
        moved = len(hit) > 2 and hit[2]
        return Refined(int(round(hit[0])), name, float(hit[1]), agreement, level_gated=moved)

    if source == "mixture_full":
        return done(mixture(True), "mixture_full")
    if source == "mixture":
        return done(mixture(False), "mixture")
    if source in ("stem", "stem_band"):
        if band_floor_db is not None and stem in stem_banks:
            rel = band_rel_db(
                stem_banks[stem], mix_bank, band if source == "stem_band" else None, start, radius
            )
            if rel < band_floor_db:
                return Refined(int(start), "detector", None, band_rel_db=rel, guarded=True)
        hit = from_stem(source == "stem_band", level_gate_db)
        if hit is None and stem not in stem_banks:  # no stem: the lattice falls back to the mix
            return done(mixture(True), "mixture_full")
        return done(hit, source)
    if source == "substem":
        key = substem_key(stem, cls)
        if key is None or key not in stem_banks:
            return refine(
                start, stem, cls, "stem", mix_bank, stem_banks, biases, cfg, stem_offset_ms
            )
        b = biases.get("substem", lab) * to_s + off
        return done(_peak(stem_banks[key].envelope(None), start, radius, b), "substem")
    if source == "hybrid":
        m, s = mixture(False), from_stem(False)
        if s is None and stem not in stem_banks:
            return done(m, "mixture")
        if m is None or s is None:
            return done(s or m, "stem" if s is not None else "mixture")
        agreement = abs(m[0] - s[0]) / to_s
        if agreement <= cfg["agree_ms"]:
            return done(m, "mixture", agreement)
        return done(s, "stem", agreement)
    raise ValueError(f"unknown timing source {source!r} (known: {SOURCES})")
