# m2m-beatmap reader for TypeScript

A second reference reader of the m2m-beatmap package ([format](../../../m2m-beatmap.md),
[integration guide](../../../m2m-beatmap-integration.md)), behaving like the Python one
(`src/m2m/beatmap/loader.py`). No dependencies, no build step, no `package.json`.

| File | What |
|---|---|
| `m2m-beatmap.ts` | The reader. Engine-agnostic: pure functions from parsed JSON (and bytes, for checksums) to typed objects; file access and SHA-256 are injected. Copy this one file into a game. |
| `tempo.ts` | Optional: the exact tempo map (beats as BigInt rationals) between beats, samples and ms, as `spec/FORMAT.md` "Beat to sample conversion" defines it. |
| `node.ts` | Node adapter: a package directory with `node:fs`, SHA-256 with `node:crypto`. |
| `conformance.test.ts` | Every case of `tests/fixtures/beatmap/conformance.json`, then `tempo.ts` against the golden packages' own times, then reader details. |

## Run the tests

From the repository root, with Node 22.18 or later (it runs `.ts` files directly by type
stripping; on 22.6 to 22.17 add `--experimental-strip-types`):

```sh
node --test docs/formats/m2m-beatmap/reference/typescript/conformance.test.ts
```

`pytest tests/test_beatmap_ts.py` (and so `scripts/check.sh`) runs the same command when
`node` is on the PATH, and skips otherwise. `M2M_BEATMAP_FIXTURES=DIR` points the tests at
another fixture directory.

## Use it

What the reader does, as the Python one: refuse another `format` or major version; ignore
unknown fields (they stay in `note.detail` and on the documents); check that every note has
`type`, an integer `time_ms` and `lane`, a lane below `lanes.count`, and holds an
`end_time_ms`; check a map's and the song's SHA-256 against the manifest when read
(`verify: false` to skip). From format 1.2 it also applies the format's JSON encoding rules and
limits to every document (UTF-8 without a byte order mark, unique member names, finite numbers,
integers within 2^53 - 1, `LIMITS`), refuses a map whose times decrease or whose exact beats
are not canonical, and `node.ts` refuses a symbolic link out of the package. It never rounds,
moves, drops or adds a note. Errors are `BeatmapError`, with `where` naming the file.

In Node:

```ts
import { loadPackage, verifiedAudioPath } from "./node.ts";

const pkg = await loadPackage("out/pkg");                      // reads and checks manifest.json
for (const m of pkg.maps) console.log(m.id, m.notes, m.nps);   // song select: no map opened
const map = await pkg.loadMap(pkg.find("drums", "hard", "kick").id);  // drums.kick.hard
const audio = await verifiedAudioPath("out/pkg", pkg);         // sha256 checked; time 0 = first frame
```

In a browser or any engine, give it a source and a SHA-256 (a bundler such as Vite or esbuild
takes the `.ts` imports as they are):

```ts
import { openPackage } from "./m2m-beatmap.ts";

const base = "songs/some-song/";
const source = {
  async read(path: string) {
    const r = await fetch(base + path);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return new Uint8Array(await r.arrayBuffer());
  },
};
const sha256 = async (bytes: Uint8Array) =>
  Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");

const pkg = await openPackage(source, { sha256 });
const map = await pkg.loadMap("drums.hard");
```

The game loop needs only the four core fields. Notes are sorted by time, then lane; take the
song time from the audio clock, not a frame timer (integration guide, "The clock"):

```ts
const LOOKAHEAD_MS = 2000;  // how far ahead notes appear
let next = 0;
function frame(songMs: number) {  // ms since the first frame of pkg.audioFile
  while (next < map.notes.length && map.notes[next]!.time_ms <= songMs + LOOKAHEAD_MS) {
    const n = map.notes[next++]!;
    spawn(n.lane, n.time_ms, n.type === "hold" ? n.end_time_ms : null);  // your engine
  }
}
```

Format 1.1 (all optional; a game that ignores them still plays every map):

```ts
for (const slot of pkg.bandSlots) {        // one player per part, any map of slot.maps
  console.log(slot.part, slot.maps, slot.inputs, slot.stem);
}
const lines = await pkg.loadPitch("vocals"); // pitch lines for a microphone, or null
for (const ph of lines?.phrases ?? []) {
  ph.frames.time_ms;  // integer ms, one frame every hop_samples
  ph.frames.pitch;    // fractional MIDI note number, null where unvoiced
}
await pkg.checkLinks();                     // every `from` link resolves; returns the count
const hold = map.notes.find((n) => n.type === "hold");
hold?.detail.release_window_ms;             // [early, late] ms around end_time_ms
hold?.detail.end_kind;                      // kick, 808, bass_note, cymbal, selector, or none
pkg.syncPoint("vocals").reference;          // "perceptual_attack": vocals mark the vowel onset
```

Beats, for engines that work in them (`tempo.ts`):

```ts
import { TempoMap, toNumber } from "./tempo.ts";

const tm = TempoMap.fromSong(await pkg.song());
const sr = pkg.manifest.audio.sample_rate;
tm.gridMs([8, 1, 3], sr);              // time_ms of beat 8 + 1/3, as the exporter writes it
toNumber(tm.beatAtMs(songMs, sr));     // the beat under the audio clock (a float clock is fine)
```

## Type-checking

Node strips types without checking them. The files use only erasable syntax (no enums,
namespaces or parameter properties) and `.ts` import extensions. With TypeScript 5.8 or later:

```sh
tsc --noEmit --strict --target es2022 --lib es2022 --module esnext --moduleResolution bundler \
    --allowImportingTsExtensions --erasableSyntaxOnly --verbatimModuleSyntax \
    --noUncheckedIndexedAccess --exactOptionalPropertyTypes m2m-beatmap.ts tempo.ts
```

`m2m-beatmap.ts` and `tempo.ts` pass this with ES2022 libraries only (no DOM, no Node types),
which is how they are kept free of engine APIs. `node.ts` and the tests also need `@types/node`.

## Porting

Times are integers (ms and sample indices, all far below 2^53), so a port needs no float
handling for notes, and the conformance hash is plain integer formatting. Only `tempo.ts`
needs exact rationals: BigInt here, `BigInteger` in C#, and 64-bit integers suffice in GDScript
for real songs (sample index times a beat denominator stays far below 2^63).
