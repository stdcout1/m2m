"""Human-made charts as a target (track H): readers for four games' formats, in one model.

Every reader returns `Chart`s whose notes carry exact times on the chart's own clock:
seconds (a `Fraction`) from the start of the chart's audio file *as the game plays it*,
with every offset the file itself states already applied (StepMania's `#OFFSET`, a `.chart`
`Offset`, `song.ini`'s `delay`, osu!'s pre-v5 24 ms). What a reader cannot know is how the
game's decoder places that audio against ours: that constant is a *convention offset*,
measured per source by `m2m.human.build` and recorded in each item's `case.json`. Only the
builder turns chart times into integer samples of a canonical FLAC (invariant 1).

Beats are exact rationals on the chart's own grid where the format has one (StepMania rows,
BMS measures, Clone Hero ticks); osu! stores milliseconds, so its notes have no beat here.

Readers never execute anything a package ships; they parse text and bytes with this code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

READER_VERSION = "0.1.0"


@dataclass(frozen=True)
class Note:
    time: Fraction  # seconds on the chart's clock (see the module docstring)
    lane: int  # 0-based column in the chart's own lane order
    beat: Fraction | None = None  # exact beat on the chart's grid, where it has one
    end_time: Fraction | None = None  # holds (and rolls): the release
    end_beat: Fraction | None = None
    kind: str = "tap"  # tap | hold | roll | lift
    sound: str | None = None  # BMS: the keysound file; Clone Hero: the pad or fret
    attrs: tuple[tuple[str, str], ...] = ()  # format-specific flags (cymbal, forced, ...)


@dataclass
class Chart:
    source: str  # osu | sm | bms | ch
    mode: str  # mania-4k, dance-single, bms-7k, pms-9k, ch-guitar, ch-drums, ...
    difficulty: str  # the chart's own difficulty name
    level: float | None  # the chart's own number (SM meter, BMS #PLAYLEVEL, ...)
    lanes: int
    notes: list[Note]
    instrument: str | None = None  # Clone Hero part; None: the whole song
    file: str = ""
    audio: list[str] = field(default_factory=list)  # audio files the game plays with it
    meta: dict = field(default_factory=dict)  # title, artist, charter, ...
    warnings: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        part = f"{self.instrument}." if self.instrument else ""
        return f"{self.source}.{part}{self.mode}.{self.difficulty}"


def frac_str(x: Fraction | None) -> str | None:
    if x is None:
        return None
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def decimal(text: str) -> Fraction:
    """An exact value from a decimal string as charts write them ('120.000', '-0.009', '1e2')."""
    t = text.strip()
    if not t:
        raise ValueError("empty number")
    return Fraction(t)


def summary(chart: Chart) -> dict:
    """A structural summary, safe to print for any source (no note lists): counts only."""
    kinds: dict[str, int] = {}
    for n in chart.notes:
        kinds[n.kind] = kinds.get(n.kind, 0) + 1
    span = float(chart.notes[-1].time - chart.notes[0].time) if len(chart.notes) > 1 else 0.0
    return {
        "id": chart.id,
        "lanes": chart.lanes,
        "level": chart.level,
        "notes": len(chart.notes),
        "kinds": kinds,
        "onsets": len({n.time for n in chart.notes}),
        "span_s": round(span, 1),
        "warnings": len(chart.warnings),
    }
