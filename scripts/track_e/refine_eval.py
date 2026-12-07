"""Track E analysis (docs/tracks/E.md). Run from the repository root inside the dev shell.
Per-class metrics (official matching) for a profile on the first N items of a dataset.
usage: refine_eval.py PROFILE DATASET N [classes]"""

import shutil
import sys
import tempfile
from pathlib import Path

from m2m import metrics
from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile, with_overrides

prof, ds, n = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
classes = (
    sys.argv[4].split(",") if len(sys.argv) > 4 else ["kick", "snare", "hihat", "tom", "cymbal"]
)
items = read_json(ds / "index.json")["items"][:n]
profile = with_overrides(load_profile(prof), oracle=("tempo", "stems"))
work = Path(tempfile.mkdtemp(prefix="bench-reval-", dir="shared/cache"))
ref, raw = [], []
try:
    for it in items:
        tp = ds / it["truth"]
        truth = read_json(tp)
        ch = Pipeline(profile, work, force=True, truth=tp).run(ds / it["file"]).chart
        sr = ch["audio"]["sample_rate"]
        ref.append(metrics.events_song(truth["events"], ch["events"], sr, "sample"))
        raw.append(metrics.events_song(truth["events"], ch["events"], sr, "raw_sample"))
finally:
    shutil.rmtree(work, ignore_errors=True)
a, r = metrics.aggregate_events(ref), metrics.aggregate_events(raw)


def f(v):
    return "  –  " if v is None else f"{v:5.2f}"


print(
    f"{Path(prof).stem} on {ds.name}[:{n}]   F@5 F@10 F@20 F@50 | sd p95 | raw: F@5 F@10 F@20 F@50 | sd p95"
)
for c in classes:
    s = "." + c
    print(
        f"  {c:7}",
        " ".join(f(a.get(f"f1_{t}ms{s}")) for t in (5, 10, 20, 50)),
        "|",
        f(a.get("timing_sd_ms" + s)),
        f(a.get("timing_p95_ms" + s)),
        "| raw",
        " ".join(f(r.get(f"f1_{t}ms{s}")) for t in (5, 10, 20, 50)),
        "|",
        f(r.get("timing_sd_ms" + s)),
        f(r.get("timing_p95_ms" + s)),
    )
