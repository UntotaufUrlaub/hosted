# Crate: YouTube music discovery and collection

Crate is a single-page web app for discovering music on YouTube on an Android phone. You collect YouTube links (videos, playlists, channels) into a backlog. Crate plays them in short rounds that repeat, so songs become familiar. You judge each song with a swipe. Songs you love end up in an exportable list; songs you don't are dropped and logged.

- **Live:** https://untotaufurlaub.github.io/hosted/crate/
- **Code:** one file, [`index.html`](index.html) (HTML + CSS + JS, no build step, no server).
- **Tests:** [`tests/`](tests/) (headless Chrome via Playwright, with a fake YouTube player and API).
- **Version:** shown next to the title and at the bottom of Settings (e.g. `v2.11 · 2026-12-03`). Bump it with every change so the user can tell whether the phone has the new build.

---

## 1. The idea in one paragraph

Discovery needs both **variety** and **repetition**. Crate samples a round of N songs (default 10) from the backlog and loops it, swapping in a few new songs per pass. Every play is counted. After a song has used up its plays (default 10), it leaves rotation on its own: into **Keep suggestions** if you ever soft-kept it, otherwise into **Undecided** (stored as `ignore`), or **dropped** if you only ever soft-dropped it. You can decide earlier with a swipe. Hard keeps leave rotation and go into an exportable list. Downloading isn't possible (YouTube's terms forbid it, and a web page can't do it anyway).

## 2. Setup for a user

1. **Hosting:** GitHub Pages from this repository (`main`, root), so the app lives at `/hosted/crate/`. It must be served over http(s): YouTube refuses to play inside a local file, and Claude's artifact hosting blocks YouTube embeds and API calls.
2. **API key** (YouTube Data API v3, free, 10,000 units/day): needed for playlists, channels, Discover, subscriptions, splitting and description embeddings. Single videos work without one (via noembed.com).
   - Google Cloud Console → new project → enable "YouTube Data API v3" → Credentials → API key.
   - **Website restriction must be `https://untotaufurlaub.github.io/*`**, i.e. the origin only. Brave sends only the origin as referrer for cross-site requests, so a path-specific rule like `/hosted/*` gets blocked.
   - API restriction: YouTube Data API v3 only.
   - Paste the key in Crate → Settings. It's stored only in the browser, and it's included in backup files.
3. **Brave on Android:** Settings → Media → enable background video playback. This is what keeps music playing with the screen locked; it was a base requirement.

## 3. Features and their exact rules

### Swipes and buttons (Play tab)
| Gesture | Button | Effect |
|---|---|---|
| ← left | Drop | Status `dropped`, logged in Drops, round slot refilled, next song plays |
| → right | Hard keep | Status `hard` (Keeps tab, exportable), out of rotation. The current song keeps playing, then its slot is refilled |
| ↑ up | Soft keep | +1 `soft`; counts as `bonus` (default 2) plays |
| ↓ down | Soft drop | +1 `sdrop`; counts as `bonus` plays; skips to the next song |

Sideways = final decisions, up/down = soft (mirrored on purpose). The transport row has: Undo, Previous, Play/Pause, Next, **Later** (send back to the backlog). "New round" sits next to the "This round" heading. Undo is a stack (40 entries) that restores the item, the drop log and the round.

### Play counting and the play limit
- A play counts once per playback, after `min(countAfter (30 s), 50 % of the duration)`, or when the song ends. For split parts, time is measured relative to the part.
- `eff = plays + bonus × (soft + sdrop)`. When `eff ≥ max` (default 10) the song retires:
  `soft > 0` → `keep` (Keep suggestions); else `sdrop > 0` → `dropped` (logged with `auto: true`); else `ignore`.
  - The last play usually retires the song while it's still playing (it's counted after 30 s). A soft keep or soft drop during the rest of that play still decides where it goes (v2.25, `retiredNow`): Undecided → Keep suggestions on a soft keep, Undecided → dropped on a soft drop, auto-dropped → Keep suggestions on a soft keep (its Drops entry is removed; Undo brings it back). Before v2.25 it was only "noted" and the song stayed in Undecided.
  - Its slot in the round gets a new song as soon as you leave it, whichever way (`leaveCur()`): Next, tapping another song in the strip, Play now or Previous. Before v2.32 only Next did that, so a song left another way stayed grey in the strip until the next pass.
- Before a song's **last** play (`eff + 1 ≥ max`), Crate plays a chime and speaks `annText` via the browser's `speechSynthesis` (the phone's TTS). German voice if the text looks German. Optional.
  - It's announced again whenever the song comes back after something else played (v2.33, `annLast`): skip it before the play counts, and the next time it plays (later in the round, the next pass, Previous) the announcement comes again. Only a reload of the same song without anything in between (`annFor` = id + plays) stays silent. Before v2.33 a final play skipped before it counted was never announced again unless another song's final play had been announced in between.
  - If the song has soft keeps or soft drops, a status sentence follows the text (`annStatus()`), in German if the text looks German: e.g. "It has 2 soft keeps and 1 soft drop. Afterwards it goes to keep suggestions." or "It has 1 soft drop. Afterwards it gets dropped." Songs with neither get no extra sentence (they go to Undecided).
- Preview plays (Discover) and duel plays are **never** counted.

### Rounds (`S.queue`, `S.pos`, `S.roundNo`)
- **Size** `round` (default 10), always kept full while the backlog has songs: any song that leaves (drop, hard keep, play limit, unplayable, Later, soft keep/drop with `softBack`) is replaced in its slot by `replaceSlot()`. If the song leaving is the one playing and it should finish (hard keep, play limit, soft keep with `softBack`), it's replaced when it ends.
- **New pass:** after the last song, `newRound()` swaps out `rotate` songs (default 1; songs without soft keeps first, then most soft drops, then most played), refills, and increments `roundNo` (a lifetime counter; reset only by "Erase everything").
- **Split parts stay in mix order:** when several parts of the same mix are in the round, `orderParts()` sorts them by start time among the slots they occupy (whole round on a new pass / New round, only upcoming slots after a replacement). Play now still plays the chosen part right away.
- **Reorder by hand** (v2.17): in the "This round" strip, hold a song for about 0.35 s until it lifts, then drag it sideways and let go. Moving the finger first scrolls the strip as usual and a short tap still plays the song. The strip scrolls by itself near its edges. The playing song keeps playing wherever it ends up (`S.pos` follows it); Next plays whatever comes after it now. Undoable. A hand-made order wins over the mix order of split parts until the next pass: `S.mo` stores the `roundNo` of the reordered pass, and `replaceSlot()` skips `orderParts()` while it matches. The next pass (or New round) sorts parts again. Built on pointer events plus a non-passive `touchmove` that blocks scrolling only while a song is lifted (`moveSlot()` does the move).
- **New round** button: everything goes back to the backlog with its counts, and a fresh round is sampled while avoiding the previous songs. Undoable.
- **Play now** (Library) on a song outside the round: it's inserted after the current song and played. To keep the set length, the song with the **lowest play count** goes back to the backlog; if several tie, the **last** of them in the round. Songs added with Play now during the current pass (`item.pn === roundNo`) are spared, so a second Play now doesn't push out the first; only if nothing else is left is one of them sent back.
- **Later:** the current song goes back to the backlog with its counts kept, and its slot is refilled immediately. There's deliberately **no cooldown** (user decision).
- **Setting `softBack`** (off by default): soft drop also sends the song back to the backlog immediately; a soft keep does so once the song finishes playing.

### Mix in keeps (v2.19)
- Settings → **Mix in keeps**: a slider `keepMix` (0–9, default 0 = off) that plays songs from **Hard keeps and Keep suggestions** between the round songs. Steps: Off · 1 per round (after a random slot of each pass) · 1 per 4 / 3 / 2 round songs · every second song (1 : 1) · 2 / 3 / 5 / 10 after each round song.
- Keeps come after a round song is left (it ended or you pressed Next; not after a drop, which refills the slot in place). Fractional steps use a running credit (`mixC`, in memory only), so "1 per 4" is every 4th round song. Picks are weighted by status (v2.26, user decision): per song a **hard keep has weight 1, a keep suggestion 0.1**, so a single keep suggestion comes up a tenth as often as a single hard keep. Since v2.29 the weight is also multiplied by the keep's **hotness** (0.1 to 10, see below). Each pick hands every keep credit equal to its share of the pool's weight and costs the picked keep 1; the draw is by credit among keeps with credit left that weren't picked within half of their own expected gap (pool weight ÷ own weight ÷ 2 picks; with equal weights that's the most recent half of the pool, the rule before v2.29, but a hot keep may come back sooner), else any with credit except the last one, else the keep with the most credit except the last one (v2.29; a uniform draw there let cold keeps through when a very hot one held most of the credit). So the long-run ratio follows the weights (plain weighted draws plus the recency rule would push it back towards uniform), and no keep plays twice in a row while there's another, which also caps the hottest keep at every second pick in a tiny pool. Credit (capped at 2) and the pick times live in memory only.
- Local files of folders picked this session (v2.28, Keeps → Local) are in the pool too, as hard keeps (weight 1); see "Local music folders".
- **Hotness** (v2.29, user decision: "a hot song 100 times more likely than a cold song"): every keep (hard keep, keep suggestion, local file) has a score from −5 to +5, starting at 0 (stored to 2 decimals, shown to 1). Its pick weight is multiplied by 10^(score/5): 0.1 at −5, 1 at 0, 10 at +5, so the hottest keep comes up **100× as often** as the coldest of the same status. Combined with the status weight, a cold keep suggestion is 0.01 and a hot hard keep 10.
  - **Cooler (−1):** pressing Next (button or lock screen) on a mixed-in or picked keep before 80 % of it was heard (`skipCool()`, `heardFrac()`; an outro skip near the end doesn't count). Previous, Drop and Hard keep don't change it.
  - **Warmer (+0.25, v2.30):** a mixed-in or picked keep played to its end, or left with Next after 80 % was heard (`WARM`). User: deliberate plays are rare, "otherwise everything goes to cold". One early skip undoes four full plays, so a keep skipped less than 1 time in 5 drifts hotter and more often drifts cooler.
  - **Hotter (+1):** playing a keep on purpose (`playKeep()`): tap its cover (a ▶ on the thumbnail) in Keeps → Hard keeps / Keep suggestions, or in Library rows of keeps; for local files the ▶ next to each file in Keeps → Local → folder (only while the folder is ready this session). It plays right away like a one-song keep run (badge "Hard keep · picked · hot +1", not counted, listening history as for mixed-in keeps), then the round song plays again from where the round was. Picking and then skipping right away nets 0.
  - Shown as "hot +2" (orange) / "cool −3" (blue) on keep rows, local file rows and the play card badge; neutral shows nothing.
  - **Distribution chart** (v2.30, Settings → Mix in keeps, under the note; `hotDist()`, `renderHotDist()`): one bar per step −5 … +5 (score rounded), height = number of keeps there (all hard keeps and keep suggestions plus every file of every registered local folder, ready or not), blue cool / grey neutral / orange hot, count above each bar, then "n cool · n neutral · n hot · average". To see whether hotness drifts to one side. No decay over time and no hotness sort yet (open in the backlog); contextual hotness (per mood) is still in the backlog.
  - Rounds, duel and Discover previews don't touch hotness. A song sent back to rotation keeps its score (it only matters again once it's a keep).
  - Stored as `Item.h` (omitted at 0) and, for local files, `S.lh['<folder name>/<path>']` (by folder name so it survives removing and re-adding the folder). Both are in `S`, so in backups and cleared by Erase everything.
- A mixed-in keep plays like a preview (`preview` = a copy of the item with `mix` = how many keeps still follow): **not counted**, no announcement, no mix resume, status unchanged. The round's position has already moved on, so when the run ends the next round song plays. Next skips to the next keep (or back to the round). Previous leaves the run and goes back to the round song before it. A run right after a new round started has no round song before it, so Previous plays the round's first song (v2.26 fix; before, the keep kept playing under the round song's card). Play now, a strip tap or New round end the run.
- The card gets a **golden frame** and a badge ("Hard keep · mixed in · 2 more"). Only decisions that change something are active (`mixOk()`): on a hard keep only **Drop**; on a keep suggestion **Drop** and **Hard keep** (it stays playing, then only Drop is left). The other buttons are greyed out and their swipes snap back. Later is ignored.

### Sampling (`fill()`)
- Base weight `1 / (1 + eff)`: less-heard songs are likelier. Songs from subscriptions get **no boost** (user decision: new isn't more important).
- Two sliders, `gArt` (group by artist) and `gDesc` (group by description), 0–100. Each pick is "themed" with probability `max(gArt, gDesc)`; otherwise random.
- A themed pick is an **artist pick** or a **description pick**, chosen by the ratio `gArt : gDesc` (100/100 → 50/50). Without embeddings for the round, every themed pick is an artist pick.
  - Artist pick (v2.12, user decision: proportional to the artist's share of the round, damped by a log so one dominating artist doesn't take over): every artist (`artistKey`) that has songs in the round **and** at least one active song left in the pool gets weight `log2(1 + n)`, n = their songs in the round (1 → 1, 2 → 1.58, 3 → 2, 7 → 3). One artist is drawn, then one of their pool songs by base weight. Choosing the artist first keeps artists with big libraries from winning just by having more candidates. If no artist qualifies, a plain draw by base weight. Replaced the old "artist distance within best + 0.08" band.
  - Description pick: distance `1 − cosine(embedding, round centroid)`; candidates within `best + 0.08` are drawn by base weight.
- `artistKey` (v2.13/v2.14): the part before the dash in the title (" - ", also "Artist -Song" / "Artist- Song"; chapter name for split parts), otherwise the channel name with "- Topic", "VEVO" and "official" removed. The channel wins instead when it's a "- Topic" channel (their titles are "Song - Remastered 2011"), when the part after the dash is a version tag ("Live at …", "Remastered", "Radio Edit", "From …"), or when the channel is the first artist of a later title part ("Song - Artist", "SONG | Artist x Other", "Song | by Artist ft. X"; v2.14) or follows "by" inside one ("NARUTO SONG | ITACHI UCHIHA by OPFuture ft. GARP"; v2.23). Otherwise a part starting with "by " names the artist. " | " splits like " - ". Only the first artist is used (feat., ft., featuring, x, &, and, vs, with, +, comma, "(feat. …)"). The key ignores case, accents, punctuation, spaces and a leading "The", so "Beyoncé"/"Beyonce", "The Weeknd"/"Weeknd" and "DaftPunkVEVO"/"Daft Punk" match. `artistName` shows the original spelling.
- Set artist by hand (v2.15; v2.16 fixed the channel line showing a black box because its class collided with the cover's `.art`): tap the grey channel line of a song row in Library or Keeps. A field opens with the current artist and suggests every artist Crate already knows; Enter or tapping away saves, Escape cancels. Stored as `Item.a`; it beats all the rules above, so grouping, themed artist picks and duel pairing follow it (drop-log entries look it up on their song). Typing the automatic artist or clearing the field removes the override. The row then shows "<artist> · <channel>" (artist in white). Since v2.23 a row also shows the automatic artist as "<artist> · <channel>" whenever it differs from the channel name, so the grouping is visible without opening the field. No group merge (rejected for now as more UI than it's worth; per-song fixes cover the messy cases).

### Description embeddings
- transformers.js `@huggingface/transformers@3.8.1`, model `Xenova/all-MiniLM-L6-v2` (q8, about 30 MB, cached by the browser), running in a **module Web Worker created on demand and terminated when done**. No idling.
- Runs only when `gDesc > 0` (or "Compute now") and some songs lack an embedding. Input text = title, channel, up to 12 tags, the first 200 description characters (`item.x`, deleted after embedding).
- Vectors are stored in IndexedDB `crate` / store `emb` (key = item id). They're **not** in backups and get recomputed after a restore.

### Long videos (mixes)
- Videos longer than `resumeMin` minutes (default 5; 0 = off) **remember their position** (`item.resume`): saved every 10 s while playing and when switching songs. Finishing the video resets it. A "Mix · at mm:ss · start over" chip sits on the card.
- **Splitting into songs:** `parseChapters()` reads timestamps from the description (YouTube chapters come from the same timestamps). It needs ≥ 3 timestamps that increase, with the first ≤ 90 s. Accepted formats: `0:00 Name`, `[00:00] 1. Name`, `Name 6:10`, `Name (11:45)`, timestamps without names (→ "Song N").
  - Each part becomes its own item with id `VIDEOID@startSeconds` and fields `s, e, chap, part, parts`, title `"<video title> · <chapter name>"`. It plays with `loadVideoById({videoId, startSeconds, endSeconds})`, and the ticker also ends it at `e` as a fallback (`endOnce()` guards against firing twice).
  - The original video gets status `split` (out of rotation). Library → "Split mixes" → undo split removes the parts that are still active.
  - Automatic on import when `autoSplit` is on (default) and the video is longer than the `resumeMin` limit (5 min if that's 0). Manual: the "Split into songs" chip on the card. Needs the API key. Tracklists that are only in comments aren't detected.
- **Split by hand** (v2.36, for mixes with no or wrong timestamps; no API key needed): a **Split…** chip on the card of a long video (longer than `resumeMin`) or a split part, and on every local file. It opens a box under the card with **Split here at m:ss** (the time is taken when the box opens) and a text field for a tracklist typed or pasted by hand (one `m:ss` or `h:mm:ss` per line, any order, names optional, same line formats as the description) with **Split by list**. Undoable.
  - **Jump buttons** (v2.37, user: without them "it's basically impossible to find the right split point" in a local song): **−10 s · −2 s · +2 s · +10 s** in the box seek the playing song (YouTube or local) and move the split point to where it landed (`seekBy()`). They stay inside the playing part, since its end would stop it.
  - A split point cuts the piece that holds it (`splitVid()`): the **left piece keeps its id** (`VIDEOID@start`) and with it all its plays, soft keeps/drops, status, hotness and history (`e` and `d` shortened, a hand-set `end` past the point moves to the right piece); the **right piece is a new item** `VIDEOID@<second>` with 0 plays. A point that hits an existing piece's start only renames it; points closer than 3 s to a piece's start or end are skipped. Points before the first part of an automatic split make a piece up to it.
  - A whole video is first turned into one piece `VIDEOID@0` that **takes over** its plays, soft keeps/drops, `w`, `mx`, `h`, `last`, artist, end time and `pn` (moved, not copied, so nothing counts twice; `Item.mv` marks it). The video gets status `split` like an automatic split, and Library → Split mixes → undo split gives those counts back to the video.
  - Pieces are **numbered by position in the video** (user decision): `part`/`parts` are rewritten on every piece of the video after each split, so splitting part 2 makes it 2 and 3 and every later part moves up one. Only shown, so nothing stored changes.
  - Names: from the tracklist (`chap`, title "<video title> · <name>", so `artistKey` reads "Artist - Song" names), otherwise "<video title> · from m:ss". New named pieces get embedded like automatic parts.
  - If the playing round song is split, playback carries on **without reloading** (`followSplit()`): the piece that holds the current position takes its slot in the round, the part before it goes back to the backlog with its plays, and the new piece counts from here.
  - Local files: see "Local music folders". Not built yet: moving a split point later (the piece's id would change, so its data would have to move), and typing a name for a single piece without the list.

### Song end time (v2.18)
- For videos with an outro after the song. In the second half of the playing song, a quiet **End song here** chip appears on the card (hidden in the first half so it doesn't clutter the card). Tapping it stores the current position as `Item.end` (whole seconds, video time) and ends the song right away, as if it had finished: the play counts and the next song starts. Undoable.
- From then on the card shows **Ends at m:ss ✕** instead (time relative to the start of a split part); tapping it removes the end time, and the song keeps playing.
- The 1 s ticker ends the song at `end` (same check as split parts, so up to about a second late; not passed to YouTube as `endSeconds`, so removing it works on the loaded video). Progress bar and the count threshold use the shortened length. A remembered mix position past the end is ignored.
- Split parts: `endOf()` takes the earlier of `end` and the part's `e`, so an end inside the part wins and the part still loads with its own `endSeconds`. Applies in duel and preview too; the chip is only shown in the round.

### Duel (Keeps → Keep suggestions → "Duel")
- Pool: **only** status `keep`. Pairs are the most similar first: the average of artist distance (same artist = 0) and description distance if both have embeddings. Undecided pairs are remembered for the session.
- The two **whole songs alternate**; tap a cover to switch. **Not counted.** Options: Keep left/right (→ `hard`), Drop left/right (→ dropped and logged), Undecided (new pair), Undo (restores the song and the pair). Leaving the view ends the duel and resumes the round.

### Library (import)
- Paste any mix of links/IDs: `watch?v=`, `youtu.be/`, `shorts/`, `embed/`, `live/`, `music.youtube.com`, `playlist?list=`, `/channel/UC…`, `/@handle`, `/user/…`, `/c/…` (search, 100 units). A link with both `v=` and `list=` adds just the video unless "add the whole playlist" is ticked. YouTube mixes (`RD…`) can't be opened.
- **Deduplication by video ID** against everything ever added (any status, including dropped). The same song as a different video (lyric video, Topic upload, re-upload) isn't detected; the user decided that's fine.
- Bulk imports skip non-embeddable videos, livestreams and videos shorter than `minDur` (60 s). Channel imports take `chLimit` (200) videos, chosen by `pick`:
  - `newest`: the top of the uploads playlist
  - `views` / `random`: scan up to 1,000 uploads, read view counts (videos.list, 1 unit/50), filter **before** sorting
- Filters: Backlog, New from subscriptions (sub songs never played), This round, Keep suggestions, Undecided, Unplayable, Split mixes, All.
- **Status tags** (v2.34, user asked whether keeps and drops look the same in All): in **All** and in an artist's song list each row shows a small coloured tag before the play count: Hard keep (green), Keep suggestion (blue), Undecided (grey), Dropped (red), Unplayable and Split mix (grey); colours as in the artist outcome bar. Backlog songs get none. Single-status filters and the Keeps tab show no tag (`stTag()`, third argument of `row()`). The user declined fading dropped rows.

### Artists (Library → Artists, v2.22)
- A chip in Library's filter row lists every artist (`artistKey`, shown as `artistName`; split originals left out, their parts count). Each row: songs, plays, a bar of how the songs ended up (hard keep, keep suggestion, undecided, dropped, in round, in backlog) and the counts. **In round** (v2.35, gold): backlog songs that are in the current round, counted there instead of in backlog. Order chips: **Most played** (default; equal plays: the smaller share of dropped songs first, so artists with only drops come last among those with 0 plays; v2.24), **Most songs**, **A–Z**, **Drop suggested** (filter). The search box searches artist names here. In memory only (`aSel`, `asort`).
- **Hide dropped** (v2.24): the first chip in that row hides artists whose songs are all dropped (whether by Drop artist or one by one). Remembered on the phone in `localStorage` `crate.ahide` (not in backups).
- **Plays** here = `plays` + `mx` (mixed-in keep listens), so keeps you hear in Mix in keeps count for their artist.
- Tap an artist: songs / plays / plays this year, the outcome bar with a legend, soft keep and soft drop totals, a bar chart of plays per ISO week for the last 12 weeks, **Drop artist**, and their songs (most played first) with the usual Library buttons.
- **Drop artist** (two taps within 4 s): drops every song of that artist with status `active` or `ignore` and no soft keep. Hard keeps, keep suggestions and soft-kept songs stay. Each drop is logged with `art: true`; songs in the round are replaced (the playing one moves on). One Undo restores them all.
- **Drop suggestion** ("Drop?" tag): each song scores hard keep = 1 keep, dropped = 1 drop, otherwise a soft keep = ½ keep, otherwise a soft drop = ½ drop. Suggested when drops ≥ 10 **and** drops > 10 × keeps (covers both backlog rules: 10 drops with no keep, and a ratio worse than 1 : 10), and something is left to drop. Crate doesn't pop up the suggestion on its own.

### Listening history (v2.22)
- Local files and their pieces (v2.36) have their own record in `S.lt` (see "Local music folders").
- Every real listen is added to `Item.w`, a map of ISO week (local time, `wk()`, e.g. `'2026-W49'`) → count, via `tally()`: counted round plays (`countIt()`) and mixed-in keeps (`countMix()`, same threshold: `countAfter` or half the length, or the end). Mixed-in listens also go to `Item.mx`; `plays` stays untouched, so rotation is unaffected. Previews and duel plays aren't recorded.
- Meant for a later year review. It can't be backfilled: nothing before v2.22 has a date. Restoring a dropped song (or Back to rotation) resets `plays` but keeps `w` and `mx`. It's part of the state, so it's in backups.

### Subscriptions (Library → Subscriptions)
- Kinds: `channel` (paste link → Subscribe), `playlist`, `artist` (official releases via the artist's "<Name> - Topic" channel; falls back to `search` if there's none or its uploads list isn't readable), `search` (filtered).
- On subscribing, only **future** uploads are added, unless "also add what's already there" is ticked (backfill).
- **No server**, so checks run **when the app is opened or becomes visible** and a subscription is ≥ 7 days old (`lastCheck`). Each check covers `since − 2 days` (overlap; dedupe handles repeats). A failed check retries after 1 hour (`retryAt`).
- **Only the first N songs** (playlists only, v2.20): an optional number field under each playlist subscription (`sub.top`, empty = off, the default). With it set, every check reads just positions 1–N and adds any song not already in Crate (dedupe covers keeps, drops and undecided), instead of "added since the last check". Meant for chart playlists such as a Top 100: songs climbing into the top N are caught too. A backfill when subscribing still reads the whole playlist (the field appears only after subscribing).
- Search filter: Music category (10), 1–15 min, the artist name (normalized) in the title or channel, none of the blocklist words (setting `block`, editable; a blocked word that's part of the artist's own name is ignored), max 10 per check, order by `pick` (date / viewCount / relevance + shuffle). Costs 100 units per check; the others about 1.
- New songs go into the backlog like any other, flagged `item.sub` and `src: 'sub'`.

### Discover
- Sources (multi-select): hard keeps, soft keeps, current round, backlog. Up to 3 artists are picked, weighted by how often they appear.
- Modes: **Similar artists** (search.list for playlists containing the artist name, take 2, read their items, keep only other artists) and **More from these artists** (their uploads).
- Results: Music category only, embeddable, 1–15 min, max 3 per artist, 24 shown, ordered by `pick`. ▶ previews (not counted), + picks, "Add picked".
- YouTube's own "related videos" isn't available: `relatedToVideoId` was removed from the Data API in 2023, and scraping libraries (YouTube.js, ytmusicapi) need a server.

### Keeps, Drops, export
- Keeps tab: Hard keeps / Keep suggestions / Undecided. Export: copy links, CSV, JSON, and "Open on YouTube" via `watch_videos?video_ids=` (50 per link; it can be saved as a YouTube playlist).
- **Undecided → Keep suggestions by hand** (v2.38): every Undecided song has a blue **up arrow** (Keeps → Undecided, Library → Undecided / All, an artist's songs) that moves it to Keep suggestions (`act('suggest')`). Plays, soft keeps and soft drops stay unchanged, it goes to the top of the Newest order (`retiredAt` = now), and from then on it counts as a keep suggestion everywhere (duel, Mix in keeps). Undoable. With four buttons, Undecided rows show them as a 2×2 block of 44 px buttons so the title keeps its width at 360 px.
- Drops tab: every drop with its date and plays, including auto-drops. Restore sets the counts to 0.

### Local music folders (Keeps → Local, v2.27; playback v2.28)
- Register folders with your own music (bought downloads, EPs, CD rips), see the audio files in them, and hear them in **Mix in keeps**. Linking a file to a particular keep song isn't built yet (see the backlog).
- The **Local** chip in Keeps (after Undecided, with the number of folders) shows **Add music folder**, the registered folders (name, number of audio files, "ready to play" or "not loaded this session", **Rescan** ↺ or **Pick again to play**, **Remove** ✕ with two taps within 4 s) and, after tapping a folder, its audio files (file name, sub folder below; 300 at a time, then "Show more"). Removing only forgets the folder; nothing on the phone is changed or deleted. Crate only ever reads.
- Audio = file extension mp3, m4a, m4b, aac, flac, ogg, oga, opus, wav, wma, weba, webm, mka, aif(f), alac, ape, wv, mp2, amr, 3gp, or a MIME type `audio/*`. Sub folders are scanned too; files are sorted by path with numbers in order ("2" before "10").
- Two ways to pick, chosen by feature detection (`hasDirPicker()`):
  - **File System Access API** (`showDirectoryPicker`, read only): Chrome (also on Android in recent versions). The folder handle is stored, so **Rescan** reads the folder again later (after a reload the browser asks for permission once). Adding a folder that's already registered rescans it instead (`isSameEntry`).
  - **Fallback** `<input type=file webkitdirectory multiple>` (`#locIn`): used when the API is missing. **Brave disables the API**: on desktop it can be turned on with `brave://flags/#file-system-access-api` ([brave-browser#44411](https://github.com/brave/brave-browser/issues/44411)), but **on Android that flag says "not available on your platform"** (checked by the user on their phone, Dec 2026). So on the user's phone this fallback is the only way. Only the file list is stored; Rescan / Pick again to play opens the picker again. Picking a folder with the same name updates that entry. If the phone's picker ignores `webkitdirectory` and lets you pick files instead, the entry is called "Picked files".
- **Playing (v2.28), once per session:** the files of a folder can only be read while the browser holds them, so every folder picked or rescanned in this session keeps its `File` objects (fallback) or file handles (API) in memory, `LOC.mem` (folder id → path → file). After a reload or a new session that's empty: the folder row shows "not loaded this session" and an orange **Pick again to play** button. With the fallback it opens the folder picker (choose the same folder; it updates that entry); with the API it asks for permission once and rescans. Settings → Mix in keeps names folders that are waiting ("… are left out until you tap “Pick again to play” in Keeps → Local").
  - Every audio file of a ready folder joins the **Mix in keeps pool as a hard keep (weight 1)** (`localPool()`, user decision: "sample them into the round according to the keep setting"). Its id is `loc:<folder id>/<path>`; it's not an `S.items` entry. Title = file name without extension and a leading 2–3 digit track number ("01 ", "01. ", "01 - "); "Artist - Title" names are split, otherwise the channel line shows the sub folder or the folder name. No ID3 tags are read.
  - It plays in an `<audio>` element (`lau`, from `URL.createObjectURL(file)`) instead of the YouTube player, which is stopped meanwhile (`locPlay`, `locStop`, `locOn()`); YouTube's state events are ignored while a local file is loaded. Pause/Play, Next, Previous, the lock-screen controls and keepAlive (resume if paused in the background) work as for YouTube keeps. When it ends the run continues as usual. Cover: a music-note image, no Video button; badge "Local file · mixed in".
  - **No decisions**: all decision buttons are greyed out and swipes snap back. A file that can't be read or played any more is skipped with a toast.
  - **Plays and history** (v2.36): a listen (same threshold as mixed-in keeps: `countAfter` or half the length, or the end) is recorded in `S.lt['<folder name>/<path>']` = `{n, w, last}` (`n` = plays, `w` = listens per ISO week like `Item.w`), the same key as hotness, so it survives removing and re-adding the folder. Shown on the card ("3 plays (not in rounds)") and on the file rows. Local files still don't take part in rounds or the play limit, and they don't appear in Library → Artists.
  - **Split by hand** (v2.36): **Split…** on the card of a playing local file (see "Long videos" for the box). Split points are stored per file in `S.ls['<folder name>/<path>']` = `[{s:0, n?}, {s, n?}, …]` (starts in seconds, optional names). Each piece is its own entry in the Mix in keeps pool (`locPieces()`), id `loc:<folder id>/<path>@<start>`, key `<folder name>/<path>@<start>` for hotness and plays; the **first piece keeps the file's plain id and key**, so its hotness and plays stay. A new piece starts at 0. Named pieces split "Artist - Title" like file names. A piece starts with a media fragment (`#t=start`) and the 1 s ticker ends it at the next start. In the folder's file list a split file shows "split into N parts", a **Join** button (later pieces lose their plays and hotness; undoable) and one row per piece with times, plays, hotness and its own ▶.
  - Background playback of an `<audio>` element on Brave Android isn't verified by the developer.
- Stored in IndexedDB `crate` / store `dirs` (keyPath `id`; the database went from version 1 to 2 for it, `emb` is kept). Not in `S`, so **not in backups** (handles can't be exported) and not touched by "Erase everything".

### List order (Library, Keeps, Drops)
- An **order row** under each list: **Newest** (default), **By artist**, **Similar**. One choice shared by all three tabs, remembered in `localStorage` `crate.ord` (not in backups). Library → "This round" always stays in play order.
- Newest: Library by `added`; Hard keeps by `keptAt`; Keep suggestions / Undecided by `retiredAt` (when the plays ran out and the song landed there); Drops by drop time (the log is newest first). `keptTime()`; since v2.31 a `keptAt` left over from an earlier hard keep is ignored outside Hard keeps, and Back to rotation / Restore delete it.
- **Added to Crate** (v2.31, Keeps tabs only, `ORD_K`): by `added`, when the song first came into Crate. User asked for it next to Newest after asking which of the two Newest meant. Library has no such chip (its Newest already is `added`); while it's chosen, Library and Drops show Newest as chosen and use their Newest order. Exports keep the Newest order.
- By artist: groups by `artistKey`, header shows `artistName` (original spelling). Biggest groups first; inside a group, the Newest order.
- Similar (`groupList`): one pass in Newest order. A song joins the group its artist is already in; otherwise the group whose summed embedding has cosine ≥ `SIM_T` (0.5) with it, else starts a new group. Inside a group, songs are ordered artist by artist. Groups are labelled with their top 3 artists; single-song groups go into a final "No close match". Songs without an embedding can only group by artist; if under 80 % of the list has one, a note offers "Compute embeddings now".
- Exports (copy, CSV, JSON, Open on YouTube) keep the Newest order.

### Saving, backup, multiple tabs
- State lives in `localStorage['crate.v1']` (about 2 MB for 8,000 songs). It's written only when something changed (`dirty`), on a 250 ms debounce, immediately when the page is hidden, and on `pagehide`. `navigator.storage.persist()` is requested.
- If another tab writes, this tab **adopts** that state (`storage` event) instead of overwriting it later.
- Settings → Download backup (the full state as JSON, **including the API key**) / Restore backup (rejects non-Crate files and fills in missing new settings with defaults) / Erase everything (two taps; keeps the API key).

## 4. Data model

```js
S = {
  settings: { key, round:10, max:10, bonus:2, rotate:1, countAfter:30, minDur:60, chLimit:200,
              gArt:0, gDesc:0, resumeMin:5, autoSplit:true, softBack:false, keepMix:0, pick:'newest',
              block:'cover, karaoke, …', announce:true, annText:'…', keepAlive:true, lockCtl:true,
              quota:{day, used} },             // quota day = Pacific time (YouTube's reset)
  items: { [id]: Item },
  queue: [id…], pos: 0, roundNo: 1, mo /*optional: roundNo of a pass reordered by hand*/,
  log:  [{id, t, c, at, plays, soft, sdrop?, from, auto?, art? /*artist drop*/, restored?}],   // newest first
  subs: [{id, kind:'channel'|'playlist'|'artist'|'search', q, cid?, name, created, since,
          lastCheck, added, last, err?, retryAt?, paused?, top?}]
}
Item = { id, t /*title*/, c /*channel*/, cid, d /*seconds*/, added, plays, soft, sdrop?,
         status: 'active'|'hard'|'keep'|'ignore'|'dropped'|'bad'|'split',
         src: 'link'|'sub'|'discover'|'split', last?, keptAt?, retiredAt?, err?, resume?, sub?,
         x? /*text to embed*/, s?, e?, chap?, part?, parts? /*split parts*/,
         pn? /*roundNo of the pass it was added with Play now*/, a? /*artist set by hand*/,
         end? /*hand-set end time in video seconds, v2.18*/,
         w? /*listens per ISO week {'2026-W49': n}, v2.22*/, mx? /*mixed-in keep listens, v2.22*/,
         h? /*hotness -5..5 for Mix in keeps, v2.29*/, mv? /*piece @0 that took over a whole video's counts, v2.36*/ }
S.lh? = { '<folder name>/<path>[@start]': hotness }    // local files' hotness (v2.29), optional
S.lt? = { '<folder name>/<path>[@start]': {n, w, last} } // local listens (v2.36): plays, per ISO week, last
S.ls? = { '<folder name>/<path>': [{s, n?}…] }          // local split points (v2.36), first is {s:0}
```
IndexedDB `crate` (version 2) holds what doesn't fit in `S`: store `emb` (embeddings, key = item id) and store `dirs` (v2.27, local music folders): `{id, name, kind:'handle'|'pick', handle? /*FileSystemDirectoryHandle*/, files:[relative paths], added, scanned}`.

Split part ids are `VIDEOID@start`; `vidOf(id)`, `th(id)` and `yurl(id)` handle them (the link gets `&t=…s`).

## 5. Code map (`index.html`, one `<script>` block wrapped in `{ }`)
In file order: state and `save`/`writeNow` → toast and undo (`snap`, `doUndo`) → rotation (`checkRetire`, `artistKey`, listening history and artist stats (`wk`, `tally`, `artistStats`, `dropArtist`), `artistPick`, `fill`, `newRound`, `orderParts`, `replaceSlot`, `ensureQueue`, `moveSlot`) → Mix in keeps (`localPool`, `keepPool`, hotness `heat`/`hotOf`/`heatW`/`skipCool`/`playKeep`, `pickKeep`, `mixDue`, `mixStart`) → player (`load`, `next`, `prev`, `onState`, `endOnce`, `countIt`, the 1 s ticker, `pause`/`resume`, `countMix`, `annStatus`, `announce`, the silent audio loop + MediaSession, `loadYT`, `start`) → `act()` (drop / sdrop / soft / hard / suggest / revive / later) → YouTube Data API (`api`, `details`, `playlistIds`, `channelId`, `channelPick`) → link parsing and import (`parse`, `addItem`, `addLinks`) → split (`parseChapters`, `splitItem`, `splitNow`, `unsplit`; by hand v2.36: `parseStamps`, `splitVid`, `followSplit`, `splitYT`, `splitLoc`, `splitLocal`, `joinLocal`, `openSplit`/`doSplit`) → Discover → export → embeddings (IndexedDB + worker, `embedAll`) → local music folders (`loadDirs`, `addFolder`, `scanHandle`, `rescanDir`, `onLocPick`, `removeDir`) → subscriptions → duel → rendering (`render*`) → events, swipe handling, strip drag to reorder, boot.

- The YouTube IFrame API is loaded only on the first "Start listening" (privacy: nothing goes to Google before that). No Google Fonts (system fonts).
- `?test` in the URL exposes `window.__c` (state accessors and a few functions) for the tests.

## 6. Constraints and decisions (so nobody re-explores them)
- **No server** by user choice → no scraping, no audio extraction, no background jobs; scheduled things run when the app is opened.
- **Not hostable as a Claude artifact** (its security policy blocks YouTube iframes and API calls), hence GitHub Pages.
- **Locked-screen playback** depends on Brave's background-play setting. Extras: auto-resume if paused while hidden (`keepAlive`), and a silent audio loop + MediaSession for lock-screen next/pause (`lockCtl`). Not verified on the device by the developer.
- **Rejected:** custom lock-screen swipe buttons (MediaSession only has fixed media icons, too messy); caching or replaying the YouTube buffer (impossible: cross-origin iframe, one-time stream URLs); a "New" boost in sampling; a cooldown for Later; duplicate detection across different uploads of the same song.
- **Data saver** (v2.21): YouTube embeds ignore `setPlaybackQuality` and the `vq` link setting; they pick quality from player size and bandwidth. So while the cover hides the video, the player iframe is only 200×113 px (CSS `.art:not(.video) #yt`, hidden under the cover image), and YouTube streams a low quality. Tapping Video enlarges it to the full card; resizing doesn't reload the video, so the position is kept. 200 px wide follows YouTube's minimum-size guidance; untested whether smaller sizes still play reliably.
- **Privacy/legal** (Germany): a private, non-commercial tool → no Impressum needed (§ 5 DDG). `noindex` is set, there are no Google Fonts, and YouTube loads only after a tap.

## 7. Working on it
1. Edit `crate/index.html`. Keep it one file, with no build step and no external assets beyond the YouTube API, jsDelivr/Hugging Face (embeddings) and i.ytimg.com thumbnails.
2. Bump the version string (it appears twice, as `vX.Y · YYYY-MM-DD`).
3. Syntax check: extract the last `<script>` and run `node --check`.
4. Run the tests (below). When adding a setting, also add it to the seed in `tests/test_backup.py`, otherwise the "exact backup" check flags the newly defaulted key.
5. Commit and push to `main`. Pages updates in about 1 minute, and the phone may cache for up to 10 minutes; the user checks the version label.

### Tests
```bash
pip install playwright          # Chrome/Chromium needed; set CHROME=/path/to/chrome if not /usr/bin/google-chrome
python3 crate/tests/test_features.py   # rounds, Later, counting, split (manual + auto + undo), duel, softBack, swipes, New round, list order, split order, Play now twice, announcement status, re-announcing a skipped final play, soft keep/drop during the last play
python3 crate/tests/test_reorder.py    # reorder the round: moveSlot, hold-and-drag by touch (phone emulation) and mouse, swipe still scrolls, tap still plays
python3 crate/tests/test_leave.py     # a song that retired while playing leaves the round via strip tap, Previous and Play now too; active songs stay
python3 crate/tests/test_keeporder.py  # Keeps order: Newest by when it became a keep (stale keptAt ignored), Added to Crate chip (Keeps only, remembered, Library shows Newest), Back to rotation clears keptAt, 360 px
python3 crate/tests/test_statustag.py  # Library status tags: All and an artist's songs tagged, backlog untagged, none in single-status filters or Keeps, 360 px
python3 crate/tests/test_suggest.py    # Undecided → Keep suggestions button: Keeps, Library and artist rows, only on Undecided, counts kept, top of Newest, Undo, saved, a later soft drop doesn't undo it, 360 px
python3 crate/tests/test_keepmix.py    # mix in keeps: off by default, each slider step's ratio, not counted, greyed decisions, golden frame, drop, Previous, suggestion weight 0.1, 360 px settings
python3 crate/tests/test_endtime.py    # song end time: chip in the second half, End song here, Undo, Ends at / clear, split parts, 360 px layout
python3 crate/tests/test_subtop.py     # playlist 'only the first N': off by default, top N minus existing, climbers, clear/0, reload, 360 px
python3 crate/tests/test_artists.py    # Artists view: ISO weeks, stats, drop suggestion, list/detail at 360 px, artist drop + undo (also on the playing round), in-round segment, weekly plays incl. mixed-in keeps
python3 crate/tests/test_local.py      # Keeps → Local: fallback picker (list only, update, reload, remove, 360 px), File System Access handle (recursive scan, no duplicate, rescan after reload), v1 → v2 database upgrade
python3 crate/tests/test_localplay.py  # local files in Mix in keeps: pool as hard keeps, titles, audio playback (YouTube stopped, badge, greyed decisions, pause/play, end, Next), reload → Pick again to play (button, Settings note, 360 px)
python3 crate/tests/test_hotness.py    # hotness: weights 0.1…10 and the ±5 cap, 100x hottest vs coldest in sampling (with the 0.1 suggestion weight), early Next cools, late Next and end warm by 0.25, Previous doesn't, 4 full plays undo a skip, cover tap plays and heats (badge, row text, 360 px), local file ▶ heats, skip cools, distribution chart (bins, summary, 360 px), S.lh saved
python3 crate/tests/test_split.py      # split by hand: tracklist parsing, Split here on a whole video, −10/−2/+2/+10 s jumps (counts move to the first piece, no reload, Undo), tracklist adds and names pieces, renumbering, too close, undo split gives counts back, 360 px; local files: plays and weeks in S.lt, split a playing file, pieces in the pool, piece ends, list rows, Join + Undo
python3 crate/tests/test_backup.py     # backup = state, erase, bad files, restore, reload, two tabs, old backups
```
Both serve the repository on localhost, block all external traffic, and replace YouTube with a fake player (`window.__yt`, with `__speed` for fast-forward and `__yt.end()`) and a mocked Data API.
