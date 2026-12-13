"""A search's table: each variant's objective and gates against the default, per set.

Usage: python scripts/track_h/search_table.py SEARCH RESULTS.json [RESULTS.json ...] [--out F]

SEARCH is `heldout`, `ladder`, `keys`, `gap_guitar` or `gap_vocals`; each results file is one set's scorecard of the search
(scripts/track_h/scorecard.py --spec). Every measure is per song (a mean over the song's tiers
or pairs), with a 95 % bootstrap interval over songs; differences from the default are paired
by song. A gate fails where the variant is worse than the default and the paired interval
excludes zero (the plan's gate: no loss beyond the default's interval).
"""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m.jsonio import read_json
from m2m.scorecard.core import TIERS, band, band_score
from m2m.scorecard.table import HEADLINE_FAMILIES, Results, fmt, headline_per_song, paired, summary

WHOLE_PAIR = {"kind": "pair", "group": "whole"}
WHOLE_CHART = {"kind": "chart", "group": "whole"}


def key(name: str, **where):
    return lambda res, v: res.per_song(name, variant=v, **where)


def tier_key(name: str, tier: str):
    return lambda res, v: res.per_song(name, variant=v, tier=tier, **WHOLE_CHART)


def band_of(name: str):
    """Per song, the mean band score of our whole-song tiers against their tier's human band."""
    return lambda res, v: res.band_per_song(name, v)


def hard_ok(res: Results, v: str) -> dict[str, float]:
    ok: dict[str, list] = defaultdict(list)
    for r in res.select(variant=v, **WHOLE_CHART):
        x = r["values"].get("hard_violations")
        if x is not None:
            ok[r["item"]].append(float(x == 0))
    return {i: float(np.mean(x)) for i, x in ok.items()}


def human_spread_band(res: Results) -> tuple[float, float] | None:
    """The human ladders' tier_spread band: per song and mode, log of the expert chart's onset
    rate over the easy chart's (the tiers the set's reader names)."""
    rates: dict[str, dict] = defaultdict(dict)
    for r in res.select(kind="chart", group="human"):
        x = r["values"].get("onset_rate")
        if x and r.get("tier") in ("easy", "expert"):
            rates[r["item"]].setdefault(r["tier"], []).append(x)
    vals = [
        math.log(np.median(t["expert"]) / np.median(t["easy"]))
        for t in rates.values()
        if t.get("easy") and t.get("expert")
    ]
    return band(vals)


def spread_score(res: Results, v: str) -> dict[str, float]:
    b = human_spread_band(res)
    return {
        i: band_score(x, b)
        for i, x in res.per_song("tier_spread", kind="ladder", variant=v).items()
        if b is not None
    }


def headline(family: str):
    return lambda res, v: headline_per_song(res, family, v)


def overall(res: Results, v: str) -> dict[str, float]:
    per = [headline_per_song(res, f, v) for f in HEADLINE_FAMILIES]
    items = set().union(*per)
    out = {}
    for i in items:
        xs = [p[i] for p in per if i in p]
        out[i] = float(np.mean(xs))
    return out


# (label, measure, direction: up | down | one | info, gate)
LADDER = [
    (
        "closeness F1 50 ms (density)",
        key("close_f1_50ms", pairing="density", **WHOLE_PAIR),
        "up",
        False,
    ),
    ("closeness F1 50 ms (name)", key("close_f1_50ms", pairing="name", **WHOLE_PAIR), "up", False),
    (
        "closeness F1 10 ms (density)",
        key("close_f1_10ms", pairing="density", **WHOLE_PAIR),
        "up",
        False,
    ),
    ("ladder_log_err", key("ladder_log_err", kind="ladder"), "down", False),
    *[(f"ladder_ratio_{t}", key(f"ladder_ratio_{t}", kind="ladder"), "one", False) for t in TIERS],
    ("tier_spread", key("tier_spread", kind="ladder"), "info", False),
    ("tier_spread, band score", spread_score, "up", False),
    ("difficulty headline (sr_1lane band)", headline("difficulty"), "up", False),
    ("tier_order_ok", key("tier_order_ok", kind="ladder"), "up", True),
    ("flam_rate (whole)", key("flam_rate", **WHOLE_CHART), "down", True),
    ("gap_violations_per_min (whole)", key("gap_violations_per_min", **WHOLE_CHART), "down", True),
    ("hard_ok (whole)", hard_ok, "up", True),
    ("keysound_timing_p95_ms", key("keysound_timing_p95_ms", **WHOLE_CHART), "down", True),
    ("keysound_precision_10ms", key("keysound_precision_10ms", **WHOLE_CHART), "up", True),
    ("musicality headline", headline("musicality"), "up", False),
    ("overall (equal weights)", overall, "up", False),
]

LANE_KEYS = ("chord_share", "jack_rate", "anchor_rate", "hand_balance")
KEYS = [
    *[(f"{k}, band score", band_of(k), "up", False) for k in LANE_KEYS],
    *[(f"{k} {t}", tier_key(k, t), "info", False) for k in LANE_KEYS for t in TIERS],
    (
        "lane contour agreement (density)",
        key("close_lane_contour_agreement", pairing="density", **WHOLE_PAIR),
        "up",
        False,
    ),
    (
        "lane reversal rate (density)",
        key("close_lane_reversal_rate", pairing="density", **WHOLE_PAIR),
        "down",
        False,
    ),
    (
        "lane repeat agreement (density)",
        key("close_lane_repeat_agreement", pairing="density", **WHOLE_PAIR),
        "up",
        False,
    ),
    ("flam_rate (whole)", key("flam_rate", **WHOLE_CHART), "down", True),
    ("gap_violations_per_min (whole)", key("gap_violations_per_min", **WHOLE_CHART), "down", True),
    ("hard_ok (whole)", hard_ok, "up", True),
    (
        "closeness F1 50 ms (density)",
        key("close_f1_50ms", pairing="density", **WHOLE_PAIR),
        "up",
        True,
    ),
]
PART_PAIR = {"kind": "pair", "group": "part"}


def part_chart(name: str, inst: str, tier: str | None = None):
    """Per song, the mean of a key over our part charts of one instrument (ids `inst.<tier>`)."""

    def f(res: Results, v: str) -> dict[str, float]:
        by: dict[str, list] = defaultdict(list)
        for r in res.select(kind="chart", group="part", variant=v):
            if not str(r.get("chart", "")).startswith(inst + ".") or r["chart"].count(".") != 1:
                continue
            if tier and r.get("tier") != tier:
                continue
            x = r["values"].get(name)
            if x is not None and np.isfinite(x):
                by[r["item"]].append(float(x))
        return {i: float(np.mean(x)) for i, x in by.items()}

    return f


def gap_measures(inst: str) -> list:
    """The onset-gap search on one part (Clone Hero): closeness to the human part charts, the
    objective at 50 ms by density; `flam_rate` of our part charts, the gate. Tier B's
    tight-truth timing gate is scripts/track_h/tight_gate.py, on track C's results."""

    def pair(k: str, pairing: str = "density"):
        return key(k, pairing=pairing, instrument=inst, **PART_PAIR)

    return [
        (f"{inst} closeness F1 50 ms (density)", pair("close_f1_50ms"), "up", False),
        *[
            (f"{inst} F1 {ms} ms (density)", pair(f"close_f1_{ms}ms"), "up", False)
            for ms in (5, 10, 20)
        ],
        (f"{inst} closeness F1 50 ms (name)", pair("close_f1_50ms", "name"), "up", False),
        (f"{inst} precision 50 ms (density)", pair("close_precision_50ms"), "info", False),
        (f"{inst} recall 50 ms (density)", pair("close_recall_50ms"), "info", False),
        (f"{inst} density ratio, ours/human (density)", pair("close_density_ratio"), "one", False),
        (f"{inst} flam_rate (part charts)", part_chart("flam_rate", inst), "down", True),
        *[
            (f"{inst} flam_rate {t}", part_chart("flam_rate", inst, t), "info", False)
            for t in TIERS
        ],
        (
            f"{inst} gap_violations_per_min",
            part_chart("gap_violations_per_min", inst),
            "down",
            True,
        ),
    ]


# The held-out ranking: the frozen candidates against the default, every tolerance, the
# headlines and the 4-key band scores, with the search's gates (closeness is the objective, not a
# gate; keysound precision gates at 10 ms).
HELDOUT = [
    *[
        (
            f"closeness F1 {ms} ms (density)",
            key(f"close_f1_{ms}ms", pairing="density", **WHOLE_PAIR),
            "up",
            False,
        )
        for ms in (5, 10, 20, 50)
    ],
    ("closeness F1 50 ms (name)", key("close_f1_50ms", pairing="name", **WHOLE_PAIR), "up", False),
    (
        "precision 50 ms (density)",
        key("close_precision_50ms", pairing="density", **WHOLE_PAIR),
        "info",
        False,
    ),
    (
        "recall 50 ms (density)",
        key("close_recall_50ms", pairing="density", **WHOLE_PAIR),
        "info",
        False,
    ),
    ("ladder_log_err", key("ladder_log_err", kind="ladder"), "down", False),
    *[(f"ladder_ratio_{t}", key(f"ladder_ratio_{t}", kind="ladder"), "one", False) for t in TIERS],
    ("difficulty headline (sr_1lane band)", headline("difficulty"), "up", False),
    ("musicality headline", headline("musicality"), "up", False),
    ("overall (equal weights)", overall, "up", False),
    *[(f"{k}, band score", band_of(k), "up", False) for k in LANE_KEYS],
    ("tier_order_ok", key("tier_order_ok", kind="ladder"), "up", True),
    ("flam_rate (whole)", key("flam_rate", **WHOLE_CHART), "down", True),
    ("gap_violations_per_min (whole)", key("gap_violations_per_min", **WHOLE_CHART), "down", True),
    ("hard_ok (whole)", hard_ok, "up", True),
    ("keysound_timing_p95_ms", key("keysound_timing_p95_ms", **WHOLE_CHART), "down", True),
    *[
        (
            f"keysound_precision_{ms}ms",
            key(f"keysound_precision_{ms}ms", **WHOLE_CHART),
            "up",
            ms == 10,  # the search's gate; the other tolerances reported beside it
        )
        for ms in (5, 10, 20, 50)
    ],
]

# The confirmatory run (H13): the held-out table, and BMS keysound precision per tier at 10, 20
# and 50 ms (reported, not gated: easy and normal carried the first loss).
CONFIRM = [
    *HELDOUT,
    *[
        (f"keysound_precision_{ms}ms {t}", tier_key(f"keysound_precision_{ms}ms", t), "up", False)
        for t in TIERS
        for ms in (10, 20, 50)
    ],
]

SEARCHES = {
    "heldout": HELDOUT,
    "confirm": CONFIRM,
    "ladder": LADDER,
    "keys": KEYS,
    "gap_guitar": gap_measures("guitar"),
    "gap_vocals": gap_measures("vocals"),
}


def human_bands(res: Results, names: tuple[str, ...]) -> list[str]:
    out = ["| key | " + " | ".join(TIERS) + " |", "|---|" + "---|" * len(TIERS)]
    for k in names:
        cells = []
        for t in TIERS:
            b = res.human_band(k, t)
            cells.append(f"{b[0]:.3g} to {b[1]:.3g}" if b else "–")
        out.append(f"| {k} | " + " | ".join(cells) + " |")
    return out


def table(
    res: Results,
    measures: list,
    against: str = "default",
    only: str = "",
    margins: dict[str, float] | None = None,
) -> tuple[list[str], dict]:
    """With `margins` (gate label -> limit), a gate is lost when its 95 % interval's bound
    passes the limit: the lower bound below it for a rising measure, the upper bound above it
    for a falling one. Without, when the interval excludes zero on the losing side."""
    if margins is not None:
        missing = [m[0] for m in measures if m[3] and m[0] not in margins]
        if missing:
            raise SystemExit(f"no margin for the gates {missing}")
    variants = res.variants
    others = [v for v in variants if v != against and v.startswith(only)]
    lines = [
        f"| measure | {against} | " + " | ".join(others) + " |",
        "|---|---|" + "---|" * len(others),
    ]
    fails: dict[str, list[str]] = defaultdict(list)
    for label, fn, direction, gate in measures:
        base = fn(res, against)
        if not base:
            continue
        m, ci, n = summary(base)
        cells = [fmt(m, ci, 3)]
        for v in others:
            got = fn(res, v)
            mv, _civ, _ = summary(got)
            d, dci, _ = paired(got, base)
            s = f"{fmt(mv, None, 3)} ({fmt(d, dci, 3, sign=True)})" if mv is not None else "–"
            clear = dci and (dci[0] > 0 or dci[1] < 0)
            worse = d is not None and (
                (direction == "up" and d < 0)
                or (direction == "down" and d > 0)
                or (direction == "one" and abs(mv - 1) > abs(m - 1))
            )
            if clear:
                s = f"**{s}**"
            if margins is not None and gate and dci:
                limit = margins[label]
                lost = dci[0] < limit if direction == "up" else dci[1] > limit
            else:
                lost = gate and clear and worse
            if lost:
                s += " ✗"
                fails[v].append(label)
            cells.append(s)
        arrow = {"up": "↑", "down": "↓", "one": "→1", "info": ""}[direction]
        tag = ""
        if gate:
            tag = f" (gate, margin {margins[label]:+g})" if margins is not None else " (gate)"
        lines.append(f"| {label} {arrow}{tag} | " + " | ".join(cells) + " |")
    return lines, fails


def _in_sync(set_dir: Path, items: list[str]) -> set[str]:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ch_groups", Path(__file__).resolve().parent / "ch_groups.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.groups(set_dir, items)["in sync"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("search", choices=sorted(SEARCHES))
    ap.add_argument("results", nargs="+", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--against", default="default", help="the variant differences are taken from")
    ap.add_argument("--only", default="", help="show only the variants with this prefix")
    ap.add_argument(
        "--in-sync",
        type=Path,
        metavar="SET_DIR",
        help="Clone Hero: only the songs whose own sync is within 5 ms (ch_groups.groups)",
    )
    ap.add_argument(
        "--margins",
        type=Path,
        help="JSON {gates: {label: {limit}}}: each gate lost only past its margin (H13)",
    )
    a = ap.parse_args()
    margins = None
    if a.margins:
        margins = {k: float(v["limit"]) for k, v in read_json(a.margins)["gates"].items()}
    out = []
    for path in a.results:
        doc = read_json(path)
        if a.in_sync:
            keep = _in_sync(a.in_sync, sorted({r["item"] for r in doc["rows"]}))
            rows = [r for r in doc["rows"] if r["item"] in keep]
            doc = {**doc, "rows": rows, "items": [i for i in doc["items"] if i in keep]}
        res = Results(doc)
        out += [
            f"### {doc['dataset']}, {doc['split']}, {len(res.items)} songs (`{path}`)",
            "",
            f"Each cell: the variant's mean (its difference from {a.against}, paired by song, "
            "with a 95 % interval). Bold: the interval excludes zero. ✗: a gate lost"
            + (f" (its interval's bound past its margin, `{a.margins}`)." if margins else "."),
            "",
        ]
        lines, fails = table(res, SEARCHES[a.search], a.against, a.only, margins)
        out += lines
        out += [
            "",
            "Gates lost: "
            + ("; ".join(f"{v}: {', '.join(f)}" for v, f in fails.items()) or "none"),
            "",
        ]
        if a.search == "keys":
            out += [
                "Human band (10th to 90th percentile) per tier:",
                "",
                *human_bands(res, LANE_KEYS),
                "",
            ]
        if a.search == "ladder":
            b = human_spread_band(res)
            out += [
                f"Human tier_spread band: {b[0]:.2f} to {b[1]:.2f}"
                if b
                else "Human tier_spread band: –",
                "",
            ]
    text = "\n".join(out)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
