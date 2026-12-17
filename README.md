# m2m: MP3 in, rhythm-game map out

m2m turns a song into rhythm-game charts. It separates the stems, tracks the beat, transcribes
drums and pitched notes, and chooses notes for each difficulty tier. Every note is timed to a
sample of the decoded audio. The output does not depend on any game: a chart that keeps exact
times and musical positions, and a beatmap package with integer-millisecond maps that a game
can load.

## Quick start (Nix)

You need [Nix](https://nixos.org/download/) with flakes, on x86_64 Linux.

```sh
nix run github:stdcout1/m2m -- setup --dry-run   # what setup will download, sizes, licences
nix run github:stdcout1/m2m -- setup             # model environments and weights, once
nix run github:stdcout1/m2m -- run song.mp3 --out out
nix run github:stdcout1/m2m -- export out/chart.json --out pkg --preview
```

Open `pkg/preview.html` in a browser to see and hear the maps. To keep `m2m` on your PATH:
`nix profile install github:stdcout1/m2m`. Without flakes enabled, add
`--extra-experimental-features 'nix-command flakes'`.

`m2m setup` creates the model backends' Python environments and fetches their weights into
`~/.local/share/m2m` (`$M2M_SHARED` overrides it). It downloads about 2.4 GB: hash-pinned
wheels and checksummed weights. Nothing is compiled. [docs/USAGE.md](docs/USAGE.md) is the
complete guide: every command, the outputs, the warnings, the environment variables and exit
statuses.

## What you get

| Path | What it is |
|---|---|
| `out/audio.flac` | The canonical audio: its sample 0 is the time origin of every time. |
| `out/chart.json` | The chart ([`m2m-chart`](spec/FORMAT.md)): tempo map, timed events, and the notes of each tier (`easy` to `expert`; with the default profile also `drums.easy` ... `vocals.expert`). |
| `out/validation.json` | What was checked, and the warnings. |
| `pkg/` | A beatmap package ([`m2m-beatmap`](docs/formats/m2m-beatmap.md)): a manifest, one map per part, tier and drum piece, the audio, and pitch lines of the vocals. |
| `pkg/preview.html` | One self-contained page to check the maps by eye and ear. |

## The machine

- x86_64 Linux. No GPU: every model runs on the CPU.
- About 6 GB of memory free for a run of the default profile, and 6 GB of disk for the models.
- A few minutes per song (the stem separation dominates). [docs/USAGE.md](docs/USAGE.md#memory-and-time) has the measurements.

## Licences

- **Code:** MIT ([LICENSE](LICENSE)).
- **Model weights** are not part of the code. `m2m setup` fetches them, and `m2m backends` lists each with its licence:

| Model | Used for | Weights' licence |
|---|---|---|
| BS-RoFormer SW (audio-separator) | stem separation | unverified (community checkpoint, no licence stated) |
| Beat This! `final0` | beats and downbeats | unverified (the code is MIT) |
| ADTOF Frame_RNN (PyTorch port) | drum transcription | CC-BY-NC-SA-4.0: non-commercial |
| Basic Pitch | pitched notes | Apache-2.0 |
| CREPE tiny (torchcrepe) | vocal pitch lines | MIT |

  Charts made with the default profile therefore come from non-commercial and unverified
  weights. Each chart records the models that made it (`provenance.models`).
- **No audio or chart data is included.** The only songs and charts in this repository are
  synthetic test material that the code generates (`m2m synth`).

## Accuracy

Numbers are measured on synthetic songs with exact truth (Tier A) and on real drum recordings
(Tier B), at 5, 10, 20 and 50 ms tolerances ([bench/BENCHMARK.md](bench/BENCHMARK.md)).

- Drum onsets on 32 real drum recordings under accompaniment: separating the stems first
  raises F1 at 5 ms by 0.08 to 0.11 over the same model on the mixture
  ([DECISIONS, "version 1 acceptance re-checked"](docs/DECISIONS.md#version-2-version-1-acceptance-re-checked-2026-12-16-a7f548d)).
- Pitched notes of the split charts: F1 0.47 / 0.65 / 0.66 / 0.66 at 5 / 10 / 20 / 50 ms (same section).
- Against an end-to-end model (Mapperatorinator) on the same songs: F1 at 10 ms 0.75 against
  0.61, timing p95 1.4 ms against 8.7 ms (same section).

These are the figures of 2026-12-16; [docs/DECISIONS.md](docs/DECISIONS.md) has every
decision with its numbers, and [docs/LEADERBOARD.md](docs/LEADERBOARD.md) ranks the profiles.

## Development

```sh
git clone https://github.com/stdcout1/m2m && cd m2m
direnv allow                    # or: nix develop --no-pure-eval
scripts/check.sh                # contract, lint, calibration, tests: must pass before a merge
m2m run song.mp3 --out out      # in a checkout, the shared dir is ./shared and work dirs ./work
```

The dev shell (devenv) pins Python 3.11, uv, ffmpeg and the agent tools. `nix flake check`
builds the package and runs the tests. [CLAUDE.md](CLAUDE.md) is the working guide (commands,
code layout, how to add a backend), [handoff.md](handoff.md) the original plan and the rules,
and `docs/tracks/` the reports of each piece of work. The project was built by coding agents
under a human's direction.
