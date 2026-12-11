"""Cross-check the osu!mania star-rating port (m2m.scorecard.difficulty) against rosu-pp-py.

rosu-pp-py (MIT) lives in its own environment (`uv venv shared/envs/rosu-pp`, then
`uv pip install --python shared/envs/rosu-pp/bin/python rosu-pp-py`), which has no numpy and no
m2m. So each side writes its ratings to a JSON keyed by the map's sha256, and `compare` joins
them. Only aggregates are printed: osu! maps' contents never reach the output (DECISIONS,
2026-12-11), and errors are counted by exception type, never by message.

  python scripts/track_h/difficulty_crosscheck.py synth OUT_DIR        # writes .osu + port.json
  shared/envs/rosu-pp/bin/python -I scripts/track_h/difficulty_crosscheck.py rosu-dir OUT_DIR
  python scripts/track_h/difficulty_crosscheck.py compare OUT_DIR/port.json OUT_DIR/rosu.json

  python -I scripts/track_h/difficulty_crosscheck.py port-osz OUT.json shared/datasets/osu/search-*
  shared/envs/rosu-pp/bin/python -I scripts/track_h/difficulty_crosscheck.py rosu-osz OUT.json \
      shared/datasets/osu/search-*
  python scripts/track_h/difficulty_crosscheck.py compare PORT.json ROSU.json
"""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

# ------------------------------------------------------------------------------------ #
# Synthetic maps (our own code writes them)
# ------------------------------------------------------------------------------------ #


def osu_text(keys: int, notes: list[tuple[int, int, int | None]], od: float = 8.0) -> str:
    """A minimal osu!mania .osu (format v14): notes (time ms, column, end ms or None)."""
    lines = [
        "osu file format v14",
        "",
        "[General]",
        "AudioFilename: audio.mp3",
        "Mode: 3",
        "",
        "[Metadata]",
        "Title:synthetic",
        "Version:synthetic",
        "",
        "[Difficulty]",
        "HPDrainRate:8",
        f"CircleSize:{keys}",
        f"OverallDifficulty:{od}",
        "ApproachRate:5",
        "SliderMultiplier:1.4",
        "SliderTickRate:1",
        "",
        "[TimingPoints]",
        "0,500,4,2,0,50,1,0",
        "",
        "[HitObjects]",
    ]
    for t, col, end in notes:
        x = (2 * col + 1) * 512 // (2 * keys)
        if end is None:
            lines.append(f"{x},192,{t},1,0,0:0:0:0:")
        else:
            lines.append(f"{x},192,{t},128,0,{end}:0:0:0:0:")
    return "\n".join(lines) + "\n"


def synth_maps(seed: int = 0) -> dict[str, tuple[int, list]]:
    """Named synthetic charts covering chords, jacks, long notes, 4 and 7 keys."""
    import random

    rng = random.Random(seed)
    maps: dict[str, tuple[int, list]] = {}

    def stream(keys, n, gap, start=1000):
        return [(start + i * gap, (i * 3) % keys, None) for i in range(n)]

    maps["stream_4k_125ms"] = (4, stream(4, 300, 125))
    maps["stream_4k_83ms"] = (4, stream(4, 400, 83))
    maps["stream_7k_100ms"] = (7, stream(7, 400, 100))
    maps["jack_4k_150ms"] = (4, [(1000 + i * 150, 1, None) for i in range(200)])
    maps["jack_7k_120ms"] = (7, [(1000 + i * 120, 3, None) for i in range(250)])
    chords = []
    for i in range(160):
        t = 1000 + i * 200
        for c in rng.sample(range(4), rng.randint(2, 4)):
            chords.append((t, c, None))
    maps["chords_4k"] = (4, chords)
    chords7 = []
    for i in range(160):
        t = 1000 + i * 180
        for c in rng.sample(range(7), rng.randint(1, 5)):
            chords7.append((t, c, None))
    maps["chords_7k"] = (7, chords7)
    ln = []
    for i in range(120):
        t = 1000 + i * 300
        ln.append((t, i % 4, t + 600 + rng.randint(-40, 40)))
        ln.append((t + 150, (i + 2) % 4, None))
    maps["ln_overlap_4k"] = (4, ln)
    ln_rel = []
    for i in range(100):
        t = 1000 + i * 400
        ln_rel.append((t, 0, t + 800))
        ln_rel.append((t + 100, 1, t + 800 + rng.choice([0, 10, 25, 30, 35, 60, 120])))
        ln_rel.append((t + 200, 2, None))
    maps["ln_releases_4k"] = (4, sorted(ln_rel))
    ln7 = []
    for i in range(140):
        t = 1000 + i * 250
        c = rng.randrange(7)
        if rng.random() < 0.5:
            ln7.append((t, c, t + rng.randint(100, 1200)))
        else:
            ln7.append((t, c, None))
        if rng.random() < 0.4:
            ln7.append((t, (c + 3) % 7, None))
    maps["ln_mixed_7k"] = (7, ln7)
    rnd = []
    t = 1000
    for _ in range(600):
        t += rng.choice([0, 0, 1, 2, 40, 60, 90, 125, 250, 500, 1500])
        col = rng.randrange(4)
        end = t + rng.randint(30, 900) if rng.random() < 0.2 else None
        rnd.append((t, col, end))
    maps["random_4k_ties"] = (4, rnd)
    rnd7 = []
    t = 1000
    for _ in range(700):
        t += rng.choice([0, 1, 30, 70, 110, 220, 2000])
        col = rng.randrange(7)
        end = t + rng.randint(20, 1500) if rng.random() < 0.3 else None
        rnd7.append((t, col, end))
    maps["random_7k_ties"] = (7, rnd7)
    maps["two_notes"] = (4, [(1000, 0, None), (1200, 1, None)])
    maps["breaks_4k"] = (
        4,
        [(1000 + i * 100, i % 4, None) for i in range(50)]
        + [(20000 + i * 90, (i * 2) % 4, None) for i in range(80)],
    )
    for k in range(6):
        keys = 4 if k % 2 == 0 else 7
        notes = []
        t = 500
        for _ in range(rng.randint(200, 900)):
            t += rng.choice([0, 50, 75, 100, 150, 200, 300])
            col = rng.randrange(keys)
            end = t + rng.randint(50, 2000) if rng.random() < rng.choice([0.0, 0.1, 0.5]) else None
            notes.append((t, col, end))
        maps[f"random_{keys}k_{k}"] = (keys, notes)
    return maps


def cmd_synth(out_dir: Path) -> None:
    from m2m import osu
    from m2m.human import osumania
    from m2m.scorecard import difficulty

    out_dir.mkdir(parents=True, exist_ok=True)
    port = {}
    for name, (keys, notes) in synth_maps().items():
        text = osu_text(keys, notes)
        (out_dir / f"{name}.osu").write_text(text)
        sha = hashlib.sha256(text.encode()).hexdigest()
        # The direct arrays, in file order, and the same map through the repo's reader.
        direct = difficulty.star_rating(
            [n[0] for n in notes],
            [n[2] if n[2] is not None else n[0] for n in notes],
            [n[1] for n in notes],
            keys,
        )
        ch = osumania.from_beatmap(osu.parse(text))
        via_reader = _port_chart(ch)
        port[sha] = {
            "name": name,
            "keys": keys,
            "stars": direct,
            "stars_reader": via_reader,
            **_structure_notes(keys, notes),
        }
    (out_dir / "port.json").write_text(json.dumps(port, indent=1))
    print(f"{len(port)} synthetic maps written to {out_dir}")


def _structure_notes(keys: int, notes: list) -> dict:
    n = len(notes)
    times = [t for t, _, _ in notes]
    per_t: dict[int, int] = {}
    for t in times:
        per_t[t] = per_t.get(t, 0) + 1
    return {
        "n": n,
        "ln_share": sum(1 for x in notes if x[2] is not None) / n if n else 0.0,
        "chord_share": sum(c for c in per_t.values() if c > 1) / n if n else 0.0,
    }


def _port_chart(ch) -> float:
    from m2m.scorecard import difficulty

    start = [float(x.time) * 1000.0 for x in ch.notes]
    end = [
        float(x.end_time) * 1000.0 if x.end_time is not None else s
        for x, s in zip(ch.notes, start, strict=True)
    ]
    return difficulty.star_rating(start, end, [x.lane for x in ch.notes], ch.lanes)


# ------------------------------------------------------------------------------------ #
# rosu-pp side (runs in shared/envs/rosu-pp, stdlib + rosu_pp_py only)
# ------------------------------------------------------------------------------------ #


def _rosu_stars(data: bytes) -> float | None:
    import rosu_pp_py as rosu

    bm = rosu.Beatmap(bytes=data)
    if bm.mode != rosu.GameMode.Mania:
        return None
    return float(rosu.Difficulty().calculate(bm).stars)


def cmd_rosu_dir(out_dir: Path) -> None:
    out = {}
    for p in sorted(out_dir.glob("*.osu")):
        data = p.read_bytes()
        out[hashlib.sha256(data).hexdigest()] = {"stars": _rosu_stars(data)}
    (out_dir / "rosu.json").write_text(json.dumps(out, indent=1))
    print(f"rosu-pp: {len(out)} maps")


def _osu_entries(folders: list[Path]):
    """(folder name, sha256 of the .osu bytes, bytes) for every .osu in every .osz."""
    for folder in folders:
        for osz in sorted(folder.glob("*.osz")):
            try:
                with zipfile.ZipFile(osz) as z:
                    for info in z.infolist():
                        if info.filename.lower().endswith(".osu"):
                            data = z.read(info)
                            yield folder.name, hashlib.sha256(data).hexdigest(), data
            except (zipfile.BadZipFile, OSError) as e:
                yield folder.name, None, type(e).__name__


def cmd_rosu_osz(out_json: Path, folders: list[Path]) -> None:
    out, errors = {}, {}
    for folder, sha, data in _osu_entries(folders):
        if sha is None:
            errors[data] = errors.get(data, 0) + 1
            continue
        try:
            s = _rosu_stars(data)
        except Exception as e:  # noqa: BLE001 - counted by type only
            errors[type(e).__name__] = errors.get(type(e).__name__, 0) + 1
            continue
        if s is not None:
            out[sha] = {"stars": s, "folder": folder}
    out_json.write_text(json.dumps(out))
    print(f"rosu-pp: {len(out)} mania maps; errors by type: {errors}")


# ------------------------------------------------------------------------------------ #
# Port side on the human maps (core environment; run with python -I)
# ------------------------------------------------------------------------------------ #


def cmd_port_osz(out_json: Path, folders: list[Path]) -> None:
    from m2m import osu
    from m2m.human import osumania
    from m2m.scorecard import difficulty

    out, errors = {}, {}
    for folder, sha, data in _osu_entries(folders):
        if sha is None:
            errors[data] = errors.get(data, 0) + 1
            continue
        try:
            bm = osu.parse(data.decode("utf-8-sig"))
            ch = osumania.from_beatmap(bm)
            if ch is None:
                continue
            reader = _port_chart(ch)
            # osu!'s own order: the file's objects stably sorted by time (m2m.osu.parse).
            keys = ch.lanes
            fs, fe, fc = [], [], []
            shift = 24.0 if (bm.format_version or 14) < 5 else 0.0
            for h in bm.hit_objects:
                if h.kind not in ("circle", "hold"):
                    continue
                s = float(h.time_ms) + shift
                fs.append(s)
                fe.append(
                    float(h.end_ms) + shift if h.kind == "hold" and h.end_ms is not None else s
                )
                fc.append(min(keys - 1, max(0, (h.x * keys) // 512)))
            file_order = difficulty.star_rating(fs, fe, fc, keys)
            one = _port_one_lane(ch)
        except Exception as e:  # noqa: BLE001 - counted by type only
            errors[type(e).__name__] = errors.get(type(e).__name__, 0) + 1
            continue
        notes = ch.notes
        n = len(notes)
        times: dict = {}
        for x in notes:
            times[x.time] = times.get(x.time, 0) + 1
        ln = [x for x in notes if x.end_time is not None]
        out[sha] = {
            "folder": folder,
            "keys": keys,
            "n": n,
            "stars": reader,
            "stars_file_order": file_order,
            "stars_1lane": one,
            "tier": _tier(ch.difficulty),
            "ln_share": len(ln) / n if n else 0.0,
            "chord_share": sum(c for c in times.values() if c > 1) / n if n else 0.0,
            "ln_chord": sum(1 for x in ln if times[x.time] > 1),
            "old_format": (bm.format_version or 14) < 5,
            "zero_len_holds": sum(
                1
                for h in bm.hit_objects
                if h.kind == "hold" and (h.end_ms is None or h.end_ms <= h.time_ms)
            ),
            "frac_ms": sum(1 for h in bm.hit_objects if h.time_ms.denominator != 1),
            "span_s": float(notes[-1].time - notes[0].time) if n > 1 else 0.0,
        }
    out_json.write_text(json.dumps(out))
    print(f"port: {len(out)} mania maps; errors by type: {errors}")


def _tier(name: str) -> str | None:
    from m2m.closeness import tier_by_name

    return tier_by_name(name or "")


def _port_one_lane(ch) -> float:
    import numpy as np

    from m2m.scorecard import core, difficulty

    sr = 48000
    notes = core.Notes(
        id="x",
        source="human",
        sample_rate=sr,
        start=np.array([round(x.time * sr) for x in ch.notes], dtype=np.int64),
        end=np.array(
            [round(x.end_time * sr) if x.end_time is not None else -1 for x in ch.notes],
            dtype=np.int64,
        ),
        lane=np.array([x.lane for x in ch.notes], dtype=np.int64),
        n_lanes=ch.lanes,
    )
    return difficulty.sr_one_lane(notes)


# ------------------------------------------------------------------------------------ #
# Compare (aggregates only)
# ------------------------------------------------------------------------------------ #


def cmd_compare(port_json: Path, rosu_json: Path, field: str = "stars") -> None:
    import numpy as np

    port = json.loads(port_json.read_text())
    rosu = json.loads(rosu_json.read_text())
    common = [k for k in port if k in rosu and rosu[k]["stars"] is not None]
    print(f"maps: port {len(port)}, rosu {len(rosu)}, both {len(common)}")
    fields = [f for f in ("stars", "stars_reader", "stars_file_order") if f in port[common[0]]]
    for f in fields:
        a = np.array([port[k][f] for k in common])
        b = np.array([rosu[k]["stars"] for k in common])
        d = np.abs(a - b)
        print(
            f"  {f}: corr {np.corrcoef(a, b)[0, 1]:.6f}; |diff| median {np.median(d):.2e}, "
            f"p95 {np.percentile(d, 95):.2e}, max {d.max():.2e}; over 0.01: "
            f"{int((d > 0.01).sum())}; over 1e-6: {int((d > 1e-6).sum())}"
        )
        if (d > 0.01).any():
            _by_structure(
                [port[k] for k, x in zip(common, d, strict=True) if x > 0.01],
                [port[k] for k in common],
            )


def _by_structure(bad: list[dict], every: list[dict]) -> None:
    """Differences over 0.01 stars by structure only: counts, key counts, long-note shares."""
    from collections import Counter

    def bins(rows):
        return Counter(
            (
                r.get("keys"),
                "ln>0.2"
                if r.get("ln_share", 0) > 0.2
                else "ln>0"
                if r.get("ln_share", 0) > 0
                else "noln",
            )
            for r in rows
        )

    print(f"    over 0.01 by (keys, LN share): {dict(bins(bad))}")
    print(f"    every map by (keys, LN share):  {dict(bins(every))}")
    for flag in ("old_format", "zero_len_holds", "frac_ms", "ln_chord"):
        if flag in bad[0]:
            print(
                f"    {flag}: {sum(1 for r in bad if r.get(flag))} of {len(bad)} "
                f"(all maps: {sum(1 for r in every if r.get(flag))} of {len(every)})"
            )


def main() -> None:
    cmd, *args = sys.argv[1:]
    if cmd == "synth":
        cmd_synth(Path(args[0]))
    elif cmd == "rosu-dir":
        cmd_rosu_dir(Path(args[0]))
    elif cmd == "rosu-osz":
        cmd_rosu_osz(Path(args[0]), [Path(a) for a in args[1:]])
    elif cmd == "port-osz":
        cmd_port_osz(Path(args[0]), [Path(a) for a in args[1:]])
    elif cmd == "compare":
        cmd_compare(Path(args[0]), Path(args[1]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
