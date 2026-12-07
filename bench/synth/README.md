# Tier A synthetic data

The generator lives in the package, `src/m2m/synth.py`, so tests and benchmarks can import
it. Run it with `m2m synth`; it writes `shared/datasets/tier_a/` (one directory per case,
plus `index.json` listing the benchmark items). Everything is a pure function of each
case's seed, so the dataset is regenerated, never committed.

Cases cover every row of the Tier A table in `bench/BENCHMARK.md`: click tracks at 120,
150, 174, 93.5 and 128.37 BPM; a 4/4 song with drums, bass, pad and lead and repeated
sections; the same with a tempo change, in 3/4, with swing and triplet fills, and with a
pickup before beat 0; soft-attack material (pads and bowed lines); each as lossless FLAC
and as MP3 at 128 and 320 kbps. Some cases add reverb, compression, humanised drums and
randomised levels.
