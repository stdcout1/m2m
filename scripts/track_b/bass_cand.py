"""Bass truth notes covered by a Basic Pitch candidate (events stage) and by the expert chart, within 50 ms, repeated against changing pitches (docs/tracks/B.md 3.2). Usage: python -I scripts/track_b/bass_cand.py WORK_DIR VARIANT DATASET [EVENTS_BACKEND]"""

import collections
import gzip
import json
import sys
from pathlib import Path

import numpy as np

from m2m import splitmetrics as sm
from m2m.jsonio import read_json

W = Path(sys.argv[1])
var = sys.argv[2]
ds = Path(sys.argv[3])
be = sys.argv[4] if len(sys.argv) > 4 else "bp_attack"
CH = Path("shared/cache/split/charts") / var
idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
C = collections.defaultdict(lambda: [0, 0])
for wd in sorted(W.iterdir()):
    run = wd / "run.json"
    if not run.exists():
        continue
    r = read_json(run)
    iid = next((i for i, it in idx.items() if it["file"] in json.dumps(r)), None)
    if iid is None:
        continue
    sr = 44100
    cands = [json.loads(line) for line in open(wd / "30_events" / be / "candidates.jsonl")]
    cb = np.array(sorted(c["sample"] for c in cands if c.get("stem") == "bass"), float)
    tr = read_json(ds / idx[iid]["truth"])
    tb = sorted([e for e in tr["events"] if e["stem"] == "bass"], key=lambda e: e["sample"])
    f = CH / f"{iid.replace('/', '__')}.json.gz"
    hit = set()
    if f.exists():
        doc = json.load(gzip.open(f, "rt"))
        by = {e["id"]: e for e in doc["events"]}
        ch = [c for c in doc["charts"] if c["id"] == "bass.expert"]
        if ch:
            co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
            to = sm.truth_onsets(tr["events"], "bass", sr)
            ts = [o.sample for o in to]
            hit = {ts[i] for i, _ in sm._pairs(to, co, sr, 50.0)}
    for k, e in enumerate(tb):
        prev = tb[k - 1] if k else None
        rep = (
            prev is not None
            and prev.get("pitch_midi") == e.get("pitch_midi")
            and e["sample"] - prev["sample"] < 0.4 * sr
        )
        key = "repeat" if rep else "change"
        near = len(cb) and np.min(np.abs(cb - e["sample"])) <= 0.05 * sr
        C[key + " cand"][0] += bool(near)
        C[key + " cand"][1] += 1
        C[key + " chart"][0] += e["sample"] in hit
        C[key + " chart"][1] += 1
print({k: (round(v[0] / v[1], 3), v[1]) for k, v in sorted(C.items())})
