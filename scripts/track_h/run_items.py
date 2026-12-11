"""Run a profile over a Tier H set's items, one song at a time, recording throughput.

Usage: run_items.py SET_DIR PROFILE WORK_ROOT [--split train|heldout|all] [--limit N]

Each item's audio.flac goes through the pipeline into WORK_ROOT/<song_id>/ (cached per stage,
so a second profile over the same work root reuses the separation). The separator takes
shared/cache/heavy.lock itself: never wrap this script in flock. Before each song it waits
until at least 3 GB of memory is available. One line per song goes to WORK_ROOT/runs.jsonl.
"""

import argparse
import json
import time
from pathlib import Path

from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile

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
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    index = read_json(a.set_dir / "index.json")
    items = [i for i in index["items"] if a.split == "all" or i["split"] == a.split]
    if a.limit:
        items = items[: a.limit]
    a.work_root.mkdir(parents=True, exist_ok=True)
    log = a.work_root / "runs.jsonl"
    for it in items:
        while available_gb() < MIN_AVAILABLE_GB:
            print(f"waiting: {available_gb():.1f} GB available", flush=True)
            time.sleep(60)
        audio = a.set_dir / it["file"]
        pipe = Pipeline(load_profile(a.profile), a.work_root, log=lambda m: print(m, flush=True))
        t0 = time.perf_counter()
        row = {"item": it["id"], "song": it["song"], "split": it["split"], "profile": a.profile}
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


if __name__ == "__main__":
    main()
