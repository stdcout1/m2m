# Using m2m

This guide covers installing m2m, setting up its models, and every command a user needs, with
examples. The formats are specified in [spec/FORMAT.md](../spec/FORMAT.md) (the chart) and
[docs/formats/m2m-beatmap.md](formats/m2m-beatmap.md) (the game package). The decisions and
their numbers are in [docs/DECISIONS.md](DECISIONS.md).

Contents: [Install](#install) · [Setup](#setup) · [Run](#run) · [Tempo](#tempo) ·
[Profiles](#profiles) · [Outputs](#outputs) · [Export](#export) · [Preview](#preview) ·
[Audition](#audition) · [Validate](#validate) · [Backends](#backends) · [Warnings](#warnings) ·
[Environment variables](#environment-variables) · [Caches and work directories](#caches-and-work-directories) ·
[Exit statuses](#exit-statuses) · [Memory and time](#memory-and-time) · [For agents](#for-agents)

## Install

m2m runs on x86_64 Linux. The Nix flake gives the command with its Python, ffmpeg and uv:

```sh
nix run github:stdcout1/m2m -- --help        # run without installing
nix profile install github:stdcout1/m2m      # or install `m2m` on your PATH
```

Without flakes enabled, add `--extra-experimental-features 'nix-command flakes'` to each `nix`
command. Every dependency comes from the Nix binary cache or as a prebuilt wheel; nothing is
compiled. The examples below write `m2m` for either form.

From a checkout, the dev shell has the same command (see the README, "Development"). There, the
shared directory is the checkout's `shared/` and work directories go to `./work`.

## Setup

The models run in their own Python environments, outside the `m2m` package. `m2m setup` creates
them once per machine, and fetches the weights:

```sh
m2m setup --dry-run     # what it would create and download, with sizes and licences
m2m setup               # create the environments and fetch the weights
m2m backends --check    # confirm: exit 0 when everything is in place
```

- **What.** By default, the environments the default profile needs (`audio-separator`,
  `beat_this`, `adtof`, `basic_pitch`) and `crepe`, the tracker for the export's vocal pitch
  lines. `--profile P` (repeatable) sets up other profiles; `crepe` comes with a profile that
  separates a vocal stem (not `no_separation` or `dsp_only`, which have none to track).
  `--pitch off` leaves it out, `--pitch crepe` asks for it anyway (for `m2m export --stems`),
  and `--pitch pyin` uses Basic Pitch's environment instead; `--envs a,b` adds environments by
  name.
- **Where.** Under the shared directory: `~/.local/share/m2m/envs/<name>` and
  `~/.local/share/m2m/models/` (`$M2M_SHARED` or `$XDG_DATA_HOME` move it).
- **Pinned.** Each environment installs a lock with every package at the version the benchmarks
  ran with, each wheel checked against its SHA-256. Each weight is checked against its SHA-256.
  Torch is the CPU build.
- **How much.** About 1.6 GB of wheels and 0.8 GB of weights, 3.1 GB on disk. uv's cache
  (`~/.cache/uv`) serves wheels it already holds; the dry run says how many.
- **One package is built.** diffq 0.2.4, which the separator imports, has no wheel for
  Python 3.11 on PyPI. The Nix package builds it (one small C extension, in seconds) and
  setup installs that wheel; elsewhere setup builds it from its pinned source, which needs a
  C compiler.
- **Idempotent.** Run it again at any time: an environment is brought back to its lock, and a
  weight with the right checksum is kept. It never removes a package.
- **Local weights.** `--weights-from DIR` takes the weights from another shared directory (a
  checkout's `shared/`) by hard link instead of downloading them.
- **Licences.** The dry run prints each package's and model's licence. The ADTOF drum weights
  are CC-BY-NC-SA-4.0 and diffq, which the separator imports, CC-BY-NC-4.0 (both
  non-commercial); the separator's and Beat This!'s checkpoints state no licence (unverified).
  See the README, "Licences".

The dry run prints, for each environment and weight:

```text
m2m setup into /home/me/.local/share/m2m (backend Python: /nix/store/...-python3-3.11.18-env/bin/python3.11)
  envs/adtof: to create
    for events.adtof_mix: drum transcription (events.adtof_mix, events.adtof_drumstem)
    40 pinned wheels, 356 MB to download
    uv's cache holds 0 of them; 40 to download
    packages: ADTOF-pytorch 85c192e (code: no licence file, unverified), torch 2.15.0+cpu (BSD-3-Clause), librosa (ISC)
  ...
  models/audio-separator/BS-Roformer-SW.ckpt: 699 MB, download
    BS-RoFormer SW checkpoint (6 stems, by jarredou); licence unverified (...); from audio-separator's model list (...)
  ...
  to download: up to 1,614 MB of wheels (less what uv's cache holds), and 784 MB of weights
```

A profile that needs no model (`dsp_only`) needs no setup. Environments outside setup's scope
(SongFormer, Mapperatorinator: research backends) are named with a pointer to their backend
module.

## Run

```sh
m2m run song.mp3 --out out
```

It decodes the song to `out/audio.flac`, runs the stages (separation, tempo, events, structure,
selection), and writes `out/chart.json` and `out/validation.json`. It prints a summary:

```text
out/chart.json: OK; 510 events, easy 54, normal 118, hard 192, expert 195, drums.easy 38, ..., piano.expert 22
  tempo: 138 BPM detected, confidence 0.68
  warning: stem vocals has no usable energy (rms -110 dBFS <= -60; ...); skipped
  warning: 97 of 510 events are off-grid
```

A part the song does not have (here vocals) gets no charts.

- Any format ffmpeg decodes works: MP3, FLAC, WAV, OGG, M4A.
- A second run of the same song reuses every cached stage and takes seconds;
  `--force` recomputes all of them ([Caches](#caches-and-work-directories)).
- `-q` silences the progress lines on stderr.
- `--export PKG` also writes the game package ([Export](#export)); `--export-stems` copies the
  separated stems into it, and `--pitch` chooses its vocal pitch tracker.

`m2m run` checks the profile's environments before it decodes anything. If one is missing it
names it and stops with exit 2:

```text
profile default: backend environments missing (nothing was run):
  shared/envs/basic_pitch/bin/python, for events.bp_attack
Set them up once per machine: m2m setup --profile default (--dry-run first shows the download and each model's licence; docs/USAGE.md, 'Setup').
```

## Tempo

The tempo stage finds the beats and downbeats. When it is wrong, give the tempo yourself; the
separation and other cached stages are reused.

```sh
m2m run song.mp3 --out out --half-tempo        # half the detected tempo
m2m run song.mp3 --out out --double-tempo      # twice the detected tempo
m2m run song.mp3 --out out --bpm 128           # an exact tempo; the downbeat phase is detected
m2m run song.mp3 --out out --bpm 93.5 --offset-ms 37.5   # and the first downbeat's time
m2m run song.mp3 --out out --tempo-map tm.json # a tempo_map object, or a chart to take it from
```

- `--bpm` and `--tempo-map` also leave out the beat model's output that the learned note selection
  reads, so those runs choose the whole-song notes with `split_wide_pool`'s rules and say so.
  `--double-tempo` and `--half-tempo` keep the learned selection.
- `--double-tempo` / `--half-tempo` scale the detected tempo map. Use them when the beat you hear
  is twice or half the reported one.
- `--bpm` replaces the detection with one constant tempo. `--offset-ms` is the time of the first
  downbeat in the canonical audio (`out/audio.flac`), in milliseconds.
- `--tempo-map` takes a `tempo_map` object as specified in spec/FORMAT.md, or a whole chart file
  whose tempo map is used as is (for example one you corrected by hand).

The tempo stage doubles a slow tempo (under 95 BPM) by itself when the half-beats are played; the
run then says "twice the tracker's ... (beat level rule)", and `--half-tempo` undoes it.

## Profiles

A profile names a backend for each stage and its settings (`profiles/*.yaml` in the repository,
inside the package when installed). `--profile NAME` chooses one.

| Profile | What it gives | Needs |
|---|---|---|
| `default` | Whole-song charts (4 keys, `easy` to `expert`) and per-instrument charts (`drums.*`, `bass.*`, `guitar.*`, `piano.*`, `vocals.*`). | `m2m setup` |
| `holds_kick808_absorb_osu` | The whole-song charts alone, on one lane, from the drum events only: sparser than the default's. | setup without Basic Pitch |
| `split_wide_pool` | The default with hand-written rules choosing the whole-song notes, no learned model (the default before 2026-12-23). | `m2m setup` |
| `level_off` | The default with the tracker's own beat level (no automatic doubling of slow tempos). | `m2m setup` |
| `no_separation` | Drums and tempo on the mixture, no stems: faster, less accurate on drums, no pitched notes. | setup |
| `permissive_only` | Only permissively licensed code and weights (HPSS, DSP tempo and onsets). Less accurate: it fails the synthetic gates. | nothing |
| `dsp_only` | No model at all: the floor, for tests. | nothing |

The other profiles are benchmark variants; each file's comment says what it changes, and
docs/DECISIONS.md says why the default is what it is.

## Outputs

| File | Content | Specification |
|---|---|---|
| `out/audio.flac` | The canonical audio, decoded once by ffmpeg. Sample 0 is the time origin of every time in the chart. | spec/FORMAT.md, "Audio" |
| `out/chart.json` | The chart: `format` `m2m-chart/1.0`, the audio's hash, the tempo map, the sections, the timed events, and the charts (one per tier) with their notes; `provenance` records every model, version, setting and measured bias. | spec/FORMAT.md, spec/canonical-chart.schema.json |
| `out/validation.json` | The validator's errors (none in a valid chart), the warnings, and metrics per chart (density, offset, supported notes). | — |

A note's time is an integer sample index into `audio.flac`, and its musical position an exact
fraction of a beat (`"7/2"`). The chart never rounds; only the export to a game's format does.

## Export

```sh
m2m export out/chart.json --out pkg
m2m export out/chart.json --out pkg --stems ~/.local/share/m2m/work/<song_id>/10_stems/bs_roformer_sw --preview
m2m run song.mp3 --out out --export pkg            # the same, in one step
```

The package (`docs/formats/m2m-beatmap.md`, format 1.2) holds:
- `manifest.json`: the maps with their checks, the bands (the parts a player can choose), the
  timing measurements, and the checksums of every file;
- `song.json`: title, artist, length, tempo and sections;
- `maps/<id>.json`: one map per part and tier (`drums.easy` ...), per drum piece and tier
  (`drums.kick.easy` ...), and the whole song's tiers (`easy` ...): times in integer
  milliseconds, within 0.5 ms of the chart's samples;
- the audio (`--audio copy`, the default; `wav` for the same PCM as WAV; `none` to leave it out);
- `pitch/vocals.json`: pitch lines of the vocal stem for a microphone, when a vocal stem is
  given (`--stems` or `--vocal-stem`; `m2m run --export` uses the run's). `--pitch` picks the
  tracker: `auto` (CREPE), `pyin`, `off`.

It prints each map with its note count, holds, notes per second and the playability checks.
`--title` and `--artist` set the song's names; `--detail core` keeps only the fields a game needs.
Exporting into an existing package replaces it. [docs/formats/m2m-beatmap-integration.md](formats/m2m-beatmap-integration.md)
explains how a game loads it.

## Preview

```sh
m2m preview pkg                   # writes pkg/preview.html
m2m export out/chart.json --out pkg --preview
```

`preview.html` is one self-contained page (it uses no network): a map picker, a note highway,
an overview strip, the checks, and clicks on the notes. Open it in a browser and load the
package's audio file into it: then the clicks are sample-accurate. The page states its sync
accuracy.

## Audition

A click track over the song, to judge timing and the note choice by ear:

```sh
m2m audition out/chart.json                       # the hardest whole-song tier
m2m audition out/chart.json --tier normal --mode split   # music left, clicks right
m2m audition pkg --map drums.kick.easy            # one map of a package
m2m audition pkg --pitch vocals                   # the pitch lines sung back as a tone
```

`--pitch` needs a package with pitch lines: a song whose vocal stem holds singing (a song
without vocals gets none, and the command says so).

It writes `audition_<tier>.flac` beside the chart (`audition_<map>.flac` in the package), or
`--out FILE`. A hold sounds as a tone through its
length (`--hold-db` sets its level, `--no-holds` makes holds clicks). With a package,
`--audio FILE` uses another file, and refuses one whose PCM differs from the package's.

## Validate

```sh
m2m validate out/chart.json
```

Checks the chart against the schema and the format's invariants (spec/FORMAT.md): exact
musical positions, sorted unique events, notes on existing events, positions matching times
within `--snap-tolerance-ms`. It prints `<file>: OK` for a valid file, and one line per error
on stderr otherwise (exit 1). `python spec/validate_chart.py --strict FILE` is the same validator, standalone.

## Backends

```sh
m2m backends              # every backend: licence, measured timing bias, version
m2m backends --check      # exit 1 if anything the default needs is missing
m2m backends --check --profile no_separation    # what that profile needs (no pitch tracker)
```

`--check` fails when a timing backend's bias was not measured for its current version, or when
an environment or weight the profile needs is missing, and says which and how to set it up.

## Warnings

`m2m run` prints warnings after the summary, and records them in `out/validation.json`.

- **The beat level may be wrong** (with the reasons). The detected tempo may be half or twice
  the one you hear. Listen (`m2m audition`), then rerun with the flag it suggests,
  `--half-tempo` or `--double-tempo`, or give `--bpm`. Only the stages after the tempo rerun.
- **Twice the tracker's tempo (beat level rule).** The tempo stage doubled a slow tempo. If the
  beat you hear is the slower one, rerun with `--half-tempo`.
- **Low tempo confidence** (under 0.5). The beat tracker is unsure: rubato, a free intro, no
  steady pulse. Check by ear; give `--bpm` or `--tempo-map` if it is wrong.
- **Tempo changes: N constant-tempo segments.** The song changes tempo; the chart follows it.
  Check the transitions by ear.
- **N of M events are off-grid.** Sounds between grid positions (a flam, a swung note) keep their
  measured times; they are not snapped.
- **Chart X: only N% of notes are well supported.** Many of the tier's notes sit on weak sounds.
- **Stem X has no usable energy; skipped.** The song has no such part (or the separator found
  none): that part gets no charts. Expected for an instrumental's vocals.
- **Timing bias is unstable across calibration cases** (per backend). The backend's measured
  offset differs by more than 1 ms between the calibration's click tracks. m2m subtracts the
  median offset and reports the spread rather than tune it away. The default's drum and note
  backends print it on every run; it needs no action.
- **A backend environment is missing.** `m2m run` stops before starting (exit 2): run
  `m2m setup` ([Setup](#setup)).
- **No pitch lines** (export). No vocal stem was given, or the pitch tracker's environment is
  missing: `m2m setup` sets up CREPE; `--pitch off` silences it.

## Environment variables

| Variable | Default | Effect |
|---|---|---|
| `M2M_SHARED` | `$XDG_DATA_HOME/m2m`, else `~/.local/share/m2m` (a checkout: `shared/`) | The shared directory: environments, weights, work directories, datasets, results. |
| `M2M_WORK` | `$M2M_SHARED/work` (a checkout: `./work`) | The per-song work directories (`m2m run --work` overrides it). |
| `M2M_PROFILES` | the package's profiles | A directory of profiles to use instead. |
| `M2M_CALIBRATION` | the package's calibration | The measured timing biases. |
| `M2M_FFMPEG`, `M2M_FFPROBE` | the packaged ffmpeg 9.0.2 (else `ffmpeg` on PATH) | The decoder. Another version may decode MP3s with another delay: the calibration assumes this one. |
| `M2M_BACKEND_PYTHON` | the packaged Python 3.11 | The interpreter `m2m setup` creates environments with. |
| `M2M_AUDIO_SEPARATOR_PYTHON`, `M2M_BEAT_THIS_PYTHON` | `$M2M_SHARED/envs/<name>/bin/python` | Another environment for that backend. |
| `M2M_CREATED_UTC` | the clock | Pins `created_utc` in the outputs, for byte-identical runs. |
| `M2M_GIT_SHA` | the package's revision (a checkout: `git rev-parse`) | The revision recorded in provenance. |
| `M2M_REPO` | | Treat the package as running from this checkout. |

## Caches and work directories

Each run keeps its intermediate results in a work directory per song,
`<work>/<song_id>/` (the `song_id` is the first 16 hex digits of the song file's SHA-256):
`00_audio`, `10_stems`, `20_tempo`, `30_events`, `35_lattice`, `40_structure`, `50_charts`. A
stage is cached under a key made from its backend, version, settings, code, measured bias and
its inputs' hashes. A run recomputes a stage only when its key changes or its output no longer
matches its hash; so `--half-tempo` reuses the separation, and a new m2m version recomputes
only the stages whose code changed.

- `--force` recomputes every stage.
- `--work DIR` (or `$M2M_WORK`) puts the work directories elsewhere.
- Deleting `<work>/<song_id>` is always safe; the next run recomputes it.
- The separation keeps its stems in `10_stems/<backend>/` (`drums.flac`, `bass.flac`, ...,
  and `stems.json`): `m2m export --stems` takes that directory.

## Exit statuses

| Status | Meaning |
|---|---|
| 0 | Done: the chart is valid, the check passed, the setup is complete. |
| 1 | Failed: the chart is invalid (`run`, `validate`), a check failed (`backends --check`), a step failed (`export`, `preview`, `audition`, `setup`), or an unexpected error (with a Python traceback). |
| 2 | Not started: a usage error (unknown option, missing song or profile), a missing backend environment (`run`), or a request `setup` cannot meet here (another platform, an unknown environment). |

## Memory and time

Measured on the development machine (x86_64, 16 threads, 15 GB of memory, no GPU) with the
default profile, from an empty shared directory (docs/tracks/N.md):

| Step | Wall time | Peak memory |
|---|---|---|
| `m2m setup`, wheels from uv's cache and weights linked (`--weights-from`) | 33 s | |
| `m2m run`, a 28 s song, first run | 433 s, of which 386 s separation | 2.4 GiB |
| `m2m run`, the same song again (every stage cached) | 5 s | 0.4 GiB |

- **The separation dominates.** Over 400 separations on this machine it took 6.2 times the
  song's length (median; 5.3 at best, 11 at the 90th percentile when other work loads the
  CPU). A 3-minute song takes about 20 minutes. It uses 6 threads.
- **Memory.** A run needs about 3 GB free; the separation holds the six stems of the whole song
  in memory, so a long song needs more. Runs on one machine separate one at a time (the lock in
  [For agents](#for-agents)); the other stages take seconds.
- **Disk.** The environments and weights take 3.1 GB; each song's work directory keeps its
  stems (six FLACs).
- `m2m setup` downloads about 1.6 GB of wheels and 0.8 GB of weights when nothing is cached
  (`--dry-run` gives the exact figure for your cache).

## For agents

- **Non-interactive.** Every command runs without prompts; results go to stdout, progress and
  warnings to stderr, and the exit status says whether it worked ([Exit statuses](#exit-statuses)).
- **Machine-readable output.** Read `out/chart.json` and `out/validation.json`, not the printed
  summary. `validation.json`'s `summary.warnings` lists the warnings; `errors` is empty in a
  valid chart. In a package, `manifest.json` lists the maps with their checks.
- **Before a batch.** `m2m backends --check` (exit 0) confirms the setup, and `m2m setup
  --dry-run` measures what is missing before any download.
- **Reproducible.** The same song, profile and m2m version give the same chart, apart from
  `created_utc`; set `M2M_CREATED_UTC` to pin it too.
- **Long runs.** A song takes about 6 times its length. Run one at a time on machines with
  little memory. The separation takes a lock (`$M2M_SHARED/cache/heavy.lock`), so concurrent
  runs separate one after another. Never wrap `m2m` in `flock` on that lock yourself: it would
  deadlock.
- **The beat level.** When `m2m run` warns that the beat level may be wrong, rerun with the flag
  it names; do not edit the chart's times.
- **Times are samples.** Every time is an integer sample index into `out/audio.flac`. Never time
  against the MP3 or another decode of it; convert with the chart's `audio.sample_rate`.
- **Developing m2m** is another guide: [AGENT.md](../AGENT.md) and [handoff.md](../handoff.md).
