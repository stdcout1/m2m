/**
 * Conformance of the TypeScript reader: every case of tests/fixtures/beatmap/conformance.json,
 * then the tempo helper against the golden packages' own arithmetic, then reader details.
 *
 *     node --test docs/formats/m2m-beatmap/reference/typescript/conformance.test.ts
 *
 * M2M_BEATMAP_FIXTURES overrides the fixture directory (default: the repository's).
 */

import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, test } from "node:test";
import {
  BeatmapError,
  coreLines,
  decodeJson,
  duplicateMember,
  LIMITS,
  openPackage,
  parseMap,
  parseNote,
  READER_MAJOR,
  utf8Length,
} from "./m2m-beatmap.ts";
import type { Beat, Note, PackageSource } from "./m2m-beatmap.ts";
import { audioPath, loadPackage, sha256Hex, verifiedAudioPath } from "./node.ts";
import {
  beatToRational,
  equals,
  fromNumber,
  msFromSample,
  rational,
  rationalToBeat,
  roundHalfEven,
  TempoMap,
  toNumber,
} from "./tempo.ts";

const FIXTURES =
  process.env.M2M_BEATMAP_FIXTURES ??
  resolve(import.meta.dirname, "../../../../../tests/fixtures/beatmap");

interface ExpectedMap {
  notes: number;
  holds: number;
  lane_count: number;
  core_sha256: string;
}

interface Case {
  id: string;
  package: string;
  expect: "ok" | "reject";
  why: string;
  reason?: string;
  stage?: "manifest" | "map" | "pitch" | "links" | "audio";
  map?: string;
  part?: string;
  maps?: Record<string, ExpectedMap>;
  /** 1.1: derived-from links a reader finds, and pitch lines per part. */
  links?: number;
  pitch?: Record<string, { phrases: number; frames: number }>;
  /** 1.1: each part's sync point. */
  sync?: Record<string, { reference: string | null; bias_ms: number }>;
}

const conformance = JSON.parse(readFileSync(join(FIXTURES, "conformance.json"), "utf8")) as {
  format_version: string;
  cases: Case[];
};
const okCases = conformance.cases.filter((c) => c.expect === "ok");

// This reader's message for each reject case's `reason` (an unknown reason only has to throw
// BeatmapError).
const REASONS: Record<string, RegExp> = {
  version: /is not readable by a 1\.x reader/,
  format: /not an m2m-beatmap document/,
  checksum: /sha256 does not match the manifest/,
  hold_end: /hold without end_time_ms/,
  lane: /lane \d+ outside/,
  integer: /is not an integer/,
  note_type: /is not tap or hold/,
  path: /leaves the package/,
  band: /band slot .* names no map/,
  pitch: /pitch frame/,
  link: /link to/,
  sync: /sync point of part/,
  // format 1.2
  encoding: /byte order mark|not UTF-8|unpaired surrogate|appears twice/,
  number: /not JSON|not a finite number|outside \+-\(2\^53 - 1\)/,
  limit: /over the limit|nested deeper than/,
  order: /out of order/,
  beat: /not in canonical form/,
  duplicate: /duplicate map id/,
  symlink: /leaves the package through a symbolic link/,
};

function rejectsFor(c: Case): RegExp | typeof BeatmapError {
  return (c.reason !== undefined ? REASONS[c.reason] : undefined) ?? BeatmapError;
}

function coreSha256(notes: readonly Note[]): string {
  return createHash("sha256").update(coreLines(notes), "utf8").digest("hex");
}

describe("conformance.json", () => {
  test("is for this reader's major version, with cases of every kind", () => {
    assert.equal(Number(conformance.format_version.split(".")[0]), READER_MAJOR);
    assert.ok(okCases.length > 0);
    assert.ok(conformance.cases.some((c) => c.stage === "manifest"));
    assert.ok(conformance.cases.some((c) => c.stage === "map"));
  });

  for (const c of conformance.cases) {
    const root = join(FIXTURES, c.package);
    const label = c.expect === "ok" ? "loads" : `is rejected at the ${c.stage}`;
    test(`${c.id} ${label}: ${c.why}`, async () => {
      if (c.expect === "ok") {
        const pkg = await loadPackage(root);
        assert.deepEqual(new Set(pkg.mapIds()), new Set(Object.keys(c.maps!)));
        for (const [id, want] of Object.entries(c.maps!)) {
          const map = await pkg.loadMap(id);
          assert.equal(coreSha256(map.notes), want.core_sha256, `${id}: core_sha256`);
          assert.equal(map.lane_count, want.lane_count, `${id}: lane_count`);
          assert.equal(map.notes.length, want.notes, `${id}: notes`);
          assert.equal(map.notes.filter((n) => n.type === "hold").length, want.holds);
        }
        for (const e of pkg.maps.filter((m) => m.same_as)) {
          const [a, b] = [await pkg.loadMap(e.id), await pkg.loadMap(e.same_as!)];
          assert.equal(coreLines(a.notes), coreLines(b.notes), `${e.id} same_as ${e.same_as}`);
        }
        assert.equal((await pkg.song()).format, "m2m-beatmap");
        assert.deepEqual(await pkg.verifyFiles(), []);
        await pkg.verifyAudio();
        if (c.links !== undefined) {
          assert.equal(await pkg.checkLinks(), c.links, "links");
          for (const [part, want] of Object.entries(c.pitch ?? {})) {
            const lines = await pkg.loadPitch(part);
            assert.ok(lines, `pitch lines of ${part}`);
            assert.equal(lines.phrases.length, want.phrases);
            assert.equal(lines.phrases.reduce((a, ph) => a + ph.frames.sample.length, 0), want.frames);
          }
          for (const [part, want] of Object.entries(c.sync ?? {})) {
            const got = pkg.syncPoint(part);
            assert.deepEqual([got.reference, got.bias_ms], [want.reference, want.bias_ms], part);
          }
        }
      } else if (c.stage === "manifest") {
        await assert.rejects(loadPackage(root), rejectsFor(c));
      } else {
        const pkg = await loadPackage(root); // the manifest is fine; the rest is not
        const step =
          c.stage === "map"
            ? pkg.loadMap(c.map!)
            : c.stage === "audio"
              ? verifiedAudioPath(root, pkg)
              : c.stage === "pitch"
              ? pkg.loadPitch(c.part!)
              : pkg.checkLinks();
        await assert.rejects(step, rejectsFor(c));
      }
    });
  }
});

describe("tempo.ts reproduces the packages' own arithmetic", () => {
  for (const c of okCases) {
    test(c.id, async () => {
      const pkg = await loadPackage(join(FIXTURES, c.package));
      const sr = pkg.manifest.audio.sample_rate;
      const song = await pkg.song();
      const tm = TempoMap.fromSong(song);
      const grid = (beat: Beat | number) =>
        tm.gridSample(typeof beat === "number" ? [beat, 0, 1] : beat);
      let checked = 0;
      for (const a of song.tempo.anchors) {
        assert.equal(grid(a.beat), a.sample);
        assert.equal(msFromSample(a.sample, sr), a.time_ms);
      }
      for (const b of song.beats) {
        assert.equal(grid(b.beat), b.sample, `beat ${b.beat}`);
        assert.equal(tm.gridMs([b.beat, 0, 1], sr), b.time_ms, `beat ${b.beat}`);
      }
      for (const p of song.timing_points) {
        assert.equal(grid(p.beat!), p.sample);
        assert.equal(msFromSample(p.sample!, sr), p.time_ms);
      }
      for (const s of song.sections ?? []) {
        assert.equal(grid(s.start_beat!), s.start_sample, `section ${s.id}`);
        assert.equal(grid(s.end_beat!), s.end_sample, `section ${s.id}`);
        assert.equal(msFromSample(s.end_sample!, sr), s.end_ms, `section ${s.id}`);
      }
      for (const id of pkg.mapIds()) {
        const map = await pkg.loadMap(id);
        for (const n of map.notes) {
          const d = n.detail;
          if (d.sample === undefined || d.beat === undefined) continue;
          const at = `${id} at ${n.time_ms}`;
          assert.equal(msFromSample(d.sample, sr), n.time_ms, at);
          assert.deepEqual(rationalToBeat(beatToRational(d.beat)), d.beat, `${at}: canonical beat`);
          if (map.doc.time_basis === "grid") assert.equal(grid(d.beat), d.sample, at);
          if (n.type === "hold") {
            assert.equal(grid(d.end_beat!), d.end_sample, `${at}: holds end on the grid`);
            assert.equal(msFromSample(d.end_sample!, sr), n.end_time_ms, at);
          }
          checked++;
        }
      }
      assert.ok(checked > 0, "no note with full detail");
    });
  }

  test("segment tempos match the timing points' bpm", async () => {
    const pkg = await loadPackage(join(FIXTURES, "song_tempo_change/package"));
    const song = await pkg.song();
    const tm = TempoMap.fromSong(song);
    const sr = pkg.manifest.audio.sample_rate;
    const bpms = song.timing_points.map((p) => p.bpm);
    assert.deepEqual(bpms, [120, 132]);
    assert.deepEqual([0, 1].map((i) => Math.round(tm.segmentBpm(i, sr) * 1e6) / 1e6), bpms);
  });
});

describe("tempo.ts arithmetic", () => {
  test("round half to even", () => {
    const r = (n: number, d: number) => roundHalfEven(rational(n, d));
    assert.deepEqual(
      [r(1, 2), r(3, 2), r(5, 2), r(-1, 2), r(-3, 2), r(-5, 2), r(7, 3), r(-7, 3), r(4, 1)],
      [0n, 2n, 2n, 0n, -2n, -2n, 2n, -2n, 4n],
    );
    // The format's own example: sample 141468 at 44.1 kHz is 3207.93 ms.
    assert.equal(msFromSample(141468, 44100), 3208);
    assert.equal(msFromSample(441, 882_000), 0); // exactly 0.5 ms: to even
    assert.equal(msFromSample(1323, 882_000), 2); // exactly 1.5 ms: to even
  });

  test("beats round-trip exactly, inside and outside the anchors", () => {
    const tm = new TempoMap([
      { beat: [0, 0, 1], sample: 26473 },
      { beat: [56, 0, 1], sample: 1261273 },
      { beat: [78, 0, 1], sample: 1702273 },
    ]);
    for (const beat of [[-2, 1, 3], [0, 0, 1], [7, 2, 7], [56, 0, 1], [70, 1, 4], [90, 5, 6]]) {
      const b = beat as Beat;
      assert.deepEqual(rationalToBeat(tm.beatExact(tm.sampleExact(b))), b);
    }
    assert.equal(tm.gridSample([-1, 0, 1]), 4423); // extrapolated before the first anchor
    assert.equal(tm.gridSample([84, 0, 1]), 1822546); // and after the last
    assert.ok(equals(tm.beatAtMs(600, 44100), rational(-13, 22050))); // 26460: 13 samples early
    assert.ok(equals(tm.beatAtMs(rational(1261273n * 1000n, 44100n), 44100), rational(56)));
    const late = toNumber(tm.beatAtMs(28600.5, 44100)) - 56; // 9.05 samples after beat 56
    assert.ok(Math.abs(late - 9.05 / (441000 / 22)) < 1e-12);
  });

  test("a float clock converts exactly", () => {
    assert.ok(equals(fromNumber(0.5), rational(1, 2)));
    assert.ok(equals(fromNumber(-3.25), rational(-13, 4)));
    assert.ok(equals(fromNumber(0.1), rational(3602879701896397n, 36028797018963968n)));
    assert.equal(rationalToBeat(rational(-1, 2)).join(), "-1,1,2");
  });

  test("anchors must increase", () => {
    assert.throws(() => new TempoMap([{ beat: [0, 0, 1], sample: 0 }]), BeatmapError);
    const flat = [
      { beat: [0, 0, 1] as Beat, sample: 10 },
      { beat: [1, 0, 1] as Beat, sample: 10 },
    ];
    assert.throws(() => new TempoMap(flat), BeatmapError);
  });
});

describe("reader", () => {
  const header = { format: "m2m-beatmap", format_version: "1.0.0" };
  const map = (notes: unknown[], count = 2) => ({
    ...header,
    document: "map",
    id: "bass.hard",
    part: "bass",
    tier: "hard",
    level: 7,
    lanes: { count, scheme: "pitch_rank" },
    notes,
  });

  test("a note keeps its core fields and every other field in detail", () => {
    const n = parseNote({ time_ms: 5, lane: 1, type: "tap", pitch: 45, added_in_1_9: [1] });
    assert.deepEqual(n, {
      time_ms: 5,
      lane: 1,
      type: "tap",
      end_time_ms: null,
      detail: { pitch: 45, added_in_1_9: [1] },
    });
    const evil = parseNote(JSON.parse('{"time_ms":1,"lane":0,"type":"tap","__proto__":{"x":1}}'));
    assert.equal(Object.getPrototypeOf(evil.detail), Object.prototype);
    assert.deepEqual(Object.keys(evil.detail), ["__proto__"]);
  });

  test("notes the reader refuses rather than round or guess", () => {
    const bad: [unknown, RegExp][] = [
      [{ time_ms: 1, lane: 0 }, /without 'type'/],
      [{ time_ms: 1, lane: 0, type: "hold" }, /hold without end_time_ms at 1/],
      [{ time_ms: 1.5, lane: 0, type: "tap" }, /time_ms 1.5 is not an integer/],
      [{ time_ms: "1", lane: 0, type: "tap" }, /not an integer/],
      [{ lane: 0, type: "tap" }, /without 'time_ms'/],
      [{ time_ms: 1, lane: 0, type: "hold", end_time_ms: 2.5 }, /end_time_ms 2.5/],
    ];
    for (const [raw, message] of bad) {
      assert.throws(() => parseMap(map([raw])), (e: unknown) => {
        return e instanceof BeatmapError && message.test(e.message);
      });
    }
    const lane = (l: number) => parseMap(map([{ time_ms: 1, lane: l, type: "tap" }]));
    assert.throws(() => lane(2), /lane 2 outside 0..1/);
    assert.throws(() => lane(-1), /lane -1/);
    assert.throws(() => parseMap({ ...map([]), format_version: "2.0.0" }), /not readable/);
    assert.doesNotThrow(() => parseMap({ ...map([]), format_version: "1.99.0" }));
    for (const v of ["x.0.0", "1.2", "1.02.0", 1.2]) {
      assert.throws(() => parseMap({ ...map([]), format_version: v }), /not MAJOR\.MINOR\.PATCH/);
    }
    assert.throws(() => parseMap({ ...map([]), document: "song" }), /expected a map document/);
  });

  test("core lines: a tap's end is '-', even if the file gives one", () => {
    const notes = [
      parseNote({ time_ms: -3, lane: 0, type: "tap", end_time_ms: 7 }),
      parseNote({ time_ms: 10, lane: 1, type: "hold", end_time_ms: 20 }),
    ];
    assert.equal(notes[0]!.end_time_ms, 7); // kept as read, as the Python reader does
    assert.equal(coreLines(notes), "-3 0 tap -\n10 1 hold 20\n");
  });

  test("verify: false reads a map whose checksum is wrong; verifyFiles lists it", async () => {
    const root = join(FIXTURES, "cases/bad_checksum");
    const pkg = await loadPackage(root, { verify: false });
    assert.equal((await pkg.loadMap("full.hard")).notes.length, 7);
    assert.deepEqual(await pkg.verifyFiles(), ["maps/full.hard.json"]);
    await assert.rejects((await loadPackage(root)).loadMap("full.hard"), /sha256 does not match/);
  });

  test("future_minor: unknown fields are ignored and kept in detail", async () => {
    const pkg = await loadPackage(join(FIXTURES, "cases/future_minor"));
    const map = await pkg.loadMap("full.hard");
    assert.equal(map.notes[0]!.detail.added_in_1_7, true);
    const example = await loadPackage(join(FIXTURES, "example/package"));
    const base = await example.loadMap("full.hard");
    assert.equal(coreLines(map.notes), coreLines(base.notes));
  });

  test("find, entry and the audio path", async () => {
    const pkg = await loadPackage(join(FIXTURES, "song_34/package"));
    assert.equal(pkg.find("drums", "easy", "kick").id, "drums.kick.easy");
    assert.equal(pkg.find("drums", "easy").id, "drums.easy");
    assert.throws(() => pkg.find("drums", "easy", "cowbell"), BeatmapError);
    assert.throws(() => pkg.entry("nope.easy"), /no map "nope.easy"/);
    assert.equal(audioPath(FIXTURES, pkg), null); // golden packages carry no audio
  });

  test("in memory, with an async SHA-256 and paths that would leave the package", async () => {
    const files: Record<string, unknown> = {
      "manifest.json": {
        ...header,
        document: "manifest",
        song: { title: "t", duration_ms: 1000 },
        audio: { file: "../secret.flac", sample_rate: 1000, num_samples: 1000, pcm_sha256: "0" },
        timing: {},
        maps: [
          { id: "bass.hard", file: "maps/bass.hard.json", part: "bass", tier: "hard" },
          { id: "evil.hard", file: "maps/../../evil.json", part: "evil", tier: "hard" },
        ],
      },
      "maps/bass.hard.json": map([{ time_ms: 0, lane: 1, type: "hold", end_time_ms: 9 }]),
    };
    const source: PackageSource = {
      read(rel) {
        if (!(rel in files)) throw new Error(`no ${rel}`);
        return new TextEncoder().encode(JSON.stringify(files[rel]));
      },
    };
    const sha256 = async (b: Uint8Array) => sha256Hex(b);
    await assert.rejects(openPackage(source), /no sha256 function/);
    const pkg = await openPackage(source, { sha256 });
    assert.equal(coreLines((await pkg.loadMap("bass.hard")).notes), "0 1 hold 9\n");
    await assert.rejects(pkg.loadMap("evil.hard"), /leaves the package/);
    assert.throws(() => audioPath("/pkg", pkg), /leaves the package/);
    await assert.rejects(pkg.song(), /song.json: cannot be read/);
  });

  test("limits too large for fixtures: a document's bytes and notes per map", async () => {
    const pkg = await loadPackage(join(FIXTURES, "example/package"));
    const notes = (await pkg.loadMap("full.hard")).notes.length;
    const saved = { ...LIMITS };
    try {
      LIMITS.notes = notes - 1;
      await assert.rejects(pkg.loadMap("full.hard"), new RegExp(`${notes} notes, over the limit`));
      LIMITS.notes = saved.notes;
      LIMITS.documentBytes = 100;
      await assert.rejects(pkg.loadMap("full.hard"), /bytes, over the limit of 100/);
      assert.throws(() => decodeJson(new Uint8Array(101), "x"), /101 bytes, over the limit/);
    } finally {
      Object.assign(LIMITS, saved);
    }
  });

  test("JSON encoding helpers", () => {
    assert.equal(duplicateMember('{"a": {"b": 1, "c": [{"b": 2}]}, "b": "a"}'), null);
    assert.equal(duplicateMember('{"a": 1, "b": {"x": "\\"a\\""}, "\\u0061": 2}'), "a");
    assert.equal(utf8Length("aé€😀"), 1 + 2 + 3 + 4);
    assert.equal(utf8Length("\ud800"), -1);
    assert.equal(utf8Length("\udc00x"), -1);
    const enc = (s: string) => new TextEncoder().encode(s);
    assert.deepEqual(decodeJson(enc('{"a": [1, 2.5, "x"]}'), "x"), { a: [1, 2.5, "x"] });
    assert.throws(() => decodeJson(enc("[9007199254740992]"), "x"), /outside/);
    assert.throws(() => decodeJson(enc("[1e400]"), "x"), /not a finite number/);
    assert.throws(() => decodeJson(enc("[NaN]"), "x"), /not JSON/);
  });
});
