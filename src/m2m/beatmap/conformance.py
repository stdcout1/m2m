"""Golden packages and reader conformance cases (tests/fixtures/beatmap/).

Any implementation of an m2m-beatmap reader, in any language, can test itself against
tests/fixtures/beatmap/conformance.json:

- golden packages exported from synthetic charts (Tier A and spec/example.chart.json; no
  audio): a reader must load every map and reproduce each map's `core_sha256`;
- small cases derived from the example package: a newer minor version with unknown fields
  everywhere (must load, same notes), a newer major version, a wrong format name, a map whose
  bytes do not match the manifest's sha256, a hold without an end, a lane out of range (must
  each be rejected at the stated stage).

core_sha256 of a map: SHA-256 of UTF-8 text with one line per note, in file order,
"<time_ms> <lane> <type> <end_time_ms or ->\\n".

    python -m m2m.beatmap.conformance --write    # rebuild after a deliberate format change
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import shutil
import sys
from pathlib import Path

from m2m.beatmap.export import ExportOptions, _write, dumps, export_package
from m2m.jsonio import read_json

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "beatmap"
# name -> (canonical chart relative to the repository, title)
GOLDEN = {
    "example": ("spec/example.chart.json", "m2m-chart example"),
    "song_34": ("tests/fixtures/beatmap/song_34/chart.json", "Tier A song_34"),
    "song_tempo_change": (
        "tests/fixtures/beatmap/song_tempo_change/chart.json",
        "Tier A song_tempo_change",
    ),
}


def core_lines(notes: list[dict]) -> str:
    return "".join(
        f"{n['time_ms']} {n['lane']} {n['type']} "
        f"{n['end_time_ms'] if n['type'] == 'hold' else '-'}\n"
        for n in notes
    )


def core_sha256(notes: list[dict]) -> str:
    return hashlib.sha256(core_lines(notes).encode("utf-8")).hexdigest()


def slim_chart(chart: dict) -> dict:
    """A fixture copy of a pipeline chart: only events some chart note references."""
    used = {n["event"] for c in chart["charts"] for n in c["notes"]}
    used |= {m for c in chart["charts"] for n in c["notes"] for m in n.get("merged_events", [])}
    out = copy.deepcopy(chart)
    out["events"] = [e for e in chart["events"] if e["id"] in used]
    return out


def export_golden(name: str, out: Path) -> dict:
    src, title = GOLDEN[name]
    res = export_package(ROOT / src, out, ExportOptions(audio="none", title=title))
    return res.manifest


def _expect_ok(pkg_dir: Path) -> dict:
    manifest = read_json(pkg_dir / "manifest.json")
    maps = {}
    for e in manifest["maps"]:
        doc = read_json(pkg_dir / e["file"])
        maps[e["id"]] = {
            "notes": len(doc["notes"]),
            "holds": sum(1 for n in doc["notes"] if n["type"] == "hold"),
            "lane_count": doc["lanes"]["count"],
            "core_sha256": core_sha256(doc["notes"]),
        }
    return maps


def _rewrite(pkg: Path, rel: str, doc: dict, fix_manifest: bool) -> None:
    sha, size = _write(pkg / rel, doc)
    if fix_manifest:
        m = read_json(pkg / "manifest.json")
        for f in m.get("files", []):
            if f["file"] == rel:
                f["sha256"], f["bytes"] = sha, size
        for e in m["maps"]:
            if e["file"] == rel:
                e["sha256"] = sha
        _write(pkg / "manifest.json", m)


def _with_unknown(doc: dict) -> dict:
    """A 1.7.0 document: unknown fields at every level a reader walks, and an extension."""
    doc = copy.deepcopy(doc)
    doc["format_version"] = "1.7.0"
    doc["added_in_1_7"] = {"anything": [1, 2, 3]}
    doc["ext"] = {"com.example.game": {"note": "readers ignore this"}}
    for key in ("maps", "notes", "beats", "timing_points", "sections"):
        for row in doc.get(key, []):
            if isinstance(row, dict):
                row["added_in_1_7"] = True
    if doc.get("document") == "map":
        doc["checks"].append({"check": "new_check_1_7", "severity": "info", "count": 1})
    return doc


def build_cases(golden_example: Path, out: Path) -> list[dict]:
    """Reader cases derived from the example package, written under `out`."""
    if out.exists():
        shutil.rmtree(out)
    cases = []
    example_maps = _expect_ok(golden_example)

    def fresh(name: str) -> Path:
        d = out / name
        shutil.copytree(golden_example, d)
        return d

    d = fresh("future_minor")
    for rel in ["song.json", *(e["file"] for e in read_json(d / "manifest.json")["maps"])]:
        _rewrite(d, rel, _with_unknown(read_json(d / rel)), fix_manifest=True)
    _write(d / "manifest.json", _with_unknown(read_json(d / "manifest.json")))
    cases.append(
        {
            "id": "future_minor",
            "package": "cases/future_minor",
            "expect": "ok",
            "why": "format 1.7.0 with unknown fields everywhere: a 1.x reader ignores them",
            "maps": example_maps,
        }
    )

    d = fresh("future_major")
    m = read_json(d / "manifest.json")
    m["format_version"] = "2.0.0"
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "future_major",
            "package": "cases/future_major",
            "expect": "reject",
            "stage": "manifest",
            "why": "format 2.0.0: another major version is not readable",
        }
    )

    d = fresh("wrong_format")
    m = read_json(d / "manifest.json")
    m["format"] = "some-other-format"
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "wrong_format",
            "package": "cases/wrong_format",
            "expect": "reject",
            "stage": "manifest",
            "why": "not an m2m-beatmap document",
        }
    )

    d = fresh("bad_checksum")
    rel = "maps/full.hard.json"
    doc = read_json(d / rel)
    doc["notes"][0]["time_ms"] += 1
    _rewrite(d, rel, doc, fix_manifest=False)
    cases.append(
        {
            "id": "bad_checksum",
            "package": "cases/bad_checksum",
            "expect": "reject",
            "stage": "map",
            "map": "full.hard",
            "why": "the map's bytes do not match the manifest's sha256 (a reader that verifies)",
        }
    )

    d = fresh("hold_without_end")
    doc = read_json(d / rel)
    hold = next(n for n in doc["notes"] if n["type"] == "hold")
    del hold["end_time_ms"]
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "hold_without_end",
            "package": "cases/hold_without_end",
            "expect": "reject",
            "stage": "map",
            "map": "full.hard",
            "why": "a hold needs end_time_ms",
        }
    )

    d = fresh("lane_out_of_range")
    doc = read_json(d / rel)
    doc["notes"][0]["lane"] = doc["lanes"]["count"]
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "lane_out_of_range",
            "package": "cases/lane_out_of_range",
            "expect": "reject",
            "stage": "map",
            "map": "full.hard",
            "why": "lane must be below lanes.count",
        }
    )
    return cases


def build(fixtures: Path = FIXTURES) -> dict:
    """Every golden package and case under `fixtures`, and conformance.json."""
    golden = []
    for name in GOLDEN:
        pkg = fixtures / name / "package"
        if pkg.exists():
            shutil.rmtree(pkg)
        export_golden(name, pkg)
        golden.append(
            {
                "id": name,
                "package": f"{name}/package",
                "expect": "ok",
                "why": f"golden export of {GOLDEN[name][0]}",
                "maps": _expect_ok(pkg),
            }
        )
    cases = build_cases(fixtures / "example" / "package", fixtures / "cases")
    doc = {
        "about": "m2m-beatmap reader conformance (src/m2m/beatmap/conformance.py). A reader "
        "loads each package's manifest, then each listed map; 'reject' cases must fail at "
        "'stage' (manifest or map). core_sha256: SHA-256 of one line per note, "
        "'<time_ms> <lane> <type> <end_time_ms or ->\\n'.",
        "format_version": "1.0.0",
        "cases": golden + cases,
    }
    (fixtures / "conformance.json").write_text(dumps(doc), encoding="utf-8")
    return doc


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--write", action="store_true", help="rebuild tests/fixtures/beatmap")
    p.add_argument(
        "--slim",
        nargs=2,
        metavar=("CHART", "OUT"),
        help="write a fixture copy of a pipeline chart (unreferenced events dropped)",
    )
    a = p.parse_args(argv)
    if a.slim:
        Path(a.slim[1]).parent.mkdir(parents=True, exist_ok=True)
        Path(a.slim[1]).write_text(dumps(slim_chart(read_json(a.slim[0]))), encoding="utf-8")
        return 0
    if a.write:
        doc = build()
        print(f"{len(doc['cases'])} cases written to {FIXTURES}")
        return 0
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
