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
 * Compatibility (the format's policy): a reader of major version 1 reads every 1.y document
 * and ignores fields it does not know; it refuses another major version.
 *
 * Times are returned exactly as the package wrote them: the reader never rounds, moves,
 * drops or adds a note. A time that is not an integer is refused, not truncated.
 */

export const FORMAT = "m2m-beatmap";
export const READER_MAJOR = 1;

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
}

export interface PartEntry {
  id: string;
  tiers?: string[];
  pieces?: string[];
  timing_p95_ms?: number;
  timing_measured?: boolean;
  /** Advisory +- windows per judgement: perfect, great, good, miss. */
  hit_windows_ms?: Record<string, number>;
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
  /** Count per playability check that fired. */
  checks?: Record<string, number>;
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
  const version = String(doc.format_version ?? "");
  const major = version.split(".")[0] ?? "";
  need(/^[0-9]+$/.test(major), where, `bad format_version ${JSON.stringify(version)}`);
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

/** One note: its core fields checked, every other field kept in `detail`. */
export function parseNote(raw: unknown, where = "note"): Note {
  need(isObject(raw), where, "a note must be an object");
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
  const notes = doc.notes.map((n, i) => parseNote(n, `${where} notes[${i}]`));
  for (const n of notes) {
    need(0 <= n.lane && n.lane < count, where, `lane ${n.lane} outside 0..${count - 1}`);
  }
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
  const files = doc.files ?? [];
  need(Array.isArray(files), where, "'files' must be an array");
  files.forEach((f: unknown, i) => {
    need(
      isObject(f) && typeof f.file === "string" && typeof f.sha256 === "string",
      where,
      `files[${i}] needs a string 'file' and 'sha256'`,
    );
  });
  return doc as unknown as ManifestDocument;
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
  const td = new TD("utf-8", { fatal: true }) as { decode(b: Uint8Array): string };
  return (b) => td.decode(b);
}

/** JSON from UTF-8 bytes. */
export function decodeJson(bytes: Uint8Array, where: string, utf8?: Utf8Decoder): unknown {
  const decode = utf8 ?? defaultUtf8();
  if (!decode) throw new Error("no TextDecoder in this engine: pass options.utf8");
  let text: string;
  try {
    text = decode(bytes);
  } catch (e) {
    throw new BeatmapError(where, "not UTF-8", { cause: e });
  }
  try {
    return JSON.parse(text);
  } catch (e) {
    throw new BeatmapError(where, `not JSON (${(e as Error).message})`, { cause: e });
  }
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
      throw new BeatmapError(rel, `cannot be read (${(e as Error).message})`, { cause: e });
    }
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
