# m2m-beatmap reference readers

Readers of the m2m-beatmap package ([`../../m2m-beatmap.md`](../../m2m-beatmap.md)), each
tested against the language-neutral cases in `tests/fixtures/beatmap/conformance.json`.

| Language | Where | Tests |
|---|---|---|
| Python 3.9+ (standard library only, one file) | `src/m2m/beatmap/loader.py` | `pytest tests/test_beatmap.py` |
| TypeScript (no dependencies; Node 22.18+ runs it as is) | [`typescript/`](typescript/README.md) | `node --test docs/formats/m2m-beatmap/reference/typescript/conformance.test.ts` |

A port to another language (C#, GDScript, ...) passes when it loads every `ok` case,
reproduces each map's `core_sha256` (SHA-256 of one line per note,
`<time_ms> <lane> <type> <end_time_ms or ->\n`), and fails every `reject` case at the stated
stage: `manifest` when opening the package, `map` when loading that map.
