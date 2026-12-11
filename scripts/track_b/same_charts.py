"""Whether two runs chart one song alike (docs/tracks/B.md 8.7). Run from the checkout:

  python -I scripts/track_b/same_charts.py OLD.json.gz NEW.json.gz

OLD and NEW are kept chart documents (shared/cache/split/charts/<variant>/<item>.json.gz). Every
note of every chart is compared by its event's sample, class and stem, its lane, type, hold end
and merged events' samples (event ids may differ between runs). A note that differs only by
becoming a hold on a cymbal event (track E's crash lengths) is counted apart; the last line says
how many notes differ otherwise."""

import gzip
import json
import sys


def notes(doc: dict) -> dict[str, list[dict]]:
    ev = {e["id"]: e for e in doc["events"]}
    out = {}
    for c in doc["charts"]:
        rows = [
            {
                "sample": ev[n["event"]]["sample"],
                "class": ev[n["event"]]["class"],
                "stem": ev[n["event"]]["stem"],
                "lane": n.get("lane"),
                "type": n["type"],
                "end": n.get("end_beat"),
                "merged": tuple(sorted(ev[m]["sample"] for m in n.get("merged_events", []))),
            }
            for n in c["notes"]
        ]
        out[c["id"]] = sorted(rows, key=lambda r: (r["sample"], str(r["lane"]), r["type"]))
    return out


def main(old_path: str, new_path: str) -> int:
    old, new = (notes(json.load(gzip.open(p, "rt"))) for p in (old_path, new_path))
    print(
        "charts only in old:",
        sorted(set(old) - set(new)),
        "only in new:",
        sorted(set(new) - set(old)),
    )
    total = crash = other = 0
    for cid in sorted(set(old) & set(new)):
        a, b = old[cid], new[cid]
        total += len(b)
        if a == b:
            continue
        ka = {(r["sample"], r["lane"]): r for r in a}
        kb = {(r["sample"], r["lane"]): r for r in b}
        diffs = [
            (ka.get(k), kb.get(k))
            for k in sorted(set(ka) | set(kb), key=lambda k: (k[0], str(k[1])))
        ]
        diffs = [d for d in diffs if d[0] != d[1]]
        held = [
            d
            for d in diffs
            if d[0]
            and d[1]
            and d[1]["class"] == "cymbal"
            and d[1]["type"] != d[0]["type"]
            and all(d[0][k] == d[1][k] for k in ("sample", "class", "stem", "lane"))
        ]
        rest = [d for d in diffs if d not in held]
        crash += len(held)
        other += len(rest)
        print(
            f"{cid}: {len(a)} -> {len(b)} notes; {len(held)} cymbal tap -> hold; {len(rest)} other"
        )
        for d in rest[:5]:
            print("   ", d)
    print(f"notes compared {total}; cymbal holds {crash}; other differences {other}")
    return 0 if other == 0 and set(old) == set(new) else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
