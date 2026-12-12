"""Track H's search specs: the variants each search scores against the default.

Usage: python scripts/track_h/search_specs.py NAME [--out DIR]   (NAME: ladder, keys1, ...)

Writes `<out>/<NAME>.json` ({name, base, variants: {variant: [profile, params]}}), the input of
`scripts/track_h/scorecard.py --spec`. Every variant is the default profile with select
parameters over it, replayed on the cached runs (m2m.replay): no time moves, no event is made.

- `ladder`: the whole-song charts' tier ladder (heuristic_v1's `ladder`, m2m.ladder: easy at
  `easy_nps`, expert every eligible position, the middle tiers bent by `curve`) in place of
  heuristic_v1's fixed targets (1.5, 3, 5 and 7.5 notes per second). The part maps keep their
  own targets: each instrument's heuristic settings set `ladder` back to None.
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

BASE = "default"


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


def ladder() -> dict:
    out = {}
    for e, c in itertools.product((0.75, 1.0, 1.5), (0.6, 0.8, 1.0, 1.25)):
        lad = {"easy_nps": e, "min_ratio": 3.0, "expert_cap": None, "curve": c}
        out[f"lad_e{e:g}_c{c:g}"] = [
            BASE,
            {
                "heuristic": {**_heuristic(), "ladder": lad},
                "instrument_holds": _instrument_holds_without("ladder"),
            },
        ]
    return out


SEARCHES = {"ladder": ladder}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name", choices=sorted(SEARCHES))
    ap.add_argument("--out", type=Path, default=Path("shared/results/H/search_specs"))
    a = ap.parse_args()
    spec = {"name": a.name, "base": BASE, "variants": SEARCHES[a.name]()}
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"{a.name}.json"
    path.write_text(json.dumps(spec, indent=1, default=str) + "\n")
    print(path, len(spec["variants"]), "variants")


if __name__ == "__main__":
    main()
