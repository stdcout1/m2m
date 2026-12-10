# Track G-ts: TypeScript reference reader for m2m-beatmap

Sub-task of track G. Branch `track-g-ts`, rebased on `track-g-game-export` at d7e6494
(`same_as`, `charted` and the regenerated fixtures included).

## What was built

`docs/formats/m2m-beatmap/reference/typescript/`, no dependencies and no build step (Node 24
runs the `.ts` files directly):

- `m2m-beatmap.ts`, the reader. It is engine-agnostic: pure functions (`parseManifest`,
  `parseMap`, `parseNote`, `parseSong`, `coreLines`) from parsed JSON to typed objects, and a
  `Package` (via `openPackage(source, { sha256 })`) that mirrors the Python `Package`: `maps`,
  `mapIds()`, `entry()`, `find(part, tier, piece)`, `loadMap()`, `song()`, `verifyFiles()`,
  `audioFile`. File access (`PackageSource.read`) and SHA-256 (sync or async) are injected.
  Types cover every field of the manifest, map, note (core fields plus `detail`) and song
  documents (tempo anchors, time signatures, timing points, beats, sections, preview, energy),
  including `same_as` and `charted`.
- `tempo.ts`, the exact tempo map as `spec/FORMAT.md` defines it: BigInt rationals,
  `sampleExact`, `gridSample`, `gridMs`, `beatExact`, `beatAtMs` (which also takes a float
  clock, converted exactly), `segmentBpm`, and round-half-even.
- `node.ts`: `loadPackage(dir)`, `audioPath(dir, pkg)` and `sha256Hex`, using `node:fs` and
  `node:crypto`.
- `conformance.test.ts` (`node:test`) and `README.md` (running the tests, Node and browser
  use, a game loop, beats, type-checking, porting).
- `docs/formats/m2m-beatmap/reference/README.md`: an index of both readers. The format doc and
  the integration guide point at `reference/`.
- `tests/test_beatmap_ts.py` runs `node --test` when `node` is on the PATH, adds
  `--experimental-strip-types` on Node 22.6 to 22.17 (and 23.0 to 23.5), and skips otherwise.
  `node` is on the PATH inside `direnv exec`, so `scripts/check.sh` runs it here.

It behaves like `loader.py`: it refuses another `format` or major version, ignores unknown
fields (and keeps them in `note.detail`), checks lanes against `lanes.count` and that every
hold has an end, and verifies a map's and the song's sha256 against the manifest unless
`verify: false` is passed. Where the TypeScript reader is stricter, it is listed under
proposals.

## How to run

```sh
node --test docs/formats/m2m-beatmap/reference/typescript/conformance.test.ts
pytest tests/test_beatmap_ts.py      # the same, from Python; skipped without node
```

## Results

Node v24.22.3: **26 of 26 tests pass**, including **all 9 conformance cases**:

- 4 `ok` cases (example, song_34, song_tempo_change, future_minor): every map loads, all 52 maps
  reproduce `core_sha256`, `lane_count`, the note count and the hold count, the song loads, and
  `verifyFiles()` is empty. Each `same_as` pair (6) has identical core lines.
- 5 `reject` cases: future_major and wrong_format fail at the manifest; bad_checksum,
  hold_without_end and lane_out_of_range fail at the map. The test also checks why each one
  fails, by its message.

Beyond the cases:

- `tempo.ts` reproduces the packages' own arithmetic in every ok package. Every anchor, beat
  line, timing point and section boundary sample equals `gridSample(beat)`, and its `time_ms`
  equals `msFromSample`. Every note's `time_ms` is `msFromSample(sample)`; on `grid` maps
  `sample == gridSample(beat)`; every hold's `end_sample == gridSample(end_beat)` (holds end on
  the grid); every beat is canonical. This includes the three-anchor tempo change, with
  extrapolation before beat 0 and after the last anchor. Segment tempos give the timing
  points' 120 and 132 BPM.
- `tsc` 5.9.3 (a copy already in the Nix store, used only to check, not added to the project)
  passes with `--strict --erasableSyntaxOnly --verbatimModuleSyntax --noUncheckedIndexedAccess
  --exactOptionalPropertyTypes`. `m2m-beatmap.ts` and `tempo.ts` were checked against the
  ES2022 libraries only (no DOM, no Node types), which shows they use no engine API.
  `node.ts` and the test were checked against a small `node:*` type stub.
- Mutation check: five deliberate bugs (no lane check, no checksum, any major version accepted,
  holds without an end accepted, a tap's end in the core line) each make the suite fail. The
  last one was caught only after adding a unit test, because no fixture has a tap with an
  `end_time_ms` (proposal 3).

`scripts/check.sh` exits 0 on the final commit (rebased on a0acfc5): 284 passed. One earlier
run failed `tests/test_e2e.py::test_bench_reuse_work_shares_stages_and_keeps_cost` (13.7
against a floor of 14.8 s per audio minute) at load average 23, with other tracks benching. It
passed alone and in the next full run. That test compares the wall-clock time of two bench runs,
so it can fail under load; this branch does not touch the bench.

## Awkward to read from TypeScript

Very little. Integer ms and sample indices are exact in a JS `number`, and the conformance hash
is plain integer formatting, so nothing drifts between languages. The awkward points:

- **Two shapes for "beat".** `song.json` `beats[].beat` is an integer, while every other
  `beat` (anchors, timing points, sections, notes) is a `[whole, num, den]` triple. The type
  has to differ by place (`BeatLine.beat: number` against `Beat`).
- **Exact beats need BigInt.** Doubles can represent no third of a beat, so `tempo.ts` uses
  BigInt rationals. This is fine, but it is the one place a port needs big or 64-bit integers.
- **SHA-256 is async in browsers** (`crypto.subtle`), so loading is `async` where the Python
  reader is synchronous. This affects the API only, not the format.
- **`audio.file` is null in every golden package**, so no fixture exercises a package that
  carries audio. `audioPath` is tested only for the null case and for a path that leaves the
  package.

## Proposals (nothing in the format, schemas, fixtures or Python was changed)

1. **The Python reader should refuse non-integer times instead of truncating them.**
   `int(raw["time_ms"])` turns `1000.7` into `1000`, which moves a note. That is against the
   rule that a reader never rounds or moves a note. The TypeScript reader refuses a
   non-integer `time_ms`, `lane` or `end_time_ms`.
2. **One error type for every refusal in the Python reader.** It raises `KeyError` for a map
   without `lanes` or `id`, `JSONDecodeError` for bad JSON, and `FileNotFoundError` for a
   missing map file. The TypeScript reader raises `BeatmapError` for all of them, with `where`
   naming the file.
3. **More conformance cases.** Suggested: a tap carrying `end_time_ms` (ok: the core line ends
   in `-`); a fractional `time_ms` (reject at map); a manifest `file` with `..` (reject); a
   missing `song.json`. Also give each reject case a machine-readable `reason` (`version`,
   `format`, `checksum`, `hold_end`, `lane`), so that ports can check why a case failed, not
   only that it failed. Here that is done with a table in the test.
4. **Say what package paths may be.** The format should state that every path in the manifest
   is relative, uses `/`, and contains no `..`. The TypeScript reader refuses absolute,
   drive-letter, backslash and `..` paths (packages may come from elsewhere). The Python
   reader joins them as given.
5. **Say whether note `type` is closed.** The schema enumerates `tap` and `hold`, but
   `type` is not in the format doc's list of open enumerations, and both readers pass any
   string through. I suggest it be closed in 1.x: a new note type changes what a player must
   do, so it needs a major version. If it is open, the doc should say what a reader does with
   an unknown type.
6. A small leftover: `lanes.count` below 1 is refused by the TypeScript reader (the schema's
   `minimum: 1`); the Python reader accepts it when the map has no notes.
