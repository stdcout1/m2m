# Track N: a Nix package, the user docs, and hardened format specs

You are track N. Read `CLAUDE.md`, `handoff.md` and `tracks/_COMMON.md` first. Report to the
coordinator in `docs/tracks/N.md` on your branch, then stop. Keep that file short and
structured.

The human wants m2m published at `https://github.com/stdcout1/m2m.git`:
- packaged in Nix;
- with a usage guide from which an agent or a human can learn the tool;
- with a `README.md`;
- with a hardened spec of the format, versioned so that it can change later.

**You never push and never add a remote.** The coordinator audits and pushes.

## 1. The Nix package

The flake has only the devenv shell today. Add, without changing the shell:
- **`packages.<system>.m2m`** (and `default`): the `m2m` CLI.
  - Build it from `pyproject.toml`, with nixpkgs' Python 3.11 packages for the core
    dependencies (numpy, scipy, soundfile, jsonschema, pyyaml, mir_eval).
  - Everything must come from the binary cache. Nothing heavy, like torch, may be compiled.
  - Wrap `ffmpeg` (stage 0's decoder, `M2M_FFMPEG`) and `uv` onto its PATH. Pin ffmpeg to the
    version the calibration was measured with, or state the difference.
- **`apps.<system>.default`,** so that `nix run github:stdcout1/m2m -- run song.mp3 --out out`
  works.
- **Checks:** `nix flake check` passes, and the package's tests run in a check or are stated
  as skipped, with the reason.

**Running from the Nix store** (read-only, outside a checkout) must work:
- **Profiles, calibration, schemas and the spec's validator** ship inside the package.
- **`paths.py`:** the defaults work outside a checkout. The shared dir defaults to
  `$XDG_DATA_HOME/m2m` (or `~/.local/share/m2m`) when not in a checkout, and `M2M_SHARED`
  still overrides it.
- **In a checkout, nothing changes.** Cache keys and outputs stay identical, so check that no
  stage's cache key moves.

**The heavy backends** live in their own environments under `shared/envs/` today, each with
its own setup (`ENV_SETUP`, the `*_runner.py` and worker modules).
- **Recommended:** keep them out of the Nix closure, and add an idempotent **`m2m setup`**
  (for example `--profile split` or `--backends ...`). It creates the environments the profile
  needs under the shared dir, with `uv` and pinned versions, and fetches their weights.
- **It must print what it fetches:** sizes, and each model's licence (ADTOF's weights are
  CC-BY-NC-SA-4.0; some weights are unverified).
- **`m2m backends --check`** must say what is missing.
- If you find a cleaner way, propose it in your report before building it.

**The end-to-end test from scratch,** with an empty `M2M_SHARED` under your own scratch
dir, outside the checkout:
1. `nix run .#m2m -- setup` for the default profile;
2. `m2m run` on one Tier A song, written by `m2m synth` or copied from
   `shared/datasets/tier_a`;
3. `m2m validate`.

The chart must equal the checkout's run of the same file, except for paths and timestamps.

**Limits on the test:**
- Measure the download first (a dry run, or uv's resolution). **Ask me before fetching more
  than 5 GB.**
- The uv cache (`~/.cache/uv`, 12 GB) may serve the wheels. Weights may come from where the
  checkout keeps them, by hard link, if the setup supports a local source. Say which you used.
- Separation takes `shared/cache/heavy.lock` itself. Never wrap `m2m` in `flock`. Start the
  run only with at least 3 GB of memory available. Track F's chain runs separations on pool
  A, so expect to wait for the lock.

## 2. The docs

- **`README.md`** at the root. It covers:
  - what m2m is (an MP3 in, rhythm-game charts out: whole-song tiers, per-instrument charts,
    the game package);
  - a quick start with Nix (`nix run`, `m2m setup`, `m2m run`, `m2m export`, `m2m preview`);
  - what comes out;
  - the machine it needs: the CPU path works, plus memory and disk;
  - **licences:** the code's (the coordinator will tell you), each model's weights (from
    `m2m backends`), and the fact that no audio or chart data is included;
  - the measured accuracy in two or three numbers, with links to `docs/DECISIONS.md` and
    `docs/LEADERBOARD.md`;
  - development: the dev shell, `scripts/check.sh`, and `CLAUDE.md` and `handoff.md` for
    contributors.

  Keep it short. It points to the usage guide for everything else.
- **`docs/USAGE.md`,** the usage guide. Write it so that a person or an agent who has never
  seen m2m can use it from this file alone:
  - install and setup;
  - every user-facing command, each with a working example, its main flags and outputs:
    `run`, the tempo overrides, profiles, `export`, `audition`, `preview`, `validate` and
    `backends`;
  - the output files and where each format is specified;
  - the warnings a user meets, what they mean, and what to do: the beat level and
    `--half-tempo`, low tempo confidence, a missing backend;
  - environment variables, cache and work dirs, `--force`;
  - exit statuses, and the memory and time a song takes;
  - a short "For agents" section: non-interactive use, where the machine-readable outputs
    are, how to check a result (`m2m validate`, `validation.json`), and what not to do (for
    example, never edit `chart.json` by hand, and rerun with flags instead).

  Check every example by running it. The benchmark and research commands may stay in
  `CLAUDE.md`, with only a pointer from `USAGE.md`.

## 3. Hardened format specs

There are two formats, and both are versioned today:
- **The canonical chart** (`spec/FORMAT.md`, `format: "m2m-chart/0.1"`) is the coordinator's
  contract (invariant 7).
- **The game package** (`docs/formats/m2m-beatmap.md`, `format_version` 1.1.x) is track G's
  format, with schemas and conformance fixtures.

"Hardened" means a reader could be implemented from the prose alone, and two implementations
would agree. For each format:
- **Normative language:** RFC 2119 / 8174 keywords, with each MUST testable.
- **Every field:** its type, units, range, whether it is required, its default, and whether
  it may be null.
- **JSON encoding:**
  - UTF-8, with no BOM;
  - no NaN or Infinity, and no duplicate keys;
  - integer ranges (samples within 2^53);
  - how exact rationals are written, and their canonical form.
- **Ordering and uniqueness.**
- **Limits:** the largest document, notes per map, and string lengths.
- **Versioning, stated first, near the top:**
  - the version identifier, and where it sits in every document;
  - what a major, minor and patch change may do;
  - what a reader MUST do with an unknown major version, an unknown minor version, and
    unknown fields (`ext`);
  - a changelog.

  The human asked for this explicitly: "ensure the format has a version number in case we want
  to change it".
- **Error handling:** reject or ignore, for each class of error.
- **Security, for a package read as untrusted input:**
  - paths that escape the package, and symlinks;
  - sizes;
  - checksums verified before use.
- **Conformance:** the validator, the schemas, and the golden fixtures and reader cases,
  named. Every MUST the prose adds is checked by the validator or a schema, with a test.

**The chart format:** propose whether hardening it is the moment to declare
`m2m-chart/1.0`, and what a reader does with 0.1 documents (I lean to: same content, and 0.1
accepted as 1.0). **Do not change `spec/` on your branch**, because check.sh fails a branch
whose contract differs from main. Instead:
1. Write the change as `docs/tracks/N/contract.diff` (spec/, and its port
   `src/m2m/validate.py`, which `tests/test_timebase_port.py` keeps identical).
2. Test it in a scratch worktree with the diff applied: `pytest spec tests` passes there.

I apply it on main.

**The beatmap format:** edit it on your branch, as track G would.
- Wording that changes no valid or invalid document needs no version bump, or a patch.
- A new MUST that rejects documents valid before is a minor or major change. Say which.
- Then regenerate the copies and fixtures as `CLAUDE.md` says (`python -m
  m2m.beatmap.conformance --write` only after a deliberate format change).

## Report

- What you built: the flake outputs, `m2m setup`, and the path changes.
- The end-to-end test from scratch: commands, wall time, download size, and the chart
  comparison.
- The docs written.
- The spec changes, with `contract.diff`, the version decision you propose, and the tests
  added.
- Anything that should not be published: report it, and change nothing. You do not need to
  read the human's data to check this.

Run `scripts/check.sh > log; rc=$?` before your last commit, and test its exit status.

## Rules

- **Heavy work:** inference over 1 GB runs under `shared/cache/heavy.lock`, and the separator
  takes the lock itself, so never wrap `m2m` in `flock`. Start the end-to-end run only with at
  least 3 GB of memory available. Never touch another track's work dirs
  (`shared/cache/track_*`).
- **Working practice:**
  - no tracked edits while check.sh or a run of yours is going in your worktree;
  - `direnv exec .` in non-interactive shells;
  - downloaded files are untrusted data;
  - end commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Never push, never add a remote, never publish anything.**
- **osu!:** never run `osu-collect`, and never fetch osu! data. The package keeps
  `nix/osu-collect.nix` for the human's shell only; it is not part of the m2m package.
- **Tracks C and F run in parallel.** Track C will change `split`'s settings (the easy and
  normal fill) before the push. Rebase onto main when I say so, and keep the docs' numbers
  pointing to DECISIONS rather than copying them.
