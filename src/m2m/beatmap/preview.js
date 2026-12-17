/* m2m beatmap preview: the script of preview.html (src/m2m/beatmap/preview.py).
 *
 * One page per package, opened from disk. It reads the data block the exporter embedded
 * (manifest, song.json, every map's notes as compact rows) and only displays and sounds the
 * package's times: it never moves or invents a note.
 *
 * Two clocks (the page says which one is in use):
 * - "element": the package's audio file through an <audio> element (works from file://).
 *   Clicks are Web Audio, scheduled from the element's reported position: a second clock with
 *   its own output latency, so clicks are approximate (tens of ms).
 * - "buffer": the audio file decoded into Web Audio (picked by the user, dropped on the page,
 *   or fetched when the page is served over http). Music and clicks are scheduled on one
 *   Web Audio clock at sample frames: each click within a frame of its note's sample.
 * - "silent": no audio; the Web Audio clock alone (clicks exact, no music).
 *
 * The first part ("core") is pure and runs under node for the tests.
 */
"use strict";

const core = (function () {
  // Note rows: [time_ms, lane, flags, end_time_ms, sample, end_sample, event, merged].
  const T = 0, LANE = 1, FLAGS = 2, END_T = 3, S = 4, ES = 5, EV = 6, MG = 7;
  const HOLD = 1, ACCENT = 2;

  function lowerBound(a, x) {
    let lo = 0, hi = a.length;
    while (lo < hi) {
      const m = (lo + hi) >>> 1;
      if (a[m] < x) lo = m + 1; else hi = m;
    }
    return lo;
  }

  // The sample nearest an integer-ms time: round half to even of ms * sr / 1000
  // (m2m.beatmap.audition.ms_to_sample).
  function msToSample(ms, sr) {
    const num = ms * sr;
    const q = Math.floor(num / 1000);
    const r = num - q * 1000;
    if (2 * r > 1000) return q + 1;
    if (2 * r < 1000) return q;
    return q % 2 === 0 ? q : q + 1;
  }

  // A map's rows as sorted typed arrays: start and end in samples (exact where the map has
  // them) and seconds.
  function prepareMap(m, sr) {
    const rows = m.notes.slice();
    const key = (r) => (r[S] != null ? r[S] : msToSample(r[T], sr));
    rows.sort((a, b) => key(a) - key(b) || a[LANE] - b[LANE]);
    const n = rows.length;
    const sStart = new Float64Array(n), sEnd = new Float64Array(n);
    const start = new Float64Array(n), end = new Float64Array(n);
    let maxHold = 0;
    for (let i = 0; i < n; i++) {
      const r = rows[i];
      sStart[i] = key(r);
      start[i] = sStart[i] / sr;
      if (r[FLAGS] & HOLD) {
        sEnd[i] = r[ES] != null ? r[ES] : msToSample(r[END_T], sr);
        end[i] = sEnd[i] / sr;
        maxHold = Math.max(maxHold, end[i] - start[i]);
      } else {
        sEnd[i] = -1;
        end[i] = NaN;
      }
    }
    return { id: m.id, map: m, rows, n, sStart, sEnd, start, end, maxHold, sr };
  }

  // The context frame at which a sample of the song sounds, when the music buffer started at
  // context frame startFrame from song sample offFrames (same rate: integer arithmetic).
  function frameOf(sample, startFrame, offFrames) {
    return startFrame + sample - offFrames;
  }

  // The sounds of m2m.audition: click, hold tone, release tick (same formulas).
  function clickSamples(sr, accent) {
    const n = Math.floor(0.025 * sr);
    const f = accent ? 2400 : 1600;
    const rampN = Math.max(1, Math.floor(0.0003 * sr));
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const t = i / sr;
      out[i] = Math.sin(2 * Math.PI * f * t) * Math.exp(-t / 0.005) * Math.min(1, i / rampN);
    }
    return out;
  }

  function holdSamples(sr, n, hz) {
    const out = new Float32Array(Math.max(0, n));
    const a = Math.min(n, Math.floor(0.010 * sr));
    const r = Math.min(n, Math.floor(0.040 * sr));
    for (let i = 0; i < n; i++) {
      const t = i / sr;
      const tone = Math.sin(2 * Math.PI * hz * t) + 0.3 * Math.sin(4 * Math.PI * hz * t);
      let env = i < a ? i / a : 1;
      const j = i - (n - r);
      if (j >= 0) env = Math.min(env, r > 1 ? 1 - j / (r - 1) : 1);
      out[i] = (tone * env) / 1.3;
    }
    return out;
  }

  function releaseSamples(sr, hz) {
    const n = Math.floor(0.020 * sr);
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const t = i / sr;
      out[i] = 0.5 * Math.sin(2 * Math.PI * hz * t) * Math.exp(-t / 0.004);
    }
    return out;
  }

  // Decoded float channels back to interleaved 16-bit PCM. Decoders map int16 k to k/32768
  // (most) or, for k > 0, k/32767 (Chromium's integer conversion): posScale picks which.
  function pcmInt16(channels, n, posScale) {
    const ch = channels.length;
    const out = new Int16Array(n * ch);
    for (let c = 0; c < ch; c++) {
      const d = channels[c];
      for (let i = 0, j = c; i < n; i++, j += ch) {
        const v = d[i];
        let k = Math.round(v < 0 ? v * 32768 : v * posScale);
        if (k > 32767) k = 32767; else if (k < -32768) k = -32768;
        out[j] = k;
      }
    }
    return out;
  }

  function littleEndianBytes(pcm) {
    if (new Uint8Array(new Uint16Array([1]).buffer)[0] === 1) {
      return new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength);
    }
    const out = new Uint8Array(pcm.length * 2);
    const dv = new DataView(out.buffer);
    for (let i = 0; i < pcm.length; i++) dv.setInt16(2 * i, pcm[i], true);
    return out;
  }

  async function sha256Hex(bytes) {
    const h = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
  }

  // pcm_sha256 of decoded channels: {ok, scale} under either int16 -> float convention.
  async function verifyPcm(channels, n, expected) {
    for (const scale of [32768, 32767]) {
      const h = await sha256Hex(littleEndianBytes(pcmInt16(channels, n, scale)));
      if (h === expected) return { ok: true, scale };
    }
    return { ok: false, scale: null };
  }

  function fmtTime(sec) {
    const neg = sec < 0;
    let ms = Math.round(Math.abs(sec) * 1000);
    const m = Math.floor(ms / 60000);
    ms -= m * 60000;
    const s = Math.floor(ms / 1000);
    ms -= s * 1000;
    return (neg ? "-" : "") + m + ":" + String(s).padStart(2, "0") + "." + String(ms).padStart(3, "0");
  }

  function beatLabel(b) {
    if (!b) return "";
    const [w, n, d] = b;
    return n ? w + " " + n + "/" + d : String(w);
  }

  return {
    T, LANE, FLAGS, END_T, S, ES, EV, MG, HOLD, ACCENT,
    lowerBound, msToSample, prepareMap, frameOf, clickSamples, holdSamples, releaseSamples,
    pcmInt16, littleEndianBytes, sha256Hex, verifyPcm, fmtTime, beatLabel,
  };
})();

if (typeof module === "object" && module.exports) module.exports = core;

if (typeof document !== "undefined") (function () {
  const C = core;
  const D = JSON.parse(document.getElementById("m2m-data").textContent);
  const M = D.manifest, SONG = D.song || {}, PAGE = D.page;
  const SR = M.audio.sample_rate, NFRAMES = M.audio.num_samples, DUR = NFRAMES / SR;
  const HOLD_HZ = 660, RELEASE_HZ = 900;
  const CLICK_DB = -6, HOLD_DB = -20; // m2m.audition defaults
  const $ = (id) => document.getElementById(id);
  const db = (x) => Math.pow(10, x / 20);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");

  // ---- data -------------------------------------------------------------------------- //
  const mapData = new Map(D.maps.map((m) => [m.id, m]));
  const entries = M.maps.filter((e) => mapData.has(e.id));
  const entryById = new Map(entries.map((e) => [e.id, e]));
  const evCols = D.events.columns;
  const evRows = D.events.rows;
  const evField = (idx, name) => (idx >= 0 ? evRows[idx][evCols.indexOf(name)] : null);
  const beats = SONG.beats || [];
  const beatSec = Float64Array.from(beats, (b) => (b.sample != null ? b.sample : C.msToSample(b.time_ms, SR)) / SR);
  const sections = (SONG.sections || []).map((s) => ({
    ...s,
    a: (s.start_sample != null ? s.start_sample : C.msToSample(s.start_ms, SR)) / SR,
    z: (s.end_sample != null ? s.end_sample : C.msToSample(s.end_ms, SR)) / SR,
  }));
  const points = (SONG.timing_points || []).map((p) => ({ ...p, t: (p.sample != null ? p.sample : C.msToSample(p.time_ms, SR)) / SR }));
  const prepared = new Map();
  function prep(id) {
    if (!prepared.has(id)) prepared.set(id, C.prepareMap(mapData.get(id), SR));
    return prepared.get(id);
  }
  let cur = null; // the prepared map on screen

  // ---- colours ----------------------------------------------------------------------- //
  const PIECE_COL = { kick: "#ff8a3d", snare: "#ff4d6d", hihat: "#ffd23f", ride: "#c9e66b", tom: "#3ddc97", cymbal: "#4dabff", other: "#b48cff" };
  const PART_COL = { drums: "#ff8a3d", bass: "#4dabff", guitar: "#3ddc97", piano: "#ffd23f", vocals: "#ff4d6d", other: "#b48cff", lead: "#ff7ad9", full: "#e8e8f0" };
  const LANE_COL = ["#4dabff", "#3ddc97", "#ffd23f", "#ff8a3d", "#ff4d6d", "#b48cff", "#ff7ad9", "#7ee8fa"];
  function laneName(i) {
    const names = cur.map.lanes.names;
    return names && i < names.length ? names[i] : null;
  }
  function noteColour(i) {
    const r = cur.rows[i];
    const name = laneName(r[C.LANE]);
    if (name && PIECE_COL[name]) return PIECE_COL[name];
    const e = entryById.get(cur.id);
    if (e.part === "full") {
      const piece = evField(r[C.EV], "piece");
      if (piece && PIECE_COL[piece]) return PIECE_COL[piece];
      const part = evField(r[C.EV], "part");
      if (part && PART_COL[part]) return PART_COL[part];
      return PART_COL.full;
    }
    if (cur.map.lanes.count === 1 && PART_COL[e.part]) return PART_COL[e.part];
    return LANE_COL[r[C.LANE] % LANE_COL.length];
  }

  // ---- header and sync panel ------------------------------------------------------- //
  const song = M.song || {};
  $("title").textContent = song.title || "untitled";
  $("songmeta").textContent = [
    song.artist,
    C.fmtTime(DUR),
    SR + " Hz",
    M.format + " " + M.format_version,
    M.maps.length + " maps",
  ].filter(Boolean).join(" · ");
  $("dur").textContent = C.fmtTime(DUR);

  const P = {
    mode: "silent", playing: false, pos: 0, ctx: null, buffer: null, src: null,
    startCtx: 0, startFrame: 0, offFrames: 0, offSec: 0, el: $("audio"), anchor: null,
    sched: new Set(), schedT: 0, check: null, clicksTouched: false, bufs: null,
  };

  function setSync(kind, html) {
    const badge = $("syncbadge");
    badge.className = "badge " + kind;
    badge.textContent = { exact: "sync: sample-accurate", approx: "sync: approximate", none: "no audio", busy: "decoding…", bad: "sync: not verified" }[kind] || kind;
    $("syncinfo").innerHTML = html;
  }
  const LOAD_HINT =
    "<p>For sample-accurate clicks, load the audio file into Web Audio: <b>Load audio file…</b> " +
    "below, or drop it on this page. A page opened from disk may not read the files beside it; " +
    "served over http (for example <code>python -m http.server</code> in the package folder) " +
    "it loads " + (PAGE.audio_href ? "<code>" + esc(PAGE.audio_href) + "</code>" : "it") + " by itself.</p>";
  function describeMode() {
    if (P.mode === "buffer") {
      const k = P.check;
      let html = "<p>Music: <code>" + esc(k.name) + "</code> decoded into Web Audio (" + k.rate + " Hz, " +
        k.frames.toLocaleString("en") + " frames, " + k.channels + " ch).</p>";
      let kind = "exact";
      if (k.resampled) {
        kind = "bad";
        html += "<p class='warn'>The browser would not run Web Audio at " + SR + " Hz and resampled the audio to " +
          k.rate + " Hz. Music and clicks still share one clock, but the decoded samples could not be " +
          "checked against the manifest.</p>";
      } else if (k.hash === "ok") {
        html += "<p class='ok'>Decoded PCM matches <code>audio.pcm_sha256</code>: this is the package's timebase, sample for sample.</p>";
      } else if (k.hash === "mismatch") {
        kind = "bad";
        html += "<p class='warn'>The frame count matches the manifest but the decoded PCM does not match " +
          "<code>audio.pcm_sha256</code> (another file, or a decoder that alters samples). Timing is not verified.</p>";
      } else {
        kind = "bad";
        html += "<p class='warn'>The frame count matches; the PCM hash could not be computed here (no <code>crypto.subtle</code>).</p>";
      }
      html += "<p>Music and note clicks are scheduled on the same Web Audio clock, each click at its " +
        "note's sample frame: within one frame (" + (1000 / k.rate).toFixed(3) + " ms) of the music, " +
        "by construction. Device output latency delays both alike. The highway is drawn at screen " +
        "refresh from the audio output clock: within about a frame (17 ms at 60 Hz). Judge timing by ear.</p>";
      setSync(kind, html);
    } else if (P.mode === "element") {
      setSync("approx",
        "<p>Music: <code>" + esc(PAGE.audio_href) + "</code> through the browser's audio element.</p>" +
        "<p class='warn'>Note clicks are Web Audio, scheduled from the element's reported position: two " +
        "clocks with different output latencies, and a position the browser updates coarsely. Expect " +
        "clicks off by up to a few tens of ms, with jitter. Use this mode to see and hear which notes " +
        "a map plays, not to judge their timing.</p>" + LOAD_HINT);
    } else {
      setSync("none",
        "<p>" + (PAGE.audio_href ? "The audio element could not play <code>" + esc(PAGE.audio_href) + "</code>." :
          "This package has no audio (exported with <code>--audio none</code>).") +
        " Playback runs on the Web Audio clock alone: clicks without music.</p>" +
        "<p>Load audio whose decoded samples match <code>audio.pcm_sha256</code> (" +
        esc(M.audio.pcm_sha256.slice(0, 12)) + "…) to hear the music: <b>Load audio file…</b> below, or drop it here.</p>");
    }
  }

  // ---- audio ------------------------------------------------------------------------- //
  function ensureCtx() {
    if (P.ctx) return P.ctx;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    try {
      P.ctx = new AC({ sampleRate: SR, latencyHint: "interactive" });
    } catch (e) {
      P.ctx = new AC();
    }
    const c = P.ctx;
    P.music = c.createGain();
    P.clickBus = c.createGain();
    P.holdBus = c.createGain();
    P.music.connect(c.destination);
    P.clickBus.connect(c.destination);
    P.holdBus.connect(c.destination);
    const mk = (data) => {
      const b = c.createBuffer(1, Math.max(1, data.length), c.sampleRate);
      b.getChannelData(0).set(data);
      return b;
    };
    P.bufs = {
      click: mk(C.clickSamples(c.sampleRate, false)),
      accent: mk(C.clickSamples(c.sampleRate, true)),
      release: mk(C.releaseSamples(c.sampleRate, RELEASE_HZ)),
      mk,
    };
    applyVolumes();
    return c;
  }
  function applyVolumes() {
    const music = db(+$("musicvol").value), clicks = +$("clickvol").value;
    if (P.el) P.el.volume = Math.min(1, music);
    if (!P.ctx) return;
    P.music.gain.value = music;
    P.clickBus.gain.value = db(CLICK_DB + clicks);
    P.holdBus.gain.value = db(HOLD_DB + clicks);
  }

  function ctxOutTime() {
    const c = P.ctx;
    if (c.getOutputTimestamp) {
      const ts = c.getOutputTimestamp();
      if (ts && ts.contextTime > 0 && ts.performanceTime > 0) {
        return ts.contextTime + (performance.now() - ts.performanceTime) / 1000;
      }
    }
    return c.currentTime - (c.outputLatency || c.baseLatency || 0);
  }
  function elementNow() {
    const el = P.el, ct = el.currentTime, p = performance.now();
    if (!P.anchor || el.paused || el.seeking) {
      P.anchor = { m: ct, p, last: ct };
      return ct;
    }
    const pred = P.anchor.m + (p - P.anchor.p) / 1000;
    if (ct !== P.anchor.last) {
      P.anchor.last = ct;
      const err = ct - pred;
      if (Math.abs(err) > 0.05) {
        P.anchor = { m: ct, p, last: ct };
        return ct;
      }
      P.anchor.m += err * 0.1; // slew toward the element's clock
    }
    return P.anchor.m + (p - P.anchor.p) / 1000;
  }
  // The song time now audible (display).
  function songNow() {
    if (!P.playing) return P.pos;
    if (P.mode === "element") return elementNow();
    return Math.min(DUR, Math.max(P.offSec, P.offSec + (ctxOutTime() - P.startCtx)));
  }
  // The song time the context is rendering now (scheduling; ahead of songNow by the latency).
  function songSched() {
    if (P.mode === "element") return elementNow();
    return P.offSec + (P.ctx.currentTime - P.startCtx);
  }
  // Context time at which song sample s sounds.
  function whenOf(s) {
    const c = P.ctx;
    if (P.mode === "element") return c.currentTime + (s / SR - elementNow());
    if (c.sampleRate === SR) return C.frameOf(s, P.startFrame, P.offFrames) / SR;
    return P.startCtx + (s / SR - P.offSec);
  }

  function startNode(node, bus, when, offset) {
    const c = P.ctx;
    node.connect(bus);
    P.sched.add(node);
    node.onended = () => {
      P.sched.delete(node);
      node.disconnect();
    };
    node.start(Math.max(when, c.currentTime), offset || 0);
  }
  function stopScheduled() {
    for (const n of P.sched) {
      try {
        n.stop();
      } catch (e) { /* not started */ }
      n.disconnect();
    }
    P.sched.clear();
  }
  // Note i's click, and its hold tone and release tick. `into` (song samples) > 0 resumes a
  // hold already sounding: its tone from that far in, no click.
  function scheduleNote(i, into) {
    const c = P.ctx, r = cur.rows[i];
    const when = whenOf(cur.sStart[i]);
    if (!(into > 0)) {
      if (when < c.currentTime - 0.005) return; // too late to sound in time
      const b = c.createBufferSource();
      b.buffer = r[C.FLAGS] & C.ACCENT ? P.bufs.accent : P.bufs.click;
      startNode(b, P.clickBus, when);
    }
    if (!(r[C.FLAGS] & C.HOLD) || !$("holds").checked) return;
    const s = cur.sStart[i], e = Math.min(cur.sEnd[i], NFRAMES);
    if (!(s >= 0 && s < e)) return;
    const frames = c.sampleRate === SR ? e - s : Math.round(((e - s) / SR) * c.sampleRate);
    const h = c.createBufferSource();
    h.buffer = P.bufs.mk(C.holdSamples(c.sampleRate, frames, HOLD_HZ));
    const skip = into > 0 ? into : 0;
    startNode(h, P.holdBus, whenOf(s + skip), skip / SR);
    if (cur.sEnd[i] < NFRAMES) {
      const t = c.createBufferSource();
      t.buffer = P.bufs.release;
      startNode(t, P.clickBus, whenOf(cur.sEnd[i]));
    }
  }
  function resetSchedule(pos) {
    stopScheduled();
    P.schedT = pos;
    if (!P.playing || !P.ctx || !$("clicks").checked || !cur) return;
    // Holds already sounding at pos: their tone from pos on.
    const at = P.mode === "element" ? Math.round(pos * SR) : P.ctx.sampleRate === SR ? P.offFrames : Math.round(P.offSec * SR);
    const i0 = C.lowerBound(cur.start, pos - cur.maxHold - 1e-9), i1 = C.lowerBound(cur.start, pos);
    for (let i = i0; i < i1; i++) if (cur.sEnd[i] > at && cur.sStart[i] < at) scheduleNote(i, at - cur.sStart[i]);
  }
  function tick() {
    if (!P.playing || !P.ctx || !cur) return;
    const ahead = document.hidden ? 1.5 : 0.2;
    const to = Math.min(DUR + 1, songSched() + ahead);
    if (to <= P.schedT) return;
    const from = P.schedT;
    P.schedT = to;
    if (!$("clicks").checked) return;
    const i0 = C.lowerBound(cur.start, from), i1 = C.lowerBound(cur.start, to);
    for (let i = i0; i < i1; i++) scheduleNote(i, 0);
  }

  async function play() {
    if (P.playing) return;
    const c = ensureCtx();
    if (c && c.state !== "running") {
      try {
        await c.resume();
      } catch (e) { /* stays suspended: no clicks */ }
    }
    if (P.pos >= DUR - 0.005) P.pos = 0;
    if (P.mode === "element") {
      P.el.currentTime = P.pos;
      try {
        await P.el.play();
      } catch (e) {
        toElementError();
        return;
      }
      P.anchor = null;
      P.playing = true;
    } else {
      if (!c) {
        setSync("none", "<p class='warn'>This browser has no Web Audio: nothing can play.</p>");
        return;
      }
      const rate = c.sampleRate;
      P.startFrame = Math.ceil((c.currentTime + 0.1) * rate);
      P.startCtx = P.startFrame / rate;
      P.offFrames = Math.round(P.pos * (rate === SR ? SR : rate));
      P.offSec = rate === SR ? P.offFrames / SR : P.pos;
      if (P.mode === "buffer") {
        const src = c.createBufferSource();
        src.buffer = P.buffer;
        src.connect(P.music);
        src.onended = () => {
          if (P.src === src && P.playing) {
            P.src = null;
            pause(DUR);
          }
        };
        src.start(P.startCtx, P.offFrames / rate);
        P.src = src;
      }
      P.playing = true;
    }
    resetSchedule(P.pos);
    $("play").textContent = "❚❚";
  }
  function pause(at) {
    if (!P.playing) return;
    P.pos = at != null ? at : Math.min(DUR, P.mode === "element" ? P.el.currentTime : songNow());
    P.playing = false;
    if (P.mode === "element") P.el.pause();
    if (P.src) {
      const s = P.src;
      P.src = null;
      try {
        s.stop();
      } catch (e) { /* ended */ }
      s.disconnect();
    }
    stopScheduled();
    $("play").textContent = "▶";
  }
  function seek(t) {
    const was = P.playing;
    if (was) pause();
    P.pos = Math.min(DUR, Math.max(0, t));
    if (P.mode === "element") P.el.currentTime = P.pos;
    if (was) play();
  }
  function toggle() {
    if (P.playing) pause(); else play();
  }
  function toElementError() {
    if (P.mode !== "element") return;
    pause();
    P.mode = "silent";
    describeMode();
  }

  async function loadAudio(arrayBuf, name) {
    const c = ensureCtx();
    if (!c) {
      setSync("none", "<p class='warn'>This browser has no Web Audio.</p>");
      return;
    }
    setSync("busy", "<p>Decoding <code>" + esc(name) + "</code>…</p>");
    let buf;
    try {
      buf = await new Promise((res, rej) => c.decodeAudioData(arrayBuf, res, rej));
    } catch (e) {
      describeMode();
      $("loadmsg").textContent = "Could not decode " + name + " (" + (e && e.message ? e.message : e) + ").";
      return;
    }
    const k = { name, rate: buf.sampleRate, frames: buf.length, channels: buf.numberOfChannels, resampled: buf.sampleRate !== SR, hash: null };
    if (!k.resampled && buf.length !== NFRAMES) {
      describeMode();
      $("loadmsg").textContent = name + ": " + buf.length + " frames, the manifest says " + NFRAMES +
        ". Not used: its times would not be the package's.";
      return;
    }
    if (k.resampled && Math.abs(buf.length / buf.sampleRate - DUR) > 2 / buf.sampleRate) {
      describeMode();
      $("loadmsg").textContent = name + ": " + (buf.length / buf.sampleRate).toFixed(4) + " s long, the package " +
        DUR.toFixed(4) + " s. Not used.";
      return;
    }
    if (!k.resampled) {
      if (typeof crypto !== "undefined" && crypto.subtle) {
        const chans = [];
        for (let i = 0; i < buf.numberOfChannels; i++) chans.push(buf.getChannelData(i));
        try {
          k.hash = (await C.verifyPcm(chans, buf.length, M.audio.pcm_sha256)).ok ? "ok" : "mismatch";
        } catch (e) {
          k.hash = null;
        }
      }
    }
    const was = P.playing, pos = songNow();
    pause();
    if (P.mode === "element") P.el.removeAttribute("src");
    P.mode = "buffer";
    P.buffer = buf;
    P.check = k;
    P.pos = pos;
    $("loadmsg").textContent = "";
    if (!P.clicksTouched) $("clicks").checked = true;
    describeMode();
    if (was) play();
  }
  function loadFile(file) {
    if (!file) return;
    file.arrayBuffer().then((ab) => loadAudio(ab, file.name));
  }

  // ---- map picker and info --------------------------------------------------------- //
  function tierOrder() {
    const seen = [];
    for (const e of [...entries].sort((a, b) => a.difficulty_index - b.difficulty_index)) {
      if (!seen.includes(e.tier)) seen.push(e.tier);
    }
    return seen;
  }
  function buildPicker() {
    const tiers = tierOrder();
    const rows = [];
    for (const part of M.parts) {
      rows.push([part.id, null]);
      for (const piece of part.pieces || []) rows.push([part.id, piece]);
    }
    let html = "<table class='picker'><thead><tr><th></th>" + tiers.map((t) => "<th>" + esc(t) + "</th>").join("") + "</tr></thead><tbody>";
    for (const [part, piece] of rows) {
      html += "<tr><th class='" + (piece ? "piece" : "part") + "'>" + esc(piece ? piece : part) + "</th>";
      for (const t of tiers) {
        const e = entries.find((x) => x.part === part && (x.piece || null) === piece && x.tier === t);
        if (!e) {
          html += "<td></td>";
          continue;
        }
        const checks = mapData.get(e.id).checks || [];
        const badges = checks.map((k) => "<i class='sev-" + esc(k.severity) + "' title='" + esc(k.check + ": " + k.count) + "'>" +
          (k.severity === "info" ? "i" : "!") + "</i>").join("");
        const title = e.id + ": " + e.notes + " notes, " + e.holds + " holds, " + e.nps + " nps (peak " + e.peak_nps + ")" +
          (checks.length ? "; " + checks.map((k) => k.check + " " + k.count).join(", ") : "");
        html += "<td><button data-map='" + esc(e.id) + "' title='" + esc(title) + "'><b>" + esc(e.notes) + "</b> <span>" +
          Number(e.nps).toFixed(1) + "/s</span>" + badges + "</button></td>";
      }
      html += "</tr>";
    }
    $("picker").innerHTML = html + "</tbody></table>";
    for (const b of $("picker").querySelectorAll("button[data-map]")) {
      b.addEventListener("click", () => selectMap(b.dataset.map));
    }
  }
  function dl(pairs) {
    return pairs.filter((p) => p[1] !== null && p[1] !== undefined && p[1] !== "")
      .map(([k, v]) => "<dt>" + esc(k) + "</dt><dd>" + v + "</dd>").join("");
  }
  function mapLink(id) {
    return "<a href='#" + esc(id) + "' data-map='" + esc(id) + "'>" + esc(id) + "</a>";
  }
  function showInfo() {
    const e = entryById.get(cur.id), m = cur.map, st = m.stats || {};
    const part = M.parts.find((p) => p.id === e.part) || {};
    const lanes = m.lanes || {};
    const hw = part.hit_windows_ms;
    $("mapid").textContent = e.id;
    $("mapinfo").innerHTML = dl([
      ["tier", esc(e.tier) + " (level " + esc(e.level) + ", index " + esc(e.difficulty_index) + ")"],
      ["time basis", esc(e.time_basis)],
      ["lanes", esc(lanes.count) + " · " + esc(lanes.scheme || "") + (lanes.names ? " · " + esc(lanes.names.join(", ")) : "")],
      ["notes", esc(st.notes) + " (" + esc(st.taps) + " taps, " + esc(st.holds) + " holds, " + esc(st.chords) + " chords)"],
      ["density", esc(st.nps) + " nps, peak " + esc(st.peak_nps)],
      ["min lane gap", st.min_lane_gap_ms != null ? esc(st.min_lane_gap_ms) + " ms" : null],
      ["span", st.first_ms != null ? C.fmtTime(st.first_ms / 1000) + " – " + C.fmtTime(st.last_ms / 1000) : null],
      ["subset of", e.subset_of ? mapLink(e.subset_of) : "—"],
      ["same notes as", e.same_as ? mapLink(e.same_as) : null],
      ["source", esc((m.source || {}).chart || "") + " · " + esc((m.source || {}).selector || "") +
        ((m.source || {}).filter ? " · filter " + esc(JSON.stringify(m.source.filter)) : "")],
      ["hit windows", hw ? Object.entries(hw).map(([k, v]) => esc(k) + " ±" + esc(v)).join(", ") + " ms (advisory)" : null],
    ]);
    for (const a of $("mapinfo").querySelectorAll("a[data-map]")) {
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        selectMap(a.dataset.map);
      });
    }
    const checks = m.checks || [];
    $("checks").innerHTML = checks.length ? checks.map((k) =>
      "<div class='check sev-" + esc(k.severity) + "'><b>" + esc(k.check) + "</b> ×" + esc(k.count) +
      " <span class='muted'>" + esc(k.detail) + "</span><div>" +
      (k.examples || []).map((x) => "<button class='chip' data-t='" + esc(x.time_ms) + "'>" + C.fmtTime(x.time_ms / 1000) +
        (x.lane != null && lanes.count > 1 ? " · lane " + esc(x.lane) : "") + "</button>").join("") + "</div></div>").join("")
      : "<p class='muted'>No playability checks fired.</p>";
    for (const b of $("checks").querySelectorAll("button[data-t]")) {
      b.addEventListener("click", () => seek(+b.dataset.t / 1000 - 1.5));
    }
    for (const b of $("picker").querySelectorAll("button[data-map]")) {
      b.classList.toggle("sel", b.dataset.map === cur.id);
    }
  }
  function selectMap(id) {
    if (!mapData.has(id)) return;
    cur = prep(id);
    showInfo();
    overviewDirty = true;
    if (P.playing) resetSchedule(songSched());
    if (location.hash.slice(1) !== id) {
      try {
        history.replaceState(null, "", "#" + id);
      } catch (e) { /* file:// may refuse */ }
    }
  }
  function stepTier(d) {
    const e = entryById.get(cur.id);
    const same = entries.filter((x) => x.part === e.part && (x.piece || null) === (e.piece || null))
      .sort((a, b) => a.difficulty_index - b.difficulty_index);
    const k = same.findIndex((x) => x.id === e.id) + d;
    if (k >= 0 && k < same.length) selectMap(same[k].id);
  }

  // ---- drawing ----------------------------------------------------------------------- //
  const stage = $("stage"), ov = $("overview");
  let layout = null, hover = null, overviewDirty = true, ovStatic = null, ovHover = null;
  function fit(cv) {
    const r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(r.width * dpr)), h = Math.max(1, Math.round(r.height * dpr));
    if (cv.width !== w || cv.height !== h) {
      cv.width = w;
      cv.height = h;
      if (cv === ov) overviewDirty = true;
    }
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { g, W: r.width, H: r.height };
  }
  function roundRect(g, x, y, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  }
  function sectionAt(t) {
    for (const s of sections) if (t >= s.a && t < s.z) return s;
    return null;
  }
  function drawStage(t) {
    const { g, W, H } = fit(stage);
    g.fillStyle = "#0b0d13";
    g.fillRect(0, 0, W, H);
    if (!cur) return;
    const L = cur.map.lanes.count || 1;
    const gut = 84;
    const lw = Math.max(28, Math.min(120, (W - gut - 16) / L));
    const x0 = gut + Math.max(0, (W - gut - 16 - lw * L) / 2);
    const hitY = H - 48;
    const pps = +$("zoom").value;
    const y = (s) => hitY - (s - t) * pps;
    const tTop = t + hitY / pps, tBot = t - (H - hitY) / pps;
    layout = { L, lw, x0, hitY, pps, t };
    // lanes
    for (let l = 0; l < L; l++) {
      g.fillStyle = l % 2 ? "#12151e" : "#151924";
      g.fillRect(x0 + l * lw, 0, lw, H);
    }
    // sections
    g.font = "11px system-ui, sans-serif";
    for (const s of sections) {
      if (s.z < tBot || s.a > tTop) continue;
      const ys = y(s.a);
      g.fillStyle = "rgba(160,170,255,0.55)";
      g.fillRect(4, ys - 1, x0 + lw * L - 4, 2);
      g.fillStyle = "#c9cdff";
      g.fillText((s.label || s.id) + (s.repeat_cluster ? " " + s.repeat_cluster : ""), 6, ys - 5);
    }
    // beat and bar lines
    let k = C.lowerBound(beatSec, tBot);
    for (; k < beats.length && beatSec[k] <= tTop; k++) {
      const yy = Math.round(y(beatSec[k])) + 0.5;
      const down = beats[k].beat_in_bar === 0;
      g.strokeStyle = down ? "rgba(255,255,255,0.42)" : "rgba(255,255,255,0.12)";
      g.lineWidth = down ? 2 : 1;
      g.beginPath();
      g.moveTo(x0, yy);
      g.lineTo(x0 + lw * L, yy);
      g.stroke();
      if (down) {
        g.fillStyle = "rgba(255,255,255,0.55)";
        g.fillText("bar " + beats[k].bar, x0 - 44, yy + 4);
      }
    }
    // notes
    const i0 = C.lowerBound(cur.start, tBot - cur.maxHold - 1e-9), i1 = C.lowerBound(cur.start, tTop);
    for (let i = i0; i < i1; i++) {
      const r = cur.rows[i], isHold = r[C.FLAGS] & C.HOLD;
      if (isHold ? cur.end[i] < tBot : cur.start[i] < tBot) continue;
      const x = x0 + r[C.LANE] * lw;
      const col = noteColour(i);
      const strength = evField(r[C.EV], "strength");
      const past = (isHold ? cur.end[i] : cur.start[i]) < t - 0.03;
      g.globalAlpha = (past ? 0.3 : 1) * (strength != null ? 0.55 + 0.45 * strength : 1);
      const ys = y(cur.start[i]);
      if (isHold) {
        const ye = y(cur.end[i]);
        g.fillStyle = col;
        g.globalAlpha *= 0.45;
        g.fillRect(x + lw * 0.3, ye, lw * 0.4, ys - ye);
        g.globalAlpha /= 0.45;
        g.fillRect(x + lw * 0.2, ye - 1.5, lw * 0.6, 3);
      }
      g.fillStyle = col;
      roundRect(g, x + 4, ys - 5, lw - 8, 10, 3);
      g.fill();
      if (evField(r[C.EV], "on_grid") === false) {
        g.globalAlpha = past ? 0.4 : 1;
        g.strokeStyle = "#ffffff";
        g.setLineDash([3, 2]);
        g.lineWidth = 1.5;
        roundRect(g, x + 2.5, ys - 6.5, lw - 5, 13, 4);
        g.stroke();
        g.setLineDash([]);
      }
      if (hover === i) {
        g.globalAlpha = 1;
        g.strokeStyle = "#ffffff";
        g.lineWidth = 2;
        roundRect(g, x + 1, ys - 8, lw - 2, 16, 4);
        g.stroke();
      }
      g.globalAlpha = 1;
    }
    // hit line, flashes, lane names
    const j0 = C.lowerBound(cur.start, t - 0.12), j1 = C.lowerBound(cur.start, t);
    for (let i = j0; i < j1; i++) {
      const a = 1 - (t - cur.start[i]) / 0.12;
      g.fillStyle = noteColour(i);
      g.globalAlpha = 0.5 * a;
      g.fillRect(x0 + cur.rows[i][C.LANE] * lw, hitY - 14, lw, 28);
    }
    g.globalAlpha = 1;
    g.fillStyle = "#ffffff";
    g.fillRect(x0 - 6, hitY - 1, lw * L + 12, 2);
    g.fillStyle = "#aab0c8";
    g.textAlign = "center";
    for (let l = 0; l < L; l++) {
      const name = laneName(l);
      g.fillText(name != null ? name : (cur.map.lanes.scheme === "pitch_rank" ? (l === 0 ? "low " : l === L - 1 ? "high " : "") + l : String(l)), x0 + (l + 0.5) * lw, H - 18);
    }
    g.textAlign = "left";
    g.fillStyle = "#ffffff";
    g.font = "12px ui-monospace, monospace";
    g.fillText(C.fmtTime(t), 6, hitY + 4);
  }

  function buildOverview(W, H) {
    const c = document.createElement("canvas"), dpr = window.devicePixelRatio || 1;
    c.width = Math.max(1, Math.round(W * dpr));
    c.height = Math.max(1, Math.round(H * dpr));
    const g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const x = (sec) => (sec / DUR) * W;
    g.fillStyle = "#0e1118";
    g.fillRect(0, 0, W, H);
    const hues = {};
    let nh = 0;
    g.font = "10px system-ui, sans-serif";
    for (const s of sections) {
      const key = s.repeat_cluster || s.label || s.id;
      if (!(key in hues)) hues[key] = (nh++ * 67) % 360;
      g.fillStyle = "hsla(" + hues[key] + ",60%,55%,0.16)";
      g.fillRect(x(s.a), 0, Math.max(1, x(s.z) - x(s.a)), H);
      g.fillStyle = "hsla(" + hues[key] + ",70%,75%,0.9)";
      g.save();
      g.beginPath();
      g.rect(x(s.a), 0, Math.max(1, x(s.z) - x(s.a)), H);
      g.clip();
      g.fillText(s.label || s.id, x(s.a) + 3, 11);
      g.restore();
      g.fillStyle = "rgba(255,255,255,0.25)";
      g.fillRect(x(s.a), 0, 1, H);
    }
    const en = SONG.energy;
    if (en && en.values && en.values.length) {
      g.beginPath();
      g.moveTo(0, H);
      en.values.forEach((v, i) => g.lineTo(x((i * en.hop_ms) / 1000), H - v * (H - 16)));
      g.lineTo(x((en.values.length * en.hop_ms) / 1000), H);
      g.closePath();
      g.fillStyle = "rgba(255,255,255,0.10)";
      g.fill();
    }
    const dens = cur && cur.map.stats && cur.map.stats.density;
    if (dens && dens.counts && dens.counts.length) {
      const max = Math.max(1, ...dens.counts), wsec = dens.window_ms / 1000;
      g.fillStyle = "rgba(120,190,255,0.75)";
      dens.counts.forEach((n, i) => {
        if (n) g.fillRect(x(i * wsec) + 0.5, H - (n / max) * (H - 18), Math.max(1, x(wsec) - 1), (n / max) * (H - 18));
      });
      g.fillStyle = "rgba(170,215,255,0.9)";
      g.textAlign = "right";
      g.fillText("density, peak " + max + "/s", W - 4, H - 4);
      g.textAlign = "left";
    }
    const pv = SONG.preview;
    if (pv) {
      g.fillStyle = "rgba(255,210,63,0.9)";
      g.fillRect(x(pv.start_ms / 1000), H - 3, Math.max(2, x((pv.end_ms - pv.start_ms) / 1000)), 3);
    }
    return c;
  }
  function drawOverview(t) {
    const { g, W, H } = fit(ov);
    if (overviewDirty || !ovStatic) {
      ovStatic = buildOverview(W, H);
      overviewDirty = false;
    }
    g.drawImage(ovStatic, 0, 0, W, H);
    if (ovHover != null) {
      g.fillStyle = "rgba(255,255,255,0.35)";
      g.fillRect(ovHover, 0, 1, H);
      const label = C.fmtTime((ovHover / W) * DUR);
      g.font = "11px ui-monospace, monospace";
      g.fillStyle = "#ffffff";
      g.fillText(label, Math.min(ovHover + 4, W - 70), 24);
    }
    const px = (t / DUR) * W;
    g.fillStyle = "#ffffff";
    g.fillRect(px - 1, 0, 2, H);
  }

  function readouts(t) {
    $("time").textContent = C.fmtTime(t);
    const k = C.lowerBound(beatSec, t + 1e-9) - 1;
    $("barbeat").textContent = k >= 0 ? "bar " + beats[k].bar + " · beat " + (beats[k].beat_in_bar + 1) : "before the first beat";
    const s = sectionAt(t);
    $("section").textContent = s ? (s.label || s.id) + (s.repeat_cluster ? " " + s.repeat_cluster : "") : "";
    let p = points[0];
    for (const q of points) if (q.t <= t) p = q;
    $("bpm").textContent = p ? (+p.bpm).toFixed(2) + " BPM · " + p.meter + "/" + p.meter_denominator : "";
  }

  function frame() {
    let t = songNow();
    if (P.playing && P.mode === "silent" && t >= DUR) {
      pause(DUR);
      t = DUR;
    }
    drawStage(t);
    drawOverview(t);
    readouts(t);
    requestAnimationFrame(frame);
  }

  // ---- note inspector -------------------------------------------------------------- //
  function noteAt(px, py) {
    if (!layout || !cur) return null;
    const { lw, x0, hitY, pps, t, L } = layout;
    const lane = Math.floor((px - x0) / lw);
    if (lane < 0 || lane >= L) return null;
    const tt = t + (hitY - py) / pps, tol = 9 / pps;
    const i0 = C.lowerBound(cur.start, tt - cur.maxHold - tol), i1 = C.lowerBound(cur.start, tt + tol);
    let best = null, bd = Infinity;
    for (let i = i0; i < i1; i++) {
      if (cur.rows[i][C.LANE] !== lane) continue;
      const inHold = cur.rows[i][C.FLAGS] & C.HOLD && tt >= cur.start[i] && tt <= cur.end[i];
      const d = inHold ? 0 : Math.abs(cur.start[i] - tt);
      if (d <= tol && d < bd) {
        best = i;
        bd = d;
      }
    }
    return best;
  }
  function showTip(i, px, py) {
    const tip = $("tip");
    if (i == null) {
      tip.hidden = true;
      return;
    }
    const r = cur.rows[i], ev = r[C.EV];
    const f = (name) => evField(ev, name);
    tip.innerHTML = "<dl>" + dl([
      ["time", C.fmtTime(r[C.T] / 1000) + " (" + r[C.T] + " ms)"],
      ["sample", r[C.S]],
      ["type", r[C.FLAGS] & C.HOLD ? "hold to " + C.fmtTime(r[C.END_T] / 1000) : "tap"],
      ["lane", r[C.LANE] + (laneName(r[C.LANE]) ? " (" + esc(laneName(r[C.LANE])) + ")" : "")],
      ["beat", esc(C.beatLabel(f("beat"))) + (r[C.FLAGS] & C.ACCENT ? " (downbeat)" : "")],
      ["event", ev >= 0 ? esc(f("id")) : null],
      ["part", esc(f("part") || "")],
      ["piece", esc(f("piece") || "")],
      ["pitch", f("pitch") != null ? esc(f("pitch")) : null],
      ["strength", f("strength") != null ? esc(f("strength")) : null],
      ["confidence", f("confidence") != null ? esc(f("confidence")) + " · timing " + esc(f("timing_confidence")) : null],
      ["on grid", f("on_grid") != null ? (f("on_grid") ? "yes" : "no (measured off the grid)") : null],
      ["merged", r[C.MG] ? r[C.MG] + " other event" + (r[C.MG] > 1 ? "s" : "") : null],
    ]) + "</dl>";
    tip.hidden = false;
    const box = stage.getBoundingClientRect();
    tip.style.left = Math.min(px + 14, box.width - tip.offsetWidth - 4) + "px";
    tip.style.top = Math.max(4, Math.min(py + 10, box.height - tip.offsetHeight - 4)) + "px";
  }

  // ---- events ------------------------------------------------------------------------ //
  $("play").addEventListener("click", toggle);
  // A clicked control keeps no focus, so the space bar always plays and pauses.
  document.addEventListener("click", (e) => {
    const b = e.target && e.target.closest ? e.target.closest("button") : null;
    if (b) b.blur();
  });
  $("clicks").addEventListener("change", (e) => {
    P.clicksTouched = true;
    if (e.target && e.target.blur) e.target.blur();
    if (P.playing) resetSchedule(songSched());
  });
  $("holds").addEventListener("change", (e) => {
    if (e.target && e.target.blur) e.target.blur();
    if (P.playing) resetSchedule(songSched());
  });
  for (const id of ["musicvol", "clickvol"]) $(id).addEventListener("input", applyVolumes);
  $("load").addEventListener("click", () => $("file").click());
  $("file").addEventListener("change", (e) => loadFile(e.target.files[0]));
  document.addEventListener("dragover", (e) => {
    e.preventDefault();
    document.body.classList.add("drop");
  });
  document.addEventListener("dragleave", () => document.body.classList.remove("drop"));
  document.addEventListener("drop", (e) => {
    e.preventDefault();
    document.body.classList.remove("drop");
    loadFile(e.dataTransfer.files[0]);
  });
  P.el.addEventListener("ended", () => {
    if (P.mode === "element" && P.playing) pause(DUR);
  });
  P.el.addEventListener("error", toElementError);

  let drag = null;
  ov.addEventListener("pointerdown", (e) => {
    ov.setPointerCapture(e.pointerId);
    drag = { was: P.playing };
    if (P.playing) pause();
    const r = ov.getBoundingClientRect();
    P.pos = Math.min(DUR, Math.max(0, ((e.clientX - r.left) / r.width) * DUR));
  });
  ov.addEventListener("pointermove", (e) => {
    const r = ov.getBoundingClientRect();
    ovHover = e.clientX - r.left;
    if (drag) P.pos = Math.min(DUR, Math.max(0, (ovHover / r.width) * DUR));
  });
  ov.addEventListener("pointerleave", () => (ovHover = null));
  ov.addEventListener("pointerup", () => {
    if (!drag) return;
    const was = drag.was;
    drag = null;
    seek(P.pos);
    if (was && !P.playing) play();
  });
  stage.addEventListener("mousemove", (e) => {
    const r = stage.getBoundingClientRect();
    hover = noteAt(e.clientX - r.left, e.clientY - r.top);
    showTip(hover, e.clientX - r.left, e.clientY - r.top);
  });
  stage.addEventListener("mouseleave", () => {
    hover = null;
    showTip(null);
  });
  stage.addEventListener("click", () => {
    if (hover != null) seek(cur.start[hover] - 1.5);
  });
  stage.addEventListener("wheel", (e) => {
    e.preventDefault();
    if (e.ctrlKey) {
      const z = $("zoom");
      z.value = Math.min(+z.max, Math.max(+z.min, +z.value * (e.deltaY < 0 ? 1.1 : 1 / 1.1)));
      return;
    }
    if (P.playing) pause();
    P.pos = Math.min(DUR, Math.max(0, P.pos - e.deltaY / +$("zoom").value));
    if (P.mode === "element") P.el.currentTime = P.pos;
  }, { passive: false });
  document.addEventListener("keydown", (e) => {
    if (e.target && (e.target.tagName === "INPUT" && e.target.type !== "range" && e.target.type !== "checkbox")) return;
    const k = e.key;
    if (k === " ") toggle();
    else if (k === "ArrowLeft") seek(songNow() - (e.shiftKey ? 5 : 1));
    else if (k === "ArrowRight") seek(songNow() + (e.shiftKey ? 5 : 1));
    else if (k === "ArrowUp" || k === "ArrowDown") {
      const z = $("zoom");
      z.value = Math.min(+z.max, Math.max(+z.min, +z.value * (k === "ArrowUp" ? 1.15 : 1 / 1.15)));
    } else if (k === "Home") seek(0);
    else if (k === "c" || k === "C") {
      $("clicks").checked = !$("clicks").checked;
      $("clicks").dispatchEvent(new Event("change"));
    } else if (k === "h" || k === "H") {
      $("holds").checked = !$("holds").checked;
      $("holds").dispatchEvent(new Event("change"));
    } else if (k === "[") stepTier(-1);
    else if (k === "]") stepTier(1);
    else if ((k === "p" || k === "P") && SONG.preview) seek(SONG.preview.start_ms / 1000);
    else return;
    e.preventDefault();
  });
  window.addEventListener("hashchange", () => selectMap(decodeURIComponent(location.hash.slice(1))));

  // ---- start ------------------------------------------------------------------------- //
  buildPicker();
  const wanted = decodeURIComponent(location.hash.slice(1));
  selectMap(mapData.has(wanted) ? wanted : (entries.find((e) => e.notes > 0) || entries[0]).id);
  if (PAGE.audio_href) {
    P.mode = "element";
    P.el.src = PAGE.audio_href;
    applyVolumes();
    // Served over http the file can be read: decode it for sample-accurate sync. Opened from
    // disk, browsers refuse the request; the audio element plays it instead.
    if (typeof fetch === "function" && /^https?:$/.test(location.protocol)) {
      fetch(PAGE.audio_href)
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(r.status))))
        .then((ab) => loadAudio(ab, PAGE.audio_href))
        .catch(() => { /* stay with the audio element */ });
    }
  }
  describeMode();
  // For the browser console and the tests (tests/beatmap_preview_harness.js).
  window.m2mPreview = {
    core: C, state: P, data: D, current: () => cur, layout: () => layout,
    selectMap, seek, play, pause, tick, loadAudio, drawStage, drawOverview, noteAt,
  };
  setInterval(tick, 25);
  requestAnimationFrame(frame);
})();
