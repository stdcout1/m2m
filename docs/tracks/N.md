# Track N: Nix package, README and usage guide, hardened format specs

Brief: `tracks/N-nix-package.md`. Branch `track-n-nix-package`. Nothing was pushed and no remote
was added.

## What was built

**Flake outputs** (`flake.nix`, `nix/package.nix`, `nix/checks.nix`; the human chose uv2nix):
- `packages.x86_64-linux.m2m` and `default`, and `apps.default`:
  `nix run github:stdcout1/m2m -- run song.mp3 --out out`.
  - The core environment comes from `uv.lock` through uv2nix, pyproject-nix and
    build-system-pkgs. Every wheel is a binary from PyPI or the Nix cache; nothing heavy is
    compiled.
  - `soundfile` is overridden to its manylinux wheel. pyproject-nix picked the pure wheel,
    which cannot find libsndfile.
  - diffq 0.2.4 is built as a wheel (one Cython file, seconds; `$M2M_WHEELS`): audio-separator
    imports it on every separation, and PyPI has no Python 3.11 wheel of it.
  - The wrapper puts ffmpeg and uv on PATH, with a Python 3.11 for the backend environments
    (`$M2M_BACKEND_PYTHON`).
    - ffmpeg is 9.0.2 (`$M2M_FFMPEG`, `$M2M_FFPROBE`), the dev shell's own `ffmpeg-headless`
      derivation from the same nixpkgs.
    - Stage 0's cache key holds the decoder's version, and the package's charts record the
      same decoder as the checkout's.
  - Profiles, calibration, schemas, the spec's validator and the environment locks ship inside
    the package. The docs go to `share/doc/m2m`.
  - Closure: 725 MiB.
- `checks`: `tests` (`pytest spec tests` against the packaged code) and `cli` (the installed
  CLI outside any checkout: synth, `run --profile dsp_only`, validate, `backends --check`).
  - `nix flake check` passes (x86_64-linux; Nix omits the other systems as incompatible).
    `tests`: 853 passed, 28 skipped, none deselected (`-rs` prints each skip's
    reason in the build log):
    - track H's absent datasets: 20;
    - backend environments, which the sandbox has none of: 5;
    - `piece_melody`-only tests: 2;
    - a checkout-only test: 1.
  - The tests read the copied tree's fixtures through `M2M_REPO`.
  - Making the checks pass found:
    - The beatmap fixtures were located from the module's own path, which is wrong for an
      installed package (`conformance.ROOT` now uses `paths.repo_root()`).
    - A track E test copied the read-only calibration with its permissions.
    - `backends --check` without `--profile` now includes the default's environments. The
      track E test that meant only the calibration now names `dsp_only`.
- The dev shell is unchanged (same derivation). Its devenv outputs are gated on impure
  evaluation: a pure `nix flake check` failed on main at devenv's assertion.

**`m2m setup`** (`src/m2m/envsetup.py`): creates the backend environments a profile needs and
fetches their weights, idempotently.
- Hash-pinned locks per environment (`src/m2m/envs/locks/`, `uv pip install --require-hashes
  --no-deps`, PyTorch's CPU index plus PyPI).
- Weights are verified by SHA-256 after download.
- `--dry-run` prints each environment's wheels, sizes, what uv's cache already holds, and every
  package's and weight's licence.
- `--weights-from DIR` hard-links weights from another shared directory (a local source).
- ADTOF's PyTorch port is built from a pinned commit, from a copy so the source stays clean.
- `m2m backends --check [--profile P] [--pitch T]` names what is missing and the setup command
  that fixes it; `m2m run` stops with the same hint before starting.
- `--pitch auto` sets up CREPE only for a profile that separates a vocal stem (found by the
  `cli` check: `dsp_only` asked for CREPE it can never use).

**Paths** (`src/m2m/paths.py`):
- Outside a checkout, the shared directory is `$M2M_SHARED`, else `$XDG_DATA_HOME/m2m` (else
  `~/.local/share/m2m`), with `work/` under it. Profiles, calibration and the spec come from
  the package.
- In a checkout nothing changes.
- `git_sha` is the flake's revision outside a checkout.

**Cache keys.** A backend's code hash concatenated its source files sorted by absolute path.
In an installed package the venv links modules into the store while a runner's path is
resolved, so the order (and every events and later stage's key) depended on store hashes: the
end-to-end test's package run had 6 of 8 stage keys differ from the checkout's, though its chart
was identical. `stages.package_order` orders files by their path inside the package, which in a
checkout is the old order: no checkout key moved.
- A test checks the order for every backend.
- The checkout's code hashes for the default's events backends equal those recorded in
  main's reference run.
- The fixed package, run on a copy of the checkout's work directory for song_34, reused all 8
  stages ("cached") and wrote the same chart.

## End-to-end test from scratch

- **Where.** An empty `M2M_SHARED` in the scratchpad, outside the checkout, in a clean
  environment (`env -i`, the real `~/.cache/uv`). `heavy.lock` was a link to the real one, so
  the separation waited for the other tracks.
- **The song.** Tier A `song_34` (28.2 s, the MP3 at 320 kbit/s).
- **Reference.** The checkout's run of the same file with main's code, default profile.

| Step | Command | Wall time | Downloaded |
|---|---|---|---|
| Dry run | `nix run .#m2m -- setup --dry-run` | 5 s | 2.2 MB (uv's index metadata) |
| Setup | `m2m setup --weights-from <checkout's shared dir>` | 33 s | 1.1 MB |
| Check | `m2m backends --check` | passed | |
| First run | `m2m run song_34.mp3 --out out_pkg` | 433 s (separation 386 s), peak RSS 2.37 GiB | |
| Second run | the same, every stage cached | 5.1 s, 0.43 GiB | |
| Validate | `m2m validate out_pkg/chart.json` | OK | |

- **Local sources.** All 200 wheels came from uv's cache (the dry run counted them: 0 to
  download). The weights (BS-RoFormer SW 699 MB, Beat This! `final0` 81 MB) were hard-linked
  from the checkout's shared directory. ADTOF's PyTorch port was built from the local clone
  `shared/models/adtof-pytorch` at the pinned commit. diffq came from the Nix-built wheel.
- **Without those sources** the download would be 1.6 GB of wheels and 0.8 GB of weights, under
  the 5 GB that needs asking. On disk: environments 2.3 GB, the whole shared directory 3.1 GB.
- **Chart comparison.** `out_pkg/chart.json` equals the checkout's run in all 15,014 values but
  two: `provenance.created_utc` and `provenance.pipeline.git_sha` (`unknown` in the
  checkout's detached archive, `dd1a8c7-dirty` from the package). `validation.json` equal in
  all 132 values; `audio.flac` byte-identical. The summary line is the same: 510 events, the
  16 tiers' note counts, 138 BPM at confidence 0.68.
- **Found by the test.**
  - The first package run failed after 327 s: audio-separator imports diffq. The fix is
    above; that run was discarded, and the test was restarted from an empty shared directory.
  - The package's stage keys differed from the checkout's (Cache keys, above).
- **Which package.** The table's runs used the package as of 7e51dd5. The later fixes (key
  order, the pitch rule, beatmap 1.2) do not change a chart. The fixed package wrote the same
  chart from the checkout's cache.

## Docs

- `README.md`: what m2m is, Nix quick start, outputs, the machine (measured), licences (code
  MIT, `LICENSE`; each model's licence; no audio or chart data), accuracy with links to
  DECISIONS and the leaderboard, development.
- `docs/USAGE.md`: the complete guide (install, setup, run, tempo, profiles, outputs, export,
  preview, audition, validate, backends, warnings, environment variables, caches, exit
  statuses, memory and time, for agents). Numbers point to DECISIONS.
- Every example in the guide was run with the package, outside the checkout, on song_34
  (`m2m run`, the five tempo forms, `export` with and without stems, `preview`, `audition` of a
  chart and a package map, `validate`, `backends` and its checks, a missing song and an
  unknown profile).
  - All gave what the guide says.
  - `run` also took the song as FLAC, WAV, OGG and M4A.
  - `audition --pitch vocals` needs a package with pitch lines, which song_34 (no vocals)
    has none of. The guide now says so; the test suite covers the pitch audition.
  - Fixed on the way: the dry run's summary when nothing is to be downloaded ("up to nothing
    of wheels").
- `src/m2m/schemadoc.py`: field tables (type, units, range or values, required, nullable,
  default) generated from the JSON Schemas, kept in step by a test:
  `docs/formats/m2m-beatmap-fields.md`, and `spec/FIELDS.md` in the contract diff.

## The chart format: `docs/tracks/N/contract.diff`

**`m2m-chart/1.0`, accepted by the coordinator**: the content of 0.1, with 0.1 accepted as 1.0.
- 1.0 is where the versioning rules begin; 0.x promised none.
- Readers MUST accept both identifiers. Writers SHOULD write 1.0.
- **What users receive is written as 1.0**: `m2m run`'s chart (so a package's provenance
  names 1.0), the spec's example, the beatmap golden fixtures. **The dataset writers stay at
  0.1** (`m2m synth`, the Tier B truth builders), so the datasets' bytes and the
  leaderboard's item lists do not change. Tier H's truth is `m2m-human/0.2`, not a chart.
- `m2m export` records the identifier its source chart carries: 1.0 for every new run, 0.1
  for a chart written before.

**Why the writer switch is in the diff, not on the branch.** The packaged schema must be
byte-identical to `spec/`'s (`test_timebase_port`), and the branch's spec reads 0.1 only. A
branch that wrote 1.0 would fail every run's validation, so the switch must land with the
spec side. The branch holds everything else.

**No stage cache key moves.**
- The chart is assembled in stage 6, which is not cached, and `pipeline.py` is in no code
  hash. The diff touches no module that is (`timebase`, `dsp`, `audio`, `lattice`, the
  backends).
- With the diff applied, song_34 against a copy of the checkout's work directory reused all
  8 stages. Its chart equals main's reference in all 15,014 values except `format` (0.1 to
  1.0), `created_utc` and `git_sha`. `validation.json` is equal and `audio.flac` is
  byte-identical.

**What the diff changes** (55 files, in two parts).

*The contract* (`spec/`, the port `src/m2m/validate.py`, `m2m validate`, `schemadoc`, tests):
- `spec/FORMAT.md` rewritten:
  - RFC 2119/8174 conventions.
  - Versioning first: identifier, minor and major rules, the reader's behaviour per version, no
    patch level in the identifier.
  - JSON encoding: J1 UTF-8 without a BOM, unique names, no unpaired surrogate; J2 finite
    numbers; J3 integers within 2^53 - 1. Exact rationals in canonical form.
  - Limits: L1 256 MiB, L2 strings of 65,536 bytes, L3 nesting 64, L4 1,000,000 events and
    notes per chart.
  - Ordering and uniqueness in one table.
  - Error handling, security, conformance (every MUST to its test), changelog.
- `audio.canonical_file` must be a relative path inside the chart's directory. A bare name was
  first proposed, but every work directory's chart names `00_audio/audio.flac`.
- The validator reads bytes (`load_document`, `validate_bytes`): V1, J1–J3, L1–L4, then the
  schema (objects opened for a later minor), then I1–I9. `m2m validate` uses it.
- `spec/FIELDS.md`, generated from the schema.
- Tests:
  - `spec/test_validate_chart.py`: versions, a later minor, encoding, numbers, integers, size,
    value limits, `canonical_file`.
  - `tests/test_timebase_port.py`: new mutations, and the port reads bytes like the reference.
  - `tests/test_chart_contract.py`: export refuses audio of another PCM, `m2m validate` reads
    strictly, the field reference matches the schema.

*The 1.0 writers*:
- `pipeline.py`'s chart writer, `spec/example.chart.json`, `handoff.md`, and USAGE's output
  table.
- The beatmap golden fixtures: the two slim pipeline charts set to 1.0, then
  `python -m m2m.beatmap.conformance --write`. Only `format` values and SHA-256s change
  (40 files); no map's notes or `core_sha256` move.

**Checked against existing charts:**
- Applied to a fresh worktree at 01389cb (the branch, rebased on main, before this report's
  last edit), `pytest spec tests` passes: 893 passed, 15 skipped. The skips are track H's
  absent sets, and `piece_melody`-only tests. The example validates with `--strict`, and ruff
  passes.
- All 5,736 charts on the machine pass the new reading rules: the fixtures, the shared
  datasets, and every work directory's chart. The exception is 20 Tier B BabySlakh truth
  files, which have no `audio`, `sync_convention` or `provenance` and fail 0.1 already.
- Largest string 573 bytes, most events 10,636, most notes in one chart 2,472.

## The beatmap format: 1.2.0, on the branch

**Version decision: minor (1.2.0), with no new field.** Each new reader check refuses only
documents no m2m writer produced. The changelog's table classifies them one by one.
- **Evidence.** All 104 packages on the machine (64 of 1.0.0, 40 of 1.1.0) load with the new
  readers, and a 1.1 reader reads 1.2 packages. The regenerated golden packages differ only
  in `format_version` and checksums.
- **The text** (`docs/formats/m2m-beatmap.md`):
  - RFC 2119; versioning first (patch, minor and major rules; the reader's behaviour per case;
    `ext`).
  - JSON encoding, limits (64 MiB documents, 1,000,000 notes per map, 65,536-byte strings,
    nesting 64), ordering and uniqueness.
  - Error handling (what a refusal stops), security (paths, symbolic links, sizes, checksums
    before use, the audio's included).
  - Conformance: every MUST to its case or test.
- **Both reference readers** (`loader.py`, the TypeScript reader) apply the new checks.
  `audio_path` / `verifyAudio()` check the audio's checksum, and `node.ts` refuses symbolic
  links out of the package. The TypeScript reader type-checks under its README's strict flags
  (TypeScript 5.9).
- **The exporter** (1.2.0) checks every document against the reader's rules before writing it.
- **Conformance.** 15 new reject cases (35 cases in all): byte order mark, not UTF-8, unpaired
  surrogate, duplicate member, NaN, overflow, big integer, long string, deep nesting, out of
  order, non-canonical beat, malformed version, duplicate map id, symlink escape, audio
  checksum. The document-size and notes-per-map limits are unit-tested in both languages
  (too large for fixtures).
- **Found on the way:**
  - 1.1 said notes are "sorted by time, then lane". The exporter sorts by exact sample, so
    notes a fraction of a ms apart are not in lane order. A reader enforcing the text would
    refuse every package. 1.2 states the exporter's order, and readers check only that
    `time_ms` never decreases.
  - The two readers disagreed. Python refused a byte order mark and accepted NaN; TypeScript
    accepted the BOM (TextDecoder drops it) and refused NaN.
  - `preview.html` inserted a map's note count into the page unescaped (preview 1.0.1 escapes
    it).

## Tests added

- `tests/test_install.py` (14): paths in and outside a checkout, the packaged profiles and
  spec, hash-pinned locks, the default's needs (and the pitch rule), weights matching the
  backends, `backends --check`, a setup dry run changes nothing, `run` refuses a missing song
  or profile, the code-hash order.
- `tests/test_schemadoc.py`: the field references match the schemas.
- `tests/test_beatmap.py`: the 1.2 reasons, the audio's checksum, the limits, the exporter's
  self-check. The TypeScript suite gained the 1.2 reasons, the `audio` stage, the limits and
  the encoding helpers.
- The chart contract's tests are in the diff (above).

## Publication: the current files cleaned

The human chose to push the full history with the current files cleaned (DECISIONS, 2920554).

**The human's songs have neutral names in every tracked file.**
- **The names.** The one file in `shared/datasets/user_songs/`, and the 18 rock recordings
  that DECISIONS says stay in the ignored `./mp3/` folder: titles, performers and the original
  artists their file names give. Only the first file's name and two of the rock titles were
  in tracked files.
- **How.** Prose says "user song 1" to "user song 3"; identifiers and paths say `user_song_1`,
  and a command that opened the song reads `shared/datasets/user_songs/<user song 1>`. The
  mapping from numbers to names is only in my scratchpad. 49 files changed (with the email
  addresses below); the Tier C note moved to `docs/tier_c/user_song_1.md`.
- **Code that opens a song** asks the new `m2m.user_songs`: a key (`user_song_1`) maps to the
  file and to the name its cache directories carry, through `shared/user_songs.json` (git
  ignores `shared/`; `$M2M_USER_SONGS` overrides). I wrote that file on this machine, with the
  one entry the code needs. `tests/test_user_songs.py` covers it.
  - `tierc_struct.py`: the Tier C item is `user_song_1/mp3`. Built with the new code, the set
    equals the existing one except that id and one provenance string. `m2m structref`
    rebuilds it; I did not rewrite the shared dataset.
  - `s_band_guard`, `s_level_gate` and `track_e/kick808_bench` find the song's runs by their
    recorded source and its work directory by the mapping. On this machine they find its run.
  - Track R's six results: the item id renamed and `items_sha256` (a hash of the item ids)
    recomputed, so they group with a rebuilt Tier C set; the leaderboard's heading likewise.
  - Paths under `shared/cache/` in the docs now say `user_song_1` where the directories on
    disk keep the old name; the mapping's `token` translates.
- **Cache keys (asked; the human chose to clean them now).** Five modules that feed keys named a
  song in comments: `backends/derive.py`, `backends/select_split.py`,
  `backends/structure_selfsim.py`, `sustain.py`, `timing_source.py`. So these keys move once:
  - the lattice stage's, for the profiles with sustain or timing_source (the default among
    them);
  - the structure stage's, for 163 of the 164 profiles (`bars_selfsim`, `songformer_snap`);
  - the select stage's after them.

  Separation, tempo and events keep their caches. Recomputing takes seconds per song, except
  SongFormer in the two `songformer_snap` profiles.
- **Left (reported only):**
  - Two rock renders' GigaMIDI md5 prefixes (`docs/tracks/B.md`, `C.md`, `G.md`, in profile
    and directory names) identify their MIDI files in the public dataset, and so the songs.
  - The original artist of one title (its file name gives none) appears in two tests and a
    docstring about how artist names are spelled, never with the song.
  - Work directories are named by the audio's SHA-256; that identifies a file only to someone
    who has it.
  - The history keeps the names, as the human chose. That includes this report's earlier
    versions on this branch.
  - Track C's branch (`track-c-easy-normal`) changes `docs/tracks/C.md` and `select_split.py`
    but adds no name, so merging it after this one should keep the replacements. Track F's
    branch changes no file that had a name.

**Third parties' email addresses** are gone: 7 addresses in the 5 files, each replaced by a
pointer to the page it came from.
- Kept: the MIT notice in `src/m2m/scorecard/difficulty.py`. The code is ported from osu!, and
  the licence requires its copyright notice, which includes ppy's address, to stay with the
  code.

**The final grep** (tracked files, case-insensitive; patterns in my scratchpad, as they name
the songs):
- The `user_songs` file's name and stem, anywhere, identifiers included: 0.
- The 18 recordings' titles as words (spaces, underscores or hyphens): 0. The exception is one
  title that is an ordinary English word, found 8 times as that word (survey ratings).
- Their performers: 0. Their original artists: 0, except one band named twice, in GigaMIDI's
  statistics (DECISIONS) and in a test of artist-name spelling, neither with a song.
- `user_songs/<file>` paths: 0.
- Email-like strings other than `noreply@anthropic.com`: 3.
  - The osu! notice, twice (kept, above).
  - In `contract.diff`, an added line's `+` directly before the decorator
    `@pytest.mark.parametrize`: not an address.

**Decided earlier:**
- diffq in the Nix closure is fine: no binary cache is served, and the README states its
  licence beside ADTOF's.
- The beatmap spec's licence note gives the facts and points to the README.
- The commits' author identity: the coordinator's history audit covers it.

## Check

- `scripts/check.sh` on the branch rebased on main (2920554), with the names and addresses
  cleaned: exit status 0 (contract unchanged, example chart, lint, calibration, tests: 881
  passed, 2 skipped).
- `nix flake check` passed before the cleaning (853 passed, 28 skipped in the `tests` check);
  see the last commit for the run after it.
