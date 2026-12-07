"""Reference timebase, ported from spec/validate_chart.py (normative).

Exact rational arithmetic and round-half-even, exactly as the spec defines them
(spec/FORMAT.md, "Beat to sample conversion"). Never reimplement any of this with floats.

Differences from the spec copy, none of which change a result:
- segment lookup uses bisect instead of a linear scan (anchored_per_bar maps have hundreds
  of anchors);
- a few helpers the pipeline needs on top (bars, segment tempo, local beat length).

tests/test_timebase_port.py checks the port against spec/validate_chart.py.
"""

from __future__ import annotations

from bisect import bisect_right
from fractions import Fraction
from math import gcd

Beat = list[int]  # [whole, numerator, denominator], canonical form


def beat_to_fraction(beat: Beat) -> Fraction:
    """[whole, numerator, denominator] -> exact Fraction."""
    whole, num, den = beat
    return Fraction(whole) + Fraction(num, den)


def fraction_to_beat(value: Fraction | int) -> Beat:
    """Exact Fraction -> canonical [whole, numerator, denominator] (floor semantics)."""
    value = Fraction(value)
    whole = value.numerator // value.denominator  # floor, also for negatives
    rest = value - whole
    return [whole, rest.numerator, rest.denominator]


def is_canonical_beat(beat: Beat) -> bool:
    _whole, num, den = beat
    if den < 1 or not (0 <= num < den):
        return False
    if num == 0:
        return den == 1
    return gcd(num, den) == 1


def minimal_divisor(beat: Fraction) -> int:
    """Smallest d such that beat is a multiple of 1/d."""
    return Fraction(beat).denominator


class TempoMap:
    """Piecewise-linear map between exact beats and PCM sample indices.

    Outside the anchored range the first / last segment is extrapolated.
    """

    def __init__(self, anchors: list[dict]):
        if len(anchors) < 2:
            raise ValueError("a tempo map needs at least two anchors")
        self.beats = [beat_to_fraction(a["beat"]) for a in anchors]
        self.samples = [int(a["sample"]) for a in anchors]

    def _segment_for_beat(self, beat: Fraction) -> int:
        i = bisect_right(self.beats, beat) - 1
        return min(max(i, 0), len(self.beats) - 2)

    def _segment_for_sample(self, sample: Fraction) -> int:
        i = bisect_right(self.samples, sample) - 1
        return min(max(i, 0), len(self.samples) - 2)

    def sample_exact(self, beat: Fraction) -> Fraction:
        beat = Fraction(beat)
        i = self._segment_for_beat(beat)
        b0, b1 = self.beats[i], self.beats[i + 1]
        s0, s1 = self.samples[i], self.samples[i + 1]
        return s0 + (beat - b0) * Fraction(s1 - s0) / (b1 - b0)

    def grid_sample(self, beat: Fraction) -> int:
        """Integer sample of a grid position: round-half-even of the exact value."""
        return round(self.sample_exact(beat))  # Fraction.__round__ is half-even

    def beat_exact(self, sample: int | Fraction) -> Fraction:
        sample = Fraction(sample)
        i = self._segment_for_sample(sample)
        b0, b1 = self.beats[i], self.beats[i + 1]
        s0, s1 = self.samples[i], self.samples[i + 1]
        return b0 + (sample - s0) * (b1 - b0) / Fraction(s1 - s0)

    def snap(self, sample: int, divisor: int) -> tuple[Fraction, int]:
        """Nearest grid position at `divisor` subdivisions per beat.

        Returns (beat, residual_samples) with residual = sample - grid_sample(beat).
        Ties go to the earlier grid position.
        """
        exact = self.beat_exact(sample) * divisor
        lower = Fraction(exact.numerator // exact.denominator, divisor)
        upper = lower + Fraction(1, divisor)
        r_lower = sample - self.grid_sample(lower)
        r_upper = sample - self.grid_sample(upper)
        if abs(r_upper) < abs(r_lower):
            return upper, r_upper
        return lower, r_lower

    def segment_bpm(self, i: int, sample_rate: int) -> Fraction:
        """Derived tempo of segment i in beats per minute (display only)."""
        return (
            Fraction(60 * sample_rate)
            * (self.beats[i + 1] - self.beats[i])
            / Fraction(self.samples[i + 1] - self.samples[i])
        )

    # Helpers on top of the reference --------------------------------------------------

    @property
    def num_segments(self) -> int:
        return len(self.beats) - 1

    def samples_per_beat_at(self, sample: int | Fraction) -> Fraction:
        """Exact length of one beat, in samples, in the segment containing `sample`."""
        i = self._segment_for_sample(Fraction(sample))
        return Fraction(self.samples[i + 1] - self.samples[i]) / (self.beats[i + 1] - self.beats[i])

    def bpm_at_sample(self, sample: int | Fraction, sample_rate: int) -> Fraction:
        return self.segment_bpm(self._segment_for_sample(Fraction(sample)), sample_rate)


class BarGrid:
    """Bar lines implied by the time signatures. Beat 0 is a downbeat by definition."""

    def __init__(self, time_signatures: list[dict]):
        self.entries = [(beat_to_fraction(t["beat"]), int(t["numerator"])) for t in time_signatures]

    def _entry_for(self, beat: Fraction) -> tuple[Fraction, int]:
        start, numerator = self.entries[0]
        for entry_start, entry_numerator in self.entries:
            if beat >= entry_start:
                start, numerator = entry_start, entry_numerator
        return start, numerator

    def is_bar_line(self, beat: Fraction) -> bool:
        start, numerator = self._entry_for(beat)
        # Before the first entry the first time signature extends backwards.
        offset = (beat - start) / numerator
        return offset.denominator == 1

    def numerator_at(self, beat: Fraction) -> int:
        return self._entry_for(Fraction(beat))[1]

    def bar_start(self, beat: Fraction) -> Fraction:
        """Beat of the bar line at or before `beat`."""
        beat = Fraction(beat)
        start, numerator = self._entry_for(beat)
        bars = (beat - start) / numerator
        return start + numerator * (bars.numerator // bars.denominator)

    def bar_lines(self, first: Fraction, last: Fraction) -> list[Fraction]:
        """Every bar line b with first <= b <= last, in order."""
        out = []
        b = self.bar_start(Fraction(first))
        if b < first:
            b += self.numerator_at(b)
        while b <= last:
            out.append(b)
            b += self.numerator_at(b)
        return out
