"""Track E, version 5: the ring bench's crash rings beside each Tier B case's truth.

    python scripts/track_e/ring_truth.py tier_b_rock tier_b_rock_live tier_b_pop ...

Tier B's truths give no cymbal a length, so a drums chart's crash holds are unscored in the split
hold metrics (`part_hold_*`, m2m.splitmetrics). This writes the crash rings that
scripts/track_e/ring_bench.py scores against (ring_bench.true_rings) as `truth.rings.json` in
each case's directory, beside truth.chart.json, and split_bench merges them into the truth
(splitmetrics.with_ring_truth):
- each truth crash (General MIDI 49, 57, 55 splash, 52 china) is rung by m2m.ring's fade and
  choke rules on the true drum stem, the truth's own pieces ending it (the next hit of the same
  piece);
- on B's GigaMIDI renders (rock, rock played live, pop, electronic, rap) a ring also ends where
  the crash note rendered alone is 20 dB under its peak (crash_iso.py, the ring bench's
  default `iso` bound); on E-GMD and Slakh the fade on the whole kit's stem is the end;
- a crash ring shorter than m2m.ring's minimum is no ring (the ring bench's rule).
A case's file lists every crash ring of its truth by truth event id, with the end rule and the
piece; a case without a crash ring gets a file with none, which says that its drum rings were
measured (a crash hold there is a false one). Rides are left out: a ride is a tap (the human,
"Long notes, ride stays"). Sets without a true drum stem (RWC-P) get no file.

The files are data derived from the sets' sources (GigaMIDI and RWC are CC BY-NC 4.0): they stay
in shared/datasets, never in the repository.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ring_bench as rb  # noqa: E402

from m2m import ring  # noqa: E402
from m2m.jsonio import read_json, utc_now, write_json  # noqa: E402
from m2m.paths import shared_dir  # noqa: E402
from m2m.splitmetrics import RING_TRUTH  # noqa: E402

GENERATOR_VERSION = "0.1.0"
CRASH_NOTES = {49, 57, 55, 52}


def case_rings(dataset: str, cdir: Path, shared: Path, named: dict | None, iso: dict | None):
    """(truth, {truth event id: {duration_samples, end_rule, piece}} of its crash rings, the
    bound), or None without a true drum stem."""
    clean_path = cdir / "stems" / "drums.flac"
    if not clean_path.exists():
        return None
    t = read_json(cdir / "truth.chart.json")
    clean, _sr = rb.mono(clean_path)
    truth_cfg = ring.settings({"crash": None, "plateau": None, "max_ms": None})
    named_case = named[cdir.name] if named is not None else None
    bound = "iso" if iso is not None else "none"
    _hits, truth = rb.true_rings(
        dataset,
        cdir,
        t,
        clean,
        shared,
        named_case,
        (iso or {}).get(cdir.name, {}),
        bound,
        truth_cfg,
    )
    by_hit: dict[int, list[dict]] = {}
    for e in t["events"]:
        if e["stem"] == "drums" and e["class"] == "cymbal":
            by_hit.setdefault(e["sample"], []).append(e)
    out = {}
    for (s, c), (end, rule, piece) in sorted(truth.items()):
        if c != "cymbal" or end is None or piece not in rb.CRASH:
            continue
        evs = sorted(by_hit.get(s, []), key=lambda e: e["id"])
        if not evs:
            raise ValueError(f"{cdir}: a truth crash at {s} has no cymbal event")
        if len(evs) > 1 and named_case is not None:  # the event the MIDI names a crash
            notes = named_case["events"]
            evs = [e for e in evs if set(notes.get(e["id"], [])) & CRASH_NOTES] or evs
        out[evs[0]["id"]] = {"duration_samples": int(end - s), "end_rule": rule, "piece": piece}
    return t, out, bound


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("datasets", nargs="+")
    ap.add_argument("--shared", default=str(shared_dir()))
    a = ap.parse_args()
    shared = Path(a.shared)
    git = rb.git_sha()
    for ds in a.datasets:
        ds_dir = shared / "datasets" / ds
        pieces = shared / "cache" / "track_e" / "v3" / "pieces" / f"{ds}.json"
        named = read_json(pieces) if ds in rb.PIECE_SETS else None
        iso_path = shared / "cache" / "track_e" / "v31" / "iso" / f"{ds}.json"
        iso = read_json(iso_path) if iso_path.exists() else None
        cases = sorted({i["case"] for i in read_json(ds_dir / "index.json")["items"]})
        n_files = n_rings = 0
        for case in cases:
            got = case_rings(ds, ds_dir / case, shared, named, iso)
            if got is None:
                continue
            t, rings, bound = got
            write_json(
                ds_dir / case / RING_TRUTH,
                {
                    "what": "track E's crash rings of this case's truth (m2m.splitmetrics."
                    "with_ring_truth reads them; scripts/track_e/ring_truth.py)",
                    "generator_version": GENERATOR_VERSION,
                    "git": git,
                    "ring_version": ring.VERSION,
                    "created_utc": utc_now(),
                    "dataset": ds,
                    "case": case,
                    "truth_pcm_sha256": t["audio"]["pcm_sha256"],
                    "bound": bound,
                    "events": rings,
                },
            )
            n_files += 1
            n_rings += len(rings)
        print(f"{ds}: {n_files} of {len(cases)} cases, {n_rings} crash rings", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
