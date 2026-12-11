"""Stage 35: merge detector candidates into the event lattice, refine times, snap to the grid.

Detectors decide that an event exists; this stage decides exactly when (handoff, rule 5 and
"Stage notes", stage 3):

1. Refine: move each candidate to a feature of a high-rate onset envelope (hop about 1 ms)
   within +-window of its bias-corrected detector time. `refine_rule` picks the feature
   (track E compares them):
   - `max`: the highest envelope peak in the window (model id "lattice.refine");
   - `nearest`: the local peak nearest the detector time, among peaks at least half the
     window's highest ("lattice.refine_nearest");
   - `rise`: the steepest rise of the envelope before the peak `nearest` picks
     ("lattice.refine_rise");
   - `centroid`: the energy-weighted centre of the lobe above half height around that peak
     ("lattice.refine_centroid").
   Each rule's own bias is measured by the calibration harness like any detector's. The
   stem's envelope is used when the event's stem exists and `refine_on` is "auto", the
   mixture's otherwise. `refine_classes` (default: all) limits refinement to the listed
   classes; the others keep the detector's time. Measured on E-GMD (docs/tracks/E.md), a
   full-band envelope sharpens hi-hats, cymbals, generic onsets and detached vocals, but
   moves kicks, snares and toms onto louder neighbours and pitched notes onto other
   features of a sounding tone.
2. Merge: the same (stem, class, pitch) reported by two detectors within merge_ms becomes one
   event, keeping the better timing_confidence. The format has one `source` per event, so a
   merged event's source is a composite provenance key naming both detectors
   (e.g. "events.a+events.b"); `merged_models` in the stats describes each such key.
3. Snap, with the starting values from the handoff:
   - allowed divisors per beat: 1, 2, 3, 4, 6, 8, 12, 16; tolerance tau (12 ms);
   - only divisors whose grid step is at least 3 * tau are candidates;
   - binary versus triplet feel is decided per bar by vote; each event then takes the
     coarsest candidate within tau, trying the bar's family first and the other family
     second (so a triplet fill in a binary bar still lands on its grid);
   - if none fits, the finest candidate of the bar's family, with on_grid false.
4. Split-only candidates (track SPLIT): a profile's `split_only` event backends give notes
   that only per-instrument charts use (Basic Pitch on the pitched stems). Their candidates
   are built after the others and apart from them, so the others come out exactly as
   without them: same merges, 808 lengths, bar feel votes and ids (e00000 on, in time
   order), and a whole-song chart chosen from them is the one the profile without the
   split-only backends gives. Split-only candidates merge and take lengths among
   themselves; every event votes on their bars' feel (all the evidence, as when one layer
   held them all); their ids continue the numbering. `build_layers` returns the two lists,
   `build` one array sorted by (sample, id). Track E's bass-stem 808 notes
   (`sustain.bass_events`) join this layer too: the primary layer's hits make them, and they
   merge with the split-only notes on the stem.

5. Ends: a sustained event's end_beat is the grid position nearest its end (at least four
   per beat), after its start. A length stops at the audio's last sample, and so does its
   end_beat: where the nearest position lies past it, the one below, else the end's exact
   beat (track G found ends past the audio, from Basic Pitch's lengths and from rounding up,
   2026-12-10).

Low-confidence events are kept with their scores; nothing is thresholded away here.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import dsp, ring, sustain
from m2m.audio import CanonicalAudio, read_pcm16
from m2m.stages import BackendInfo, Bias, load_bias
from m2m.timebase import BarGrid, TempoMap, fraction_to_beat

DEFAULTS = {
    "tau_ms": 12.0,
    "divisors": [1, 2, 3, 4, 6, 8, 12, 16],
    "min_step_tau": 3,
    "merge_ms": 20.0,
    "refine_window_ms": 30.0,
    "refine_n_fft": 512,
    "refine_hop_ms": 1.0,
    "refine_rule": "max",
    "refine_on": "auto",
    # None: refine every class (Phase 0 behaviour); or the classes to refine. The others
    # keep the detector's time (timing_source "detector"); see docs/tracks/E.md.
    "refine_classes": None,
    # Track S: which signal fixes an event's time. None keeps the rule above (the event's stem
    # when it has one, else the mixture, one bias for all). A name from m2m.timing_source.SOURCES
    # refines with that module instead (per-class biases, separator shift removed).
    "timing_source": None,
    "timing_agree_ms": 3.0,
    # Track S: with timing_source stem or stem_band, keep the detector's time when the stem
    # holds less than this (dB) of the mixture's power in the event's band around it (the
    # band guard in m2m.timing_source). None: off.
    "timing_band_floor_db": None,
    # Track S: with timing_source stem or stem_band, take the envelope maximum only among frames
    # after which the band is within this many dB of the window's loudest frame (the level gate
    # in m2m.timing_source: a separator's quiet pre-echo is not the attack). None: off.
    "timing_level_gate_db": None,
    # Track E, long notes: a hit of a listed class takes the length of the sound it starts on
    # a stem (an 808 under a kick). None: off. Settings in m2m.sustain.DEFAULTS.
    "sustain": None,
    # Track E, long notes: a hit of a drum that rings (crash, ride, open hi-hat) takes the
    # length of its ring-out on the drum stem. None: off. Settings in m2m.ring.DEFAULTS.
    "ring": None,
}

REFINE_INFO = BackendInfo(
    name="onset-envelope peak refinement",
    version="0.1.0",
    role="event time refinement (high-rate spectral-flux peak)",
    license="MIT",
    license_class="permissive",
    measures_time=True,
)
REFINE_MODEL_ID = "lattice.refine"

# refine_rule -> (model id, metadata). "max" keeps the Phase 0 id and calibration.
REFINE_RULES: dict[str, tuple[str, BackendInfo]] = {
    "max": (REFINE_MODEL_ID, REFINE_INFO),
    "nearest": (
        "lattice.refine_nearest",
        BackendInfo(
            name="onset-envelope nearest-peak refinement",
            version="0.1.0",
            role="event time refinement (nearest strong high-rate spectral-flux peak)",
            license="MIT",
            license_class="permissive",
            measures_time=True,
        ),
    ),
    "rise": (
        "lattice.refine_rise",
        BackendInfo(
            name="onset-envelope steepest-rise refinement",
            version="0.1.0",
            role="event time refinement (steepest rise of the high-rate spectral flux)",
            license="MIT",
            license_class="permissive",
            measures_time=True,
        ),
    ),
    "centroid": (
        "lattice.refine_centroid",
        BackendInfo(
            name="onset-envelope centroid refinement",
            version="0.1.0",
            role="event time refinement (energy-weighted centre of the flux lobe)",
            license="MIT",
            license_class="permissive",
            measures_time=True,
        ),
    ),
}
REFINE_MODEL_IDS = {mid: rule for rule, (mid, _info) in REFINE_RULES.items()}


def settings(overrides: dict | None) -> dict:
    s = {**DEFAULTS, **(overrides or {})}
    unknown = sorted(set(s) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown lattice settings {unknown}")
    if s["refine_rule"] not in REFINE_RULES:
        raise ValueError(f"refine_rule must be one of {sorted(REFINE_RULES)}")
    if s["refine_on"] not in ("auto", "mix"):
        raise ValueError("refine_on must be 'auto' (stem when present) or 'mix'")
    rc = s["refine_classes"]
    if rc is not None and not (isinstance(rc, list) and all(isinstance(c, str) for c in rc)):
        raise ValueError("refine_classes must be null or a list of class names")
    if s["timing_source"] is not None:
        from m2m.timing_source import SOURCES

        if s["timing_source"] not in SOURCES:
            raise ValueError(f"timing_source must be null or one of {list(SOURCES)}")
        if s["refine_rule"] != "max" or s["refine_on"] != "auto":
            raise ValueError(
                "timing_source chooses the signal and peak itself; leave refine_rule and "
                "refine_on at their defaults ('max', 'auto') when it is set"
            )
    floor = s["timing_band_floor_db"]
    if floor is not None:
        if isinstance(floor, bool) or not isinstance(floor, (int, float)):
            raise ValueError("timing_band_floor_db must be null or a number (dB)")
        if s["timing_source"] not in ("stem", "stem_band"):
            raise ValueError("timing_band_floor_db guards timing_source stem or stem_band only")
    gate = s["timing_level_gate_db"]
    if gate is not None:
        if isinstance(gate, bool) or not isinstance(gate, (int, float)) or gate <= 0:
            raise ValueError("timing_level_gate_db must be null or a positive number (dB)")
        if s["timing_source"] not in ("stem", "stem_band"):
            raise ValueError("timing_level_gate_db gates timing_source stem or stem_band only")
    s["sustain"] = sustain.settings(s["sustain"])
    s["ring"] = ring.settings(s["ring"])
    return s


def refine_envelope(x: np.ndarray, sample_rate: int, cfg: dict) -> dsp.Envelope:
    hop = max(1, round(sample_rate * cfg["refine_hop_ms"] / 1000.0))
    return dsp.spectral_flux(x, cfg["refine_n_fft"], hop)


def refine_model_id(cfg: dict | None = None) -> str:
    return REFINE_RULES[(cfg or DEFAULTS)["refine_rule"]][0]


def refine_info(cfg: dict | None = None) -> BackendInfo:
    return REFINE_RULES[(cfg or DEFAULTS)["refine_rule"]][1]


def refine_bias(cfg: dict | None = None) -> Bias:
    """The measured bias of the configured rule (the `max` rule when cfg is None)."""
    return load_bias(refine_model_id(cfg), refine_info(cfg).version)


def _parabolic(v: np.ndarray, i: int) -> float:
    if 0 < i < len(v) - 1:
        a, b, c = v[i - 1], v[i], v[i + 1]
        denom = a - 2 * b + c
        if denom < 0:
            return i + 0.5 * (a - c) / denom
    return float(i)


def refine_time(
    env: dsp.Envelope, sample: float, radius_samples: float, rule: str
) -> tuple[float, float] | None:
    """(refined sample, prominence in [0, 1]) by `rule`, or None when the window holds no
    peak (monotonic envelope, or outside the signal). Prominence: the chosen peak's height
    above the window minimum, divided by its height. No bias is applied here."""
    if rule == "max":
        return dsp.refine_peak(env, sample, radius_samples)
    v = env.values
    lo = int(np.floor(env.frame_of(sample - radius_samples)))
    hi = int(np.ceil(env.frame_of(sample + radius_samples)))
    lo, hi = max(lo, 1), min(hi, len(v) - 2)
    if hi - lo < 2:
        return None
    w = v[lo : hi + 1]
    top = float(w.max())
    if top <= 0:
        return None
    # Interior local maxima of the window at least half the window's highest.
    idx = np.arange(lo, hi + 1)
    is_peak = (v[idx] >= v[idx - 1]) & (v[idx] > v[idx + 1]) & (v[idx] >= 0.5 * top)
    peaks = idx[is_peak]
    peaks = peaks[(peaks > lo) & (peaks < hi)]
    if len(peaks) == 0:
        return None
    centre = float(env.frame_of(sample))
    p = int(peaks[np.argmin(np.abs(peaks - centre))])
    prominence = float((v[p] - w.min()) / v[p])
    if rule == "nearest":
        return float(env.sample_of(_parabolic(v, p))), prominence
    if rule == "rise":
        # Steepest rise between the window start (or the previous trough) and the peak.
        start = p
        while start > lo and v[start - 1] < v[start]:
            start -= 1
        if p - start < 1:
            return float(env.sample_of(float(p))), prominence
        slope = np.diff(v[start : p + 1])  # slope[k] sits between frames start+k, start+k+1
        k = int(np.argmax(slope))
        frac = _parabolic(slope, k) if len(slope) > 2 else float(k)
        return float(env.sample_of(start + frac + 0.5)), prominence
    if rule == "centroid":
        half = 0.5 * v[p]
        a, b = p, p
        while a > lo and v[a - 1] >= half:
            a -= 1
        while b < hi and v[b + 1] >= half:
            b += 1
        seg = v[a : b + 1] - half
        frames = np.arange(a, b + 1, dtype=np.float64)
        c = float((frames * seg).sum() / seg.sum()) if seg.sum() > 0 else float(p)
        return float(env.sample_of(c)), prominence
    raise ValueError(f"unknown refine rule {rule!r}")


def is_triplet(d: int) -> bool:
    return d % 3 == 0


class Snapper:
    """The snapping rules above, against one tempo map."""

    def __init__(
        self, tempo_map: dict, sample_rate: int, cfg: dict, num_samples: int | None = None
    ):
        self.tm = TempoMap(tempo_map["anchors"])
        # the audio's last sample: no end past it (step 5); None: unbounded
        self.last = None if num_samples is None else num_samples - 1
        self.bars = BarGrid(tempo_map["time_signatures"])
        self.tau = cfg["tau_ms"] * sample_rate / 1000.0  # float, as the validator compares
        self.divisors = sorted(set(int(d) for d in cfg["divisors"]))
        self.min_step = cfg["min_step_tau"] * self.tau

    def candidates(self, sample: int) -> list[int]:
        spb = self.tm.samples_per_beat_at(sample)
        allowed = [d for d in self.divisors if spb / d >= self.min_step]
        return allowed or [self.divisors[0]]

    def fits(self, sample: int) -> dict[int, tuple[Fraction, int]]:
        """Divisor -> (beat, residual) for every candidate within tau."""
        out = {}
        for d in self.candidates(sample):
            beat, residual = self.tm.snap(sample, d)
            if abs(residual) <= self.tau:
                out[d] = (beat, residual)
        return out

    def vote(self, sample: int) -> str | None:
        fits = self.fits(sample)
        if not fits:
            return None
        coarsest = min(fits)
        if coarsest == 1 or Fraction(fits[coarsest][0]).denominator == 1:
            return None  # on a beat: says nothing about the feel
        binary = [d for d in fits if not is_triplet(d)]
        triplet = [d for d in fits if is_triplet(d)]
        if binary and not triplet:
            return "binary"
        if triplet and not binary:
            return "triplet"
        return "triplet" if min(triplet) < min(binary) else "binary"

    def bar_of(self, sample: int) -> Fraction:
        return self.bars.bar_start(self.tm.beat_exact(sample))

    def choose(self, sample: int, feel: str) -> tuple[Fraction, int, int, bool]:
        """(beat, divisor, residual, on_grid) for one event in a bar of the given feel."""
        cands = self.candidates(sample)
        own = [d for d in cands if is_triplet(d) == (feel == "triplet") or d == 1]
        other = [d for d in cands if d not in own]
        for d in own + other:
            beat, residual = self.tm.snap(sample, d)
            if abs(residual) <= self.tau:
                return beat, d, residual, True
        d = max(own) if own else max(cands)
        beat, residual = self.tm.snap(sample, d)
        return beat, d, residual, abs(residual) <= self.tau

    def feel(self, samples: list[int]) -> dict[Fraction, str]:
        """Bar start -> "triplet" or "binary", by the events' votes (bars without a vote
        are absent: binary)."""
        votes: dict[Fraction, list[str]] = defaultdict(list)
        for s in samples:
            v = self.vote(s)
            if v:
                votes[self.bar_of(s)].append(v)
        return {
            bar: "triplet" if v.count("triplet") > v.count("binary") else "binary"
            for bar, v in votes.items()
        }

    def snap_all(
        self, samples: list[int], voters: list[int] | None = None
    ) -> list[tuple[Fraction, int, int, bool]]:
        """Snap `samples`, each bar's feel voted by `voters` (default: the samples)."""
        feel = self.feel(samples if voters is None else voters)
        return [self.choose(s, feel.get(self.bar_of(s), "binary")) for s in samples]

    def end_beat(self, start_beat: Fraction, end_sample: int, divisor: int) -> Fraction | None:
        """The end's grid position (step 5), or None when no position after the start lies
        within the audio (end_sample is then at most the last sample)."""
        d = max(divisor, 4)
        beat, _ = self.tm.snap(end_sample, d)
        if beat <= start_beat:
            beat = start_beat + Fraction(1, d)
        if self.last is None or self.tm.sample_exact(beat) <= self.last:
            return beat
        exact = self.tm.beat_exact(end_sample)
        below = Fraction(exact.numerator * d // exact.denominator, d)
        return next((b for b in (below, exact) if b > start_beat), None)


def _clamp01(v) -> float:
    return float(min(1.0, max(0.0, float(v))))


def build(
    audio: CanonicalAudio,
    tempo_map: dict,
    candidates: list[dict],
    stems: dict[str, Path],
    cfg: dict,
    stem_offset_ms: dict[str, float] | None = None,
) -> tuple[list[dict], dict]:
    """candidates: dicts with sample (bias removed), stem, class, strength, confidence, source;
    optional timing_confidence, pitch_midi, duration_samples, refine (default True),
    split_only (step 4).
    stem_offset_ms: the separator's measured shift per stem (used with cfg["timing_source"]).

    Returns (events, stats): every event, sorted by (sample, id)."""
    events, split_events, stats = build_layers(
        audio, tempo_map, candidates, stems, cfg, stem_offset_ms
    )
    return sorted_events(events + split_events), stats


def sorted_events(events: list[dict]) -> list[dict]:
    """In the events array's order (FORMAT.md, I5: by sample, then id)."""
    return sorted(events, key=lambda e: (e["sample"], e["id"]))


def build_layers(
    audio: CanonicalAudio,
    tempo_map: dict,
    candidates: list[dict],
    stems: dict[str, Path],
    cfg: dict,
    stem_offset_ms: dict[str, float] | None = None,
) -> tuple[list[dict], list[dict], dict]:
    """As `build`, with the split-only events apart (step 4): (events, split-only events,
    stats), each list sorted by (sample, id). Without split-only candidates the first list is
    `build`'s and the second empty."""
    sr = audio.sample_rate
    rule = cfg["refine_rule"]
    bias = refine_bias(cfg)
    bias_samples = bias.samples(sr)
    radius = cfg["refine_window_ms"] * sr / 1000.0
    refine_classes = None if cfg["refine_classes"] is None else set(cfg["refine_classes"])
    merge_window = cfg["merge_ms"] * sr / 1000.0

    envelopes: dict[str, dsp.Envelope] = {}

    def envelope(source: str) -> dsp.Envelope:
        if source not in envelopes:
            if source == "mix":
                x = audio.mono()
            else:
                pcm, stem_sr = read_pcm16(stems[source])
                if stem_sr != sr or pcm.shape[0] != audio.num_samples:
                    raise ValueError(f"stem {source} is not aligned with the canonical audio")
                x = pcm.astype(np.float64).mean(axis=1) / 32768.0
            envelopes[source] = refine_envelope(x, sr, cfg)
        return envelopes[source]

    chosen = cfg.get("timing_source")
    if chosen is not None:
        from m2m import timing_source as ts

        ts_cfg = {
            "n_fft": cfg["refine_n_fft"],
            "hop_ms": cfg["refine_hop_ms"],
            "window_ms": cfg["refine_window_ms"],
            "agree_ms": cfg["timing_agree_ms"],
        }
        ts_biases = ts.load_biases()
        mix_bank = ts.EnvelopeBank(audio.mono(), sr, ts_cfg)
        stem_banks: dict[str, ts.EnvelopeBank] = {}
        for name, path in sorted(stems.items()):
            pcm, stem_sr = read_pcm16(path)
            if stem_sr != sr or pcm.shape[0] != audio.num_samples:
                raise ValueError(f"stem {name} is not aligned with the canonical audio")
            stem_banks[name] = ts.EnvelopeBank(
                pcm.astype(np.float64).mean(axis=1) / 32768.0, sr, ts_cfg
            )

    guarded: dict[str, int] = defaultdict(int)
    level_gated: dict[str, int] = defaultdict(int)
    refined = []
    for c in candidates:
        raw = int(c["sample"])
        sample, timing_source = raw, "detector"
        timing_conf = c.get("timing_confidence", 0.3)
        wanted = c.get("refine", True) and (refine_classes is None or c["class"] in refine_classes)
        if chosen is not None and wanted:
            r = ts.refine(
                raw,
                c["stem"],
                c["class"],
                chosen,
                mix_bank,
                stem_banks,
                ts_biases,
                ts_cfg,
                stem_offset_ms,
                cfg["timing_band_floor_db"],
                cfg["timing_level_gate_db"],
            )
            if r.guarded:
                guarded[c["class"]] += 1
            if r.level_gated:
                level_gated[c["class"]] += 1
            if r.source != "detector":
                sample, timing_conf = r.sample, r.prominence
                timing_source = "mixture" if r.source.startswith("mixture") else "stem"
        elif wanted:
            use_stem = cfg["refine_on"] == "auto" and c["stem"] in stems
            env_name = c["stem"] if use_stem else "mix"
            hit = refine_time(envelope(env_name), raw + bias_samples, radius, rule)
            if hit is not None:
                peak_sample, prominence = hit
                sample = int(round(peak_sample)) - bias_samples
                timing_source = "stem" if env_name != "mix" else "mixture"
                timing_conf = prominence
        sample = min(max(sample, 0), audio.num_samples - 1)
        refined.append(
            {
                **c,
                "sample": sample,
                "raw_sample": raw,
                "timing_source": timing_source,
                "timing_confidence": _clamp01(timing_conf),
            }
        )

    # Merge duplicates (step 2), then lengths and snapping, per layer (step 4): the split-only
    # candidates never touch the others.
    layers = [
        [e for e in refined if not e.get("split_only")],
        [e for e in refined if e.get("split_only")],
    ]
    n_merged = 0
    merged_models: dict[str, list[str]] = {}
    built: list[list[dict]] = []
    for layer in layers:
        merged, n, models = _merge(layer, merge_window)
        n_merged += n
        merged_models.update(models)
        merged.sort(
            key=lambda e: (e["sample"], e["stem"], e["class"], e["source"], e["raw_sample"])
        )
        built.append(merged)
    primary, split = built
    sustain_stats = None
    if cfg["sustain"] is not None:  # track E: lengths of the sounds hits start (m2m.sustain)
        # bass_events (track E): the stem's notes the hits start go to the split-only layer,
        # merging with its notes there; the primary layer comes out as without them
        sustain_stats = sustain.apply(
            primary, stems, audio.num_samples, sr, cfg["sustain"], merged_models, split
        )
        if any(e["class"] in set(cfg["sustain"]["classes"]) for e in split):
            sustain_stats["split_only"] = sustain.apply(
                split, stems, audio.num_samples, sr, cfg["sustain"], merged_models
            )
        split.sort(key=lambda e: (e["sample"], e["stem"], e["class"], e["source"], e["raw_sample"]))
    ring_stats = None
    if cfg["ring"] is not None:  # track E: ring-outs of drums that ring (m2m.ring)
        ring_stats = ring.apply(primary, stems, audio.num_samples, sr, cfg["ring"])
    snapper = Snapper(tempo_map, sr, cfg, audio.num_samples)
    s_primary = [e["sample"] for e in primary]
    s_split = [e["sample"] for e in split]
    events = [
        _event(e, snap, snapper, f"e{i:05d}")
        for i, (e, snap) in enumerate(zip(primary, snapper.snap_all(s_primary), strict=True))
    ]
    snaps = snapper.snap_all(s_split, voters=s_primary + s_split) if split else []
    split_events = [
        _event(e, snap, snapper, f"e{len(events) + j:05d}")
        for j, (e, snap) in enumerate(zip(split, snaps, strict=True))
    ]
    every = events + split_events
    if ring_stats is not None and any(ring.LABEL_KEY in e for e in primary):
        # track E's names of the cymbal hits (crash, ride), by event id: m2m.split reads them
        ring_stats[ring.LABEL_KEY] = {
            ev["id"]: e[ring.LABEL_KEY]
            for e, ev in zip(primary, events, strict=True)
            if e.get(ring.LABEL_KEY)
        }

    stats = {
        "n_candidates": len(candidates),
        "n_events": len(every),
        "n_split_only": len(split_events),
        "n_merged": n_merged,
        "n_off_grid": sum(1 for e in every if not e["on_grid"]),
        "timing_source": {
            k: sum(1 for e in every if e["timing_source"] == k)
            for k in ("mixture", "stem", "detector")
        },
        "refine_bias": {
            "model_id": refine_model_id(cfg),
            "bias_ms": bias.bias_ms,
            "status": bias.status,
            "applied_samples": bias_samples,
        },
        "merged_models": merged_models,
        "timing_source_rule": chosen,
        "band_guard": (
            None
            if cfg["timing_band_floor_db"] is None
            else {
                "floor_db": cfg["timing_band_floor_db"],
                "n_guarded": sum(guarded.values()),
                "by_class": dict(sorted(guarded.items())),
            }
        ),
        "level_gate": (
            None
            if cfg["timing_level_gate_db"] is None
            else {
                "gate_db": cfg["timing_level_gate_db"],
                "n_moved": sum(level_gated.values()),
                "by_class": dict(sorted(level_gated.items())),
            }
        ),
        "stem_offset_ms": stem_offset_ms if chosen is not None else None,
        "sustain": sustain_stats,
        "ring": ring_stats,
        "settings": cfg,
    }
    return events, split_events, stats


def _merge(refined: list[dict], window: float) -> tuple[list[dict], int, dict[str, list[str]]]:
    """Step 2 on one layer's refined candidates: (events, number merged, composite source
    keys -> the detectors they name)."""
    refined = sorted(
        refined,
        key=lambda e: (
            e["stem"],
            e["class"],
            e.get("pitch_midi") or -1,
            e["sample"],
            e["source"],
            e["raw_sample"],
        ),
    )
    merged: list[dict] = []
    merged_sources: list[set[str]] = []
    n_merged = 0
    for e in refined:
        last = merged[-1] if merged else None
        if (
            last is not None
            and last["stem"] == e["stem"]
            and last["class"] == e["class"]
            and last.get("pitch_midi") == e.get("pitch_midi")
            and e["source"] not in merged_sources[-1]
            and e["sample"] - last["sample"] <= window
        ):
            n_merged += 1
            better = max((last, e), key=lambda x: (x["timing_confidence"], x["confidence"]))
            merged[-1] = {**better, "confidence": max(last["confidence"], e["confidence"])}
            merged_sources[-1].add(e["source"])
            continue
        merged.append(e)
        merged_sources.append({e["source"]})
    # One source per event in the format: a merged event names a composite provenance key.
    models: dict[str, list[str]] = {}
    for e, srcs in zip(merged, merged_sources, strict=True):
        if len(srcs) > 1:
            key = "+".join(sorted(srcs))
            models[key] = sorted(srcs)
            e["source"] = key
    return merged, n_merged, models


def _event(e: dict, snap: tuple[Fraction, int, int, bool], snapper: Snapper, eid: str) -> dict:
    """One event of the format from a merged candidate and its snap."""
    beat, d, residual, on_grid = snap
    ev = {
        "id": eid,
        "sample": e["sample"],
        "raw_sample": e["raw_sample"],
        "beat": fraction_to_beat(beat),
        "snap_divisor": d,
        "residual_samples": residual,
        "on_grid": on_grid,
    }
    if e.get("duration_samples"):
        dur = int(e["duration_samples"])
        if snapper.last is not None:  # step 5: no length past the audio's last sample
            dur = min(dur, snapper.last - e["sample"])
        end = snapper.end_beat(beat, e["sample"] + dur, d) if dur > 0 else None
        if end is not None:
            ev["duration_samples"] = dur
            ev["end_beat"] = fraction_to_beat(end)
    ev["stem"] = e["stem"]
    ev["class"] = e["class"]
    if e.get(ring.LABEL_KEY):  # a cymbal hit's name, crash or ride (m2m.ring 0.4)
        ev[ring.LABEL_KEY] = e[ring.LABEL_KEY]
    if e.get("pitch_midi") is not None:
        ev["pitch_midi"] = int(e["pitch_midi"])
    ev["strength"] = _clamp01(e["strength"])
    ev["confidence"] = _clamp01(e["confidence"])
    ev["timing_confidence"] = e["timing_confidence"]
    ev["timing_source"] = e["timing_source"]
    ev["source"] = e["source"]
    return ev
