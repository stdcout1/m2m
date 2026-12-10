"""Bench a split profile as track E and score its charts per instrument (bass-stem 808 notes).

`m2m bench` (result under shared/results/E/<variant>/, Tier A gates included), then each
instrument's charts of every item against that instrument's truth, with track SPLIT's
metrics (m2m.splitmetrics.score_song), written beside the result as `<stem>.split.json` in
scripts/split_bench.py's format, so `split_bench.py table / pivot / gate / compare` read it.
Unlike `split_bench.py run`, nothing is written under track SPLIT's directories.

Track S's 808 set has no bass part in its truth: its 808s are kicks (the layered case's are
bass notes). Here each 808 is added to the truth as a bass `note` at its first sample, with
its pitch from the set's score (synth_808) and its length to its derived end (the next 808,
or 20 dB down: chartmetrics.truth_sustains), so the bass chart's onsets are scored against
the 808s. Holds are scored as splitmetrics does on that set (808 lengths from the case
spec), so they are unchanged by this.

Usage:
  python scripts/track_e/bass808_bench.py --profile P --dataset D --work W --variant V
      [--variants flac] [--cases a,b] [--oracle tempo]
(P is a profile name or a path to a profile file.)
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

from m2m import bench, chartmetrics, split, synth_808
from m2m import splitmetrics as sm
from m2m.jsonio import read_json, sha256_file, write_json
from m2m.pipeline import load_profile
from m2m.timebase import TempoMap

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import split_bench  # noqa: E402  (scripts/split_bench.py: summary, render, case_spec)


def truth_with_808_bass(truth: dict, case: str) -> dict:
    """The 808 set's truth with each 808 as a bass note (pitch from the score)."""
    c = next((c for c in synth_808.CASES if c.id == case), None)
    if c is None or c.layered:
        return truth
    hits, _ = synth_808.score(c)
    tm = TempoMap(synth_808.synth.truth_tempo_map(synth_808.spec_of(c))["anchors"])
    sr, n = truth["audio"]["sample_rate"], truth["audio"]["num_samples"]
    spec = {"decay_s": c.decay_s, "drive": c.drive, "layered": c.layered}
    ends = {
        s: e
        for s, e, stem, _f in chartmetrics.truth_sustains(truth["events"], spec, sr, n)
        if stem == "bass"
    }
    pitch = {
        int(tm.grid_sample(h.beat)): h.pitch
        for h in hits
        if h.cls == "kick" and h.pitch is not None
    }
    out = copy.deepcopy(truth)
    for e in truth["events"]:
        if e["class"] == "kick" and int(e["sample"]) in pitch:
            out["events"].append(
                {
                    "id": f"{e.get('id', 'k')}_808",
                    "sample": e["sample"],
                    "beat": e["beat"],
                    "stem": "bass",
                    "class": "note",
                    "pitch_midi": pitch[int(e["sample"])],
                    "duration_samples": ends[int(e["sample"])] - int(e["sample"]),
                    "source": e.get("source"),
                }
            )
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--variant", required=True, help="result directory name under results/E/")
    ap.add_argument("--variants")
    ap.add_argument("--cases")
    ap.add_argument("--oracle")
    ap.add_argument("--notes", default="")
    a = ap.parse_args(argv)
    dataset, work = Path(a.dataset), Path(a.work)
    oracle = tuple(s for s in (a.oracle or "").split(",") if s)
    cases = tuple(a.cases.split(",")) if a.cases else None
    variants = tuple(a.variants.split(",")) if a.variants else None
    result_path, result = bench.run_bench(
        a.profile,
        dataset=dataset,
        variants=variants,
        cases=cases,
        track="E",
        variant=a.variant,
        oracle=oracle,
        keep_work=work,
        reuse_work=True,
        notes="; ".join(x for x in ("track E: bass-stem 808 notes", a.notes) if x),
    )
    index = read_json(dataset / "index.json")
    items = [i for i in index["items"] if not cases or i["case"] in cases]
    if variants:
        items = [i for i in items if i["variant"] in variants]
    s808 = index["dataset"].startswith("tier_a_808")
    truths = {}
    for item in items:
        t = read_json(dataset / item["truth"])
        truths[item["id"]] = truth_with_808_bass(t, item["case"]) if s808 else t
    parts_all = {e["stem"] for t in truths.values() for e in t["events"]}
    parts = tuple(p for p in split.INSTRUMENTS if p in parts_all)
    songs = {}
    for item in items:
        doc = read_json(work / sha256_file(dataset / item["file"])[:16] / "chart.json")
        made = doc["provenance"]["pipeline"]
        if made["profile"] != load_profile(a.profile).name or made["git_sha"] != result["git_sha"]:
            raise RuntimeError(f"{item['id']}: the work directory's chart is not this run's")
        songs[item["id"]] = sm.score_song(
            doc, truths[item["id"]], parts, split_bench.case_spec(dataset, item)
        )
    out = {
        "result": str(result_path),
        "profile": a.profile,
        "variant": result.get("variant"),
        "dataset": index.get("dataset"),
        "items_sha256": result["dataset"]["items_sha256"],
        "git_sha": result["git_sha"],
        "cost": result["cost"],
        "gates_passed": result.get("gates_passed"),
        "oracle": list(oracle),
        "parts": list(parts),
        "truth_note": "808s added as bass notes (track E)" if s808 else None,
        "presence": sm.presence(list(songs.values())),
        "summary": split_bench.summary(songs),
        "songs": songs,
    }
    path = Path(result_path).with_name(Path(result_path).name.replace(".json", ".split.json"))
    write_json(path, out)
    print(f"split metrics: {path}")
    print(split_bench.render([out], None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
