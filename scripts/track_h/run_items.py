"""Run a profile over a Tier H set's items, one song at a time, recording throughput.

Usage: run_items.py SET_DIR PROFILE WORK_ROOT [--split train|heldout|all] [--pool A|B]
                    [--until tempo] [--limit N] [--ids FILE] [--yield-s 30] [--redo]

Each item's audio.flac goes through the pipeline into WORK_ROOT/<song_id>/ (cached per stage,
so a second profile over the same work root reuses the separation). The separator takes
shared/cache/heavy.lock itself: never wrap this script in flock. Before each song it waits
until at least 3 GB of memory is available. One line per song goes to WORK_ROOT/runs.jsonl.

Fairness (the human, 2026-12-11: one song per lock hold, never a chain that keeps the lock
from tracks C and E): after a song whose separation ran, the runner pauses `--yield-s`
seconds before the next, so a separator waiting on the lock takes it first. Items already
done (ok in runs.jsonl for this profile) are skipped unless `--redo`. `--ids FILE` limits the
run to the item ids listed in FILE, one per line, in that order (the osu! batches). `--pool`
takes the held-out songs of one pool of split version 3 (m2m.human.build.pool_of).

`--until tempo` (track F): stage 0 and the profile's tempo stage alone, with no separation
(stems `none`), so a beat-level check can replay the tempo choice without the stems. Its
runs.jsonl rows carry `until`. Use its own work root: the tempo stage's cache key includes the
stems', so a full run in the same work root would rewrite that stage's folder.
"""

import argparse
import dataclasses
import json
import time
from pathlib import Path

from m2m.jsonio import read_json
from m2m.pipeline import BackendSpec, Pipeline, load_profile

MIN_AVAILABLE_GB = 3.0


def available_gb() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024 / 1024
    return 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("profile")
    ap.add_argument("work_root", type=Path)
    ap.add_argument("--split", default="train")
    ap.add_argument("--pool", choices=("A", "B"))
    ap.add_argument("--until", choices=("tempo",))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", type=Path)
    ap.add_argument("--yield-s", type=float, default=30.0)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    index = read_json(a.set_dir / "index.json")
    items = [i for i in index["items"] if a.split == "all" or i["split"] == a.split]
    if a.pool:
        items = [i for i in items if i.get("pool") == a.pool]
    profile = load_profile(a.profile)
    if a.until:
        profile = dataclasses.replace(profile, stems=BackendSpec("none"))
    label = f"{a.profile}@{a.until}" if a.until else a.profile
    if a.ids:
        by_id = {i["id"]: i for i in items}
        items = [by_id[x] for x in a.ids.read_text().split() if x in by_id]
    a.work_root.mkdir(parents=True, exist_ok=True)
    log = a.work_root / "runs.jsonl"
    if not a.redo and log.exists():
        done = set()
        for line in log.read_text().splitlines():
            r = json.loads(line)
            if r.get("ok") and r.get("profile") == label:
                done.add(r["item"])
        items = [i for i in items if i["id"] not in done]
    if a.limit:
        items = items[: a.limit]
    for n, it in enumerate(items):
        while available_gb() < MIN_AVAILABLE_GB:
            print(f"waiting: {available_gb():.1f} GB available", flush=True)
            time.sleep(60)
        audio = a.set_dir / it["file"]
        pipe = Pipeline(profile, a.work_root, log=lambda m: print(m, flush=True), until=a.until)
        t0 = time.perf_counter()
        row = {"item": it["id"], "song": it["song"], "split": it["split"], "profile": label}
        if it.get("pool"):
            row["pool"] = it["pool"]
        if a.until:
            row["until"] = a.until
        try:
            res = pipe.run(audio)
            row.update(ok=True, song_id=res.song_id, work=str(res.work_dir))
        except Exception as e:  # noqa: BLE001 - one song's failure must not stop the set
            row.update(ok=False, error=repr(e)[:500])
        row["wall_s"] = round(time.perf_counter() - t0, 1)
        row["stage_seconds"] = {k: round(v, 1) for k, v in pipe.timings.items()}
        row["reused"] = sorted(pipe.reused_s)
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)
        if "stems" in pipe.timings and n + 1 < len(items):
            time.sleep(a.yield_s)  # let a waiting track's separator take the lock


if __name__ == "__main__":
    main()
