"""The scorecard's tables from a results file (m2m.scorecard.run): headlines, then each
family's keys, against the human charts' band (docs/tracks/H/scorecard.md, "How the scores
combine"; docs/DECISIONS.md, version 2).

**Per song first.** A song's value of a key is the mean over its rows (our four tiers, or its
pairs, or its human charts); the table shows the mean over songs with a 95 % bootstrap interval
over songs (m2m.metrics.bootstrap_ci). Differences between variants are paired by song.

**Bands.** For a `band` key, the human band is the 10th to 90th percentile of the human
charts' values on the set, per tier (each human chart counts under the tier its difficulty's
name maps to). Our tier is scored against its own tier's band (core.band_score: 1 inside,
1 / (1 + d²) outside), and the song's score is the mean over its tiers.

**Headlines** (one per family) map to 0..1, and the overall number is their mean with equal
weights (the human, 2026-12-11), over the headlines the set can measure; the table says which.
- timing: our whole-song tiers' `keysound_timing_p95_ms` against the human charts' band of the
  same key (BMS: exact attacks). Missing elsewhere.
- closeness: `close_f1_50ms` paired by density as a share of the human ceiling
  (`close_ceiling_f1_50ms`), capped at 1.
- difficulty: band score of `sr_1lane` (osu!mania's rating on one lane: our whole-song tiers
  have none yet) per tier, against the human charts of the same tier on the set.
- playability: the mean of the share of our maps with no hard violation and the band score of
  `flam_rate`.
- musicality: the mean of the band scores of `coverage_gap_s` and `notes_in_silence`.
- per instrument: `close_f1_50ms` of our part maps paired by density with the human part
  charts (Clone Hero), as a share of the part ceiling (`close_part_ceiling_f1_50ms`, adjacent
  levels within an instrument). Missing elsewhere.
- cost: every variant here is a replay on one pipeline run, so its cost is that run's: 1.0,
  shown with the run's seconds per audio minute.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from m2m.metrics import bootstrap_ci
from m2m.scorecard.core import TIERS, band, band_score

HEADLINE_FAMILIES = (
    "timing",
    "closeness",
    "difficulty",
    "playability",
    "musicality",
    "instrument",
    "cost",
)


def fmt(x, ci=None, d=3, sign=False) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "–"
    f = f"{{:{'+' if sign else ''}.{d}f}}"
    s = f.format(x)
    if ci:
        s += " [" + f.format(ci[0]) + ", " + f.format(ci[1]) + "]"
    return s


def _mean(v):
    v = [x for x in v if x is not None and np.isfinite(x)]
    return float(np.mean(v)) if v else None


class Results:
    def __init__(self, doc: dict):
        self.doc = doc
        self.rows = doc["rows"]
        self.items = doc["items"]
        self.variants = doc["variants"]
        self.keys = doc["keys"]
        self._bands: dict = {}

    def select(self, **where) -> list[dict]:
        return [r for r in self.rows if all(r.get(k) == v for k, v in where.items())]

    def per_song(self, key: str, **where) -> dict[str, float]:
        """item -> mean of the key over the item's rows matching `where`."""
        by: dict[str, list] = defaultdict(list)
        for r in self.select(**where):
            v = r["values"].get(key)
            if v is not None and not (isinstance(v, float) and not np.isfinite(v)):
                by[r["item"]].append(float(v))
        return {i: float(np.mean(v)) for i, v in by.items() if v}

    def human_band(self, key: str, tier: str | None) -> tuple[float, float] | None:
        k = (key, tier)
        if k not in self._bands:
            vals = [
                r["values"].get(key)
                for r in self.select(kind="chart", group="human")
                if tier is None or r.get("tier") == tier
            ]
            self._bands[k] = band([v for v in vals if v is not None])
        return self._bands[k]

    def band_per_song(self, key: str, variant: str, group: str = "whole") -> dict[str, float]:
        """item -> mean over our charts of the band score against their tier's human band."""
        by: dict[str, list] = defaultdict(list)
        for r in self.select(kind="chart", group=group, variant=variant):
            b = self.human_band(key, r.get("tier") if r.get("tier") in TIERS else None)
            s = band_score(r["values"].get(key), b)
            if s is not None:
                by[r["item"]].append(s)
        return {i: float(np.mean(v)) for i, v in by.items()}


def summary(per_song: dict[str, float]) -> tuple[float | None, list | None, int]:
    v = list(per_song.values())
    return _mean(v), bootstrap_ci(v), len(v)


def paired(a: dict[str, float], b: dict[str, float]):
    common = sorted(set(a) & set(b))
    d = [a[i] - b[i] for i in common]
    return _mean(d), bootstrap_ci(d), len(d)


def headline_per_song(res: Results, family: str, variant: str) -> dict[str, float]:
    if family == "timing":
        return res.band_per_song("keysound_timing_p95_ms", variant)
    if family == "closeness":
        f1 = res.per_song(
            "close_f1_50ms", kind="pair", variant=variant, pairing="density", group="whole"
        )
        ceil = res.per_song("close_ceiling_f1_50ms", kind="humans")
        return {i: min(1.0, f1[i] / ceil[i]) for i in f1 if ceil.get(i)}
    if family == "difficulty":
        return res.band_per_song("sr_1lane", variant)
    if family == "playability":
        ok: dict[str, list] = defaultdict(list)
        for r in res.select(kind="chart", variant=variant):
            v = r["values"].get("hard_violations")
            if v is not None:
                ok[r["item"]].append(float(v == 0))
        flam = res.band_per_song("flam_rate", variant)
        out = {}
        for i in set(ok) | set(flam):
            parts = [np.mean(ok[i])] if ok.get(i) else []
            if i in flam:
                parts.append(flam[i])
            out[i] = float(np.mean(parts))
        return out
    if family == "musicality":
        a = res.band_per_song("coverage_gap_s", variant)
        b = res.band_per_song("notes_in_silence", variant)
        return {i: float(np.mean([x[i] for x in (a, b) if i in x])) for i in set(a) | set(b)}
    if family == "instrument":
        f1 = res.per_song(
            "close_f1_50ms", kind="pair", variant=variant, pairing="density", group="part"
        )
        ceil = res.per_song("close_part_ceiling_f1_50ms", kind="humans")
        return {i: min(1.0, f1[i] / ceil[i]) for i in f1 if ceil.get(i)}
    if family == "cost":
        return {i: 1.0 for i in res.per_song("replay_s", kind="cost", variant=variant)}
    raise ValueError(family)


def headlines(res: Results) -> list[str]:
    out = [
        "| variant | " + " | ".join(HEADLINE_FAMILIES) + " | overall (of 7) |",
        "|---|" + "---|" * (len(HEADLINE_FAMILIES) + 1),
    ]
    for v in res.variants:
        cells, overall = [], defaultdict(list)
        for fam in HEADLINE_FAMILIES:
            ps = headline_per_song(res, fam, v)
            m, ci, n = summary(ps)
            cells.append(fmt(m, ci, 2) if n else "–")
            for i, x in ps.items():
                overall[i].append(x)
        n_fam = sum(1 for fam in HEADLINE_FAMILIES if headline_per_song(res, fam, v))
        o = {i: float(np.mean(x)) for i, x in overall.items()}
        m, ci, _ = summary(o)
        cells.append(f"{fmt(m, ci, 2)} ({n_fam})")
        out.append(f"| {v} | " + " | ".join(cells) + " |")
    return out


def family_table(res: Results, family: str, group: str = "whole") -> list[str]:
    """Rows: the family's keys; columns: the variants (mean over songs [interval]) and, for
    chart keys, the human charts' mean and band."""
    keys = [k for k, s in res.keys.items() if s["family"] == family]
    if not keys:
        return []
    head = "| key | dir | ref | " + " | ".join(res.variants) + " | human (band) |"
    out = [head, "|---|---|---|" + "---|" * (len(res.variants) + 1)]
    kinds = {}
    for r in res.rows:
        for k in r["values"]:
            kinds.setdefault(k, set()).add(r["kind"])
    for k in keys:
        spec = res.keys[k]
        if group == "part" and "chart" not in kinds.get(k, ()):
            continue  # pair, ladder and human-only keys belong to the whole-song table
        cells = []
        for v in res.variants:
            if "pair" in kinds.get(k, ()):
                ps = res.per_song(k, kind="pair", variant=v, pairing="density", group=group)
            elif "chart" in kinds.get(k, ()):
                ps = res.per_song(k, kind="chart", variant=v, group=group)
            elif "ladder" in kinds.get(k, ()):
                ps = res.per_song(k, kind="ladder", variant=v)
            else:
                ps = {}
            m, ci, _n = summary(ps)
            cells.append(fmt(m, ci, 3))
        hum = "–"
        if "humans" in kinds.get(k, ()):
            m, ci, _n = summary(res.per_song(k, kind="humans"))
            hum = fmt(m, ci, 3)
        elif "chart" in kinds.get(k, ()):
            m, _ci, _n = summary(res.per_song(k, kind="chart", group="human"))
            b = res.human_band(k, None)
            hum = fmt(m, None, 3) + (f" ({b[0]:.3g} to {b[1]:.3g})" if b else "")
        if all(c == "–" for c in cells) and hum == "–":
            continue
        mark = "**" if spec["headline"] else ""
        out.append(
            f"| {mark}{k}{mark} | {spec['direction']} | {spec['ref']} | "
            + " | ".join(cells)
            + f" | {hum} |"
        )
    return out


def loop_guard(res: Results) -> list[str]:
    """The musicality guard: the share of our whole-song tiers whose `loop_rate` is above the
    human band's 90th percentile for the tier, where `repeat_consistency` (and
    `close_repeat_agreement`) would reward looping and are flagged, not read."""
    out = ["| variant | tiers flagged (loop_rate above the human band) |", "|---|---|"]
    any_row = False
    for v in res.variants:
        flags = []
        for r in res.select(kind="chart", group="whole", variant=v):
            x = r["values"].get("loop_rate")
            b = res.human_band("loop_rate", r.get("tier"))
            if x is not None and b is not None:
                flags.append(x > b[1])
        if flags:
            any_row = True
            out.append(f"| {v} | {np.mean(flags):.2f} ({sum(flags)} of {len(flags)}) |")
    return out if any_row else []


def deltas(res: Results, keys: list[tuple[str, dict]], against: str = "default") -> list[str]:
    """Each variant minus `against`, paired by song, for (key, where) pairs."""
    others = [v for v in res.variants if v != against]
    out = ["| key | " + " | ".join(others) + " |", "|---|" + "---|" * len(others)]
    for k, where in keys:
        base = res.per_song(k, variant=against, **where)
        cells = []
        for v in others:
            m, ci, _n = paired(res.per_song(k, variant=v, **where), base)
            s = fmt(m, ci, 3, sign=True)
            if ci and (ci[0] > 0 or ci[1] < 0):
                s = f"**{s}**"
            cells.append(s)
        label = k + (f" ({where['pairing']})" if "pairing" in where else "")
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return out


def render(doc: dict) -> str:
    res = Results(doc)
    lines = [
        f"Scorecard: {doc['dataset']}, split {doc['split']}, {len(res.items)} songs, "
        f"profile {doc['profile']}; families {', '.join(doc['families'])}.",
        "",
        "Headlines on 0..1 (95 % interval over songs) and the overall number (equal weights, "
        "over the headlines measured):",
        "",
        *headlines(res),
    ]
    for fam in ("timing", "closeness", "difficulty", "playability", "musicality"):
        t = family_table(res, fam)
        if t:
            lines += ["", f"**{fam}** (whole-song tiers; pair keys paired by density):", "", *t]
        if fam in ("playability", "difficulty", "musicality"):
            t = family_table(res, fam, group="part")
            if t and len(t) > 2:
                lines += ["", f"**{fam}**, per-part maps:", "", *t]
    g = loop_guard(res)
    if g:
        lines += ["", "The loop guard (musicality):", "", *g]
    tols = (5, 10, 20, 50)
    lines += [
        "",
        "Each variant minus the default, paired by song (bold: the interval excludes zero):",
        "",
        *deltas(
            res,
            [
                (f"close_f1_{t}ms", {"kind": "pair", "group": "whole", "pairing": "density"})
                for t in tols
            ]
            + [
                (f"close_f1_{t}ms", {"kind": "pair", "group": "whole", "pairing": "name"})
                for t in (20, 50)
            ],
        ),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    import sys

    from m2m.jsonio import read_json

    print(render(read_json(sys.argv[1])), end="")


if __name__ == "__main__":
    main()
