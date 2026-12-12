"""Beat to seconds for charts that are written in beats (StepMania, BMS, Clone Hero), exactly.

A chart's timing is a list of tempo changes at beats, plus pauses:
- a *stop* at beat b holds the chart still after the notes at b (StepMania `#STOPS`, BMS
  channel 09): notes at b sound before it, notes after b after it;
- a *delay* at beat b holds it before the notes at b (StepMania 5 `#DELAYS`);
- a *warp* of length w at beat b skips the beats [b, b + w) in no time (StepMania 5
  `#WARPS`); notes inside one are not judged by the game, and readers drop them.

`time(b) = origin + integral of 60 / bpm over [0, b) outside warps + stops before b + delays
at or before b`, with the first tempo extended before its beat and the last after it. Every
quantity is a `Fraction`, so a time is exact to the chart's own numbers.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from fractions import Fraction


@dataclass
class BeatClock:
    bpms: list[tuple[Fraction, Fraction]]  # (beat, bpm), sorted, first at the earliest beat
    origin: Fraction = Fraction(0)  # seconds at beat 0
    stops: list[tuple[Fraction, Fraction]] = field(default_factory=list)  # (beat, seconds)
    delays: list[tuple[Fraction, Fraction]] = field(default_factory=list)  # (beat, seconds)
    warps: list[tuple[Fraction, Fraction]] = field(default_factory=list)  # (beat, length)

    def __post_init__(self):
        if not self.bpms:
            raise ValueError("no tempo")
        by_beat: dict[Fraction, Fraction] = {}
        for b, v in self.bpms:
            by_beat[b] = v  # the last of several at one beat wins
        self.bpms = sorted(by_beat.items())
        if any(v <= 0 for _, v in self.bpms):
            raise ValueError("a tempo is zero or negative (old-style warp); not supported")
        self.stops = sorted(self.stops)
        self.delays = sorted(self.delays)
        self.warps = sorted(self.warps)
        self._beats = [b for b, _ in self.bpms]
        # Seconds of tempo integral at each tempo change, measured from beat 0.
        self._acc: list[Fraction] = []
        acc = Fraction(0)
        for i, (b, v) in enumerate(self.bpms):
            if i == 0:  # beat 0 to the first tempo change, at the first tempo (signed)
                acc = self._span(Fraction(0), b, v) if b > 0 else -self._span(b, Fraction(0), v)
            else:
                pb, pv = self.bpms[i - 1]
                acc += self._span(pb, b, pv)
            self._acc.append(acc)

    def _span(self, a: Fraction, b: Fraction, bpm: Fraction) -> Fraction:
        """Seconds from beat a to beat b (a <= b) at one tempo, warps removed."""
        length = b - a
        for wb, wl in self.warps:
            lo, hi = max(a, wb), min(b, wb + wl)
            if hi > lo:
                length -= hi - lo
        return length * 60 / bpm

    def in_warp(self, beat: Fraction) -> bool:
        return any(wb <= beat < wb + wl for wb, wl in self.warps)

    def bpm_at(self, beat: Fraction) -> Fraction:
        i = max(0, bisect.bisect_right(self._beats, beat) - 1)
        return self.bpms[i][1]

    def _integral(self, beat: Fraction) -> Fraction:
        i = bisect.bisect_right(self._beats, beat) - 1
        if i < 0:  # before the first tempo: extend it backwards
            b0, v0 = self.bpms[0]
            return self._acc[0] - self._span(beat, b0, v0)
        b, v = self.bpms[i]
        return self._acc[i] + self._span(b, beat, v)

    def time(self, beat: Fraction) -> Fraction:
        t = self.origin + self._integral(beat)
        t += sum((s for b, s in self.stops if b < beat), Fraction(0))
        t += sum((s for b, s in self.delays if b <= beat), Fraction(0))
        return t

    def anchors(self) -> list[tuple[Fraction, Fraction]]:
        """(beat, seconds) at every tempo change and either side of every pause."""
        pts = {b for b, _ in self.bpms} | {Fraction(0)}
        for b, _ in self.stops:
            pts.add(b)
        out = []
        for b in sorted(pts):
            out.append((b, self.time(b)))
        for b, s in self.stops:  # the end of a stop: the instant after it
            out.append((b, self.time(b) + s))
        return sorted(out)
