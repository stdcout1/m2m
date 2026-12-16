"""Score a Tier H set with the scorecard (m2m.scorecard.run) and write one results file.

Usage: scorecard.py SET_DIR WORK_ROOT [--split train|heldout|all] [--pool A|B] [--variants a,b,...]
                    [--items N] [--no-parts] [--out shared/results/H/scorecard] [--profile P]
                    [--spec SEARCH.json] [--families closeness,difficulty,...]

A search (`--spec`) writes under `<out>/search/<name>/` and scores `default` beside its variants.

Songs are those with an ok run of PROFILE (default v3_layered) in WORK_ROOT/runs.jsonl, in the
set's order; `--items N` keeps the first N. Writes `<out>/<dataset>/<UTC>_<sha>.json` and the
tables beside it (`.md`, m2m.scorecard.table).
"""

import argparse
import json
import subprocess
import time
from pathlib import Path

from m2m.jsonio import read_json, write_json
from m2m.scorecard import core, run

DEFAULT_VARIANTS = "default,layered,prominent,pulse_changes,melody,pulse_lead"


def git_sha() -> str:
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "status", "--porcelain", "-uno"], capture_output=True, text=True)
    return sha.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("work_root", type=Path)
    ap.add_argument("--split", default="train")
    ap.add_argument("--pool", choices=("A", "B"), help="a held-out pool of split version 3")
    ap.add_argument("--variants", default=DEFAULT_VARIANTS)
    ap.add_argument("--items", type=int, default=0)
    ap.add_argument("--no-parts", action="store_true")
    ap.add_argument("--profile", default="v3_layered")
    ap.add_argument("--out", type=Path, default=Path("shared/results/H/scorecard"))
    ap.add_argument(
        "--spec",
        type=Path,
        help="a search's variants: JSON {name, variants: {variant: [profile, params]}}; scores "
        "`default` and every variant unless --variants names them",
    )
    ap.add_argument("--families", help="score only these families (a search's objective, gates)")
    ap.add_argument("--modes", help="the human charts' modes, over the set's (run.SET_MODES)")
    ap.add_argument("--ids", type=Path, help="only these item ids (one per line)")
    a = ap.parse_args()
    families = run.load_families()
    spec = read_json(a.spec) if a.spec else None
    if spec:
        run.SEARCH.update({k: (v[0], v[1]) for k, v in spec["variants"].items()})
        if a.variants == DEFAULT_VARIANTS:
            a.variants = ",".join(["default", *spec["variants"]])
        a.out = a.out / "search" / spec["name"]
    if a.families:
        run.ONLY = set(a.families.split(","))
        families = [f for f in families if f in run.ONLY]
    index = read_json(a.set_dir / "index.json")
    dataset = index["dataset"].split("@")[0]
    modes = tuple(a.modes.split(",")) if a.modes else run.SET_MODES.get(dataset, ())
    runs = run.cost_rows(a.work_root, a.profile)
    items = [
        i for i in index["items"] if i["id"] in runs and (a.split == "all" or i["split"] == a.split)
    ]
    if a.pool:
        items = [i for i in items if i.get("pool") == a.pool]
    if a.ids:
        keep = set(a.ids.read_text().split())
        items = [i for i in items if i["id"] in keep]
    if a.items:
        items = items[: a.items]
    variants = a.variants.split(",")
    print(f"{dataset}: {len(items)} songs, variants {variants}, families {families}", flush=True)
    rows = []
    t_all = time.perf_counter()
    for k, it in enumerate(items):
        t0 = time.perf_counter()
        print(f"[{k + 1}/{len(items)}] {it['id']}", flush=True)
        r = runs[it["id"]]
        item_rows = run.score_item(
            a.set_dir, it, Path(r["work"]), variants, modes, parts=not a.no_parts
        )
        audio_min = core.song(a.set_dir, it).num_samples / core.song(a.set_dir, it).sample_rate / 60
        item_rows.append(
            {
                "item": it["id"],
                "split": it["split"],
                "song": it["song"],
                "variant": None,
                "kind": "cost",
                "values": {
                    "wall_s_per_audio_min": r["wall_s"] / audio_min,
                    "separation_s_per_audio_min": r["stage_seconds"].get("stems", 0) / audio_min,
                    "score_s": round(time.perf_counter() - t0, 1),
                },
            }
        )
        rows.extend(item_rows)
    out = a.out / dataset / f"{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}_{git_sha()}.json"
    write_json(
        out,
        {
            "format": run.FORMAT,
            "dataset": index["dataset"],
            "split": a.split,
            "modes": list(modes),
            "variants": variants,
            "profile": a.profile,
            "families": families,
            "search": spec,
            "keys": run.key_table(),
            "convention": index.get("convention"),
            "items": [i["id"] for i in items],
            "genres": index.get("genres"),
            "seconds": round(time.perf_counter() - t_all, 1),
            "rows": rows,
        },
    )
    from m2m.scorecard import table

    out.with_suffix(".md").write_text(table.render(read_json(out)))
    errors = {}
    for r in rows:
        for m, e in r.get("errors", {}).items():
            errors.setdefault(m, e)
    print(json.dumps({"out": str(out), "rows": len(rows), "errors": errors}, indent=1))


if __name__ == "__main__":
    main()
