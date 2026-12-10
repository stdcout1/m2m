// Drives preview.html's script under node with a stub DOM and a fake Web Audio context
// (tests/test_beatmap_preview.py). No browser: this checks the page's own logic (data,
// drawing calls, map selection, PCM verification, click scheduling), not a browser's audio.
//
//   node beatmap_preview_harness.js OPTIONS.json   -> prints a JSON report
//
// OPTIONS: {"html": path, "decoded": planar float32 file or null, "channels": n,
//           "frames": n, "maps": [map ids to schedule]}
"use strict";
const fs = require("fs");
const vm = require("vm");

const opts = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const page = fs.readFileSync(opts.html, "utf8");
const dataText = page.match(/<script type="application\/json" id="m2m-data">([\s\S]*?)<\/script>/)[1];
const script = page.match(/<script>\n([\s\S]*?)\n<\/script>/)[1];

const errors = [];
const noop = () => undefined;

function ctx2d() {
  const target = { calls: 0 };
  return new Proxy(target, {
    get: (t, p) => (p in t ? t[p] : typeof p === "string" ? (...a) => { t.calls++; return undefined; } : undefined),
    set: (t, p, v) => { t[p] = v; return true; },
  });
}

const DEFAULTS = {
  musicvol: { value: "-3", min: "-40", max: "6" },
  clickvol: { value: "0", min: "-30", max: "12" },
  zoom: { value: "400", min: "80", max: "1600" },
  clicks: { checked: false },
  holds: { checked: true },
  "m2m-data": { textContent: dataText },
};
const elements = {};
function element(id) {
  if (elements[id]) return elements[id];
  const handlers = {};
  const classes = new Set();
  const el = {
    id, textContent: "", innerHTML: "", value: "", checked: false, hidden: false, style: {},
    dataset: {}, width: 0, height: 0, offsetWidth: 100, offsetHeight: 50, handlers,
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)), contains: (c) => classes.has(c) },
    addEventListener: (type, fn) => { (handlers[type] = handlers[type] || []).push(fn); },
    dispatchEvent: (ev) => { ev.target = ev.target || el; for (const fn of handlers[ev.type] || []) fn(ev); },
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }),
    querySelectorAll: () => [],
    getContext: () => (el._g = el._g || ctx2d()),
    setPointerCapture: noop, blur: noop, click: noop, removeAttribute: noop,
    // <audio>
    paused: true, seeking: false, currentTime: 0, volume: 1, src: "",
    play() { this.paused = false; return Promise.resolve(); },
    pause() { this.paused = true; },
  };
  Object.assign(el, DEFAULTS[id] || {});
  elements[id] = el;
  return el;
}

// Fake Web Audio: records every scheduled start.
class Param { constructor() { this.value = 1; } }
class FakeNode {
  constructor(ctx, kind) { this.ctx = ctx; this.kind = kind; this.gain = new Param(); this.buffer = null; this.stopped = false; }
  connect() {} disconnect() {}
  start(when, offset) { this.ctx.started.push({ node: this, when, offset: offset || 0 }); }
  stop() { this.stopped = true; }
}
let decoded = null;
class FakeContext {
  constructor(o) { this.sampleRate = (o && o.sampleRate) || 48000; this.currentTime = 0; this.state = "running"; this.started = []; this.destination = {}; this.baseLatency = 0; this.outputLatency = 0; }
  createGain() { return new FakeNode(this, "gain"); }
  createBufferSource() { return new FakeNode(this, "src"); }
  createBuffer(ch, n, sr) { const d = Array.from({ length: ch }, () => new Float32Array(n)); return { numberOfChannels: ch, length: n, sampleRate: sr, getChannelData: (i) => d[i] }; }
  decodeAudioData(ab, res) { res(decoded); }
  resume() { return Promise.resolve(); }
}

let intervalFn = null;
const docHandlers = {};
const sandbox = {
  console, JSON, Math, Promise, Float32Array, Float64Array, Int16Array, Uint8Array, Uint16Array, DataView, Map, Set, Array, Object, String, Number, Error, RegExp, Infinity, NaN,
  crypto: globalThis.crypto, performance, decodeURIComponent, encodeURIComponent,
  Event: class { constructor(type) { this.type = type; } },
  setInterval: (fn) => { intervalFn = fn; return 1; }, requestAnimationFrame: noop,
  location: { hash: "", protocol: "file:" }, history: { replaceState: noop },
  AudioContext: FakeContext, devicePixelRatio: 2,
  fetch: () => Promise.reject(new Error("no fetch under file://")),
  document: {
    hidden: false, body: { classList: { add: noop, remove: noop } },
    getElementById: element,
    addEventListener: (type, fn) => { (docHandlers[type] = docHandlers[type] || []).push(fn); },
    createElement: () => { const c = element("canvas-" + Math.random()); return c; },
  },
};
sandbox.window = sandbox;
sandbox.addEventListener = noop;
vm.createContext(sandbox);
vm.runInContext(script, sandbox, { filename: "preview.js" });
const api = sandbox.m2mPreview;
const C = api.core, P = api.state, D = api.data;
const SR = D.manifest.audio.sample_rate, N = D.manifest.audio.num_samples, DUR = N / SR;

function tryDo(what, fn) {
  try { return fn(); } catch (e) { errors.push(what + ": " + (e && e.stack ? e.stack : e)); }
}

(async () => {
  const report = { initial_mode: P.mode, maps: {}, sync: {}, schedule: {}, errors };
  // Every map: select, draw at several times, inspect a note.
  for (const m of D.maps) {
    tryDo("select " + m.id, () => api.selectMap(m.id));
    const cur = api.current();
    const r = { notes: cur.n, drawn: 0, hover_ok: null };
    for (const t of [0, DUR * 0.25, DUR * 0.5, DUR - 0.01, DUR]) {
      tryDo("draw " + m.id + " " + t, () => { api.drawStage(t); api.drawOverview(t); r.drawn++; });
    }
    if (cur.n) {
      const i = Math.floor(cur.n / 2);
      tryDo("hover " + m.id, () => {
        api.drawStage(cur.start[i]);
        const L = api.layout();
        const got = api.noteAt(L.x0 + (cur.rows[i][C.LANE] + 0.5) * L.lw, L.hitY);
        r.hover_ok = got != null && cur.start[got] === cur.start[i] && cur.rows[got][C.LANE] === cur.rows[i][C.LANE];
      });
    }
    report.maps[m.id] = r;
  }
  // The audio element's clock (before any decoded audio): play, schedule, pause; then keys.
  if (P.mode === "element") {
    elements.clicks.checked = true;
    api.selectMap(D.maps[0].id);
    P.pos = Math.max(0, api.current().start[0] - 0.05); // just before its first note
    await api.play();
    for (let k = 0; k < 8; k++) { P.ctx.currentTime += 0.025; tryDo("element tick", () => intervalFn()); }
    report.element_scheduled = P.ctx.started.length;
    api.pause();
    elements.clicks.checked = false;
    P.ctx.started.length = 0;
  }
  api.selectMap(D.maps[0].id);
  for (const key of [" ", " ", "ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", "]", "[", "c", "c", "h", "h", "p", "Home"]) {
    await tryDo("key " + key, () => (docHandlers.keydown || []).forEach((fn) => fn({ key, shiftKey: false, target: null, preventDefault: noop })));
    await new Promise((r) => setTimeout(r, 0));
  }
  if (P.playing) api.pause();
  P.pos = 0;
  report.after_keys = { map: api.current().id, clicks: elements.clicks.checked, holds: elements.holds.checked };
  report.status_html = elements.syncinfo ? elements.syncinfo.innerHTML : "";
  report.badge = elements.syncbadge ? elements.syncbadge.textContent : "";

  // Decoded audio: wrong length refused, then the right one verified.
  if (opts.decoded) {
    const raw = fs.readFileSync(opts.decoded);
    const all = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
    const chans = Array.from({ length: opts.channels }, (_, c) => all.slice(c * opts.frames, (c + 1) * opts.frames));
    const mk = (cs, n) => ({ numberOfChannels: cs.length, length: n, sampleRate: SR, getChannelData: (i) => cs[i] });
    decoded = mk(chans.map((c) => c.slice(0, opts.frames - 1)), opts.frames - 1);
    await api.loadAudio(new ArrayBuffer(8), "short.flac");
    report.sync.short_refused = P.mode !== "buffer" && /frames/.test(elements.loadmsg.textContent);
    const v32767 = chans.map((c) => Float32Array.from(c, (v) => (v > 0 ? Math.round(v * 32768) / 32767 : v)));
    report.sync.scale_32767 = await C.verifyPcm(v32767, opts.frames, D.manifest.audio.pcm_sha256);
    const bad = chans.map((c) => c.slice());
    bad[0][1000] = bad[0][1000] + 1 / 32768;
    report.sync.altered = await C.verifyPcm(bad, opts.frames, D.manifest.audio.pcm_sha256);
    decoded = mk(chans, opts.frames);
    await api.loadAudio(new ArrayBuffer(8), "audio.flac");
    report.sync.mode = P.mode;
    report.sync.hash = P.check && P.check.hash;
    report.sync.badge = elements.syncbadge.textContent;
    report.sync.clicks_on = elements.clicks.checked;
  }
  elements.clicks.checked = true;

  // Schedule every note of each map from the start, then once from inside a hold.
  for (const id of opts.maps) {
    tryDo("select " + id, () => api.selectMap(id));
    const ctx = () => P.ctx;
    const out = { clicks: [], holds: [], releases: [], music: [] };
    await api.play(); // creates the context in silent mode
    api.pause();
    const c = ctx();
    P.pos = 0;
    c.currentTime = 1.0;
    c.started.length = 0;
    await api.play();
    out.start_frame = P.startFrame;
    out.off_frames = P.offFrames;
    out.ctx_rate = c.sampleRate;
    for (let t = 1.0; t < 1.0 + DUR + 1.0; t += 0.025) {
      c.currentTime = t;
      tryDo("tick", () => intervalFn());
    }
    const kindOf = (b) => (b === P.bufs.click ? "click" : b === P.bufs.accent ? "accent" : b === P.bufs.release ? "release" : b === P.buffer ? "music" : "hold");
    for (const s of c.started) {
      const k = kindOf(s.node.buffer);
      const row = { when_frames: s.when * c.sampleRate, offset_frames: s.offset * c.sampleRate, length: s.node.buffer ? s.node.buffer.length : null };
      if (k === "click" || k === "accent") out.clicks.push({ ...row, accent: k === "accent" });
      else if (k === "hold") out.holds.push(row);
      else if (k === "release") out.releases.push(row);
      else out.music.push(row);
    }
    api.pause();
    // From inside the first hold.
    const cur = api.current();
    const h = Array.from({ length: cur.n }, (_, i) => i).find((i) => cur.rows[i][C.FLAGS] & C.HOLD && cur.sEnd[i] - cur.sStart[i] > SR * 0.1);
    if (h !== undefined) {
      const pos = (cur.sStart[h] + Math.floor((cur.sEnd[h] - cur.sStart[h]) / 2)) / SR;
      api.seek(pos);
      c.started.length = 0;
      c.currentTime = 50.0;
      await api.play();
      const hs = c.started.filter((s) => kindOf(s.node.buffer) === "hold");
      out.mid_hold = {
        note_start: cur.sStart[h], note_end: cur.sEnd[h], start_frame: P.startFrame, off_frames: P.offFrames,
        holds: hs.map((s) => ({ when_frames: s.when * c.sampleRate, offset_frames: s.offset * c.sampleRate, length: s.node.buffer.length })),
      };
      api.pause();
    }
    report.schedule[id] = out;
  }
  process.stdout.write(JSON.stringify(report));
})().catch((e) => {
  errors.push("harness: " + (e && e.stack ? e.stack : e));
  process.stdout.write(JSON.stringify({ errors }));
});
