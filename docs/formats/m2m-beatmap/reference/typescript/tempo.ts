/**
 * The exact tempo map of song.json: beats <-> samples <-> ms, as spec/FORMAT.md "Beat to
 * sample conversion" defines it (a port of TempoMap in spec/validate_chart.py).
 *
 * Beats are exact rationals with BigInt numerator and denominator, never floats. Anchors
 * (beat, sample) are linear between consecutive anchors and extrapolated beyond the first and
 * the last. A grid time is round-half-even of the exact sample; a time in ms is round-half-even
 * of sample * 1000 / sample_rate (the format's one rounding).
 *
 *     const tm = TempoMap.fromSong(await pkg.song());
 *     const sr = pkg.manifest.audio.sample_rate;
 *     tm.gridSample([8, 1, 3]);             // integer sample of beat 8 + 1/3
 *     tm.gridMs([8, 1, 3], sr);             // its time_ms, as the exporter writes it
 *     toNumber(tm.beatAtMs(clockMs, sr));   // the beat at a time of the audio clock
 *
 * A game does not need this file to play notes (every note carries time_ms); it is for
 * engines that work in beats, and to check a package's arithmetic.
 */

import { BeatmapError } from "./m2m-beatmap.ts";
import type { Beat, SongDocument } from "./m2m-beatmap.ts";

/** An exact rational: den > 0 and gcd(|num|, den) = 1, so equal values have equal fields. */
export interface Rational {
  readonly num: bigint;
  readonly den: bigint;
}

function gcd(a: bigint, b: bigint): bigint {
  if (a < 0n) a = -a;
  if (b < 0n) b = -b;
  while (b !== 0n) [a, b] = [b, a % b];
  return a;
}

/** num / den, reduced. Numbers must be integers (BigInt() throws otherwise). */
export function rational(num: bigint | number, den: bigint | number = 1n): Rational {
  let n = BigInt(num);
  let d = BigInt(den);
  if (d === 0n) throw new RangeError("rational with denominator 0");
  if (d < 0n) {
    n = -n;
    d = -d;
  }
  const g = gcd(n, d);
  return { num: n / g, den: d / g };
}

export function add(a: Rational, b: Rational): Rational {
  return rational(a.num * b.den + b.num * a.den, a.den * b.den);
}

export function sub(a: Rational, b: Rational): Rational {
  return rational(a.num * b.den - b.num * a.den, a.den * b.den);
}

export function mul(a: Rational, b: Rational): Rational {
  return rational(a.num * b.num, a.den * b.den);
}

export function div(a: Rational, b: Rational): Rational {
  return rational(a.num * b.den, a.den * b.num);
}

/** -1, 0 or 1. */
export function cmp(a: Rational, b: Rational): number {
  const d = a.num * b.den - b.num * a.den;
  return d < 0n ? -1 : d > 0n ? 1 : 0;
}

export function equals(a: Rational, b: Rational): boolean {
  return a.num === b.num && a.den === b.den;
}

/** The largest integer <= r. */
export function floor(r: Rational): bigint {
  const q = r.num / r.den; // truncates toward zero
  return r.num % r.den !== 0n && r.num < 0n ? q - 1n : q;
}

/** Nearest integer; halves go to the even neighbour (Python's round, the format's rule). */
export function roundHalfEven(r: Rational): bigint {
  const q = floor(r);
  const twice = 2n * (r.num - q * r.den); // 2 * fractional part, in units of 1/den
  if (twice < r.den) return q;
  if (twice > r.den) return q + 1n;
  return q % 2n === 0n ? q : q + 1n;
}

/** A float approximation, for display and scrolling only. */
export function toNumber(r: Rational): number {
  return Number(r.num) / Number(r.den);
}

/** [whole, numerator, denominator] -> exact value. */
export function beatToRational(beat: Beat): Rational {
  const [whole, num, den] = beat;
  return rational(BigInt(whole) * BigInt(den) + BigInt(num), den);
}

/** Exact value -> canonical [whole, numerator, denominator] (whole is the floor). */
export function rationalToBeat(r: Rational): Beat {
  const whole = floor(r);
  return [Number(whole), Number(r.num - whole * r.den), Number(r.den)];
}

export type BeatLike = Beat | Rational;

/** The exact value of a finite float (a double is a dyadic rational: no rounding). */
export function fromNumber(x: number): Rational {
  if (!Number.isFinite(x)) throw new RangeError(`${x} is not a finite number`);
  let den = 1n;
  while (!Number.isInteger(x)) {
    x *= 2; // exact in binary floating point
    den *= 2n;
  }
  return rational(BigInt(x), den);
}

function asRational(x: BeatLike | number): Rational {
  if (typeof x === "number") return fromNumber(x);
  return Array.isArray(x) ? beatToRational(x) : x;
}

/** time_ms of a sample: round half to even of sample * 1000 / sample_rate. */
export function msFromSample(sample: number | Rational, sampleRate: number): number {
  const s = asRational(sample);
  return Number(roundHalfEven(rational(s.num * 1000n, s.den * BigInt(sampleRate))));
}

interface Segment {
  b0: Rational;
  b1: Rational;
  s0: Rational;
  s1: Rational;
}

export class TempoMap {
  /** Anchor beats and samples, exact. */
  readonly beats: readonly Rational[];
  readonly samples: readonly Rational[];

  constructor(anchors: readonly { beat: Beat; sample: number }[]) {
    if (anchors.length < 2) throw new BeatmapError("tempo.anchors", "needs at least two anchors");
    this.beats = anchors.map((a) => beatToRational(a.beat));
    this.samples = anchors.map((a) => rational(a.sample));
    for (let i = 0; i < anchors.length - 1; i++) {
      const { b0, b1, s0, s1 } = this.segment(i);
      if (cmp(b0, b1) >= 0 || cmp(s0, s1) >= 0) {
        const where = `tempo.anchors[${i + 1}]`;
        throw new BeatmapError(where, "anchors must increase in beat and sample");
      }
    }
  }

  static fromSong(song: SongDocument): TempoMap {
    return new TempoMap(song.tempo.anchors);
  }

  /** Segment i: from anchor i to anchor i + 1 (0 <= i <= anchors - 2). */
  segment(i: number): Segment {
    if (!(Number.isInteger(i) && 0 <= i && i < this.beats.length - 1)) {
      throw new RangeError(`no tempo segment ${i}`);
    }
    const [b0, b1] = [this.beats[i]!, this.beats[i + 1]!];
    return { b0, b1, s0: this.samples[i]!, s1: this.samples[i + 1]! };
  }

  /** Segment i with b_i <= x < b_(i+1); segment 0 before b_0, the last one from b_n on. */
  private segmentFor(x: Rational, points: readonly Rational[]): Segment {
    const last = points.length - 2;
    let i = 0;
    while (i < last && cmp(x, points[i + 1]!) >= 0) i++;
    return this.segment(i);
  }

  /** s_i + (x - b_i) * (s_(i+1) - s_i) / (b_(i+1) - b_i), exactly. */
  sampleExact(beat: BeatLike): Rational {
    const x = asRational(beat);
    const { b0, b1, s0, s1 } = this.segmentFor(x, this.beats);
    return add(s0, mul(sub(x, b0), div(sub(s1, s0), sub(b1, b0))));
  }

  /** Integer sample of a grid position: round half to even of the exact sample. */
  gridSample(beat: BeatLike): number {
    return Number(roundHalfEven(this.sampleExact(beat)));
  }

  /** time_ms of a grid position, as the exporter writes it (from its grid sample). */
  gridMs(beat: BeatLike, sampleRate: number): number {
    return msFromSample(this.gridSample(beat), sampleRate);
  }

  /** Exact beat of a sample (integer or exact), through the same segments, chosen by sample. */
  beatExact(sample: number | Rational): Rational {
    const s = asRational(sample);
    const { b0, b1, s0, s1 } = this.segmentFor(s, this.samples);
    return add(b0, div(mul(sub(s, s0), sub(b1, b0)), sub(s1, s0)));
  }

  /** Exact beat at a time in ms (ms * sample_rate / 1000 samples); ms may be a float clock. */
  beatAtMs(ms: number | Rational, sampleRate: number): Rational {
    return this.beatExact(mul(asRational(ms), rational(sampleRate, 1000)));
  }

  /** Derived tempo of segment i, for display: 60 * sample_rate * beats / samples. */
  segmentBpm(i: number, sampleRate: number): number {
    const { b0, b1, s0, s1 } = this.segment(i);
    return toNumber(div(mul(rational(60 * sampleRate), sub(b1, b0)), sub(s1, s0)));
  }
}
