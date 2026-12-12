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
