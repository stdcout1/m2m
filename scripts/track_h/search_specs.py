"""Track H's search specs: the variants each search scores against the default.

Usage: python scripts/track_h/search_specs.py NAME [--out DIR] [--over SPEC --over-variant V]
       [--chord c|mid|hi|free --max-keys k2233|k2334] [--suffix S]     (NAME: ladder, keys1, keys2)

Writes `<out>/<NAME>.json` ({name, base, variants: {variant: [profile, params]}}), the input of
`scripts/track_h/scorecard.py --spec`. Every variant is the default profile with select
parameters over it, replayed on the cached runs (m2m.replay): no time moves, no event is made.

- `ladder`: the whole-song charts' tier ladder (heuristic_v1's `ladder`, m2m.ladder: easy at
  `easy_nps`, expert every eligible position, the middle tiers bent by `curve`) in place of
  heuristic_v1's fixed targets (1.5, 3, 5 and 7.5 notes per second). The part maps keep their
  own targets: each instrument's heuristic settings set `ladder` back to None.
- `keys1`: the 4-key chart's chord caps (`chord_share` per tier: C's, the osu!mania 4K band's
  middle and top, or free) and `max_keys` per tier, on `pattern`'s weights.
- `keys2`: `pattern`'s hand and contour weights at one chord setting.

`--over` puts another search's variant (the ladder's winner) under every variant.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
from pathlib import Path

from m2m.backends.select_split import DEFAULT_HOLDS, DEFAULT_INSTRUMENT_HOLDS
from m2m.pipeline import load_profile
from m2m.split import INSTRUMENTS

BASE = "split_wide_pool"  # the default until 2026-12-23: the search moves its rules


def _base_params() -> dict:
    return load_profile(BASE).select.params


def _heuristic() -> dict:
    return copy.deepcopy(_base_params().get("heuristic") or dict(DEFAULT_HOLDS))


def _instrument_holds_without(key: str) -> dict:
    """The default's instrument_holds (replaced as a whole when set) with `key` None for every
    instrument, so a heuristic setting reaches the whole-song charts alone."""
    ih = copy.deepcopy(_base_params().get("instrument_holds") or DEFAULT_INSTRUMENT_HOLDS)
    for inst in INSTRUMENTS:
        ih.setdefault(inst, {})[key] = None
    return ih


def ladder(easy=(0.75, 1.0, 1.5), curve=(0.6, 0.8, 1.0, 1.25)) -> dict:
    out = {}
    for e, c in itertools.product(easy, curve):
        lad = {"easy_nps": e, "min_ratio": 3.0, "expert_cap": None, "curve": c}
        out[f"lad_e{e:g}_c{c:g}"] = [
            BASE,
            {
                "heuristic": {**_heuristic(), "ladder": lad},
                "instrument_holds": _instrument_holds_without("ladder"),
            },
        ]
    return out


# osu!mania 4K's human band per tier (scripts/track_h/osu_lane_bands.py, all 621 sets): the
# 4-key chart's target (the human, 2026-12-12: "feel like osu!mania 4K").
OSU_CHORD_SHARE = {
    "easy": (0.02, 0.32),
    "normal": (0.17, 0.46),
    "hard": (0.28, 0.58),
    "expert": (0.24, 0.65),
}
CHORD_CAPS = {
    "c": {"easy": 0.15, "normal": 0.2, "hard": 0.25, "expert": 0.3},  # track C's
    "mid": {t: round(sum(b) / 2, 2) for t, b in OSU_CHORD_SHARE.items()},  # the band's middle
    "hi": {t: b[1] for t, b in OSU_CHORD_SHARE.items()},  # the band's top
    "free": {"easy": 0.9, "normal": 0.9, "hard": 0.9, "expert": 0.9},  # what the voices allow
}
MAX_KEYS = {
    "k2233": {"easy": 2, "normal": 2, "hard": 3, "expert": 3},  # track C's
    "k2334": {"easy": 2, "normal": 3, "hard": 3, "expert": 4},
}


def _over(base_spec: Path | None, base_variant: str | None) -> dict:
    """Another search's winner as the base (its params under the keys settings)."""
    if base_spec is None:
        return {}
    spec = json.loads(base_spec.read_text())
    prof, params = spec["variants"][base_variant]
    if prof != BASE:
        raise ValueError(f"{base_variant} is on {prof}, not {BASE}")
    return copy.deepcopy(params)


def keys1(over: dict) -> dict:
    """The chord caps and the most keys at once, on `pattern`'s weights."""
    out = {}
    for (cn, caps), (kn, mk) in itertools.product(CHORD_CAPS.items(), MAX_KEYS.items()):
        if cn == "c" and kn == "k2233" and not over:
            continue  # the default itself
        keys = {"rule": "pattern", "chord_share": caps, "max_keys": mk}
        out[f"keys_{cn}_{kn}"] = [BASE, {**copy.deepcopy(over), "keys": keys}]
    return out


def keys2(over: dict, chord: str = "mid", max_keys: str = "k2233") -> dict:
    """`pattern`'s hand and contour weights (balance 0.6, one_hand 0.6, direction 0.3) at one
    chord setting: keys1's `mid` caps brought chord share into osu!'s band and cost hand
    balance; jacks and anchors were inside the band already."""
    out = {}
    for bal, one, dirn in itertools.product((0.6, 1.2, 2.4), (0.6, 1.2), (0.3, 1.0)):
        keys = {
            "rule": "pattern",
            "chord_share": CHORD_CAPS[chord],
            "max_keys": MAX_KEYS[max_keys],
            "weights": {"balance": bal, "one_hand": one, "direction": dirn},
        }
        out[f"keys_{chord}_b{bal:g}_o{one:g}_d{dirn:g}"] = [
            BASE,
            {**copy.deepcopy(over), "keys": keys},
        ]
    return out


def ladder2() -> dict:
    """The first grid's middle tiers stayed sparser than the human charts at every curve, and
    easy at 1 note per second fit best: lower curves around it."""
    return ladder(easy=(1.0, 1.25), curve=(0.25, 0.35, 0.45, 0.6))


def ladder3() -> dict:
    """osu!mania 4K's human charts are denser than the default's tiers at every tier (0.55 to
    0.66 of their onsets) and spread less than the ladder's: heuristic_v1's fixed targets
    scaled, with expert at its target or at every eligible position (`all`)."""
    from m2m.backends.select_heuristic import DEFAULT_TIERS

    out = {}
    for scale, every in itertools.product((1.0, 1.25, 1.5, 2.0), (False, True)):
        if scale == 1.0 and not every:
            continue  # the default itself
        tiers = []
        for t in DEFAULT_TIERS:
            row = {**t, "nps": round(t["nps"] * scale, 4)}
            if every and t["tier"] == "expert":
                row["all"] = True
            tiers.append(row)
        out[f"tiers_x{scale:g}{'_all' if every else ''}"] = [
            BASE,
            {"heuristic": {**_heuristic(), "tiers": tiers}},
        ]
    return out


SPECS = Path("shared/results/H/search_specs")
WINNERS = {"ladder": ("ladder3", "tiers_x1.25"), "keys": ("keys2", "keys_mid_b2.4_o1.2_d0.3")}


def final() -> dict:
    """The searches' winners, frozen on the train songs (docs/tracks/H.md, deliverable 4): the
    ladder's alone, and the ladder's with the keys' (keys2 ran over the ladder's winner)."""
    out = {}
    for what, (spec, variant) in WINNERS.items():
        prof, params = json.loads((SPECS / f"{spec}.json").read_text())["variants"][variant]
        out[f"win_{what}"] = [prof, params]
    return out


def final2() -> dict:
    """final's winners with expert's target kept at the default's (7.5 per second): ×1.25 there
    let expert take onsets under 35 ms apart (gap violations on three songs, all in expert)."""
    out = {}
    for name, (prof, params) in final().items():
        params = copy.deepcopy(params)
        for t in params["heuristic"]["tiers"]:
            if t["tier"] == "expert":
                t["nps"] = 7.5
        out[f"{name}_e7.5"] = [prof, params]
    return out


def voices() -> dict:
    """The winner (final2's `win_keys_e7.5`) alone and with `keys.voices: position` (split_v1
    0.12.3): a chord may take the sounds the tier's part charts play on its grid position."""
    prof, params = final2()["win_keys_e7.5"]
    with_voices = copy.deepcopy(params)
    with_voices["keys"]["voices"] = "position"
    return {"win_keys_e7.5": [prof, params], "win_keys_e7.5_voices": [prof, with_voices]}


# C's denser whole-song pool (split_v1 0.13.0; profiles split_mix_parts, split_mix_parts16,
# split_mix_floor03), as settings so they apply over the winner too.
POOLS = {
    "mix_parts": {"mix_pool": "parts", "mix_pool_divisors": [1, 2]},
    "mix_parts16": {"mix_pool": "parts", "mix_pool_divisors": [1, 2, 4]},
    "mix_floor03": {"mix_heuristic": {"min_confidence": 0.3}},
}


def pool() -> dict:
    """C's pool options over the default and over the winner (final2's `win_keys_e7.5`)."""
    prof, win = final2()["win_keys_e7.5"]
    out = {name: [BASE, copy.deepcopy(opt)] for name, opt in POOLS.items()}
    out["win"] = [prof, copy.deepcopy(win)]
    for name, opt in POOLS.items():
        out[f"win_{name}"] = [prof, {**copy.deepcopy(win), **copy.deepcopy(opt)}]
    return out


def final3() -> dict:
    """The candidates for the human's ear and the held-out ranking: the winner (final2's
    `win_keys_e7.5`), with C's pool `mix_parts`, and each with `keys.voices: position`."""
    prof, win = final2()["win_keys_e7.5"]
    out = {"win": [prof, copy.deepcopy(win)]}
    out["win_mix"] = [prof, {**copy.deepcopy(win), **copy.deepcopy(POOLS["mix_parts"])}]
    for name in ("win", "win_mix"):
        p = copy.deepcopy(out[name][1])
        p["keys"]["voices"] = "position"
        out[f"{name}_voices"] = [prof, p]
    return out


PIANO = {
    "onset_gap_ms": {"piano": 35},
    "onset_gap_keep": "confidence",
    "onset_gap_same_position": "keep",
}
# C's onset-gap profiles (profiles/split_onset_gap*.yaml): gap ms, keep, same_position.
GAPS = {
    "gap20": (20, "first", "merge"),
    "gap35": (35, "first", "merge"),
    "gap35_confident": (35, "confidence", "merge"),
    "gap35_confident_chords": (35, "confidence", "keep"),
    "gap35_grid": (35, "grid", "merge"),
    "gap35_grid_chords": (35, "grid", "keep"),
}


def gap(parts=("guitar", "vocals")) -> dict:
    """The onset-gap search (split_v1 rule 13) for the parts C's Slakh truth cannot judge: each
    of C's gap settings on one part, with piano's (the default after C lands it) kept.
    `onset_gap_keep` and `onset_gap_same_position` are one setting for every part, so a
    variant whose rules differ from piano's also changes piano's charts (never the part's)."""
    out = {"piano35": [BASE, copy.deepcopy(PIANO)]}
    for part in parts:
        for name, (ms, keep, same) in GAPS.items():
            params = {
                "onset_gap_ms": {"piano": 35, part: ms},
                "onset_gap_keep": keep,
                "onset_gap_same_position": same,
            }
            out[f"{part}_{name}"] = [BASE, params]
    return out


SEARCHES = {
    "final": final,
    "final2": final2,
    "final3": final3,
    "gap": gap,
    "pool": pool,
    "voices": voices,
    "ladder": ladder,
    "ladder2": ladder2,
    "ladder3": ladder3,
    "keys1": keys1,
    "keys2": keys2,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name", choices=sorted(SEARCHES))
    ap.add_argument("--out", type=Path, default=Path("shared/results/H/search_specs"))
    ap.add_argument("--over", type=Path, help="a spec whose variant is the base (--over-variant)")
    ap.add_argument("--over-variant")
    ap.add_argument("--chord", default="mid", help="keys2: the chord caps (CHORD_CAPS)")
    ap.add_argument("--max-keys", default="k2233", help="keys2: MAX_KEYS")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    over = _over(a.over, a.over_variant)
    base = {f"base_{a.over_variant}": [BASE, copy.deepcopy(over)]} if over else {}
    if a.name in (
        "ladder",
        "ladder2",
        "ladder3",
        "final",
        "final2",
        "final3",
        "gap",
        "voices",
        "pool",
    ):
        variants = SEARCHES[a.name]()
    elif a.name == "keys1":
        variants = keys1(over)
    else:
        variants = keys2(over, a.chord, a.max_keys)
    name = a.name + a.suffix
    spec = {
        "name": name,
        "base": BASE,
        "over": [str(a.over), a.over_variant] if a.over else None,
        "variants": {**base, **variants},
    }
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"{name}.json"
    path.write_text(json.dumps(spec, indent=1, default=str) + "\n")
    print(path, len(spec["variants"]), "variants")


if __name__ == "__main__":
    main()
