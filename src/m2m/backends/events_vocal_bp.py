"""Track V (detect): Basic Pitch's vocal notes, each timed at its vowel onset on the vocal stem.

Basic Pitch 0.4.0 decides that a sung note exists and its pitch (as `bp_fluxpair`, the shipped
vocals' backend, does: m2m.backends.events_split_notes); these backends decide its time, on the
vocal stem only (`stems: [vocals]`; a profile keeps `bp_attack` for the other stems, so their
events are unchanged). Chart time convention (track V, provisional): the vowel onset, the
first glottal cycle of the vowel after silence or an unvoiced consonant; a legato note (a
pitch change with no break) at the midpoint of its pitch transition (docs/tracks/V/detect.md).

`vocal_bp_periodic`, per note (m2m.backends.events_vocal_lib):
1. `periodic_rise`: the rise of the stem's periodic power at the note's own period (lagged
   product over one period, weighted by the normalised correlation of consecutive periods, at
   0.25 ms steps) from a quiet point before the note. Unvoiced consonants and drum bleed are
   noise there, so the onset is the vowel's, not the consonant's. Since 0.3.0 the power is
   that of the vowel band (`band_hz` 400-3000 Hz through the truth labeller's causal filters,
   `band_filter: causal`) and the onset is where it reaches -10 dB of the note's peak
   (`fraction` 0.1): the chart landmark's definition (src/m2m/vocal_ref.py). A nasal or other
   voiced consonant has its power mostly under 400 Hz, so the onset is the vowel's there too.
   Chosen on tier_b_vocal_construct@0.2.0's calibration group (docs/tracks/V/detect.md,
   section 4.3); 0.2.0's broadband timing is `vocal_bp_periodic_broad`.
2. A note with no quiet point whose previous note (ending within `legato_gap_ms` of its start)
   has another pitch: `transition_midpoint`, where the sung pitch crosses halfway between
   the two.
3. Otherwise the note is an orphan: the stem shows no onset for it (no rise from a quiet point,
   no pitch transition), so it is mostly Basic Pitch re-articulating a held note (vibrato, a
   swell). `orphans: drop` (default since 0.2.0) leaves it out: on RWC-P 8 of 517 orphans
   matched an F0 onset, and dropping them raised the held-out half's tight F1 at 10 ms from
   0.367 to 0.428 with the same p95. `orphans: shift` (0.1.0) keeps it at Basic Pitch's time
   plus the stem's anchor shift: the median, over the notes timed by 1, of (onset - Basic
   Pitch time), so every note of the stem keeps one time convention.

Candidates carry `bp_sample`, Basic Pitch's own time (handoff rule 5: the raw detector's time
beside the refined one); timing.json lists per note Basic Pitch's time, the new time and the
rule that gave it. The backend's bias is measured by `m2m calibrate` like any detector's and
removed by the pipeline. Calibration runs on the mixture (stem `mix`): vocal_proxy's `vox` cases
are the voice alone.
"""

from __future__ import annotations

from pathlib import Path

from m2m.backends import events_split_notes as esn
from m2m.backends import events_vocal_lib as vl
from m2m.jsonio import read_json
from m2m.stages import BackendInfo, StageInputs, register

PERIODIC_DEFAULTS = {
    "hop_ms": 0.25,
    "semitones": 1.5,  # lag range around the note's period
    "r_floor": 0.7,  # periodicity below which lagged power does not count
    "gate": "forward",  # forward | centre: which pair's periodicity weights the power
    "fraction": 0.05,  # onset: this fraction of the note's peak periodic power
    "quiet_gain_db": 10.0,  # ... and at least this far above the quiet level
    "peak_before_ms": 25.0,
    "peak_after_ms": 60.0,
    "back_ms": 100.0,
    "quiet_ms": 10.0,
    "min_rise_db": 12.0,
    "peak": "max",  # max (in the window) | first (the first local maximum of the rise)
    # | first_max (the truth labeller's rule: the first point within peak_prom_db of the max
    # not exceeded in the next peak_look_ms)
    "first_peak_min": 0.5,  # peak "first": a local maximum counts from this share of the max
    "peak_prom_db": 6.0,
    "peak_look_ms": 25.0,
    "band_hz": None,  # [lo, hi]: analyse the stem through a band-pass (a vowel band)
    "band_filter": "zerophase",  # zerophase | causal (the truth labeller's filters): vl.band
}
LEGATO_DEFAULTS = {
    "legato": "midpoint",  # midpoint | none
    "legato_gap_ms": 30.0,
    "legato_min_semitones": 1.0,
    "legato_max_semitones": 7.0,
    "legato_tol_semitones": 0.75,
    "legato_before_ms": 60.0,
    "legato_after_ms": 40.0,
}


DROPPED = "dropped"  # an orphan note under `orphans: drop`


def previous_notes(notes: list, gap_samples: float) -> list[int | None]:
    """Per note, the index of the note it follows legato: among notes that start before it and
    end no earlier than gap_samples before its start, the latest-starting one; else None."""
    order = sorted(range(len(notes)), key=lambda i: notes[i].start)
    out: list[int | None] = [None] * len(notes)
    for pos, i in enumerate(order):
        for j in reversed(order[:pos]):
            if notes[j].start >= notes[i].start:
                continue
            if notes[j].end >= notes[i].start - gap_samples:
                out[i] = j
                break
    return out


def bp_info(name: str, role: str, notes: str, version: str = "0.1.0") -> BackendInfo:
    return BackendInfo(
        name=name,
        version=version,
        role=role,
        license="Apache-2.0",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes=notes,
    )


@register
class VocalBpPeriodic(esn._RetimedBasicPitch):
    key = "vocal_bp_periodic"
    info = bp_info(
        "Basic Pitch 0.4.0 vocal notes, timed at the rise of periodic power at each note's period",
        "sung notes with pitch and length on the vocal stem; start at the vowel onset",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); periodic power, legato "
        "midpoint: own code (MIT).",
        version="0.3.0",
    )
    defaults = {
        **esn.BP_DEFAULTS,
        "stems": ["vocals"],
        "reference": "subframe",  # frame | subframe
        **PERIODIC_DEFAULTS,
        **LEGATO_DEFAULTS,
        "band_hz": [400.0, 3000.0],  # the chart landmark's vowel band (vocal_ref level_band)
        "band_filter": "causal",
        "fraction": 0.1,  # -10 dB (vocal_ref level_db)
        "orphans": "drop",  # drop | shift: a note with neither a rise nor a legato transition
        "anchor_min": 8,
    }

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        rows = super().detect(inp, out_dir)
        if not (out_dir / "timing.json").exists():  # no vocal stem (the parent returned early)
            return rows
        # timing.json lists every note's rule in the order the rows were made (stem by stem)
        stems = read_json(out_dir / "timing.json")["stems"].values()
        how = [n[3] for stem in stems for n in stem["notes"]]
        return [r for r, h in zip(rows, how, strict=True) if h != DROPPED]

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(vl.__file__)})

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        x = vl.band(x, sr, p["band_hz"], p["band_filter"])
        out: list[tuple] = []
        rise_db = []
        for n, r in zip(notes, ref, strict=True):
            t, why = vl.periodic_rise(x, sr, r, n.pitch, p)
            out.append((t, "rise") if t is not None else (None, why))
            rise_db.append(None if t is None else round(why, 2))
        if p["legato"] == "midpoint":
            prev = previous_notes(notes, p["legato_gap_ms"] * sr / 1000.0)
            for i, (n, r) in enumerate(zip(notes, ref, strict=True)):
                if out[i][0] is not None or prev[i] is None:
                    continue
                t, _why = vl.transition_midpoint(x, sr, r, notes[prev[i]].pitch, n.pitch, p)
                if t is not None:
                    out[i] = (t, "legato")
        elif p["legato"] != "none":
            raise ValueError("legato must be 'midpoint' or 'none'")
        rises = [t if h == "rise" else None for t, h in out]
        shift = esn.anchor_shift(rises, ref, p)
        info = {"anchor_samples": None if shift is None else round(shift, 2), "rise_db": rise_db}
        if p["orphans"] == "drop":  # detect leaves these out; their time stays the reference
            return [(t, h) if t is not None else (None, DROPPED) for t, h in out], info
        if p["orphans"] != "shift":
            raise ValueError("orphans must be 'drop' or 'shift'")
        if shift is None:  # too few rises: the others keep the reference time
            return out, info
        return [
            (r + shift, h + "+shift") if t is None else (t, h)
            for (t, h), r in zip(out, ref, strict=True)
        ], info


@register
class VocalBpPeriodicBroad(VocalBpPeriodic):
    """vocal_bp_periodic 0.2.0's timing, kept as its own backend: periodic power of the whole
    stem (no vowel band), onset at 0.05 of the peak (-13 dB). It times a note where voicing
    starts, nasal or voiced consonant included (RWC-P's F0 truth); vocal_bp_periodic times the
    vowel (the chart landmark of tier_b_vocal_construct). docs/tracks/V/detect.md, section 4."""

    key = "vocal_bp_periodic_broad"
    info = bp_info(
        "Basic Pitch 0.4.0 vocal notes, timed at the rise of broadband periodic power",
        "sung notes with pitch and length on the vocal stem; start where voicing starts",
        VocalBpPeriodic.info.notes,
        version="0.1.0",
    )
    defaults = {
        **VocalBpPeriodic.defaults,
        "band_hz": None,
        "band_filter": "zerophase",
        "fraction": 0.05,
        "peak": "max",
    }
