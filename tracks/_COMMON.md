# Rules for every track agent

You are one of several agents working in parallel, each in its own git worktree and
branch. Read these first, in this order: `CLAUDE.md`, `handoff.md` (sections
"Architecture" and "Parallel work"), `spec/FORMAT.md`, `bench/BENCHMARK.md`, then your
track file.

1. **Stay in your stage.** Implement backends behind the stage interface that Phase 0
   put on `main`. Do not edit other stages, `spec/`, or `bench/BENCHMARK.md`. If the
   contract blocks you, write the problem in your track report and tell the
   coordinator; do not patch it on your branch.
2. **Develop against oracle inputs first.** Tier A fixtures carry exact ground truth
   for every stage. Feed your stage the true upstream artifacts (true tempo map, true
   stems) so your numbers measure your stage alone. Repeat with real upstream backends
   once they exist.
3. **Try more than one approach.** Each track file lists variants. Build the baseline,
   then at least one challenger. Add your own variants if you see a better idea; record
   why.
4. **Calibrate before you measure.** Run every backend through the bias calibration
   harness and store its bias. A backend with unstable bias is flagged, not tuned by
   hand.
5. **Benchmark with the shared protocol.** Write one result file per run to
   `shared/results/<track>/<variant>/`, matching `bench/result.schema.json`. Report
   tolerances of 5, 10, 20 and 50 ms. Never report only 50 ms.
6. **Record licences.** Every model and dataset you add gets its licence written into
   the backend's metadata, taken from its own page. Write `unverified` if you could not
   confirm it.
7. **Ask the human before** downloading more than about 5 GB, downloading copyrighted
   music, or adding a dependency that needs a system-level install.
8. **Verify library APIs** against the installed version's own docs or source. The
   entry points quoted in `handoff.md` were read from project pages on 2026-12-06 and
   may have moved.
9. **Finish with a report**: `docs/tracks/<track>.md` containing the variants tried, a
   results table (numbers copied from your result files), what you recommend as the
   default and why, what failed, and open questions. Commit everything. Do not merge;
   the coordinator merges.

## Status from the coordinator (2026-12-07)

10. **Memory is the limit.** The machine is CPU only with 15 GB RAM, shared by several track
    agents. Run any model inference that needs more than about 1 GB under the shared lock,
    so two heavy jobs never overlap: `flock "$M2M_SHARED/cache/heavy.lock" <command>`. Cap
    torch at 6 threads (`torch.set_num_threads(6)`). Process songs one at a time.
    Never wrap an `m2m` command that may separate (`m2m run`, `m2m bench`, or a script that
    runs the pipeline with a separating profile) in that `flock`: the separator backend
    (`stems_audio_separator`) takes `shared/cache/heavy.lock` itself around inference, as do
    SongFormer and Mapperatorinator, so an outer lock on the same file deadlocks the job and
    blocks every other track's heavy work until it is killed (track SPLIT, 2026-12-09). Use
    the outer `flock` only for model scripts that do not lock for themselves.
11. **Licences.** The game and charts are private (`docs/DECISIONS.md`), so non-commercial
    weights may be used and may win the default profile. Still record every licence, and
    still build the permissive variant where your brief asks for one.
12. **Real music.** `shared/datasets/user_songs/` holds the human's songs (Tier C): use
    them for audition and qualitative checks; there are no human charts yet. Never commit,
    copy out of `shared/`, or upload that audio. `docs/DECISIONS.md` has notes per song.
13. **Phase 0 baseline** for comparison: `m2m bench --profile dsp_only` (and `--oracle tempo`).
    Result files are already in `shared/results/`.

