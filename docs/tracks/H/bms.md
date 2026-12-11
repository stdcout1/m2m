# Track H: the BMS set (`tier_h_bms`), keysounded charts rendered sample-exact

Sub-task of track H (branch `track-h-bms`, 2026-12-11). BMS charts are keysounded: every note
and every BGM object triggers its own sample. Our code plays those samples itself
(`m2m.human.render`), so a note's time in the render is exact: it is the sample where its
keysound starts. The set's audio is these renders. No MP3 is involved, and no convention
offset is needed.

**In short.**
- **Size.** 51 songs: OutFox Serenity's 10 BMS songs and 41 from Bemuse's repository. 277
  charts:
  - `bms-7k` 193, `bms-14k` 30, `pms-9k` 30, `pms-5k` 13, `bms-5k` 11;
  - 105,213 notes in the 60 s excerpts;
  - 32 songs train, 19 held out.
- **Exactness.** In the excerpts of every chart in `human.json`, every note but 35 starts on the exact sample
  where a keysound of the render starts; `truth_render.json` gives that sound's attack.
- **Offset.** 0 by construction. The check (`build.song_offset_ms`): on train songs, stage 6's
  onset envelope sits a median 2.4 ms after the note starts (95 % CI 2.0 to 2.9, MAD 0.6), and
  2.3 ms after the keysounds' attacks. That is the detector's offset on real keysounds, not the
  render's (section 6).
- **Left out.** 7 charts retimed by tempo tricks (section 8), and one BGM-only file.
- **Reader.** Three problems fixed in `m2m.human.bms` (section 7).
- **Cost.** The set takes 354 MB and the keysound cache 3.4 GB (safe to delete). The build
  takes 10.5 min with the cache and peaks at 2.8 GB RSS.

## 1. Sources and downloads

| Source | Where | Terms (docs/tracks/H/sources.md) | Size |
|---|---|---|---|
| OutFox Serenity v3.0s3, the 10 `*(BMS)` folders | `shared/datasets/h_serenity_raw/unzipped/*/*(BMS)/` (already there) | charts CC BY 3.0/4.0; music free-licensed | 235 MB (64 chart files, 7,610 `.ogg` keysounds) |
| Bemuse's music repository, `gh-pages` | `shared/datasets/h_bemuse_raw/` (new) | "Each song is copyrighted by respective author."; local research only | 566 MB of files (542 MB on disk) + 384 MiB `.git` pack |

**Bemuse download (2026-12-11).** One GitHub API request listed the tree with sizes. The ogg
archives, charts, READMEs and metadata came to 566 MB, under the 1 GB cap. Then one blobless,
shallow, sparse clone:

```sh
git clone --filter=blob:none --depth 1 --branch gh-pages --no-checkout --sparse \
    https://github.com/bemusic/music.git shared/datasets/h_bemuse_raw
git -C shared/datasets/h_bemuse_raw sparse-checkout set --no-cone \
    '/*/*.bms' '/*/*.bme' '/*/*.bml' '/*/*.pms' '/*/README.md' \
    '/*/assets/metadata.json' '/*/assets/ogg.*.bemuse'
```

- **Commit:** `472b0f3cc433c39b0a7e9849705b34af68bf5400` (2016-06-30, the branch's head).
  Recorded in every Bemuse item's `case.json` (`bemuse_commit`) and in `index.json`.
- **What came down:** 703 files: 221 charts (109 `.bms`, 87 `.bme`, 15 `.pms`, 10 `.bml`), 42
  `README.md`, 42 `metadata.json` and 398 `ogg.*.bemuse` archives. Each file's size matches
  GitHub's listing. Not downloaded: the `m4a.*`/`mp3.*` copies of the same sounds, the
  `bga.*` image archives, `*.bmson` and the repository's scripts.
- 41 song folders have BMS charts. The 42nd, `[flicknote]onlylove_remix`, has only `.bmson` and
  is left out.

## 2. Bemuse's archives (`m2m.human.bemusepack`)

The format was read from Bemuse's own source (github.com/bemusic/bemuse at `4bf3e7d`; the
module's docstring cites each file):

- A chunk is `BEMUSEPACK` (10 bytes), a little-endian uint32 metadata length, the metadata,
  then the payload. The packer writes a length of 0 (`bemuse-packer.js`, `_writeBin`); the
  reader skips `14 + length` (`bemuse-package.ts`, `getPayload`).
- `metadata.json`: `files[].ref = [chunk, start, end]` are byte offsets into the payload, and
  `refs[].path` names the chunk. Names are looked up case-blind, as Bemuse's reader does.
- **The doc and the code differ on the hash.** The doc says `hash` is the "MD5 hash of the
  chunk file content". The code (`payload.js`) hashes the payload only, and the data agree with
  the code: all 398 downloaded chunks match on the payload's MD5.
- 35,247 packed files in the ogg chunks, every one starting with `OggS`.
- **Bemuse re-encoded every keysound.** `packer.js` and `audio.js` run
  `sox <file> -t ogg -C 3 -` on every keysound, `.ogg` inputs included. The archives therefore
  hold Bemuse's Vorbis re-encodes, not the composers' files.

The module only parses. Chunk paths must be plain file names, offsets are bounds-checked, and
a payload whose MD5 differs from its `hash` is refused.

## 3. Render rules (`m2m.human.render`)

| Rule | What the code does |
|---|---|
| Decode | Each keysound used is decoded once with stage 0's ffmpeg and arguments (`stage0.decode_args`: 16-bit, its own rate and channels, no resampling). Cached in `shared/cache/track_h/keysounds/` by the file's SHA-256, the ffmpeg version (9.0.2) and the arguments. A keysound that decodes to no samples is silent and counted (`keysounds_empty`). ffmpeg writes its FLAC with no length in the header, so it is read back through ffmpeg. |
| Find the file | Case-blind, with `\` read as `/`. If the name as written is missing, the same stem is tried with `.ogg`, `.wav`, `.flac`, `.mp3`, `.m4a`, in that order (players' fallback: charts name `.wav`, packages ship `.ogg`). Each kind of resolution is counted. |
| Rate | The most common rate among the keysounds the chart uses (ties go to the higher rate). |
| Resampling | `scipy.signal.resample_poly` (polyphase FIR, Kaiser window, β = 5). The symmetric filter's delay is removed. Measured on a click (`click_delay_samples`): 0 ± 1e-12 samples for 22.05, 11.025, 32, 48 and 96 kHz to 44.1 kHz and for 44.1 to 48 kHz; the tests hold it under 0.01 sample. On a step, pre-ringing reaches −30 dB up to 7 samples (0.16 ms) early at 22.05 → 44.1 kHz and 14 samples (0.32 ms) early at 11.025 → 44.1 kHz. |
| Channels | 2 if any keysound is stereo, else 1. A mono keysound feeds both channels at full level. Beyond 2 channels, the first two are kept. |
| Placement | A sound at chart time t starts at sample `round(t * rate)` (exact rational, ties to even): its first decoded sample lands there. |
| What sounds | BGM (channel 01) and played notes, as in autoplay. A long note sounds once, at its start (neither `#LNTYPE 1` ends nor `#LNOBJ` ends sound). Invisible notes (31-49) and mines are silent. |
| Retrigger | **A new start of the same keysound id cuts the previous one** at its sample, with no fade. This is Bemuse's `WaveFactory._stopOldExclusiveSound`, shared by BGM and notes, and the usual BMS player rule. Ids that name the same file do not cut each other. |
| Level | Summed in float64. If the sum would clip, one gain for the whole song brings its peak to 32767/32768; then it is rounded to 16-bit. `#VOLWAV` is ignored (a global scale). |
| Attack | Per keysound, on its own decoded samples: the first sample whose absolute value (the largest over its channels) reaches −30 dB of the keysound's peak. For a resampled keysound, `round(k * rate / own rate)`; measured after resampling, it would sit early by the pre-ringing. An event's attack is its start plus that offset. It is null when the keysound is silent or missing, or when the event is cut before it. |

**Decoder start check.** ffmpeg's Vorbis decode starts on the same sample as libvorbis (through
libsndfile) on all 430 Bemuse keysounds compared (best lag 0 on every one). libsndfile's
length equals the stream's last Ogg granule position. ffmpeg's length differs from it only
at the end: 128 samples short on about a quarter of the files, 2 to 111 samples long on a few.
Ends move no start. On 200 Serenity `.ogg` keysounds, ffmpeg's length matched the last granule
on 158; the rest differed in the same ways.

## 4. Counts over the set

Counts are summed over each song's reference render (whole song) unless the row says
excerpt.

| What | Count |
|---|---|
| Songs, charts in `human.json`, notes in the excerpts | 51, 277, 105,213 |
| Keysounds used | 40,926 (none undecodable; 1 decodes to no samples and is silent) |
| Names found through the extension fallback | 29,500. All of Bemuse's: the charts name `.wav`, the archives hold Bemuse's `.ogg` re-encodes. Serenity: none in the reference renders. Some of its other charts name `.wav` (CRUSH THE DEVIL's two 7-key charts) and resolve the same way. |
| Names found only case-blind | 20 (Serenity, Sevish) |
| Names missing | 21 names (24 events) in 8 songs, silent |
| Ids without `#WAV` | 11 ids (274 events) in 11 songs, silent in any player: 134 in `p_stands_for_party`, 96 in `homura` |
| Render rate | 44.1 kHz for 50 songs. 48 kHz for Bemuse's `smiling`, where 1,075 keysounds are at 48 kHz and 110 at 44.1 kHz |
| Resampled keysounds | 118: 110 in `smiling`, 8 in Sevish (48 kHz among 1,194 at 44.1 kHz) |
| Events, BGM and played | 129,383 and 40,627 |
| Events cut by a new start of their id | 24,570 (14 %); 70 of them before their attack |
| Notes whose chart swaps the keysound | 354 of 105,213 (excerpts): same sample, a different keysound in the reference |
| Notes on no sounding event | 35 (excerpts): a missing file or an undefined id, or off the reference's onsets |
| Gain | median 0.44, lowest 0.30 (−10.5 dB); 6 songs need none |
| Attack offset (note sample to attack sample, events in the excerpts) | median 0.36 ms, p75 2.7 ms, p90 8.2 ms, p99 20 ms. Largest 6.0 s: a 17.8 s BGM keysound in Sevish that opens with silence. |

The attack offset differs most by song: the median is 13 ms in `[w_tre]mom`, 9.7 ms in
`upsidedown`, 8.8 ms in `musica_de_aves` and 8.6 ms in `kindlybreeze`, whose keysounds open
with a few milliseconds of silence or a slow rise.

**The offset check** (`case.json`: `song_measured_lag_ms`, and `song_measured_lag_attack_ms`
with attacks in place of note starts; `index.json`: `measured_lag_train`, **not applied**).
Negative means the notes sit before stage 6's onset envelope (`build.song_offset_ms`).

| Songs | Notes: median (95 % CI) | MAD | Range | Attacks: median | Range |
|---|---|---|---|---|---|
| train (32) | −2.36 ms (−2.89 to −1.97) | 0.61 | −20.9 to −1.0 | −2.32 ms | −8.7 to −1.0 |
| held out (19) | −2.71 ms | 0.77 | −11.4 to −0.8 | −2.61 ms | −10.2 to −0.8 |

The render places sounds exactly, so these lags measure the envelope. Its bias was calibrated
on Tier A's clicks; on real keysounds its peak comes about 2.4 ms after a keysound's −30 dB
point. Where the two lags differ (upside-down −20.9 vs −4.7 ms; kindly breeze −12.5 vs −3.9;
smiling −10.8 vs −3.8; blooming −9.7 vs −3.2), keysounds open with silence. Where both stay
large (pandora −11.4/−10.2, chop chop −8.9/−8.7, by my side −7.7/−6.5), the attacks are slow,
and the −30 dB point comes well before the rise the envelope sees.

## 5. The set

`shared/datasets/tier_h_bms/` (built by `scripts/track_h/build_sets.py bms`, which calls
`m2m.human.sets.build_bms`). There is one item per song, in Tier B's shape (`m2m.human.build`):

- `audio.flac`: 60 s of the render, centred on the middle of the charts' notes
  (`build.write_item`). Bemuse's audio is copyrighted and stays in `shared/`.
- `human.json`: every included chart of the song (`bms-5k`, `bms-7k`, `bms-14k`, `pms-5k`,
  `pms-9k`), notes in samples of `audio.flac`, with lanes, holds and exact beats.
- `case.json`: terms, the split (`build.split_of("bms", key)`, key `serenity/<folder>` or
  `bemuse/<folder>`), input hashes (every chart file, an aggregate of the keysounds' SHA-256
  values, `metadata.json`) and the Bemuse commit. Also the render's rules, gain and counts;
  every chart file's check against the render (`charts_checked`); files skipped; the
  `README.md` or `credits.txt` text (first 800 characters). `convention_offset_ms` is 0, and
  `song_measured_lag_ms` is the check below.
- `truth_render.json` (format `m2m-bms-render/0.1`): every sounding event that starts in the
  excerpt, BGM and played. Fields: `[sample, attack_sample, keysound, kind, channel, wav,
  end_sample, cut]`, samples relative to the excerpt; `keysound` indexes a `keysounds` table
  (name, SHA-256, own rate and channels, attack offset, peak dBFS, `resampled_from`). Per chart
  (in `human.json`'s order), each note `[sample, lane, event, same_keysound]`. `event` indexes
  the event of the note's own keysound at its sample. If the chart swapped that keysound for
  another, it is the sounding event at that sample with the earliest attack, and
  `same_keysound` is false. A truth key can use a note's `sample` (where a keysound starts,
  exact) or `events[event].attack_sample` (where it is heard).

**The reference render and the chart check.** A song's charts usually share one sound set
(BGM plus played notes), but not always. Some easy charts swap sounds. Gimmick charts retime
everything with tempo tricks (huge BPMs plus stops), and one chart has a shifted intro. Each
item therefore renders one *reference* chart: the one whose (time, keysound) pairs agree most
with the song's other charts, a medoid. Every chart is then checked against that render.
A chart enters `human.json` only if at least 95 % of its notes sit on a sample where a
keysound of the render starts (`notes_on_render_onset`). Any keysound counts: easier charts
often put a different keysound on a note (one chord sample in place of three notes, for
example), but at a time where the song has a sound. Also recorded per chart: the share with
the same keysound name at that sample (`played_in_render`), the share with it within 1 ms
(`played_within_1ms`), and the share of all its sounds, BGM included, that the render plays
(`sounds_in_render`). A chart below 95 % is listed in `case.json` and left out. A file
without notes (BGM only) is skipped.

**Chart ids.** `Chart.id` is `bms.<mode>.<difficulty>`. Two charts of one song can share it,
for example `[BEGINNER]` and `[LIGHT]`, both `#DIFFICULTY 1`. The second and later in file
order get ` #2`, ` #3` after the difficulty name. `closeness.tier_by_name` still reads the
name, and the file is in `human.json` as `file`.

## 6. Songs

Modes: `5k`/`7k`/`14k` are BMS 5-key, 7-key and 14-key (double play); `p5`/`p9` are PMS
five- and nine-button. Levels are the charts' own `#PLAYLEVEL` (PMS levels run to about 50).
Gain is the render's single scale. Lags are the check above. Item is the folder under
`tier_h_bms/`.

| Song (folder) | Split | Charts in `human.json` | Left out | Levels | Render s | kHz | Missing names | Resampled | Gain | Lag ms (notes / attacks) | Item |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Serenity: Ace of Beat - B-Happy | heldout | 7k×4 p5×2 |  | 1-18 | 147 | 44.1 |  |  | 0.47 | -2.4 / -2.3 | `d2db19976698` |
| Serenity: Ace of Beat - Technological Emotional | train | 7k×2 p9×1 |  | 2-47 | 166 | 44.1 |  |  | 0.53 | -2.1 / -1.9 | `275d57796b9d` |
| Serenity: Akako Hinami - Halcyon | train | 7k×4 p5×1 p9×2 |  | 2-21 | 143 | 44.1 | 1 |  | 0.55 | -2.9 / -2.6 | `a0fb5929e5f8` |
| Serenity: DeBisco - Run 4 Cover | train | 5k×1 p5×1 p9×2 |  | 5-46 | 124 | 44.1 |  |  | 0.37 | -5.5 / -4.7 | `b9477fbd6167` |
| Serenity: Kurio Prokos - Beatucada | heldout | 7k×3 p5×2 p9×3 |  | 1-45 | 107 | 44.1 |  |  | 1 | -3.5 / -3.2 | `c2cdb94d5413` |
| Serenity: PizeroFox - Tagebuch der vergangenen Erinnerungen | train | 5k×4 7k×5 p9×4 |  | 1-40 | 127 | 44.1 |  |  | 1 | -1.8 / -1.7 | `1614df776e53` |
| Serenity: Rilliam - chop chop | train | 7k×3 p5×2 |  | 1-16 | 149 | 44.1 |  |  | 1 | -8.9 / -8.7 | `01475e67c138` |
| Serenity: Sevish - Some Things Must (OutFox Edit) | heldout | 7k×3 |  | 2-7 | 144 | 44.1 |  | 8 | 0.86 | -0.8 / -0.8 | `fde5c6c01b07` |
| Serenity: spirai project -drazil- - synthborn lovebirds | heldout | 7k×4 p5×4 p9×2 |  | 1-35 | 118 | 44.1 |  |  | 1 | -2.3 / -2.2 | `2f9746bcb76b` |
| Serenity: Thomas Dingwall a.k.a. td - CRUSH THE DEVIL (IN MY BRAIN) | heldout | 7k×3 p5×1 p9×1 |  | 2-9 | 127 | 44.1 | 1 |  | 0.78 | -5.3 / -5.1 | `80bd534d4c99` |
| Bemuse: [5argon]maidbattle | heldout | 7k×4 | 2 | 1-8 | 146 | 44.1 | 8 |  | 0.45 | -2.7 / -2.6 | `6ee44b3d64de` |
| Bemuse: [5argon_encx]exargon | heldout | 7k×6 |  | 1-13 | 171 | 44.1 |  |  | 0.51 | -1.8 / -1.8 | `8648f4a6823e` |
| Bemuse: [a_hisa]anhedonia | train | 7k×5 14k×4 p9×5 | 1 | 1-48 | 137 | 44.1 | 2 |  | 0.5 | -2.3 / -2.1 | `34d71cdf5739` |
| Bemuse: [aoi]olivia | train | 7k×4 |  | 4-11 | 152 | 44.1 |  |  | 1 | -1.7 / -1.6 | `6ef14dddb3f1` |
| Bemuse: [chitose]blooming | train | 7k×5 14k×4 p9×3 |  | 3-48 | 148 | 44.1 |  |  | 0.3 | -9.7 / -3.2 | `8e41db6f804b` |
| Bemuse: [chitose]musica_de_aves | heldout | 7k×3 |  | 4-11 | 179 | 44.1 |  |  | 0.32 | -7.0 / -3.3 | `c674d81cde53` |
| Bemuse: [daisan]ddd | train | 7k×4 |  | 2-9 | 169 | 44.1 |  |  | 0.67 | -3.0 / -2.8 | `bad1300877e0` |
| Bemuse: [drreb]fakepuppet | heldout | 5k×2 7k×3 |  | 5-12 | 181 | 44.1 |  |  | 0.57 | -2.2 / -2.1 | `579725511016` |
| Bemuse: [flicknote]bymyside | train | 7k×1 |  | 0-0 | 151 | 44.1 |  |  | 0.49 | -7.7 / -6.5 | `0ebd0fce63c7` |
| Bemuse: [ice]l | train | 7k×7 14k×4 |  | 7-20 | 145 | 44.1 |  |  | 0.37 | -1.8 / -1.8 | `cb3755f9d917` |
| Bemuse: [jun_kuroda]terpsichore | train | 7k×5 |  | 3-12 | 130 | 44.1 | 7 |  | 0.3 | -2.5 / -2.4 | `b996cd3d49a6` |
| Bemuse: [leaf]malchenia | heldout | 7k×4 |  | 0-10 | 137 | 44.1 |  |  | 0.41 | -3.5 / -3.4 | `81ed0d496bdd` |
| Bemuse: [leaf]pandora | heldout | 7k×5 | 1 | 0-21 | 126 | 44.1 |  |  | 0.41 | -11.4 / -10.2 | `27cb4d8a3fa6` |
| Bemuse: [lime]harmony | train | 7k×5 |  | 2-12 | 142 | 44.1 | 1 |  | 0.35 | -2.9 / -2.8 | `7144261f502e` |
| Bemuse: [litmus]allisfair | heldout | 7k×3 14k×3 |  | 3-11 | 150 | 44.1 | 1 |  | 0.38 | -1.8 / -1.8 | `c30a547b4ea8` |
| Bemuse: [litmus]latch | train | 7k×1 | 2 | 3-3 | 142 | 44.1 |  |  | 0.44 | -2.0 / -2.0 | `319586ad0840` |
| Bemuse: [litmus]lovescream | train | 7k×3 |  | 2-9 | 130 | 44.1 |  |  | 0.36 | -2.1 / -2.1 | `5a34d4735974` |
| Bemuse: [litmus]scorpiondance | heldout | 7k×5 14k×3 p9×5 |  | 3-48 | 146 | 44.1 |  |  | 0.35 | -3.1 / -3.1 | `52c5bb33ba86` |
| Bemuse: [mo_no_chrome]kindlybreeze | train | 7k×5 |  | 1-10 | 137 | 44.1 |  |  | 0.52 | -12.5 / -3.9 | `af22f950e903` |
| Bemuse: [pluck_ryo]futurity | train | 7k×3 |  | 6-10 | 124 | 44.1 |  |  | 0.37 | -1.6 / -1.6 | `7c36459cbcb2` |
| Bemuse: [polycube]agito | heldout | 7k×5 |  | 1-12 | 151 | 44.1 |  |  | 0.34 | -2.4 / -2.4 | `c2798e6695e8` |
| Bemuse: [polycube]lastmorn | heldout | 7k×5 |  | 3-12 | 150 | 44.1 |  |  | 0.34 | -3.5 / -3.4 | `fdac110c4463` |
| Bemuse: [puru]homura | train | 7k×4 |  | 6-12 | 149 | 44.1 |  |  | 0.56 | -1.5 / -1.5 | `b9dffa23d975` |
| Bemuse: [puru]toki | heldout | 7k×7 14k×2 |  | 3-12 | 153 | 44.1 |  |  | 0.5 | -2.6 / -2.6 | `0f4818be3bb0` |
| Bemuse: [q_stol]love_this_moment | train | 7k×3 |  | 4-11 | 134 | 44.1 |  |  | 0.39 | -2.8 / -2.7 | `2a809510f4ee` |
| Bemuse: [q_stol]out_of_the_dream | heldout | 7k×4 |  | 2-12 | 169 | 44.1 |  |  | 0.33 | -7.3 / -5.4 | `7967514d8d82` |
| Bemuse: [q_stol]the_bass_kills_you | train | 7k×4 |  | 2-11 | 142 | 44.1 |  |  | 0.37 | -2.5 / -2.5 | `6c087dcbe9f6` |
| Bemuse: [ricora]epilogue | train | 5k×1 7k×2 |  | 5-12 | 142 | 44.1 |  |  | 0.55 | -1.8 / -1.8 | `2438a87264ef` |
| Bemuse: [sakamiya]lyzoande_for_sacrifice | train | 7k×4 14k×3 | 1 | 3-12 | 134 | 44.1 |  |  | 0.32 | -2.4 / -2.4 | `1721245643fe` |
| Bemuse: [sky_delta]kreuz | train | 7k×3 |  | 5-12 | 128 | 44.1 |  |  | 0.34 | -2.3 / -2.3 | `94cfe7fb0516` |
| Bemuse: [snack]dddd | train | 7k×4 14k×3 |  | 7-13 | 154 | 44.1 |  |  | 0.48 | -2.3 / -2.3 | `8a8bb54867d2` |
| Bemuse: [sobrem]encrux | train | 7k×4 14k×1 p9×1 |  | 5-42 | 137 | 44.1 |  |  | 0.44 | -1.5 / -1.6 | `61b38baf3182` |
| Bemuse: [sobrem]p_stands_for_party | train | 7k×4 |  | 1-12 | 139 | 44.1 |  |  | 0.52 | -1.8 / -1.8 | `0cc4befeb35b` |
| Bemuse: [stellabee]upsidedown | train | 7k×3 |  | 5-8 | 153 | 44.1 |  |  | 0.48 | -20.9 / -4.7 | `7f230601b08a` |
| Bemuse: [tis]airtrip | heldout | 7k×3 |  | 5-12 | 141 | 44.1 |  |  | 0.46 | -2.0 / -1.9 | `e5fa7f2d038b` |
| Bemuse: [void]caelumize | train | 7k×4 |  | 3-11 | 124 | 44.1 |  |  | 0.39 | -3.9 / -3.7 | `5c1a04672a92` |
| Bemuse: [w_tre]chicken | train | 5k×3 7k×3 p9×1 |  | 3-47 | 158 | 44.1 |  |  | 0.35 | -1.0 / -1.0 | `09e0013537ed` |
| Bemuse: [w_tre]mom | heldout | 7k×4 |  | 2-12 | 143 | 44.1 |  |  | 0.41 | -3.2 / -3.2 | `326806b45faf` |
| Bemuse: [ym1024]starless | train | 7k×4 14k×3 |  | 3-12 | 181 | 44.1 |  |  | 0.57 | -1.5 / -1.5 | `ab258d3dc142` |
| Bemuse: [yui_ichii]smiling | train | 7k×4 |  | 3-12 | 148 | 48 |  | 110 | 0.34 | -10.8 / -3.8 | `3fca2e4c49fd` |
| Bemuse: [yukitani]acp | train | 7k×3 |  | 6-12 | 129 | 44.1 |  |  | 0.39 | -3.3 / -3.3 | `376ec60a7604` |

## 7. Problems found in the reader (`m2m.human.bms`), fixed there

1. **A nine-button chart in a `.bms` file read as 14-key double play.** Serenity's
   `DeBisco - Run 4 Cover/9X_Telperion.bms` uses only 1P keys 1-5 and 2P keys 2-5, PMS's layout.
   It came out `bms-14k` with lanes 1-5 and 11-14. Now a `.bms`/`.bme`/`.bml` whose notes fit
   PMS's nine buttons and use a 2P key is read as PMS (`pms-9k`, lanes 0-8), with a warning. A
   real double-play chart uses a scratch, key 6 or 7, or 2P key 1, so it is unaffected (tested).
2. **Five-button PMS charts labelled nine-key.** Thirteen Serenity `.pms` charts (pop'n's
   five-button mode: the middle buttons 13-15 and 22-23) were `pms-9k` with lanes 2-6. Now they
   are `pms-5k`, lanes 0-4. A seven-button chart (`7Button-Begi.pms`, lanes 1-7) stays `pms-9k`.
3. **Notes on channels without a lane were dropped silently,** and their sounds with them.
   They are still dropped (no data here has any), but counted in a warning.
4. Not a reader bug, but found while checking: **chart ids collide** within a song (section 5).
   The builder disambiguates them; the reader is unchanged.

Checked and found correct: measure lengths, channel 03/08 tempos, `#STOPxx` at the tempo of its
beat (after the notes at it), `#LNTYPE 1` pairs and `#LNOBJ` (lower-case `zz` included), random
branches (one chart, resolved to 1), and no duplicate notes (same lane and beat) in any chart.
The lead's reader test passes unchanged.

## 8. Charts left out, and why

Each is a real chart: its own render would be exact. Against its song's reference render it
is not. Shares are of its notes: on a render onset, with the same keysound, and the same
keysound within 1 ms.

| Song | Chart | On onset | Same keysound | Within 1 ms | Why |
|---|---|---|---|---|---|
| `[litmus]latch` | `litmus_latch_7a.bme` (ANOTHER) | 0.000 | 0.000 | 0.735 | Tempo tricks for scroll effects (BPM 9,999,136 and 393 stops). Times drift by microseconds to milliseconds. |
| `[litmus]latch` | `litmus_latch_7h.bme` (HYPER) | 0.518 | 0.518 | 1.000 | Same kind of trick from beat 146 on (BPM 9,999,944); later notes about one sample off. |
| `[a_hisa]anhedonia` | `anhedonia_XYZ.bms` (INSANE) | 0.023 | 0.023 | 0.023 | 130 tempo changes (up to BPM 10,000,180) and 260 stops; notes 1.5 to 1.9 ms late. |
| `[5argon]maidbattle` | `[ANOTHER]`, `[HYPER]` | 0.000 | 0.000 | ≤ 0.002 | The first beat at 158 BPM where the other charts have 146: everything after it is 31 ms early. |
| `[leaf]pandora` | `_FOR_mr.Entertainers.bms` (INSANE) | 0.105 | 0.105 | 0.111 | 74 tempo changes and 146 stops; notes 60 to 85 ms late. |
| `[sakamiya]lyzoande_for_sacrifice` | `_utf8__Lyzoande_LvX.bms` (INSANE) | 0.078 | 0.078 | 0.078 | A different tempo ramp in the intro; notes 19 ms early. |

Skipped as no chart: `[chitose]musica_de_aves/Musica_de_Aves.bms`, every sound on BGM.

The first rule tried was stricter: the same keysound at the note's sample. It left out 16
more Serenity charts (PizeroFox 7, synthborn lovebirds 6, B-Happy 3; at 82 to 94 %). Every note of those charts
sits on a render onset; they only put another keysound there. Hence the onset rule
(section 5).

## 9. Open questions

1. **Which truth for timing scores:** a note's sample (where its keysound starts) or its
   attack (−30 dB of the keysound's peak)? They differ by a median 0.36 ms, but by 8 ms at
   p90 and 20 ms at p99. My suggestion: note samples for closeness (they are the charts'
   times), attacks for event-timing keys (they are what a detector can hear). `truth_render`
   carries both.
2. **The detector's offset on real material.** On these renders, stage 6's envelope sits about
   2.4 ms after the attacks (train median), and up to 10 ms on slow-attack songs. The bias is
   calibrated on clicks; this set could measure it on real keysounds. Nothing is applied here.
3. **The 7 retimed charts** could each get their own render, as extra items or a variant of
   their song's item. That needs a rule for one song with two audios (`write_item` writes
   one).
4. **Modes for whole-song scoring.** 14-key and 9-button charts have far more lanes than our
   game. Closeness compares onsets, so every mode can be scored. Should density and tier
   matching keep to 5- and 7-key charts and PMS?
5. **Bemuse's audio is a re-encode:** SoX Vorbis at quality 3 of each composer's keysound.
   Timing is unaffected (section 3); timbre is slightly altered.
6. **No limiter.** The sum is scaled once per song (gain down to 0.30); players clip or limit
   instead. Loudness differs by song, as it does for any source.
7. **Difficulty names.** 28 charts carry no `#DIFFICULTY`, so their name is the file stem
   (`kindly breeze_A`, `acph`, `mom_s3`). `closeness.tier_by_name` returns None for most of
   them, and tier matching by density has to carry them.
8. **Memory.** The build peaks at 2.8 GB RSS (one song at a time; mostly a song's decoded
   keysounds and the envelope check). It needs no lock, but it should start with 3 GB free.

## 10. Proposed contract change (for the coordinator; `bench/BENCHMARK.md`, not edited here)

A row for the coordinator to place beside track H's other sets (the lead may merge it into one
Tier H section):

```diff
 ### Tier C: human charts as reference
@@
+### Tier H: human-made charts, timed in our samples (track H)
+
+| Set | Measures | Contents |
+|---|---|---|
+| `tier_h_bms` | Closeness to human keysounded charts; event timing against exact truth | 51 songs: OutFox Serenity's 10 BMS songs (charts CC BY, music free-licensed) and 41 from Bemuse's repository (commit 472b0f3; copyrighted, local research only). Each item is a 60 s excerpt of our sample-exact render of the song's keysounds (`m2m.human.render`). 277 BMS 5/7/14-key and PMS 5/9-button charts, every one with at least 95 % of its notes on a render onset. Convention offset 0 by construction. `truth_render.json` gives every sounding keysound's start and attack (−30 dB of its peak) to the sample. Report at 5, 10, 20 and 50 ms; 70/30 train/held-out split by song hash. |
```

## 11. Reproduce

```sh
# the Bemuse clone: section 1. Then, in the dev shell:
direnv exec . python -I scripts/track_h/build_sets.py bms   # about 10.5 min with the keysound cache, about 15 without; keysound decodes cached
direnv exec . pytest -q tests/test_human_render.py
```

Code: `src/m2m/human/bemusepack.py`, `src/m2m/human/render.py`, `src/m2m/human/sets.py`
(`build_bms`, `bms_song`, `truth_render`), `src/m2m/human/bms.py` (fixes above). Tests:
`tests/test_human_render.py`. They cover archives, sample-exact placement, retrigger cuts,
fallbacks, resampling delay, attack offsets, the reader fixes, and one synthetic song through
the builder.
