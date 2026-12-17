"""Beat level: the user's quick fix when a tracker counts the beat at another level than the
listener hears (user song 1: 75 BPM detected, 150 heard). docs/DECISIONS.md, "Version 2: beat
level".

`scale_tempo_map` renumbers a detected tempo map's beats by 2 (`m2m run --double-tempo`) or
1/2 (`--half-tempo`). Every anchor keeps its measured sample, so no time is created or moved;
the grid between anchors is derived by the map as always. The time signature's numerator
stays, so doubling halves the bar in time and halving doubles it; bar lines stay on beat 0's.

`level_check` says when to suggest it. Measured on every song with a true tempo that the
default's tracker (beat_this) has run on: 84 at the right level and 3 at half of it
(tier_a_808's sine_150 and limited_150, and user song 1; all 150 BPM read as 75). A tempo
confidence under 0.5 alone catches 1 of the 3, with 25 false alarms in 84; a tempo under 90 BPM
catches all 3 (11 false alarms, among them real songs at 66 to 80 BPM in Harmonix); either,
all 3 (31). A false alarm costs one line of advice and a rerun of about 15 s with the
separation cached, so both conditions warn.

Since tempo.beat_this 0.5.0 the tempo stage chooses the level itself (track O, docs/tracks/O.md;
m2m.tempofit step 4b): a tracker tempo under 95 BPM is doubled when the tracker's beat logits
rise at the half-beats and the hi-hat band plays the quarter-beats. The map then says so in a
warning (`chosen_double`), the CLI names `--half-tempo` to undo it, and `level_check` is not
asked. Both 808 songs and user song 1 are doubled; on Tier A nothing else is.
"""

from __future__ import annotations

import copy
from fractions import Fraction

from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat

LOW_CONFIDENCE = 0.5  # as stage 6's "low tempo confidence" warning
SLOW_BPM = 90  # below: maybe every other beat of a fast song (trap at 150 read as 75)
FAST_BPM = 180  # above: maybe two counts per beat (no such case in the measured songs)


def scale_tempo_map(tempo_map: dict, factor: Fraction | int | str) -> dict:
    """A copy of `tempo_map` with every beat position multiplied by `factor` (2 or 1/2);
    anchor samples unchanged. Raises if a time signature change would leave the bar lines."""
    factor = Fraction(factor)
    if factor <= 0:
        raise ValueError(f"tempo scale must be positive, not {factor}")
    tm = copy.deepcopy(tempo_map)
    for a in tm["anchors"]:
        a["beat"] = fraction_to_beat(beat_to_fraction(a["beat"]) * factor)
        if "display_bpm" in a:
            a["display_bpm"] = f"{float(Fraction(str(a['display_bpm'])) * factor):.3f}"
    sigs = tm["time_signatures"]
    for t in sigs:
        t["beat"] = fraction_to_beat(beat_to_fraction(t["beat"]) * factor)
    for prev, cur in zip(sigs, sigs[1:], strict=False):
        span = beat_to_fraction(cur["beat"]) - beat_to_fraction(prev["beat"])
        if (span / prev["numerator"]).denominator != 1:
            raise ValueError(
                f"scaling the tempo by {factor} puts the time signature change at beat "
                f"{beat_to_fraction(cur['beat'])} off a bar line; give --tempo-map instead"
            )
    return tm


def main_bpm(tempo_map: dict, sample_rate: int) -> float:
    """The tempo that covers most of the map: the duration-weighted median segment BPM."""
    T = TempoMap(tempo_map["anchors"])
    segs = sorted(
        (float(T.segment_bpm(i, sample_rate)), T.samples[i + 1] - T.samples[i])
        for i in range(T.num_segments)
    )
    total, acc = sum(w for _, w in segs), 0
    for bpm, w in segs:
        acc += w
        if 2 * acc >= total:
            return bpm
    return segs[-1][0]


def level_check(tempo_map: dict, sample_rate: int) -> dict | None:
    """None when the detected beat level looks safe; else the reasons and the scale to try
    first (2 or 1/2), with the BPM each scale would give."""
    bpm = main_bpm(tempo_map, sample_rate)
    conf = tempo_map.get("confidence")
    reasons = []
    if conf is not None and conf < LOW_CONFIDENCE:
        reasons.append(f"low tempo confidence {conf:.2f}")
    if bpm < SLOW_BPM:
        reasons.append(f"under {SLOW_BPM} BPM")
    elif bpm > FAST_BPM:
        reasons.append(f"over {FAST_BPM} BPM")
    if not reasons:
        return None
    first = Fraction(1, 2) if bpm > FAST_BPM else Fraction(2)
    return {"bpm": bpm, "confidence": conf, "reasons": reasons, "first": first}


DOUBLED_PREFIX = "beat level: twice the tracker's"  # m2m.tempofit's warning (track O)


def chosen_double(tempo_map: dict) -> bool:
    """Whether the tempo stage chose twice its tracker's level (tempo.beat_this 0.5.0, step 4b
    of m2m.tempofit); its tempo map says so in a warning."""
    return any(w.startswith(DOUBLED_PREFIX) for w in tempo_map.get("warnings", []))


def bpm_text(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".")
