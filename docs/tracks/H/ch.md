# Track H: the Clone Hero set (`tier_h_ch`)

Sub-task of track H (branch `track-h-ch`), 2026-12-11. Per-instrument human charts with the
parts' own audio, from Chorus Encore: the first human target for our split charts (drums,
guitar, bass, vocals, keys) and for the drum pads, cymbal flags included.

**In short.**
- 40 songs, one `.sng` package each (0.61 GB). Every song has four-lane pro drums, guitar and
  bass charted Easy to Expert and a pitched vocal part; 18 also chart keys.
- Every package ships a separate audio file per charted part (drums, bass, guitar, vocals; keys
  where charted), so the set has true stems.
- Items are 60 s excerpts of the stems' sample-exact mix, with the part stems beside it
  (`stems/<name>.flac`) and every chart in `human.json`. Split: 28 train, 12 held out
  (`build.split_of("ch", md5)`, fixed before any result).
- Convention offset, measured on the 28 train songs: the human notes come 2.19 ms early (lag
  −2.19 ms, 95 % interval [−2.61, −1.67], MAD 1.17 ms), so +2.19 ms is applied. The drums
  against their own stem agree (−1.66 ms, [−2.62, −1.05]).
- Each chart's own sync is in `case.json`: 10 items' drums are more than 5 ms off after the
  convention, 4 more than 10 ms (see "Per song").
- Requests to Chorus Encore: 273 in 18 minutes, serial, 2.5 s apart.

## The songs

Genre groups: rock 24, pop 6, electronic 5, rap 5. "Stems" lists the package's audio files per
pipeline stem. "Keys": `charted` (keys part and audio), `audio` (keys audio only). 1.1 GB built.

| # | Artist | Title | Genre | Min | MB | Split | Stems (files) | Bass audio | Keys | Charter |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10-Feet | Dai Zero Kan | Rock | 4.8 | 13.9 | train | bass: bass, drums: drums, guitar: guitar, piano: keys, vocals: vocals | `bass` | audio | Alpucat |
| 2 | Amaia Montero | 4" | Rock | 3.8 | 11.7 | heldout | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 3 | Architects | Learn to Live (V) | Metal | 4.1 | 9.5 | heldout | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Venxm/RockGamer |
| 4 | BAAD | Kimi ga Suki da to Sakebitai | Rock | 3.9 | 11.7 | heldout | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 5 | Baby Lasagna | Rim Tim Tagi Dim | Rock | 3.0 | 8.5 | heldout | bass: bass, drums: drums, guitar: guitar, piano: keys, vocals: vocals | `bass` | charted | Alpucat |
| 6 | Demi Lovato | Skin of My Teeth | Rock | 2.8 | 15.1 | train | bass: bass, drums: drums, guitar: guitar, vocals: vocals | `bass` |  | Alpucat |
| 7 | Demi Lovato | Eat Me (feat. Royal & the Serpent) | Rock | 3.1 | 17.3 | train | bass: bass, drums: drums, guitar: guitar, vocals: vocals | `bass` |  | Alpucat |
| 8 | Evanescence | Tourniquet | Rock | 4.6 | 14.5 | train | bass: bass, drums: drums, guitar: guitar, piano: keys, vocals: vocals | `bass` | charted | Alpucat |
| 9 | Ghost | Twenties | Rock | 3.7 | 9.1 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 10 | Gob | I Hear You Calling | Pop Punk | 3.4 | 14.3 | train | bass: bass, drums: drums_1+drums_2+drums_3+drums_4, guitar: guitar, vocals: vocals | `bass` |  | Mickelräven |
| 11 | Lemon Demon | You're at the Party | Rock | 5.3 | 16.0 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 12 | Metric | IOU | Rock | 4.3 | 16.4 | heldout | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 13 | Metric | Succexy | Rock | 3.2 | 9.5 | heldout | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 14 | OK Go | Do What You Want | Pop Rock | 3.1 | 12.4 | train | bass: bass, drums: drums_1+drums_2+drums_3+drums_4, guitar: guitar, vocals: vocals | `bass` |  | Mickelräven |
| 15 | Porter | Rinc�n Yucateco | Rock | 4.5 | 15.9 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 16 | Porter | Murciélago | Rock | 4.6 | 14.4 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 17 | Queen | Scandal | Rock | 4.8 | 14.3 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 18 | Sidney Gish | Impostor Syndrome | Indie Pop | 4.9 | 28.6 | heldout | bass: bass, drums: drums, guitar: guitar, other: song, vocals: vocals | `bass` |  | golacotiel |
| 19 | Siouxsie and the Banshees | Arabian Knights | Rock | 3.1 | 7.6 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Rulas |
| 20 | Slipknot | Psychosocial | Nu-Metal | 4.7 | 18.3 | train | bass: rhythm, drums: drums_1+drums_2+drums_3, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Harmonix, BrianTD9192 |
| 21 | The B-52's | Lava | Rock | 5.0 | 16.3 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 22 | The Last Shadow Puppets | Standing Next to Me | Rock | 2.3 | 7.5 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 23 | The Struts | Bulletproof Baby | Rock | 3.3 | 13.7 | train | bass: bass, drums: drums_1+drums_2+drums_3+drums_4, guitar: guitar, vocals: vocals | `bass` |  | Mickelräven |
| 24 | The Warning | Qué Más Quieres | Rock | 3.1 | 15.0 | train | bass: bass, drums: drums, guitar: guitar, vocals: vocals | `bass` |  | Alpucat |
| 25 | *Luna | 8.32 (feat. flower) | J-Pop | 4.1 | 12.4 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Raspberriel |
| 26 | ABBA | Gimme! Gimme! Gimme! (A Man After Midnight) | Pop | 4.9 | 21.0 | train | bass: bass, drums: drums_1+drums_2+drums_3+drums_4, guitar: guitar, other: song, vocals: vocals | `bass` |  | Mickelräven |
| 27 | Cleopatra Stratan | Zunea-Zunea | Pop | 3.0 | 16.4 | train | bass: bass, drums: drums, guitar: guitar, other: rhythm+song, piano: keys, vocals: vocals | `bass` | audio | Ismaya Melasrana & Sang Duta |
| 28 | Coldplay | Every Teardrop Is a Waterfall | Pop | 4.3 | 21.7 | heldout | bass: bass, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `bass` | charted | golacotiel, Harmonix |
| 29 | Maríafer | Por Nada | Pop | 4.0 | 15.0 | heldout | bass: bass, drums: drums_1+drums_2+drums_3, guitar: guitar, other: song, vocals: vocals | `bass` |  | AGLSolutions |
| 30 | Murasaki Shion | Acacia Syndrome | J-Pop | 3.7 | 52.7 | heldout | bass: bass, drums: drums, guitar: guitar, other: rhythm+song, piano: keys, vocals: vocals | `bass` | audio | SunnieD_ |
| 31 | Atrax | Hard To Love Feat Andy (Salsotto Rock Mix) | Electronic | 4.2 | 26.5 | heldout | bass: bass, drums: drums_1+drums_2+drums_3+drums_4, guitar: guitar, other: song, vocals: vocals | `bass` |  | Nero146, Naonemeu |
| 32 | Dschinghis Khan | Moscow | Pop/Dance/Electronic | 4.5 | 14.1 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 33 | FLAVOR FOLEY | Static (feat. Hatsune Miku) | Synth Pop | 4.1 | 14.4 | train | bass: bass, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `bass` | charted | 3-UP |
| 34 | Party Bois | True Confessional | Pop/Dance/Electronic | 3.3 | 11.1 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Harmonix |
| 35 | Silent Circle | Touch in the Night | Pop/Dance/Electronic | 3.6 | 11.1 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 36 | Beastie Boys | No Sleep till Brooklyn | Hiphop/Rap | 4.3 | 14.6 | heldout | bass: rhythm, drums: drums_1+drums_2+drums_3, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Harmonix |
| 37 | Bondan Prakoso & Fade 2 Black | Kroncong Protol | Hip-Hop/Rap | 4.2 | 13.0 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Niv47 |
| 38 | Kendrick Lamar | Money Trees (ft. Jay Rock) | Hip-Hop/Rap | 5.9 | 19.6 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, piano: keys, vocals: vocals | `rhythm` | charted | Rulas |
| 39 | Michael Christmas | Cross That Line | Hip-Hop/Rap | 3.0 | 8.7 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Harmonix |
| 40 | STL GLD | Good | Hip-Hop/Rap | 3.2 | 11.3 | train | bass: rhythm, drums: drums, guitar: guitar, other: song, vocals: vocals | `rhythm` |  | Harmonix |

Notes per part and difficulty over the whole song (a chord counts each of its notes; an
excerpt holds about a quarter). Vocals: one chart; slides in brackets
are notes, not onsets (`slides` in `human.json`). Flags summed over every chart of the song.

| # | Song | Drums E/M/H/X | Guitar E/M/H/X | Bass E/M/H/X | Keys E/M/H/X | Vocals: notes (slides) | Flags (all parts) |
|---|---|---|---|---|---|---|---|
| 1 | 10-Feet – Dai Zero Kan | 647/903/1562/1713 | 217/1041/1359/1363 | 395/766/990/995 |  | 415 (17) | cymbal 1353, unpitched 32 |
| 2 | Amaia Montero – 4" | 796/984/1737/1750 | 202/764/1390/1400 | 190/567/825/830 | 51/101/101/151 | 618 (44) | cymbal 3104 |
| 3 | Architects – Learn to Live (V) | 742/874/1330/1744 | 343/799/1159/1702 | 245/414/619/783 |  | 342 (0) | cymbal 1798, double_kick 6, unpitched 342 |
| 4 | BAAD – Kimi ga Suki da to S | 719/911/1258/1298 | 239/657/1210/1238 | 228/436/645/859 | 109/321/434/467 | 471 (47) | cymbal 1858 |
| 5 | Baby Lasagna – Rim Tim Tagi Dim | 449/557/842/958 | 130/478/576/650 | 210/472/529/681 | 174/490/746/946 | 363 (19) | cymbal 1104, double_kick 11, unpitched 2 |
| 6 | Demi Lovato – Skin of My Teeth | 476/597/951/1031 | 159/662/816/819 | 210/480/596/620 |  | 373 (56) | cymbal 982, open 10 |
| 7 | Demi Lovato – Eat Me (feat. Royal  | 592/684/937/1089 | 220/758/848/848 | 213/383/425/425 |  | 423 (6) | cymbal 1611, open 4, unpitched 8 |
| 8 | Evanescence – Tourniquet | 483/583/1046/1376 | 147/386/632/955 | 162/293/531/757 | 131/221/221/224 | 255 (52) | cymbal 1892, unpitched 4 |
| 9 | Ghost – Twenties | 290/855/1099/1437 | 207/435/787/995 | 189/447/641/784 | 71/125/163/191 | 361 (18) | cymbal 1690, double_kick 46, unpitched 11 |
| 10 | Gob – I Hear You Calling | 420/679/946/1146 | 419/941/1154/1515 | 437/654/758/888 |  | 374 (32) | cymbal 1082, five_lane 82, open 875 |
| 11 | Lemon Demon – You're at the Party | 1034/1194/2084/2165 | 272/489/797/923 | 301/471/609/640 | 381/859/1333/1584 | 581 (86) | cymbal 1931, disco_flip 193, unpitched 29 |
| 12 | Metric – IOU | 821/984/1648/1895 | 315/923/1366/1633 | 258/514/763/870 | 201/363/377/378 | 287 (49) | cymbal 3072 |
| 13 | Metric – Succexy | 410/658/1011/1391 | 216/536/601/768 | 169/222/329/426 | 90/152/152/262 | 353 (6) | cymbal 1529, disco_flip 413 |
| 14 | OK Go – Do What You Want | 441/798/1066/1208 | 254/436/600/760 | 276/398/483/602 |  | 375 (35) | cymbal 1573, five_lane 15, open 257, unpitched 82 |
| 15 | Porter – Rinc�n Yucateco | 471/562/928/1167 | 175/431/754/1011 | 272/408/712/730 | 171/366/561/575 | 333 (96) | cymbal 1797 |
| 16 | Porter – Murciélago | 509/1088/1187/1628 | 143/482/1059/1226 | 139/303/677/800 | 91/172/425/478 | 214 (62) | cymbal 2658, disco_flip 500 |
| 17 | Queen – Scandal | 682/907/1451/1540 | 128/414/601/709 | 227/427/845/905 | 131/477/629/635 | 409 (117) | cymbal 2432, unpitched 1 |
| 18 | Sidney Gish – Impostor Syndrome | 769/1205/1361/1562 | 436/848/1105/1408 | 168/268/335/335 |  | 606 (55) | cymbal 2921, open 136, tap 482, unpitched 26 |
| 19 | Siouxsie and the – Arabian Knights | 506/695/1302/1330 | 133/320/360/441 | 185/369/554/741 |  | 223 (11) | cymbal 1239, unpitched 19 |
| 20 | Slipknot – Psychosocial | 743/1093/1502/2108 | 319/874/1420/1937 | 298/509/921/1179 |  | 467 (38) | cymbal 2014, double_kick 86, unpitched 301 |
| 21 | The B-52's – Lava | 965/1218/1652/1860 | 268/848/1367/1485 | 259/350/638/699 | 160/320/320/320 | 410 (54) | cymbal 2902, unpitched 122 |
| 22 | The Last Shadow  – Standing Next to Me | 376/634/812/1276 | 138/573/746/951 | 188/298/377/417 | 65/96/99/102 | 251 (43) | cymbal 1594 |
| 23 | The Struts – Bulletproof Baby | 347/579/750/1099 | 171/321/491/598 | 189/295/405/495 |  | 488 (109) | cymbal 1600, five_lane 22, open 184, tap 23, unpitched 10 |
| 24 | The Warning – Qué Más Quieres | 264/720/1102/1186 | 330/1403/1526/1526 | 221/479/547/562 |  | 345 (23) | cymbal 845, open 4 |
| 25 | *Luna – 8.32 (feat. flower) | 622/892/1229/1554 | 479/841/1126/1606 | 381/407/564/714 |  | 616 (117) | cymbal 2080, disco_flip 23, double_kick 2, open 113, tap 1524 |
| 26 | ABBA – Gimme! Gimme! Gimme! | 533/1067/1588/1871 | 376/634/888/1014 | 467/694/925/1067 |  | 417 (53) | cymbal 2602, five_lane 20, open 79, tap 1200 |
| 27 | Cleopatra Strata – Zunea-Zunea | 582/967/1084/1132 | 243/304/375/499 | 251/276/343/356 |  | 448 (18) | cymbal 2304, open 112 |
| 28 | Coldplay – Every Teardrop Is a  | 597/748/1127/1427 | 250/729/1236/2310 | 124/219/275/324 | 136/255/931/1231 | 369 (63) | cymbal 2599, open 1, unpitched 1 |
| 29 | Maríafer – Por Nada | 639/875/1410/1548 | 227/597/942/1229 | 234/405/704/790 |  | 675 (110) | cymbal 2643, unpitched 1 |
| 30 | Murasaki Shion – Acacia Syndrome | 609/876/1351/1588 | 298/444/596/767 | 259/384/642/900 |  | 569 (6) | cymbal 2127, open 192, tap 19, unpitched 2 |
| 31 | Atrax – Hard To Love Feat An | 488/586/1027/1121 | 248/703/1118/1173 | 265/526/595/595 |  | 419 (116) | cymbal 1505, tap 510 |
| 32 | Dschinghis Khan – Moscow | 862/1151/1753/1787 | 249/557/971/1342 | 145/293/588/612 | 252/471/639/721 | 562 (32) | cymbal 3234, unpitched 15 |
| 33 | FLAVOR FOLEY – Static (feat. Hatsun | 573/899/1207/1522 | 344/747/981/1156 | 245/370/484/506 | 292/751/1012/1126 | 744 (39) | cymbal 2115, open 3, tap 1890, unpitched 1 |
| 34 | Party Bois – True Confessional | 857/997/1070/1760 | 161/401/527/690 | 128/203/276/312 |  | 581 (92) | cymbal 3439, disco_flip 1463 |
| 35 | Silent Circle – Touch in the Night | 533/728/1155/1553 | 195/441/818/902 | 198/399/776/782 | 227/443/625/685 | 255 (37) | cymbal 2339, disco_flip 784 |
| 36 | Beastie Boys – No Sleep till Brookl | 549/887/1053/1286 | 116/297/397/542 | 106/198/250/250 |  | 485 (0) | cymbal 2180, unpitched 485 |
| 37 | Bondan Prakoso & – Kroncong Protol | 483/563/1140/1235 | 422/522/872/1132 | 223/228/301/354 |  | 531 (53) | cymbal 1956, unpitched 291 |
| 38 | Kendrick Lamar – Money Trees (ft. Jay | 964/1100/1861/2013 | 415/932/932/1140 | 217/314/315/315 | 235/470/470/832 | 1105 (58) | cymbal 4820, unpitched 578 |
| 39 | Michael Christma – Cross That Line | 333/438/495/590 | 96/206/291/351 | 72/103/123/139 |  | 588 (11) | cymbal 1025, unpitched 406 |
| 40 | STL GLD – Good | 274/343/655/863 | 204/446/446/446 | 180/275/416/473 |  | 539 (4) | cymbal 733, unpitched 429 |

## How the songs were chosen

**API.** From the site's own bundle (`www.enchor.us`, `main.df55303ab58c68c6.js`), not guessed:
`POST https://api.enchor.us/v1/search/advanced` takes the advanced-search form (`instrument`,
`difficulty`, `drumType` one of fourLane/fourLanePro/fiveLane, `drumsReviewed`, `genre` as
`{value, exact, exclude}`, `hasVocals`, `per_page` up to 250, `page`, `source` one of
website/bridge/api, ...). A result carries `md5`, `chartId`, `name`, `artist`, `genre`,
`charter`, `song_length` (ms), `drumsReviewed`, `hasVideoBackground`, `encoderVersion`, the
song.ini fields (`pro_drums`, `delay`, `diff_*`, ...) and `notesData` with `drumType` (0, 1, 2
in the order above), `hasVocals`, `instruments`, and `noteCounts` per instrument and
difficulty (vocals are not an instrument there: `hasVocals` says it). The package is
`https://files.enchor.us/[charts/v<encoderVersion>/]<md5>[_novideo].sng`, `_novideo` only when
the chart has a video (`<md5>_novideo.sng` is a 404 otherwise; sources.md corrected).

**Client.** `scripts/track_h/chorus.py` (run with `python -I`): every request one at a time,
2.5 s apart, logged to `h_chorus_raw/requests.jsonl`; searches say `source: "api"`; a package's
header is read first by a 64 KB range request (`clonehero.read_sng_index`), so its stems and
size are known before the download; downloads stop before 1.5 GB.

**Steps.**
1. 14 searches with `hasVocals: true`, `modchart: false`: genre rock, metal, punk, pop,
   electro, dance, hip hop and rap with `drumsReviewed: true` (instrument drums, fourLanePro);
   then pop, electro, hip hop, rap and metal without review (instrument bass, so bass exists),
   100 per page. 679 results.
2. Full band: drums, guitar and bass each with notes at Easy, Medium, Hard and Expert in
   `noteCounts`, `hasVocals`, 2 to 6 minutes: 478 charts, 462 songs after keeping one chart per
   song (reviewed, then pro, then fewest scanner issues, then newest).
3. Stems: the headers of 219 candidates, walked in the choice's order (pop, electronic, rap,
   then rock), at most 60 pop and 35 each of electronic and rap. 60 of 219 ship an audio file
   per charted part. Within a genre, candidates whose uploader had stems before (or that have
   no uploader account, or a pro-drums difficulty) were probed first; this only ordered probes.
4. The set: full stems; then genre by quota (pop 6, electronic 5, rap 5, rock the rest);
   at most 3 songs per artist (2 at most in the result); then reviewed, pro, fewest issues.

**Drums reviewed.** Only 3 of the 40 have `drumsReviewed`: the reviewed charts rarely ship
stems (4 of 43 probed). The brief ranks stems before genre and asks for review "if the API has
it" as a preference, so stems won. All 40 are four-lane pro by the scanner's reading.

**`rhythm` is the bass.** 23 packages have no `bass` file but a `rhythm` one and no rhythm
part charted: Frets on Fire's naming for the bass audio, which Rock Band conversions keep.
The builder treats such `rhythm` as the bass stem (`sets.ch_stem_groups`). Checked on the
decoded files: a `rhythm` file used as bass holds 85 to 100 % of its energy below 250 Hz
(median 96 %, 23 songs), as the `bass` files do (68 to 100 %, median 98 %, 17 songs) and the
guitar files do not (median 23 %).

## Reader changes (`m2m.human.clonehero`; for the lead)

Checked against the site's own scanner on all 40 packages: its `noteCounts` count drum notes
one by one and a guitar or bass chord once. Before these changes the drum charts of 4 songs
were 2 to 32 notes short per difficulty (item 5) and 13 songs had no cymbal flag (item 4);
after them all 480 part/difficulty counts agree (drum notes; guitar and bass onsets, so open
notes and taps are neither lost nor doubled).

1. **`.sng` header alone** (`read_sng_index`): files, sizes and song.ini keys from the first
   bytes, `SngTruncated(need)` when more are needed, for range requests. Real packages count
   each section's own 8-byte count field in its length; the reader now checks that strictly
   (the test fixture had it the other way), and refuses implausible counts and file names
   with a path.
2. **Open notes in MIDI**: Phase Shift SysEx phrases (`PS\0\0 <diff> 01 <on>`, diff 0xFF for
   all), and `[ENHANCED_OPENS]` with the note one below green. Without that event, notes
   40 to 59 are hand animations and stay skipped. 1970 open notes in 13 songs; the
   packages' song.ini says `sysex_open_bass` where it applies.
3. **Taps in MIDI**: SysEx type 4 phrases and note 104 (`tap`).
4. **Pro drums without `pro_drums`**: 13 of 40 songs have tom markers (110-112) and no
   `pro_drums` key, and lost every cymbal flag. A chart is now pro when song.ini says so or
   when it has tom markers (`.chart`: cymbal markers 66-68), as the site's scanner decides.
5. **Five-lane green in MIDI** (base + 5: 65, 77, 89, 101), a floor tom, read as lane 4 with
   `five_lane` (the `.chart` reader already did). 4 songs; this is the drum notes they lost.
6. **Disco flip**: `[mix <d> drums<n>d]` until the next mix event of that difficulty swaps red
   (the hi-hat there) and a yellow cymbal (the snare), flag `disco_flip` (3376 notes, 6 songs).
7. **Drum dynamics**: after `[ENABLE_CHART_DYNAMICS]`, velocity 127 `accent`, 1 `ghost`.
8. **Vocals**: syllables from lyric events or plain text events (Coldplay's file has them as
   text). `+` is a slide (`slide`; 1884 notes): no new syllable, so no onset; it stays a note
   for the pitch line and the syllable it continues is held to its end. `#` and `^` endings
   are spoken (`unpitched`; 3198 notes, mostly the rap songs). Every vocal note keeps its
   release (`end_time`), a tap too; only a long one is a hold. Syllables are not kept.
9. **Names** lose Clone Hero's rich-text tags (`<color=#FF69B4>R</color>...`).

**Builder changes** (`m2m.human.build`, `BUILDER_VERSION` 0.2.0, format `m2m-human/0.2`):
- notes gain two fields, `sound` (MIDI note; a vocal note's pitch) and `attrs` (the flags
  above, or null); a tap's release is `attrs.release_sample`. Positions 0 to 4 are unchanged,
  so `score.human_charts` reads both formats;
- slides go to a chart's `slides` list, not `notes`, so onset scores never see them;
- `mix_parts`: the mix and the part stems with one gain, so the stems add up to the mix;
- `song_offset_ms(..., span)`: the envelope over a window (four minutes at 48 kHz took 2 GB).

## The set

`shared/datasets/tier_h_ch/<item>/`, item id `build.item_id("ch", md5)`:
- `audio.flac`: 60 s of the mix of every audio file in the package (crowd left out; none of
  the 40 has one), centred on the charts' notes, 48 kHz stereo (Opus decodes at 48 kHz; every
  stem of every song had the same rate);
- `stems/<name>.flac`: the same samples of each part, named as the pipeline's stems: `drums`
  (all `drums_*` files), `bass` (`bass`, or `rhythm` as above), `guitar`, `vocals`
  (`vocals_*`), `piano` (`keys`), `other` (`song`, and `rhythm` when it is no bass). They add
  up to `audio.flac` within rounding;
- `human.json`: every chart of the modes `ch-drums`, `ch-guitar`, `ch-bass`, `ch-keys`
  (Easy to Expert) and `ch-vocals` (one chart: Rock Band's vocal difficulties share their
  notes), times in samples of `audio.flac` with the convention offset applied;
- `case.json`: terms, the package's md5 and sha256, chart id, charter, genre, song.ini's
  timing keys, the stem files per stem, each file's length, the mix gain, the song's own lags
  (diagnostics), the decode of every file, the split.

**Mix gain.** Played at unity, the stems' sum clips in most songs (Clone Hero sets each stem's
volume); `mix_parts` scales the mix and every part by one gain (in `case.json`), so the
balance is the package's. The gain is 1 in 7 songs, otherwise 0.40 to 0.98 (median 0.77).

**Stem lengths.** The files of a package start together but need not end together: the
spread is in `case.json` (`stem_length_spread_ms`). 35 packages have files of one length.
The others: Baby Lasagna 47 ms, FLAVOR FOLEY 0.6 s, Evanescence 1.0 s, *Luna 9.0 s (the drum
file runs on), and Metric's "Succexy", whose `song` file is a 5 s intro and `keys` 120 s long
(silent tails cut). It moves no time: every file is
played from its first sample, as the game does.

## Convention offset

Per song, `build.song_offset_ms` (stage 6's attack-start envelope, bias removed, against the
human onsets, ±80 ms) over 120 s centred where the excerpt is cut: every chart's onsets
(slides left out) against the mix, and each part's onsets against its own stem. Per
convention, `build.convention` over the train songs: the median, a bootstrap interval over
songs, the MAD. Applied: the whole-song value, one constant for the source (the game's
decoder and the files' Opus pre-skip act on every part alike). The per-part values are
reported, not applied.

| Onsets against | Songs | Lag median (ms) | 95 % interval (bootstrap over songs) | MAD (ms) | All songs: median | held out: median |
|---|---|---|---|---|---|---|
| song (mix) | 28 | -2.19 | [-2.61, -1.67] | 1.17 | -2.19 (n=40) | -1.92 (n=12) |
| drums (own stem) | 28 | -1.66 | [-2.62, -1.05] | 1.16 | -1.41 (n=40) | -1.16 (n=12) |
| guitar (own stem) | 28 | -1.70 | [-3.20, +2.31] | 3.23 | -0.33 (n=40) | +1.52 (n=12) |
| bass (own stem) | 28 | -4.97 | [-10.88, -2.41] | 5.65 | -4.67 (n=40) | -2.47 (n=12) |
| keys (own stem) | 12 | -2.66 | [-8.30, +3.57] | 5.64 | -3.21 (n=18) | -4.44 (n=6) |
| vocals (own stem) | 28 | +3.54 | [-2.13, +19.30] | 8.68 | +6.15 (n=40) | +15.06 (n=12) |

**Reading.**
- The whole song and the drums agree within their intervals. The drums against their own
  stem are the cleanest measure (sharp attacks, nothing else in the stem). With +2.19 ms
  applied, the median lag on the 40 items themselves (60 s, `excerpt_measured_lag_ms` in
  `case.json`) is +0.45 ms for the drums against `stems/drums.flac` and +0.15 ms for every
  chart against `audio.flac`. The convention is known to about ±0.5 ms.
- Guitar agrees, with a wider spread. Bass reads −5 ms (MAD 5.7): the 512-point flux envelope
  finds a bass attack late, so the bass notes look early; that is the measure, not the charts.
  Vocals read +3.5 ms on train songs and +15 ms on the held-out ones (MAD 8.7): Rock Band
  charts a sung note on its vowel, after the consonant whose flux the envelope finds
  (`m2m.vocal_ref` times vocals at the vowel too), and screamed or spoken parts have no clear
  attack (Architects +53 ms: every syllable unpitched). Per-part offsets are not applied: the
  game moves no part against another.
- **Per song** (diagnostics, never applied): 9 songs lag by more than 5 ms over 120 s
  (Michael Christmas −26, Dschinghis Khan +12, Slipknot −10, Demi Lovato's "Skin of My Teeth"
  −10, The Last Shadow Puppets −10, Beastie Boys +10, Queen +9, Porter's "Rincón Yucateco" −9,
  Coldplay −5). On the excerpts, 10 items' drums are more than 5 ms off and 4 more than
  10 ms (Michael Christmas −23.6, Dschinghis Khan +20.0, Beastie Boys +12.6, Queen +11.7).
  That is each chart's own sync: a charter's offset, or a tempo map drifting against the
  audio (Dschinghis Khan: +12 over 120 s, +20 at the excerpt). The same lag in the drums and
  in the whole song says the chart, not a part, is off.

### Lags per song

ms; negative: the human notes are early. Song to Keys: over 120 s, before the convention (the
convention's inputs). Excerpt: on the item, after the convention.

| # | Song | Split | Song | Drums | Guitar | Bass | Vocals | Keys | Excerpt: drums | Excerpt: mix | Mix gain |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10-Feet – Dai Zero Kan | train | -0.4 | -0.3 | +2.6 | +10.7 | -1.1 | – | +1.7 | +1.7 | 0.62 |
| 2 | Amaia Montero – 4" | heldout | +2.4 | +3.7 | +2.5 | -0.6 | +0.6 | +2.9 | +4.3 | +3.5 | 1.00 |
| 3 | Architects – Learn to Live (V) | heldout | +4.2 | +4.5 | +3.8 | +14.0 | +52.6 | – | +6.5 | +3.3 | 0.71 |
| 4 | BAAD – Kimi ga Suki da to S | heldout | -2.5 | -2.4 | -3.4 | -33.2 | +23.7 | -3.9 | +0.3 | +0.2 | 0.95 |
| 5 | Baby Lasagna – Rim Tim Tagi Dim | heldout | -1.6 | -1.3 | -3.4 | -1.7 | -2.5 | -2.2 | +0.4 | +0.2 | 0.75 |
| 6 | Demi Lovato – Skin of My Teeth | train | -10.1 | -9.7 | -12.4 | -10.5 | -10.8 | – | -7.5 | -7.9 | 0.68 |
| 7 | Demi Lovato – Eat Me (feat. Royal  | train | -3.2 | -2.8 | -3.6 | -4.9 | -4.0 | – | -0.7 | -1.2 | 0.58 |
| 8 | Evanescence – Tourniquet | train | -0.3 | +0.4 | -1.5 | +0.8 | -0.9 | -2.0 | +2.8 | +2.3 | 0.56 |
| 9 | Ghost – Twenties | train | +0.6 | +1.0 | -0.0 | -1.7 | +5.6 | -1.3 | +3.5 | +3.4 | 0.95 |
| 10 | Gob – I Hear You Calling | train | -2.6 | -2.4 | -3.8 | -4.4 | -2.1 | – | -0.8 | -1.5 | 1.00 |
| 11 | Lemon Demon – You're at the Party | train | -2.2 | -1.5 | -12.6 | -2.5 | +10.7 | -2.8 | +0.5 | -0.1 | 1.00 |
| 12 | Metric – IOU | heldout | -4.2 | -4.1 | -7.7 | -5.5 | -0.8 | -5.0 | -2.4 | -4.4 | 0.72 |
| 13 | Metric – Succexy | heldout | -4.2 | -3.8 | -13.9 | -5.2 | +38.3 | -5.0 | -1.4 | -1.9 | 0.90 |
| 14 | OK Go – Do What You Want | train | +1.0 | -2.8 | +4.8 | -5.3 | +27.3 | – | -2.8 | -2.9 | 1.00 |
| 15 | Porter – Rinc�n Yucateco | train | -8.7 | -8.6 | -22.9 | -25.8 | +6.7 | -21.7 | -8.4 | -9.8 | 0.98 |
| 16 | Porter – Murciélago | train | -2.0 | -1.1 | -4.1 | -3.1 | +27.4 | -6.0 | +0.2 | +7.1 | 0.70 |
| 17 | Queen – Scandal | train | +9.2 | +9.7 | +8.5 | -11.6 | +9.2 | +8.5 | +11.7 | +11.4 | 0.63 |
| 18 | Sidney Gish – Impostor Syndrome | heldout | +0.7 | +3.4 | +1.6 | -11.0 | +13.1 | – | +5.6 | +3.1 | 0.51 |
| 19 | Siouxsie and the – Arabian Knights | train | -2.4 | -1.0 | -3.3 | -14.2 | +32.6 | – | +1.3 | +1.2 | 0.76 |
| 20 | Slipknot – Psychosocial | train | -10.1 | -9.1 | +4.0 | -9.8 | +24.2 | – | -6.4 | -7.2 | 0.67 |
| 21 | The B-52's – Lava | train | -4.4 | -3.8 | +8.5 | +14.5 | -3.5 | +18.6 | -3.2 | -3.9 | 0.71 |
| 22 | The Last Shadow  – Standing Next to Me | train | -9.7 | -9.6 | -0.1 | -0.7 | +51.7 | -10.6 | -7.0 | -7.1 | 1.00 |
| 23 | The Struts – Bulletproof Baby | train | -3.6 | -2.9 | -4.5 | -5.0 | +32.4 | – | -0.6 | -1.4 | 1.00 |
| 24 | The Warning – Qué Más Quieres | train | -1.6 | -1.3 | -2.4 | -3.5 | +25.8 | – | +1.0 | +0.7 | 0.79 |
| 25 | *Luna – 8.32 (feat. flower) | train | -2.6 | -1.8 | -3.1 | -34.5 | -10.0 | – | +0.4 | -0.4 | 0.44 |
| 26 | ABBA – Gimme! Gimme! Gimme! | train | +1.7 | +1.9 | +8.1 | +2.6 | +1.5 | – | +4.0 | +3.6 | 0.84 |
| 27 | Cleopatra Strata – Zunea-Zunea | train | -2.6 | -2.4 | -1.9 | -73.5 | +25.1 | – | -0.2 | -0.5 | 0.77 |
| 28 | Coldplay – Every Teardrop Is a  | heldout | -5.2 | -2.4 | +7.5 | +7.2 | +18.6 | -7.3 | -0.5 | -3.4 | 0.95 |
| 29 | Maríafer – Por Nada | heldout | -2.3 | -1.0 | -0.6 | +18.7 | -19.3 | – | +1.4 | +0.2 | 0.40 |
| 30 | Murasaki Shion – Acacia Syndrome | heldout | -3.3 | -3.7 | +3.1 | -16.5 | -4.9 | – | -1.4 | -1.0 | 0.46 |
| 31 | Atrax – Hard To Love Feat An | heldout | +2.5 | +2.9 | +1.4 | -3.3 | +17.0 | – | +4.8 | +4.8 | 0.85 |
| 32 | Dschinghis Khan – Moscow | train | +11.9 | +12.3 | +12.6 | -16.9 | +38.3 | +16.9 | +20.0 | +19.8 | 0.87 |
| 33 | FLAVOR FOLEY – Static (feat. Hatsun | train | -1.9 | -1.3 | +6.4 | -18.1 | -10.6 | -2.5 | +0.9 | +0.1 | 0.43 |
| 34 | Party Bois – True Confessional | train | -1.9 | -1.3 | +6.0 | +8.3 | +1.0 | – | +1.4 | +1.0 | 0.65 |
| 35 | Silent Circle – Touch in the Night | train | -2.2 | -1.9 | -3.0 | -11.2 | -2.8 | -3.6 | +0.5 | +0.1 | 0.89 |
| 36 | Beastie Boys – No Sleep till Brookl | heldout | +9.7 | +10.3 | +31.7 | +8.9 | +21.0 | – | +12.6 | +12.0 | 0.72 |
| 37 | Bondan Prakoso & – Kroncong Protol | train | -2.2 | -2.2 | +2.0 | -9.3 | -2.2 | – | -0.2 | -0.1 | 0.94 |
| 38 | Kendrick Lamar – Money Trees (ft. Jay | train | -1.4 | -1.0 | -3.1 | -2.3 | +14.4 | -38.0 | +1.1 | +0.7 | 1.00 |
| 39 | Michael Christma – Cross That Line | train | -26.3 | -25.8 | +0.3 | -41.4 | -4.0 | – | -23.6 | -24.4 | 0.86 |
| 40 | STL GLD – Good | train | -1.8 | -1.0 | -6.4 | -0.8 | -6.3 | – | +1.2 | +0.4 | 0.73 |

## Problems

1. **Six charts credit Harmonix** (Slipknot, Coldplay, Party Bois, Beastie Boys, Michael
   Christmas, STL GLD): official Rock Band or Rock Band Network charts and multitracks shared
   on the site, not community customs. Their audio stays in `shared/` like the rest; whether
   they belong in a set of customs is the lead's call (open question 1).
2. **Per-chart sync** (above): 4 items are more than 10 ms off. At 5 and 10 ms these charts
   would score our timing against the charter's.
3. **Mix level.** The summed stems clip in 33 songs, so the mix is scaled (one gain for mix
   and stems). Clone Hero mixes at the player's per-stem volumes; the balance here is the
   package's at unity.
4. **Few reviewed drums**: 3 of 40 (stems were ranked first).
5. **Vocals of the rap and metal songs** are mostly `unpitched` (Beastie Boys 485 of 485,
   Architects 342 of 342, Michael Christmas 406 of 588): onsets, but no pitch line.
6. **Every chart is `notes.mid`.** The `.chart` path was not exercised on real files here (1 of
   219 probed packages had a `notes.chart`).
7. **Disco flip** follows Rock Band's documentation (red is the hi-hat, a yellow cymbal the
   snare); it is not checked against Clone Hero's own reading. 6 songs, 3376 notes.
8. **Metadata.** One title arrives with a broken character from upstream ("Rinc�n Yucateco").
   For the 4 five-lane songs the API's `five_lane_drums` is false while the package's own
   song.ini says true; the reader follows the package and its notes.
9. **Memory.** The onset envelope over a whole song at 48 kHz took 2 GB; the lags are measured
   over 120 s (1.7 GB peak per song), one song at a time. The build took about 40 minutes.

## Open questions

1. **Keep the six Harmonix-credited songs?** They are probably the most carefully charted of
   the set. If they go, 20 more probed packages with full stems are known (`probes.json`),
   within the 1.5 GB budget (0.61 GB used).
2. **Tight tolerances on off-sync charts.** Drop the 5 and 10 ms keys for items whose
   `excerpt_measured_lag_ms.drums` is beyond ±5 ms (10 items), as Tier B scores loose truth at
   20 and 50 ms only? Or report the keys with and without them?
3. **Vocal pitch.** `human.json` now carries each vocal note's MIDI pitch (`sound`), its
   release (`attrs.release_sample` for taps, `end_sample` for holds), `unpitched`, and the
   slides apart. Is that the shape `close_pitch_cents_mad` wants?
4. **Vocal tiers.** Rock Band vocals have one note list for every difficulty, so `ch-vocals`
   has one chart (named Expert). Pair it with each of our vocal tiers by density instead?
5. **Keys as `piano`.** Clone Hero keys are often synths or organ; the pipeline's stem names
   have no keys. `piano` was the closest.
6. **Contract.** If the set goes into `bench/BENCHMARK.md`, a row for the datasets table:

   ```diff
   +| `tier_h_ch` | Per-instrument closeness to human charts (Clone Hero / Rock Band) | 40 songs from Chorus Encore (user-made customs, 6 credit Harmonix; music copyrighted: local only), 60 s excerpts at 48 kHz with the parts' own audio as stems; drums (pro, cymbal flags), guitar, bass, keys Easy to Expert and pitched vocals in `human.json` (m2m-human/0.2). Times: chart time plus one measured convention offset (+2.19 ms, ±0.5); each item's own sync lag in `case.json`. 28 train, 12 held out (docs/tracks/H/ch.md). |
   ```

## Reproduce

```
direnv exec . python -I scripts/track_h/chorus.py search rock_rev --genre rock --instrument drums --drums-reviewed
# ... the 14 searches (h_chorus_raw/search/*.json hold each request), then:
direnv exec . python -I scripts/track_h/chorus.py candidates
direnv exec . python -I scripts/track_h/chorus.py probe --limit 70   # repeated to 219 probes
direnv exec . python -I scripts/track_h/chorus.py choose --n 40
direnv exec . python -I scripts/track_h/chorus.py download
direnv exec . python -I scripts/track_h/build_sets.py ch
```

The download is reproducible from `h_chorus_raw/manifest.json` (md5, url, sha256 per
package); the charts may change upstream, the sha256 says which file was used. The build is
deterministic given the packages (stage 0's decode, cached by file hash).
