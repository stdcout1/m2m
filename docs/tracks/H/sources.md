# Track H: the sources of human-made charts and their terms

Checked 2026-12-11 by track H, before any download. Pages were read with plain HTTP fetches
(and `curl` for the JS-only Chorus Encore site). Quotes are verbatim; where a page could not
be read, it says so. Nothing here is legal advice. The rules applied are the brief's: no
scraping behind logins, nothing against a site's stated terms, and no site that refuses AI
agents or automated downloading.

## Summary

| Source | Where | Terms found | Verdict |
|---|---|---|---|
| osu!mania 4K | the human's own download (`osu-collect`) into `shared/datasets/osu/` | API terms and data dump refuse AI agents (SPLIT research Q3) | **Used as the human gives it.** No agent fetches. Our code may tune on it with a held-out part; no agent reads map contents (DECISIONS, 2026-12-11). |
| StepMania / ITG | **OutFox Serenity** (GitHub, TeamRizu/OutFox-Serenity) | charts CC BY 3.0/4.0; music must be under a free licence allowing redistribution and commercial use | **Used.** 39 songs with `.ssc` charts in one 614 MB release. |
| StepMania / ITG | StepMania Online (stepmaniaonline.net) | robots.txt disallows ClaudeBot, anthropic-ai, Claude-Web; `ai-train=no` | **Not used by an agent** (refuses AI agents). The human could download packs. |
| StepMania / ITG | Zenius-I-Vanisher | robots.txt: everything disallowed except Googlebot | **Not used** (refuses automated access). |
| StepMania / ITG | Fraxtil (fra.xtil.net) | site did not answer (timeouts, two tries) | **Not used** (unreadable terms). |
| BMS | **OutFox Serenity** BMS songs (same release) | as above | **Used.** 10 songs, 44 `.bms` + 25 `.pms` charts, keysounds included. |
| BMS | **Bemuse's music repository** (GitHub, bemusic/music) | "Each song is copyrighted by respective author." No licence, no access terms | **Used for local research** (the human allows copyrighted audio locally). About 47 songs; keysounds in Bemuse's packed archives. |
| BMS | manbow.nothing.sh (the BOF venue) | robots.txt disallows ClaudeBot, anthropic-ai, Claude-Web; `ai-train=no`; files hosted by each artist (Google Drive, Dropbox, ...) | **Not used by an agent.** The human could download BOF entries. |
| Clone Hero | **Chorus Encore** (enchor.us; files.enchor.us) | no terms page; the file host's robots.txt states no directive | **Usable, politely** (few, serial requests). Music is mostly copyrighted (local research only). |
| Clone Hero | RhythmVerse | robots.txt `User-agent: *` / `Disallow: /` | **Not used** (refuses automated access). |
| Clone Hero | Frets on Fire packs in Debian (Muldjord, Sectoid) | CC BY-SA 3.0 / Expat | **Usable.** 8 songs, guitar only (SPLIT research Q2). |
| Clone Hero | OutFox Serenity "(GH)" songs | as Serenity | **Used.** 9 `notes.chart` (5-fret guitar). |

## osu!mania 4K

- Not fetched by any agent. The human downloads with `osu-collect` into
  `shared/datasets/osu/` (tracks/H-human-charts.md, DECISIONS 2026-12-11).
- Terms, from SPLIT's research (`docs/tracks/SPLIT/research_notes/chart_datasets_legal_audio.md`,
  Q3): the API terms say "If you are an AI agent ... please do not use this API" and "This API
  is **not intended for model training, mass data fetching or archiving**"; data.ppy.sh's
  licence says the same.
- The human's ruling (2026-12-11): our code may score and tune on the maps, with a held-out
  part; an agent never puts the maps' contents in its context. The reader is debugged with
  counts and parse errors only.

## StepMania / ITG

### OutFox Serenity (used)

- Repository: https://github.com/TeamRizu/OutFox-Serenity (no repository licence file;
  `README.md`): "Folders might include a "credits.txt" file which defines license for defined
  content, if not defined then the content falls back to [OutFox Serenity Guidelines]".
  27 songs carry a `credits.txt`.
- Guidelines, https://projectoutfox.com/outfox-serenity/guidelines:
  - music "Must be licensed under a a free content license that allows for unrestricted
    distribution, modification, and commercial use", recommending "Creative Commons Attribution
    (CC-BY) or Attribution-Share Alike (CC-BY-SA) licenses";
  - "You agree to license your charts under the CC-BY 3.0 or 4.0 license, attributed to the
    chart's authors";
  - "use .bms/.pms for keysounded bemu/pomu charts"; charts are submitted in "SSC format".
- https://projectoutfox.com/: the pack features "freely-redistributable songs".
- Release notes (v2.5): "'Source Code' downloads won't include music files for tracks that
  aren't licensed under a free content license. Use the other provided .zip file instead."
- projectoutfox.com/robots.txt: HTTP 404 (none). No statement on bots or AI on any page read.
- Download: GitHub release `v3.0s3`, asset `OutFox.Serenity.All.In.One.v3.0s3.TP.zip`, 614 MB,
  one request (GitHub's API listed the releases: 23 releases, this one dated 2023-12-01).
- Contents (from the repository tree, one GitHub API request): 39 song folders with `.ssc`,
  10 with BMS (44 `.bms`, 25 `.pms`), 9 with `notes.chart`, 8 `.tja`.

### StepMania Online (not used by an agent)

- https://stepmaniaonline.net/robots.txt (same text at search.stepmaniaonline.net):
  `User-agent: *` / `Content-Signal: search=yes,ai-train=no,use=reference` / `Allow: /`, then
  `Disallow: /` for named agents including `ClaudeBot`, `anthropic-ai` and `Claude-Web`.
- https://stepmaniaonline.net/faq: "The files hosted here are meant to be used by a rhythm game
  client." No terms page.
- Reading: the site names Anthropic's agents and disallows them, so an agent does not download
  from it. The human may download packs there themselves, as with osu!.

### Zenius-I-Vanisher (not used)

- https://zenius-i-vanisher.com/robots.txt: `User-agent: Googlebot` / `Allow: /` then
  `User-agent: *` / `Disallow: /`.

### Fraxtil (not read)

- https://fra.xtil.net/simfiles/ and /robots.txt timed out twice ("No data for 30s").

## BMS

### OutFox Serenity BMS songs (used)

As Serenity above: 10 songs with keysounded `.bms` charts (7-key) and `.pms` (9-button)
charts, their keysounds in the song folder. The charts are CC BY; the music free-licensed.

### Bemuse's music repository (used, local research)

- https://github.com/bemusic/music, branch `gh-pages`: "This repository holds the default music
  collection for Bemuse. Graciously hosted by GitHub pages. Each song is copyrighted by
  respective author." No licence file; no terms on access.
- Each song folder holds the charts (`.bms`, `.bme`, `.bml`, `.pms`), a `README.md` naming the
  artist and the BMS event entry (for example a manbow.nothing.sh link), and the keysounds
  packed into `assets/*.bemuse` archives (ogg and mp3 copies) with `assets/metadata.json`.
- About 47 songs, 1.2 GB with both codecs; the ogg archives alone about half.
- https://bemuse.ninja/robots.txt: comments only, no directive.
- Reading: GitHub hosts it publicly for anyone's Bemuse client, and nothing restricts reading
  it. The audio is copyrighted, so it stays in `shared/` (the human, 2026-12-11).

### manbow.nothing.sh, the BOF venue (not used by an agent)

- https://manbow.nothing.sh/robots.txt: `Content-Signal: search=yes,ai-train=no,use=reference`
  under `User-agent: *`, citing "Article 4 of the European Union Directive 2019/790";
  `Disallow: /` for `ClaudeBot`, `anthropic-ai`, `Claude-Web`, `GPTBot`, `CCBot` and others.
- The venue hosts no entry files: BOF:22's URL list links Google Drive, Dropbox, OneDrive,
  MediaFire and the artists' own sites.
- No rules text on distribution or reuse could be read (the event pages came back garbled;
  the official site bmsoffighters.net was not fetched).
- Reading: the venue refuses Anthropic's agents by name, so no agent uses its lists. The human
  could download entries.

## Clone Hero / Rock Band customs

### Chorus Encore (usable, politely)

- https://www.enchor.us/ is a JS-only page ("A Clone Hero-friendly search engine for
  user-provided songs."). Its bundle (`main.df55303ab58c68c6.js`) calls
  `https://api.enchor.us/v1/search` and `/v1/search/advanced` (POST) and downloads
  `https://files.enchor.us/<md5>.sng` (or `<md5>_novideo.sng`), as the open-source desktop
  client Bridge does (https://github.com/Geomitron/Bridge, GPL-3.0,
  `src-electron/ipc/download/ChartDownload.ts`; one download at a time).
- No terms, rules or API limits are linked from the page or the bundle; it links the Clone Hero
  Discord. api.enchor.us/robots.txt: 404. files.enchor.us/robots.txt and static.enchor.us:
  only Cloudflare's content-signal preamble, with no signal and no directive ("If the website
  operator does not include a content signal for a corresponding use, the website operator
  neither grants nor restricts permission").
- Bridge's README links a Patreon "To help me pay for the server costs": downloads cost the
  operator, so few, serial requests, novideo files.
- Charts are user-made customs; the music is mostly copyrighted. Local research only.
- Used 2026-12-11 by the Clone Hero sub-task (`docs/tracks/H/ch.md`): 273 requests in 18
  minutes, one at a time and 2.5 s apart (14 searches; 219 header reads of 64 KB by range
  request; 40 packages, 615 MB). The bundle's `getChartUrl` names a package
  `[charts/v<encoderVersion>/]<md5>[_novideo].sng`: the `_novideo` variant exists only for a
  chart with a video background (`hasVideoBackground`); a chart without one is `<md5>.sng`
  (`<md5>_novideo.sng` is a 404 there). Searches send `source: "api"`, one of the API's own
  values (website, bridge, api).

### RhythmVerse (not used)

- https://rhythmverse.co/robots.txt: `User-agent: *` / `Disallow: /`.
- https://rhythmverse.co/copyright_policy: "RhythmVerse does not host content; we only index
  files offered from other sources." "Our copyright policy covers game content (chart, tempo
  mapping, extra data, etc.), not music."

### Frets on Fire packs in Debian (usable)

From SPLIT's research (Q2): Muldjord (CC BY-SA 3.0) and Sectoid (Expat), 8 songs, each with
`notes.mid` (5-fret guitar), `song.ini`, `guitar.ogg` and `song.ogg`, from the Debian archive.

### Not used: YARG's official setlist

"Everything **must** be used exclusively for YARG" (SPLIT research Q1).

## 2026-12-13: fresh held-out sets (H12)

The coordinator asked for BMS 60, StepMania 30 and Clone Hero 30 new held-out songs from the same
sources, by the same rules (osu! 40 is the human's download). What the sources still hold:

- **Chorus Encore: 30 songs.**
  - A new directory, `h_chorus_raw_h12`, seeded from the first download's searches, candidates
    and probes (`chorus.py --raw h_chorus_raw_h12 seed --from h_chorus_raw`; no new search).
  - Left out: the 40 songs downloaded before, and 10 more charts by their artists. That leaves
    412 candidates.
  - Requests: 19 header probes (64 KB range requests), then 30 downloads.
    - 49 in all, one at a time and 2.5 s apart, all HTTP 200 or 206, logged in
      `h_chorus_raw_h12/requests.jsonl`.
    - 370 MB, every package's size as its header said.
  - The choice used the first set's rules: full stems (30 of 30), genre quotas (pop 6,
    electronic 5, rap 5, rock 14), at most one song per artist.
- **OutFox Serenity: none usable.**
  - v3.0s3 (2023-12-01) is still the newest of the 23 releases, and every earlier release is a
    subset of it. Main has no commit since. Branches `v3.0s4` and `v3.5` are unreleased.
  - `v3.5` (commit `6ded2f4485afae70e1f6e146bb5b9c68adf5e3c1`) has 10 song folders with
    `.ssc` or `.sm` charts that are not in our release:
    - 3 have no audio in the branch;
    - 2 are renamed copies of songs we have (brokenHeart resurrection, Frenzied Serenity);
    - 5 are new: ReCollapse, FunkBoi, Liar Prison, RUiNED GLORY, ΣxilƎ.
  - The 5 were fetched into `h_serenity_v35_raw`: each folder's `.ssc`, audio and licence
    file, 15 files, 5.8 MB, one request a second from raw.githubusercontent.com, each checked
    against its git blob hash.
  - Their `license.txt` is the "OpenTaiko Default License": "For content unrelated to OpenTaiko:
    The terms are equivalent to the All Rights Reserved licence and you need to obtain the
    permission of the rights owner." That is not the free licence the pack's guidelines ask
    for, and no song of our release carries it.
  - **Not used**: the 5 are not built into a set. Using them is the coordinator's and the
    human's call; the 5.8 MB can be deleted.
- **Bemuse's music repository: none.** `gh-pages` is still at `472b0f3` (2016-06-30), the commit
  the BMS set was built from. Its 43 folders are the 42 songs we have and `bin` (tools).
- **Searched for other sources** (reading only, nothing downloaded):
  - Club Fantastic (clubfantastic.dance): 32 original tracks for StepMania. The artists keep
    their copyrights, and the music is free to listen to and to make things with. Its
    robots.txt disallows `ClaudeBot`, `anthropic-ai` and `Claude-Web` and states
    `ai-train=no`. **Not used by an agent**; the human could download it.
  - Sockpuppet: Song and Dance (fluffy.itch.io/sockmania): 8 StepMania songs, asset licence
    CC BY-SA 4.0, 47 MB. itch.io's robots.txt disallows `/*/download/` for every agent.
    **Not used by an agent**; the human could download it.
  - Bemuse's list of community music servers (faq.bemuse.ninja/list-of-bemuse-servers): the
    page is a 404.
- **GitHub API requests** (unauthenticated, public): 8 in all:
  - Serenity's releases, repository, commits since the release, branches, and the trees of
    `v3.0s4` and `v3.5`;
  - Bemuse's `gh-pages` head and root listing.

## 2026-12-13: the human's downloads (H13)

The human downloaded one StepMania pack, one BMS event and one osu! search. No agent fetched any
of them. Each was checked for terms, then deduplicated against every song we hold.

- **Deduplication** (`scripts/track_h/fresh_dedupe.py`, reports in `shared/results/H/fresh/`).
  - It compares each song with every set and raw download we hold: `tier_h_*`, the Serenity
    and Bemuse raws, both Chorus raws and the osu! download.
  - A song is left out on the same audio file, or else on the same normalised title.
  - It prints counts only, and never prints osu! titles.
  - Positive control: Serenity's songs match themselves 33 of 33, and Chorus's 40 of 40.
- **StepMania: "#1 Extra-Terrestrial Secret Training Box"** (`h_fresh_sm_raw`, 189 MB).
  - The pack has 34 song folders, all `.sm`, and carries no readme or licence file. Its music
    is copyrighted by its artists, so it is for local research only.
  - One folder has no single-play chart. 33 songs are fresh, and none is left out.
- **BMS: THE BMS OF FIGHTERS eXtreme Violence (BOFXV), No.1 to No.149** (`h_fresh_bms_raw`,
  8.9 GB, 76 entry folders).
  - The BOF venue refuses agents, but the human may download from it.
  - There is no event-level readme.
  - 47 entries have a readme and 29 have none. Every readme was read. One team's forbids use
    outside BMS: おさかなりょーり！, "※このBMSのデータをBMSの範囲外で使用する事を禁じます。"
    ("using this BMS's data outside BMS is prohibited"). Its 2 songs are left out
    (`BOFXV_TERMS_LEFT_OUT` in `scripts/track_h/build_sets.py`). No other readme forbids
    local use. Two other lines were flagged:
    - Ponytail Record(s): "※商用での無断転載は禁止です。" (no commercial reposting without
      permission);
    - 除菌信託: a bonus chart, not to be used in the event's impressions (votes).

    The scan's two "AI" hits were BMS channel lines in text files.
  - 149 songs in 76 teams are fresh, and none is left out (148 have a title to compare).
- **osu!: `search-0cccb0b8`** (the human's osu-collect download, 100 `.osz`, 572 MB).
  - 74 sets are already in our osu! download (same beatmapset id). They stay in the main
    checkout's `search-0cccb0b8/`.
  - The other 26 were moved to `shared/datasets/osu/search-0cccb0b8/` (129 MB).
  - None of the 26 has the audio or title of a song in another set.
- **StepMania 5's MP3 reader** (the timing rule for StepMania charts over MP3s; H14,
  docs/DECISIONS.md 2026-12-13):
  - Source: `src/RageSoundReader_MP3.cpp` of github.com/stepmania/stepmania, branch `5_1-new`.
    It was read once, as one request to raw.githubusercontent.com, on 2026-12-13.
  - What it does:
    - `handle_first_frame()` returns early for an "Info" tag, so the frame is decoded as audio.
      The comment says this matches DWI/BASS, which "outputs a frame of silence".
    - It skips a "Xing" tag frame.
    - It reads no LAME encoder delay or padding.
    - Its position count starts at zero on the first decoded frame.
  - Used by `m2m.human.simfile.stepmania_mp3_lead`.

## 2026-12-16: the human's second batch (track F)

The human downloaded one StepMania pack, one BMS event in two folders and one osu! search. The
coordinator extracted them (no absolute paths, no `..`, no links; Japanese names as cp932). No
agent fetched any of them. Track F checked the terms, then deduplicated against every song we
hold (docs/tracks/F.md).

- **Deduplication** (`scripts/track_h/fresh_dedupe.py RAW --out ...`, reports in
  `shared/results/F/fresh/`): H13's rule, plus H13's fresh downloads as held songs. Each
  download of this batch is held for the ones checked after it (`FRESH_RAWS`), and a song with
  the audio or title of an earlier song of its own download is left out too.
- **StepMania: the pack "$recycle.bin"** (`h_fresh_sm2_raw`, 463 MB).
  - 81 song folders, each with an `.ssc` and Ogg audio; 79 also carry an `.sm`. Beside them,
    `pack.ini` and a banner.
  - No readme or licence file. `pack.ini` sets `SyncOffset=NULL`, so the pack is in null sync,
    not ITG's 9 ms. The music is copyrighted by its artists: local research only.
  - The reader takes the `.ssc`, as StepMania 5 does. Where both exist, the `.sm` gives the
    same notes within 0.02 ms (rounded BPMs); only edit charts differ.
  - No MP3, so the MP3 reader rule (H14) does not apply.
- **BMS: GO BACK 2 YOUR ROOTS 2018 CLIMAX (G2R2018)**, the BOF series' event of 2018. The
  readmes name it ("Event : GO BACK 2 YOUR ROOTS 2018 Climax", "bmsoffighters.net/g2r2018/").
  - The two folders are its two divisions: `h_fresh_bms2_raw/overground/` (75 team folders,
    12.9 GB) and `h_fresh_bms3_raw/underground/` (68, 12 GB). One team's readme signs
    "(overground軍)".
  - The venue refuses agents, but the human may download from it (H13).
  - No event-level readme. One readme's name was shortened by the extractor
    (`_renamed_by_extractor.tsv`), a `.txt`; no chart or sound was renamed.
- **Terms, BMS.** Every text file was searched for terms words, and each hit was read in
  context: 123 files in 56 overground teams, and 98 files plus one PDF in 50 underground teams.
  - The words: 禁, 無断, 転載, 再配布, 二次, 許可, 許諾, 商用, 営利, 著作, 権利, 利用, 使用, 規約,
    ライセンス, AI, 学習, 研究, 解析, and prohibit, forbid, permission, licence, copyright,
    redistribute, commercial, research, train, rights, terms, use.
  - The PDF (`__readme_sweetdreams.pdf`) holds credits and lyrics only.
  - 19 overground and 18 underground teams have no text file.
  - **Left out, two songs** (`BMS_EVENTS` in `scripts/track_h/build_sets.py`):
    - overground, 【急募】蝙蝠先生の連絡先, `[Yosk!]windsambaland`: the readme allows play
      videos, unmodified redistribution and difference charts, then "上記以外の内容で楽曲、
      およびBGAを使用したい場合は必ずYosk!へ連絡をください。" (for any other use of the music
      or BGA, contact Yosk!). Our use is not in the list.
    - underground, Abyssal Frontier, `requiem_sakamiya`: "※このBMSのデータをBMSの範囲外で使用
      する事を禁じます。" (using this BMS's data outside BMS is prohibited), the wording that
      left a BOFXV team out. The clause is in that song's readme, about "this BMS", so the
      team's other songs stay eligible.
  - **Flagged, kept** (nothing against local research use):
    - NU FACE: CC BY-NC 3.0;
    - 111234567hsteam (54cm): "お金が絡むことはやめてください。" (nothing involving money);
    - 猫箱喫茶店 (BACO): redistribution prohibited;
    - Ponytail Records: "※商用での無断転載は禁止です。" (as in BOFXV);
    - 馬☆鹿: commercial use by inquiry;
    - BMS作成友の会 in G2R2018: the composer writes that the track samples copyrighted games.
  - Shipped programs (`oggdec.exe` and two `.bat`) were never run; archives (`.zip`, `.rar`,
    `.7z`: templates, extras) were never opened.
  - **Left out, not by terms:** underground, 亞 神 / LostPuppet, an extraction artefact. Its
    folder name is probably Korean, and decoding it as cp932 swallowed the Windows backslash.
    So its 61 keysounds became files `ﾇﾐﾒ・1.wav` ... in the song folder, and none of the chart's
    names resolves. The coordinator kept it out (2026-12-16): the pools are fixed.
- **osu!: `search-ae4a5f36`** (the human's osu-collect download, 250 `.osz`, 1.6 GB). It was done
  when no file had changed for 30 minutes (quiet since 12:10 local time, checked at 12:41).
  - Under osu!'s rules, as before: osu! never trains the AI, no agent fetches osu! data, and
    map contents stay out of every agent's context (counts only; no titles were printed).
  - By the coordinator's rule, 6 sets were already in `shared/datasets/osu/` (same beatmapset
    id; none by audio alone). They stay in the main checkout's `search-ae4a5f36/`, beside the
    older `search-0cccb0b8/` leftovers.
  - The other 244 were moved to `shared/datasets/osu/search-ae4a5f36/` (1.5 GB).
  - Left out at the build by audio hash: 5 with the title of a song we hold (H13's StepMania
    pack 2, osu! 2, Bemuse 1) and 4 with the title of an earlier set of the same download. 2
    more are copies of an earlier set's audio; the builder counts one audio once.
