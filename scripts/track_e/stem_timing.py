"""Track E analysis (docs/tracks/E.md). Run from the repository root inside the dev shell.
Per-stem metrics for pitched notes (class 'note' is shared by bass and lead), with the
official matching (metrics.events_song / aggregate_events) on stem-filtered events.
usage: stem_timing.py PROFILE DATASET [VARIANT|-] [N] [oracle,...]"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

from m2m import metrics
from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile, with_overrides

prof, ds = sys.argv[1], Path(sys.argv[2])
variant = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
n = int(sys.argv[4]) if len(sys.argv) > 4 else 10**6
oracle = tuple(sys.argv[5].split(",")) if len(sys.argv) > 5 else ("tempo", "stems")
idx = read_json(ds / "index.json")
flt = os.environ.get("M2M_ITEM_FILTER", "")
items = [
    i for i in idx["items"] if (variant is None or i["variant"] == variant) and flt in i["id"]
][:n]
profile = with_overrides(load_profile(prof), oracle=oracle)
work = Path(tempfile.mkdtemp(prefix="bench-stemtiming-", dir="shared/cache"))
groups = {
    "bass/note": ("bass", {"note"}),
    "other/note": ("other", {"note"}),
    "vocals/vocal_note": ("vocals", {"vocal_note"}),
}
songs = {g: {"sample": [], "raw_sample": []} for g in groups}
try:
    for it in items:
        tp = ds / it["truth"]
        truth = read_json(tp)
        chart = Pipeline(profile, work, force=True, truth=tp).run(ds / it["file"]).chart
        sr = chart["audio"]["sample_rate"]
        for g, (stem, cls) in groups.items():
            t = [e for e in truth["events"] if e["stem"] == stem and e["class"] in cls]
            if not t:
                continue
            p = [e for e in chart["events"] if e["stem"] == stem and e["class"] in cls]
            for key in ("sample", "raw_sample"):
                songs[g][key].append(metrics.events_song(t, p, sr, key))
finally:
    shutil.rmtree(work, ignore_errors=True)
print(
    f"[{flt}] {prof} on {ds.name}"
    + (f"/{variant}" if variant else "")
    + f", {len(items)} items, oracle {','.join(oracle)}"
)
print(
    "| stem/class | n songs | F@5 | F@10 | F@20 | F@50 | raw F@5 | raw F@10 | raw F@20 | raw F@50 | bias | sd | p95 | raw bias | raw sd | raw p95 |"
)
print("|---|---:|" + "---:|" * 14)


def f(v):
    return "–" if v is None else f"{v:.2f}"


for g in groups:
    if not songs[g]["sample"]:
        continue
    a = metrics.aggregate_events(songs[g]["sample"])
    r = metrics.aggregate_events(songs[g]["raw_sample"])
    cells = [f(a.get(f"f1_{t}ms")) for t in (5, 10, 20, 50)] + [
        f(r.get(f"f1_{t}ms")) for t in (5, 10, 20, 50)
    ]
    cells += [f(a.get(f"timing_{k}_ms")) for k in ("bias", "sd", "p95")] + [
        f(r.get(f"timing_{k}_ms")) for k in ("bias", "sd", "p95")
    ]
    print(f"| {g} | {len(songs[g]['sample'])} | " + " | ".join(cells) + " |")
