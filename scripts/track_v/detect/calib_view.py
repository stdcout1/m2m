"""A calibration view of a constructed vocal dataset, for `m2m calibrate` (Track V, detect).

`m2m calibrate` reads `<dataset>/<case>/mix.flac` and every non-soft event of
`<case>/truth.chart.json`. On tier_b_vocal_construct those are the full mix and every part's
truth; a vocal backend's bias must come from the true vocal stem at the tight vocal landmark.
This writes, for each case of one group (index.json "groups"), a directory with
- `mix.flac`: a hard link to the case's true vocal stem (`stems/vocals.flac`);
- `truth.chart.json`: the case's truth with only the vocal events of `--source`
  (default truth.vocal_ref, the tight chart landmark);
and an index.json naming the view. Prints the `--cases` argument for `m2m calibrate`.

Usage: calib_view.py DATASET OUT [--group calibration] [--source truth.vocal_ref]
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from m2m.jsonio import read_json, write_json


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("out")
    ap.add_argument("--group", default="calibration")
    ap.add_argument("--source", default="truth.vocal_ref")
    a = ap.parse_args(argv)
    root, out = Path(a.dataset), Path(a.out)
    index = read_json(root / "index.json")
    cases = index["groups"][a.group]["cases"]
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for case in cases:
        d = out / case
        d.mkdir(exist_ok=True)
        mix = d / "mix.flac"
        mix.unlink(missing_ok=True)
        os.link(root / case / "stems" / "vocals.flac", mix)
        truth = read_json(root / case / "truth.chart.json")
        truth["events"] = [
            e for e in truth["events"] if e["stem"] == "vocals" and e["source"] == a.source
        ]
        truth["charts"] = []
        n += len(truth["events"])
        write_json(d / "truth.chart.json", truth)
    write_json(
        out / "index.json",
        {
            "dataset": f"{index['dataset']} ({a.group} group, true vocal stem, {a.source})",
            "generator_version": index["generator_version"],
            "labeller_version": index.get("labeller_version"),
            "source_index_sha256": index.get("items_sha256"),
            "items": [{"id": c, "case": c} for c in cases],
        },
    )
    print(f"{len(cases)} cases, {n} vocal events ({a.source})")
    print(",".join(cases))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
