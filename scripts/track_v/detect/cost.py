"""Cost per audio minute of events backends, from the stage records of a work directory.

Each events stage's stage.json records its compute seconds (the run that computed it, not a
cache hit). Per backend directory under 30_events/: seconds summed over the songs that have it,
divided by those songs' audio minutes (00_audio/audio.json). Wall time on this machine (CPU,
16 threads, shared with other jobs: an upper bound), Basic Pitch's inference included in every
`bp_*`/`vocal_bp_*` backend.

Usage: cost.py WORK_DIR [BACKEND ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

from m2m.jsonio import read_json


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    work = Path(argv[0])
    want = set(argv[1:])
    secs: dict[str, float] = {}
    mins: dict[str, float] = {}
    n: dict[str, int] = {}
    for song in sorted(p for p in work.iterdir() if p.is_dir()):
        meta = song / "00_audio" / "audio.json"
        if not meta.exists():
            continue
        a = read_json(meta)
        a = a.get("audio", a)
        minutes = a["num_samples"] / a["sample_rate"] / 60.0
        for d in sorted((song / "30_events").glob("*/stage.json")):
            key = d.parent.name
            if want and key not in want:
                continue
            s = read_json(d).get("seconds")
            if s is None:
                continue
            secs[key] = secs.get(key, 0.0) + float(s)
            mins[key] = mins.get(key, 0.0) + minutes
            n[key] = n.get(key, 0) + 1
    print(f"{'backend':24s} {'songs':>5s} {'audio min':>9s} {'s per audio min':>15s}")
    for key in sorted(secs):
        print(f"{key:24s} {n[key]:5d} {mins[key]:9.2f} {secs[key] / mins[key]:15.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
