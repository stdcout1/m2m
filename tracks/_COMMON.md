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
