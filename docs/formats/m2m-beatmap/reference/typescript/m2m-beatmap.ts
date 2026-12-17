/**
 * Reference reader for m2m-beatmap packages, format 1.x (docs/formats/m2m-beatmap.md).
 *
 * A TypeScript port of the Python reference reader (src/m2m/beatmap/loader.py). One file,
 * no dependencies, and no Node or browser API: the package's bytes come from an injected
 * `PackageSource`, checksums from an injected SHA-256 function. `node.ts` adapts it to a
 * directory on disk; a browser adapter is `fetch` plus `crypto.subtle.digest`.
 *
 *     const pkg = await openPackage(source, { sha256 });  // reads and checks manifest.json
 *     for (const entry of pkg.maps) entry.id, entry.notes, entry.nps;  // song select
 *     const map = await pkg.loadMap("drums.kick.easy");  // checks its sha256 by default
 *     for (const n of map.notes) n.time_ms, n.lane, n.type, n.end_time_ms;  // the core
 *     pkg.audioFile;  // play this file (relative to the manifest); time 0 is its first frame
 *
 * Format 1.1 adds, all optional to use: `pkg.bandSlots` (the parts several players can take at
 * once), `await pkg.loadPitch("vocals")` (pitch lines for a microphone, or null),
 * `await pkg.checkLinks()` (every derived-from link resolves) and `pkg.syncPoint(part)` (what
 * point of a sound a part's times mark: vocals may mark the vowel onset).
 *
 * Format 1.2 makes the reader's checks explicit (docs/formats/m2m-beatmap.md, "JSON encoding",
 * "Limits", "Security"): every document is read from bytes (UTF-8 without a byte order mark,
 * unique member names, finite numbers, integers within 2^53 - 1, size and nesting limits), a
 * map's notes are in time order with exact beats in canonical form, and `pkg.verifyAudio()`
 * checks the audio's sha256 before it is played. `node.ts` refuses symbolic links that leave
 * the package.
 *
 * Compatibility (the format's policy): a reader of major version 1 reads every 1.y.z document
 * and ignores fields it does not know; it refuses another major version.
 *
 * Times are returned exactly as the package wrote them: the reader never rounds, moves,
 * drops or adds a note. A time that is not an integer is refused, not truncated.
 */

export const FORMAT = "m2m-beatmap";
export const READER_MAJOR = 1;
const VERSION_PATTERN = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;

/**
 * Format 1.2's limits: a reader refuses a document beyond any of them. Exported so tests can
 * lower them; a conforming reader keeps these values.
 */
export const LIMITS = {
  /** Bytes of one JSON document of a package. */
  documentBytes: 64 * 2 ** 20,
  /** Notes in one map. */
  notes: 1_000_000,
  /** Bytes of one string or member name, in UTF-8. */
  stringBytes: 65_536,
  /** Arrays and objects nested in one another. */
  depth: 64,
};
const MAX_INTEGER = Number.MAX_SAFE_INTEGER; // 2^53 - 1

/** The package cannot be read: wrong format, unsupported version, bad checksum, bad note. */
export class BeatmapError extends Error {
  /** The file or part of a document that failed, e.g. "maps/full.hard.json notes[3]". */
  readonly where: string;

  constructor(where: string, message: string, options?: { cause?: unknown }) {
    super(`${where}: ${message}`, options);
    this.name = "BeatmapError";
    this.where = where;
  }
}

// --------------------------------------------------------------------------------------- //
// Types. Field names are the JSON's own. Documents are typed views of the parsed JSON: every
// field the format defines is listed; unknown fields stay on the objects and are ignored.
// --------------------------------------------------------------------------------------- //

/** Exact musical position: whole + numerator / denominator beats (beat 0 = first downbeat). */
export type Beat = [whole: number, numerator: number, denominator: number];

/** Third-party extensions, under namespaced keys ("com.example.lighting"). */
export type Extensions = Record<string, unknown>;

export type NoteType = "tap" | "hold";
export type TimeBasis = "grid" | "measured";

interface Header {
  format: string;
  format_version: string;
  ext?: Extensions;
}

/** Every optional field of a note. Readers may ignore all of it. */
export interface NoteDetail {
  sample?: number;
  end_sample?: number;
  beat?: Beat;
  end_beat?: Beat;
  event?: string;
  part?: string;
  piece?: string;
  pitch?: number;
  strength?: number;
  confidence?: number;
  timing_confidence?: number;
  on_grid?: boolean;
  merged?: string[];
  /** 1.1: the note this one was derived from (one way): that map's note of that event. */
  from?: { map: string; event: string };
  /** 1.1, holds: suggested [early, late] release window in ms around end_time_ms. */
  release_window_ms?: [number, number];
  /** 1.1, holds: kick, 808, bass_note, cymbal (a measured length) or selector; absent: unmeasured. */
  end_kind?: string;
  ext?: Extensions;
  [field: string]: unknown;
}

/** A note as the file stores it. */
export interface RawNote extends NoteDetail {
  time_ms: number;
  lane: number;
  type: string;
  end_time_ms?: number;
}

/** A parsed note: the four core fields, and every other field in `detail`. */
export interface Note {
  /** When to hit it: integer ms from the first frame of the audio. */
  time_ms: number;
  /** Integer lane in 0 .. lane_count - 1. */
  lane: number;
  /** "tap" or "hold": closed in format 1.x (the reader refuses any other type). */
  type: NoteType;
  /** When a hold ends (always set for holds); null when the note has none. */
  end_time_ms: number | null;
  detail: NoteDetail;
}

export interface Lanes {
  count: number;
  /** drum_kit, pitch_rank, single, ...: an open enumeration. */
  scheme: string;
  names?: (string | null)[];
}

export interface Check {
  /** empty, lane_overlap, note_in_hold, short_gap, hold_release, ...: an open enumeration. */
  check: string;
  severity: string;
  count: number;
  detail?: string;
  examples?: Record<string, unknown>[];
}

export interface MapStats {
  notes?: number;
  taps?: number;
  holds?: number;
  chords?: number;
  lanes_used?: number;
  first_ms?: number | null;
  last_ms?: number | null;
  nps?: number;
  peak_nps?: number;
  min_lane_gap_ms?: number | null;
  hold_ms?: number;
  density?: { window_ms: number; counts: number[] };
}

export interface MapDocument extends Header {
  document: "map";
  id: string;
  part: string;
  piece?: string | null;
  tier: string;
  level: number;
  difficulty_index?: number;
  time_basis?: TimeBasis;
  lanes: Lanes;
  source?: { chart?: string; selector?: string; filter?: Record<string, unknown> };
  stats?: MapStats;
  checks?: Check[];
  notes: RawNote[];
}

/** A map, read and checked. */
export interface Beatmap {
  id: string;
  part: string;
  piece: string | null;
  tier: string;
  level: number;
  lane_count: number;
  lane_names: (string | null)[] | null;
  notes: Note[];
  /** The whole document, as read. */
  doc: MapDocument;
}

export interface AudioInfo {
  /** Relative to the manifest; null when the package carries no audio (match pcm_sha256). */
  file: string | null;
  encoding?: string | null;
  sample_rate: number;
  channels?: number;
  num_samples: number;
  duration_ms?: number;
  pcm_sha256: string;
  sha256?: string | null;
}

export interface TimingConvention {
  unit: string;
  origin: string;
  rounding: string;
  max_rounding_error_ms: number;
  measured?: { times: number; max_error_ms: number; within_ms: Record<string, number> };
  sync_reference?: string | null;
  sync_bias_ms?: number;
  /** 1.1: parts whose times mark another point than sync_reference (e.g. vocals). */
  sync_per_part?: Record<string, SyncPoint>;
}

/** What point of a sound a time marks (m2m-chart sync_convention). */
export interface SyncPoint {
  reference: string | null;
  bias_ms: number;
  note?: string;
}

/** 1.1: the measured accuracy of one kind of hold end (track E). */
export interface EndAccuracy {
  kind: string;
  holds: number;
  lengths?: string;
  /** Added to the release window; null where the error exceeds 100 ms for 5 % of ends or more. */
  margin_ms: number | null;
  measured: {
    set: string;
    pairs: number;
    end_within_ms: Record<string, number>;
    end_err_signed_median_ms: number;
    end_err_p95_ms?: number;
  }[];
}

export interface PartEntry {
  id: string;
  tiers?: string[];
  pieces?: string[];
  timing_p95_ms?: number;
  timing_measured?: boolean;
  /** Advisory +- windows per judgement: perfect, great, good, miss. */
  hit_windows_ms?: Record<string, number>;
  /** 1.1: the suggested release window of this part's holds. */
  release?: {
    base_ms: number;
    beat_fraction: [number, number];
    holds?: number;
    end_accuracy?: EndAccuracy[];
    holds_ended_by_selector?: number;
    holds_unmeasured?: number;
    end_accuracy_source?: string | null;
  };
  /** 1.1: what point of a sound this part's times mark. */
  sync?: SyncPoint;
  stem?: string | null;
}

/** One map's summary in the manifest: enough for a song-select screen. */
export interface MapEntry {
  id: string;
  file: string;
  sha256?: string;
  part: string;
  piece?: string | null;
  tier: string;
  level: number;
  difficulty_index?: number;
  lane_count: number;
  time_basis?: TimeBasis;
  notes: number;
  holds?: number;
  nps?: number;
  peak_nps?: number;
  /** The next harder map of the same part and piece, when every note here is a sound it plays. */
  subset_of?: string | null;
  /** The next harder map, when it plays exactly the same notes: show one of the two. */
  same_as?: string | null;
  /** 1.1: the maps this map's notes come from (their `from` links). */
  derived_from?: string[];
  /** Count per playability check that fired. */
  checks?: Record<string, number>;
}

/** 1.1: a part several players can take at once; a player plays any one of its maps. */
export interface BandSlot {
  part: string;
  maps: string[];
  /** buttons, microphone, ...: an open enumeration. */
  inputs?: string[];
  /** The pitch-line document a microphone player is judged against. */
  microphone?: string | null;
  /** The part's stem in the package, to mute it on a miss. */
  stem?: string | null;
}

/** 1.1: a pitch-line document's summary. */
export interface PitchEntry {
  part: string;
  file: string;
  sha256?: string;
  tracker?: string;
  phrases?: number;
  voiced_ms?: number;
}

export interface StemEntry {
  part: string;
  /** Whether the package has maps for this part (every stem comes, to stand in for the mix). */
  charted?: boolean;
  file: string;
  sha256?: string;
  pcm_sha256?: string;
  separator?: string | null;
  energy?: boolean | null;
}

export interface FileEntry {
  file: string;
  sha256: string;
  bytes?: number;
}

export interface ManifestDocument extends Header {
  document: "manifest";
  song: {
    title: string;
    artist?: string | null;
    duration_ms: number;
    source_file?: string | null;
    source_sha256?: string | null;
  };
  audio: AudioInfo;
  timing: TimingConvention;
  song_file?: string;
  parts?: PartEntry[];
  maps: MapEntry[];
  band?: { slots: BandSlot[]; not_in_band?: string[] };
  pitch?: PitchEntry[];
  stems?: StemEntry[];
  files?: FileEntry[];
  provenance?: Record<string, unknown>;
  warnings?: string[];
}

export interface TempoAnchor {
  beat: Beat;
  sample: number;
  time_ms: number;
}

export interface TimeSignature {
  beat: Beat;
  /** Beats per bar. */
  numerator: number;
  /** For display. */
  denominator: number;
  time_ms?: number;
}

export interface TimingPoint {
  time_ms: number;
  sample?: number;
  beat?: Beat;
  /** Derived from the anchors, for display and scrolling; the anchors are authoritative. */
  bpm: number;
  beat_length_ms: number;
  meter: number;
  meter_denominator?: number;
}

export interface BeatLine {
  time_ms: number;
  sample?: number;
  beat: number;
  bar: number;
  /** 0 on a downbeat: draw a bar line. */
  beat_in_bar: number;
}

export interface Section {
  id: string;
  /** intro, verse, chorus, build, drop, outro, silence, ...: an open enumeration. */
  label?: string | null;
  start_ms: number;
  end_ms: number;
  start_sample?: number;
  end_sample?: number;
  start_beat?: Beat;
  end_beat?: Beat;
  intensity?: number | null;
  repeat_cluster?: string | null;
}

export interface SongDocument extends Header {
  document: "song";
  tempo: {
    /** piecewise_constant or anchored_per_bar. */
    kind: string;
    /** The exact tempo map (see tempo.ts). */
    anchors: TempoAnchor[];
    time_signatures: TimeSignature[];
    confidence?: number | null;
  };
  timing_points: TimingPoint[];
  beats: BeatLine[];
  sections?: Section[];
  preview?: { start_ms: number; end_ms: number; source?: string };
  /** Loudness of the mix per hop_ms window, 0 (floor_db or quieter) to 1 (the loudest). */
  energy?: { hop_ms: number; floor_db?: number; reference?: string; values: number[] };
}

/** 1.1: one phrase of pitch lines: equal-length columns, one entry per frame. */
export interface PitchFrames {
  sample: number[];
  time_ms: number[];
  /** Fractional MIDI note number (69 = A4 = 440 Hz); null where unvoiced. */
  pitch: (number | null)[];
  voiced: (0 | 1)[];
  confidence?: number[];
}

export interface PitchPhrase {
  start_ms: number;
  end_ms: number;
  start_sample: number;
  end_sample: number;
  voiced_ms?: number;
  pitch_min?: number;
  pitch_max?: number;
  frames: PitchFrames;
}

export interface PitchDocument extends Header {
  document: "pitch";
  part: string;
  unit: "midi";
  time_basis?: "measured";
  sample_rate: number;
  hop_samples: number;
  tracker?: Record<string, unknown>;
  accuracy?: Record<string, unknown> | null;
  judging?: Record<string, unknown> | null;
  stats?: Record<string, unknown>;
  phrases: PitchPhrase[];
}

// --------------------------------------------------------------------------------------- //
// Pure functions: parsed JSON in, checked and typed objects out.
// --------------------------------------------------------------------------------------- //

type Obj = Record<string, unknown>;

function isObject(v: unknown): v is Obj {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function isInt(v: unknown): v is number {
  return typeof v === "number" && Number.isInteger(v);
}

function need(cond: boolean, where: string, message: string): asserts cond {
  if (!cond) throw new BeatmapError(where, message);
}

function checkHeader(doc: unknown, document: string, where: string): asserts doc is Obj {
  need(isObject(doc) && doc.format === FORMAT, where, `not an ${FORMAT} document`);
  const version = doc.format_version;
  const match = typeof version === "string" ? VERSION_PATTERN.exec(version) : null;
  need(
    match !== null,
    where,
    `format_version ${JSON.stringify(version ?? null)} is not readable by a ${READER_MAJOR}.x reader (not MAJOR.MINOR.PATCH)`,
  );
  const major = match[1]!;
  need(
    Number(major) === READER_MAJOR,
    where,
    `format ${version} is not readable by a ${READER_MAJOR}.x reader`,
  );
  need(
    doc.document === document,
    where,
    `expected a ${document} document, got ${JSON.stringify(doc.document ?? null)}`,
  );
}

const CORE = new Set(["time_ms", "lane", "type", "end_time_ms"]);

function gcd(a: number, b: number): number {
  while (b) [a, b] = [b, a % b];
  return Math.abs(a);
}

/**
 * An exact beat [whole, numerator, denominator] in canonical form: integers,
 * 0 <= numerator < denominator, in lowest terms, denominator 1 when numerator is 0.
 */
export function checkBeat(beat: unknown, what: string, where: string): void {
  need(
    Array.isArray(beat) && beat.length === 3 && beat.every(isInt),
    where,
    `${what} ${JSON.stringify(beat)} is not [whole, numerator, denominator]`,
  );
  const [, n, d] = beat as number[];
  need(
    0 <= n! && n! < d! && gcd(n!, d!) === 1 && (n !== 0 || d === 1),
    where,
    `${what} ${JSON.stringify(beat)} is not in canonical form`,
  );
}

/** One note: its core fields checked, every other field kept in `detail`. */
export function parseNote(raw: unknown, where = "note"): Note {
  need(isObject(raw), where, "a note must be an object");
  if ("from" in raw) {
    const link = raw.from;
    need(
      isObject(link) && typeof link.map === "string" && typeof link.event === "string",
      where,
      `link ${JSON.stringify(link)} is not {map, event}`,
    );
  }
  need("type" in raw, where, "note without 'type'");
  const kind = raw.type;
  need(kind === "tap" || kind === "hold", where, `note type ${JSON.stringify(kind)} is not tap or hold`);
  const end = raw.end_time_ms ?? null;
  need(
    !(kind === "hold" && end === null),
    where,
    `hold without end_time_ms at ${JSON.stringify(raw.time_ms ?? null)}`,
  );
  for (const key of ["time_ms", "lane"]) need(key in raw, where, `note without '${key}'`);
  const { time_ms, lane } = raw;
  need(isInt(time_ms), where, `time_ms ${JSON.stringify(time_ms)} is not an integer`);
  need(isInt(lane), where, `lane ${JSON.stringify(lane)} is not an integer`);
  need(end === null || isInt(end), where, `end_time_ms ${JSON.stringify(end)} is not an integer`);
  for (const key of ["beat", "end_beat"]) if (key in raw) checkBeat(raw[key], key, where);
  // fromEntries defines own properties, so a "__proto__" key stays data.
  const detail = Object.fromEntries(Object.entries(raw).filter(([k]) => !CORE.has(k)));
  return { time_ms, lane, type: kind, end_time_ms: end, detail: detail as NoteDetail };
}

/** A map document: header, lanes, and every note (lane in range, holds with an end). */
export function parseMap(doc: unknown, where = "map"): Beatmap {
  checkHeader(doc, "map", where);
  for (const key of ["id", "part", "tier"]) {
    need(typeof doc[key] === "string", where, `'${key}' must be a string`);
  }
  need(typeof doc.level === "number", where, "'level' must be a number");
  const lanes = doc.lanes;
  need(isObject(lanes), where, "'lanes' must be an object");
  const count = lanes.count;
  need(isInt(count) && count >= 1, where, `lanes.count ${JSON.stringify(count)} is not >= 1`);
  need(Array.isArray(doc.notes), where, "'notes' must be an array");
  need(
    doc.notes.length <= LIMITS.notes,
    where,
    `${doc.notes.length} notes, over the limit of ${LIMITS.notes} per map`,
  );
  const notes = doc.notes.map((n, i) => parseNote(n, `${where} notes[${i}]`));
  notes.forEach((n, i) => {
    need(0 <= n.lane && n.lane < count, where, `lane ${n.lane} outside 0..${count - 1}`);
    const prev = notes[i - 1];
    need(
      prev === undefined || n.time_ms >= prev.time_ms,
      `${where} notes[${i}]`,
      `out of order: ${n.time_ms} ms after ${prev?.time_ms} ms (notes are sorted by time)`,
    );
  });
  const m = doc as unknown as MapDocument;
  return {
    id: m.id,
    part: m.part,
    piece: m.piece ?? null,
    tier: m.tier,
    level: m.level,
    lane_count: count,
    lane_names: Array.isArray(lanes.names) ? (lanes.names as (string | null)[]) : null,
    notes,
    doc: m,
  };
}

/** The manifest: header, and the map entries and file list the reader walks. */
export function parseManifest(doc: unknown, where = "manifest.json"): ManifestDocument {
  checkHeader(doc, "manifest", where);
  need(isObject(doc.audio), where, "'audio' must be an object");
  need(Array.isArray(doc.maps), where, "'maps' must be an array");
  doc.maps.forEach((e: unknown, i) => {
    need(
      isObject(e) && typeof e.id === "string" && typeof e.file === "string",
      where,
      `maps[${i}] needs a string 'id' and 'file'`,
    );
  });
  const ids = new Set((doc.maps as Obj[]).map((e) => e.id as string));
  const files = doc.files ?? [];
  need(Array.isArray(files), where, "'files' must be an array");
  for (const [what, names] of [
    ["map id", (doc.maps as Obj[]).map((e) => e.id as string)],
    ["map file", (doc.maps as Obj[]).map((e) => e.file as string)],
    ["files[] entry", (files as Obj[]).map((f) => (isObject(f) ? f.file : f) as string)],
  ] as const) {
    const seen = new Set<string>();
    for (const name of names) {
      need(!seen.has(name), where, `duplicate ${what} ${JSON.stringify(name)}`);
      seen.add(name);
    }
  }
  const band = doc.band ?? null;
  if (band !== null) {
    need(isObject(band) && Array.isArray(band.slots), where, "'band.slots' must be an array");
    for (const slot of band.slots as unknown[]) {
      need(isObject(slot) && Array.isArray(slot.maps), where, "a band slot needs 'maps'");
      for (const id of slot.maps as unknown[]) {
        need(
          ids.has(id as string),
          where,
          `band slot ${JSON.stringify(slot.part)} names no map ${JSON.stringify(id)}`,
        );
      }
      if (slot.microphone != null) checkRelativePath(String(slot.microphone), where);
    }
  }
  const pitch = doc.pitch ?? [];
  need(Array.isArray(pitch), where, "'pitch' must be an array");
  pitch.forEach((e: unknown, i) => {
    need(
      isObject(e) && typeof e.part === "string" && typeof e.file === "string",
      where,
      `pitch[${i}] needs a string 'part' and 'file'`,
    );
    checkRelativePath((e as Obj).file as string, where);
  });
  const parts = doc.parts ?? [];
  need(Array.isArray(parts), where, "'parts' must be an array");
  const timing = isObject(doc.timing) ? doc.timing : {};
  for (const row of parts as unknown[]) {
    need(isObject(row) && typeof row.id === "string", where, "a part needs a string 'id'");
    if (row.sync == null) continue;
    const given = pointKey(row.sync as Obj);
    const want = pointKey(timingSync(timing, row.id as string));
    need(
      given === want,
      where,
      `sync point of part ${JSON.stringify(row.id)} ${given} differs from the timing block's ${want}`,
    );
  }
  files.forEach((f: unknown, i) => {
    need(
      isObject(f) && typeof f.file === "string" && typeof f.sha256 === "string",
      where,
      `files[${i}] needs a string 'file' and 'sha256'`,
    );
  });
  return doc as unknown as ManifestDocument;
}

function timingSync(timing: Obj, part: string): Obj {
  const per = isObject(timing.sync_per_part) ? timing.sync_per_part[part] : undefined;
  if (isObject(per)) return per;
  return { reference: timing.sync_reference ?? null, bias_ms: timing.sync_bias_ms ?? 0 };
}

/** A sync point's identity: its reference and bias (its note is prose). */
function pointKey(p: Obj): string {
  return JSON.stringify([p.reference ?? null, Number(p.bias_ms ?? 0)]);
}

/** The song document: header, and the arrays a game walks (tempo, timing points, beats). */
export function parseSong(doc: unknown, where = "song.json"): SongDocument {
  checkHeader(doc, "song", where);
  const tempo = doc.tempo;
  need(isObject(tempo), where, "'tempo' must be an object");
  need(
    Array.isArray(tempo.anchors) && tempo.anchors.length >= 2,
    where,
    "tempo.anchors needs at least two anchors",
  );
  need(Array.isArray(tempo.time_signatures), where, "tempo.time_signatures must be an array");
  need(Array.isArray(doc.timing_points), where, "'timing_points' must be an array");
  need(Array.isArray(doc.beats), where, "'beats' must be an array");
  return doc as unknown as SongDocument;
}

/**
 * 1.1: a pitch-line document. Frame columns of equal length, integer samples hop_samples
 * apart, integer times, voiced 0 or 1, and a pitch exactly where voiced.
 */
export function parsePitch(doc: unknown, where = "pitch"): PitchDocument {
  checkHeader(doc, "pitch", where);
  need(doc.unit === "midi", where, `pitch unit ${JSON.stringify(doc.unit)} is not midi`);
  const hop = doc.hop_samples;
  need(isInt(hop) && hop >= 1, where, `hop_samples ${JSON.stringify(hop)} is not an integer >= 1`);
  need(isInt(doc.sample_rate), where, "sample_rate is not an integer");
  need(Array.isArray(doc.phrases), where, "'phrases' must be an array");
  doc.phrases.forEach((ph: unknown, k) => {
    const at = `${where} phrase ${k}`;
    need(isObject(ph) && isObject(ph.frames), at, "a phrase needs 'frames'");
    need(isInt(ph.start_ms) && isInt(ph.end_ms), at, "start_ms and end_ms are not integers");
    const f = ph.frames as Obj;
    const cols = [f.sample, f.time_ms, f.pitch, f.voiced, ...(f.confidence == null ? [] : [f.confidence])];
    need(
      cols.every(Array.isArray) && new Set(cols.map((c) => (c as unknown[]).length)).size === 1,
      at,
      "pitch frame columns differ in length",
    );
    const samples = f.sample as unknown[];
    for (const v of [...samples, ...(f.time_ms as unknown[])]) {
      need(isInt(v), at, `pitch frame time ${JSON.stringify(v)} is not an integer`);
    }
    for (let i = 1; i < samples.length; i++) {
      need((samples[i] as number) - (samples[i - 1] as number) === hop, at, `pitch frames are not ${hop} samples apart`);
    }
    const pitch = f.pitch as unknown[];
    (f.voiced as unknown[]).forEach((v, i) => {
      need(v === 0 || v === 1, at, `pitch frame voiced ${JSON.stringify(v)} is not 0 or 1`);
      const p = pitch[i];
      need(
        (p === null) === (v === 0) && (p === null || typeof p === "number"),
        at,
        `pitch frame ${JSON.stringify(p)} with voiced ${v}`,
      );
    });
  });
  return doc as unknown as PitchDocument;
}

/**
 * The conformance text of a map's notes: one line per note, in file order,
 * "<time_ms> <lane> <type> <end_time_ms or ->\n". Its SHA-256 is the case's core_sha256.
 */
export function coreLines(notes: readonly Note[]): string {
  return notes
    .map((n) => `${n.time_ms} ${n.lane} ${n.type} ${n.type === "hold" ? n.end_time_ms : "-"}\n`)
    .join("");
}

// --------------------------------------------------------------------------------------- //
// Bytes and checksums.
// --------------------------------------------------------------------------------------- //

/** SHA-256 of bytes as 64 lowercase hex digits (sync, as node:crypto, or async, as WebCrypto). */
export type Sha256 = (bytes: Uint8Array) => string | Promise<string>;

/** Throws when the bytes' SHA-256 is not `expected`. */
export async function verifySha256(
  bytes: Uint8Array,
  expected: string,
  sha256: Sha256,
  where: string,
): Promise<void> {
  const got = await sha256(bytes);
  need(got.toLowerCase() === expected.toLowerCase(), where, "sha256 does not match the manifest");
}

type Utf8Decoder = (bytes: Uint8Array) => string;

function defaultUtf8(): Utf8Decoder | null {
  // TextDecoder is a global in browsers, Node, Deno and Bun; an engine without one passes
  // options.utf8. Looked up through globalThis so this file needs no DOM or Node typings.
  const TD = (globalThis as { TextDecoder?: new (label: string, o: object) => unknown })
    .TextDecoder;
  if (!TD) return null;
  const td = new TD("utf-8", { fatal: true, ignoreBOM: true }) as {
    decode(b: Uint8Array): string;
  };
  return (b) => td.decode(b);
}

/** Bytes of a string in UTF-8; -1 when it holds an unpaired surrogate. */
export function utf8Length(s: string): number {
  let n = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x80) n += 1;
    else if (c < 0x800) n += 2;
    else if (c >= 0xd800 && c <= 0xdbff) {
      const d = s.charCodeAt(i + 1);
      if (!(d >= 0xdc00 && d <= 0xdfff)) return -1;
      n += 4;
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) return -1;
    else n += 3;
  }
  return n;
}

/**
 * The first member name that appears twice in one object of a JSON text, or null. The text
 * must already parse (JSON.parse keeps the last value and says nothing).
 */
export function duplicateMember(text: string): string | null {
  const stack: { keys: Set<string> | null; expectKey: boolean }[] = [];
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "{") stack.push({ keys: new Set(), expectKey: true });
    else if (c === "[") stack.push({ keys: null, expectKey: false });
    else if (c === "}" || c === "]") stack.pop();
    else if (c === ",") {
      const top = stack[stack.length - 1];
      if (top?.keys) top.expectKey = true;
    } else if (c === '"') {
      let j = i + 1;
      while (text[j] !== '"') j += text[j] === "\\" ? 2 : 1;
      const top = stack[stack.length - 1];
      if (top?.keys && top.expectKey) {
        const name = JSON.parse(text.slice(i, j + 1)) as string;
        if (top.keys.has(name)) return name;
        top.keys.add(name);
        top.expectKey = false;
      }
      i = j;
    }
  }
  return null;
}

/**
 * Every number finite, every integer (a number without a fraction) within 2^53 - 1, every
 * string and member name valid Unicode of at most LIMITS.stringBytes in UTF-8, nesting at
 * most LIMITS.depth deep (format 1.2, "JSON encoding" and "Limits").
 */
export function checkValues(doc: unknown, where: string): void {
  const string = (s: string, at: string) => {
    const size = utf8Length(s);
    need(size >= 0, where, `${at}: string with an unpaired surrogate`);
    need(
      size <= LIMITS.stringBytes,
      where,
      `${at}: string of ${size} bytes, over the limit of ${LIMITS.stringBytes}`,
    );
  };
  const stack: [unknown, string, number][] = [[doc, "/", 1]];
  while (stack.length) {
    const [v, at, depth] = stack.pop()!;
    if (typeof v === "object" && v !== null) {
      need(depth <= LIMITS.depth, where, `${at}: nested deeper than ${LIMITS.depth}`);
      const base = at.replace(/\/$/, "");
      for (const [k, x] of Object.entries(v)) {
        if (!Array.isArray(v)) string(k, at);
        stack.push([x, `${base}/${k}`, depth + 1]);
      }
    } else if (typeof v === "number") {
      need(Number.isFinite(v), where, `${at}: ${v} is not a finite number`);
      need(
        !Number.isInteger(v) || Math.abs(v) <= MAX_INTEGER,
        where,
        `${at}: integer ${v} outside +-(2^53 - 1)`,
      );
    } else if (typeof v === "string") string(v, at);
  }
}

/**
 * One document of a package from its bytes, with the format's encoding rules: at most
 * LIMITS.documentBytes, UTF-8 without a byte order mark, one JSON value, unique member names,
 * no NaN or Infinity (JSON.parse refuses them; 1e400 parses to Infinity), and checkValues.
 */
export function decodeJson(bytes: Uint8Array, where: string, utf8?: Utf8Decoder): unknown {
  need(
    bytes.length <= LIMITS.documentBytes,
    where,
    `${bytes.length} bytes, over the limit of ${LIMITS.documentBytes}`,
  );
  need(
    !(bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf),
    where,
    "starts with a byte order mark",
  );
  const decode = utf8 ?? defaultUtf8();
  if (!decode) throw new Error("no TextDecoder in this engine: pass options.utf8");
  let text: string;
  try {
    text = decode(bytes);
  } catch (e) {
    throw new BeatmapError(where, "not UTF-8", { cause: e });
  }
  let doc: unknown;
  try {
    doc = JSON.parse(text);
  } catch (e) {
    throw new BeatmapError(where, `not JSON (${(e as Error).message})`, { cause: e });
  }
  const twice = duplicateMember(text);
  need(twice === null, where, `member name ${JSON.stringify(twice)} appears twice in one object`);
  checkValues(doc, where);
  return doc;
}

/**
 * Refuses paths that could leave the package: absolute, drive-letter, backslash or `..`.
 * Every path a manifest names is relative to it, with forward slashes.
 */
export function checkRelativePath(rel: string, where: string): void {
  const bad =
    rel === "" ||
    rel.startsWith("/") ||
    rel.includes("\\") ||
    /^[A-Za-z]:/.test(rel) ||
    rel.split("/").some((seg) => seg === "..");
  need(!bad, where, `path ${JSON.stringify(rel)} leaves the package`);
}

// --------------------------------------------------------------------------------------- //
// A package: the manifest, and maps and the song read on demand.
// --------------------------------------------------------------------------------------- //

/** Where a package's bytes come from: a directory, a URL, a zip, memory. */
export interface PackageSource {
  /** The bytes of a file, by its path relative to the manifest ("maps/bass.hard.json"). */
  read(path: string): Uint8Array | Promise<Uint8Array>;
}

export interface ReaderOptions {
  /** Check each map's and the song's sha256 against the manifest when read (default true). */
  verify?: boolean;
  /** Needed when verify is on, and by verifyFiles. */
  sha256?: Sha256;
  /** UTF-8 decoder, for engines without TextDecoder. */
  utf8?: Utf8Decoder;
}

export class Package {
  readonly manifest: ManifestDocument;
  /** Every map's summary, in package order: a song-select screen needs nothing else. */
  readonly maps: MapEntry[];
  readonly verify: boolean;
  private readonly source: PackageSource;
  private readonly options: ReaderOptions;
  private readonly byId: Map<string, MapEntry>;
  private readonly sums: Map<string, string>;

  /** From an already parsed manifest (openPackage reads and parses it). */
  constructor(manifest: ManifestDocument, source: PackageSource, options: ReaderOptions = {}) {
    this.manifest = manifest;
    this.source = source;
    this.options = options;
    this.verify = options.verify ?? true;
    if (this.verify && !options.sha256) {
      throw new Error("verify is on but no sha256 function was given (or pass verify: false)");
    }
    this.maps = [...manifest.maps];
    this.byId = new Map(this.maps.map((m) => [m.id, m]));
    this.sums = new Map((manifest.files ?? []).map((f) => [f.file, f.sha256]));
  }

  /** The audio to play, relative to the manifest; null when the package carries none. */
  get audioFile(): string | null {
    return this.manifest.audio.file ?? null;
  }

  mapIds(): string[] {
    return this.maps.map((m) => m.id);
  }

  entry(mapId: string): MapEntry {
    const e = this.byId.get(mapId);
    if (!e) throw new BeatmapError("manifest.json", `no map ${JSON.stringify(mapId)}`);
    return e;
  }

  /** The map of a part and tier (and drum piece: "kick", ...; null for a part's own maps). */
  find(part: string, tier: string, piece: string | null = null): MapEntry {
    const e = this.maps.find(
      (m) => m.part === part && m.tier === tier && (m.piece ?? null) === piece,
    );
    if (!e) {
      const [p, pc, t] = [part, piece, tier].map((v) => JSON.stringify(v));
      throw new BeatmapError("manifest.json", `no map for part ${p}, piece ${pc}, tier ${t}`);
    }
    return e;
  }

  private async readBytes(rel: string): Promise<Uint8Array> {
    checkRelativePath(rel, "manifest.json");
    try {
      return await this.source.read(rel);
    } catch (e) {
      if (e instanceof BeatmapError) throw e; // the source's own refusal (a symbolic link)
      throw new BeatmapError(rel, `cannot be read (${(e as Error).message})`, { cause: e });
    }
  }

  /**
   * Format 1.2: checks the audio file's bytes against the manifest's sha256 (audio.sha256, or
   * its files[] entry) before it is played; returns its path, or null when the package
   * carries no audio. A source that streams large files may check the audio itself instead.
   */
  async verifyAudio(): Promise<string | null> {
    const rel = this.audioFile;
    if (rel === null) return null;
    const bytes = await this.readBytes(rel);
    const want = this.manifest.audio.sha256 || this.sums.get(rel);
    if (this.verify && want) await verifySha256(bytes, want, this.options.sha256!, rel);
    return rel;
  }

  /** A file's parsed JSON, its sha256 checked first when verify is on. */
  async readJson(rel: string, expected?: string): Promise<unknown> {
    const bytes = await this.readBytes(rel);
    const want = expected || this.sums.get(rel);
    if (this.verify && want) await verifySha256(bytes, want, this.options.sha256!, rel);
    return decodeJson(bytes, rel, this.options.utf8);
  }

  async loadMap(mapId: string): Promise<Beatmap> {
    const e = this.entry(mapId);
    return parseMap(await this.readJson(e.file, e.sha256), e.file);
  }

  /** 1.1: the parts several players can take at once (empty before 1.1). */
  get bandSlots(): BandSlot[] {
    return [...(this.manifest.band?.slots ?? [])];
  }

  /**
   * 1.1: what point of a sound a part's times mark (a part listed in timing.sync_per_part marks
   * its own, e.g. vocals at the vowel onset; every other part timing.sync_reference). For a
   * whole-song or lead note, ask for the note's own part (`note.part`).
   */
  syncPoint(part: string): SyncPoint {
    const row = (this.manifest.parts ?? []).find((p) => p.id === part);
    if (row?.sync) return { ...row.sync };
    return timingSync((this.manifest.timing ?? {}) as unknown as Obj, part) as unknown as SyncPoint;
  }

  /** 1.1: a part's pitch lines, or null when the package has none. */
  async loadPitch(part = "vocals"): Promise<PitchDocument | null> {
    const e = (this.manifest.pitch ?? []).find((p) => p.part === part);
    if (!e) return null;
    return parsePitch(await this.readJson(e.file, e.sha256), e.file);
  }

  /**
   * 1.1: load every map and check every derived-from link: it names another map of the
   * package holding exactly one note of that event, at the same time where both maps share a
   * time basis. Returns the number of links.
   */
  async checkLinks(): Promise<number> {
    const maps = new Map<string, Beatmap>();
    for (const id of this.mapIds()) maps.set(id, await this.loadMap(id));
    const byEvent = new Map<string, Map<unknown, Note[]>>();
    for (const [id, bm] of maps) {
      const m = new Map<unknown, Note[]>();
      for (const n of bm.notes) m.set(n.detail.event, [...(m.get(n.detail.event) ?? []), n]);
      byEvent.set(id, m);
    }
    let count = 0;
    for (const [id, bm] of maps) {
      for (const n of bm.notes) {
        const link = n.detail.from;
        if (!link) continue;
        const target = maps.get(link.map);
        need(
          target !== undefined && link.map !== id,
          id,
          `link to map ${JSON.stringify(link.map)}, not another map of the package`,
        );
        const found = byEvent.get(link.map)!.get(link.event) ?? [];
        need(
          found.length === 1,
          id,
          `link to event ${JSON.stringify(link.event)} of ${link.map}, which has ${found.length} notes of it`,
        );
        const same = (bm.doc.time_basis ?? null) === (target.doc.time_basis ?? null);
        need(
          !same || found[0]!.time_ms === n.time_ms,
          id,
          `link from ${n.time_ms} ms to a note at ${found[0]!.time_ms} ms`,
        );
        count++;
      }
    }
    return count;
  }

  async song(): Promise<SongDocument> {
    const rel = this.manifest.song_file ?? "song.json";
    return parseSong(await this.readJson(rel), rel);
  }

  /** Every file the manifest lists whose checksum does not match, or that cannot be read. */
  async verifyFiles(): Promise<string[]> {
    const sha256 = this.options.sha256;
    if (!sha256) throw new Error("verifyFiles needs options.sha256");
    const bad: string[] = [];
    for (const f of this.manifest.files ?? []) {
      try {
        await verifySha256(await this.readBytes(f.file), f.sha256, sha256, f.file);
      } catch (e) {
        if (!(e instanceof BeatmapError)) throw e;
        bad.push(f.file);
      }
    }
    return bad;
  }
}

/** Reads and checks manifest.json from a source. */
export async function openPackage(
  source: PackageSource,
  options: ReaderOptions = {},
): Promise<Package> {
  let bytes: Uint8Array;
  try {
    bytes = await source.read("manifest.json");
  } catch (e) {
    throw new BeatmapError("manifest.json", `cannot be read (${(e as Error).message})`, {
      cause: e,
    });
  }
  const manifest = parseManifest(decodeJson(bytes, "manifest.json", options.utf8));
  return new Package(manifest, source, options);
}
