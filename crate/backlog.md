# Crate backlog

Ideas for potential features. Nothing here is decided or scheduled yet.

- A playlist feature (including local songs)
  - Smart mood search: pick songs for what you feel like right now, e.g. chill, pushy/aggressive, rap, metal, or background music (lofi, instrumental, no vocals).
  - Open question: how to implement it. Possible routes: the description embeddings Crate already has (similarity to a mood text), BM25 over title, artist, channel and tags (backlog item below), an LLM tagging songs by mood (like LLM-boosted Discover), or mood tags set by hand.
- Playing all keep songs
- Hotness for keep songs, what's left after v2.29 (built: README "Mix in keeps" → Hotness; skip −1, deliberate play +1, score −5…+5, weight 0.1…10 = factor 100):
  - Contextual hotness: a song can be hot in one mood or context and cold in another, e.g. hot for background music but cold for party music. Would keep one score per context and need the current context known, so it ties into the smart mood search of the playlist item (first item).
  - "Playing all keep songs" (item above) could weight by hotness.
  - Open: slow cooling back towards 0 over time, a hotness sort or filter in Keeps, and whether the step sizes (skip −1, full play +0.25, deliberate play +1) feel right after use.
- To discuss: hotness for artists, an extension of the per-keep hotness above (v2.29/v2.30: score −5…+5, early skip −1, deliberate play ▶ +1, full play +0.25). The idea: an artist you keep skipping cools, one you keep playing heats.
  - Open: derive it from the artist's songs (e.g. average or sum of their keeps' hotness, so nothing new to store) or track it separately (its own score per `artistKey`, moved by the same skip/play events, so it also covers songs that aren't keeps yet).
  - Open: what it affects. Options: weight Mix in keeps picks by artist hotness on top of song hotness (careful not to double count if it's derived), weight the artist pick in `fill()` (README "Sampling") so hot artists' backlog songs come up sooner, show it in Library → Artists (column or sort), or feed it to the drop suggestion and Discover.
  - Related: featured artists (item below), a song by A ft. B might heat B too.
- Artist drop suggestion as a prompt: v2.22 shows a "Drop?" tag in Library → Artists; Crate could also offer it on its own (e.g. a toast after the drop that crosses the line).
- Year review (Spotify-style): top artists and songs of the year, plays per week or month, new artists discovered, keeps of the year. Weekly plays are recorded since v2.22 (`Item.w`, README "Listening history").
  - Open: soft keeps and soft drops still have no date, so "decisions per week" isn't possible yet; a per-week counter for them would be cheap.
- LLM-boosted Discover: send the keep songs (artist and title) to an LLM and get back 10 to 20 smart YouTube searches based on the library (similar artists, genres, moods), then run them through the existing Discover search.
  - Crate is browser-only, so you paste your own LLM API key once in Settings; it's stored only on the phone, like the YouTube key. Gemini's free tier is a likely fit.
- Local files for keep songs: link a keep song to a local audio file (bought digitally, an EP, a ripped CD) so Crate plays that file instead of loading YouTube.
  - Linking a file to a keep entry by hand is a must, because CD rips will often have slightly different names.
  - Nice to have: register music folders and let Crate scan them now and then for exact name matches.
  - Crate is browser-only, so it can only reach files you grant it. Related to the playlist item above.
  - Done in v2.27: Keeps → Local registers folders and lists their audio files (README "Local music folders"). Brave disables the File System Access API, and on Android its flag (`brave://flags/#file-system-access-api`) says "not available on your platform", so on the phone Crate only keeps the file list between sessions.
  - Done in v2.28: playback with option (a) below, pick once per session: every file of a folder picked this session joins Mix in keeps as a hard keep (weight 1) and plays in an `<audio>` element. "Pick again to play" on each folder that isn't loaded this session.
  - Left: link a file to a keep entry by hand (store the folder name and relative path on the item, e.g. `Item.loc`) so the song plays from the file instead of YouTube, automatic exact-name matching against keeps, and local files in rounds and the play limit (today they're only mixed in).
  - Done in v2.36: plays and weekly listening history for local files and their pieces (`S.lt`, keyed by folder name and path like hotness), and splitting local files by hand (README "Local music folders").
  - Left for local files in the pool: decisions on them (drop one from the pool, or mark it a keep suggestion with weight 0.1), local plays in Library → Artists and the year review, reading title and artist from ID3/Vorbis tags instead of the file name, and a check on the phone that the `<audio>` element keeps playing with the screen locked on Brave Android.
  - Playback without lasting folder access (Brave on Android), options:
    - (a) Pick once per session (built in v2.28 for the Mix in keeps pool). The picked `File` objects stay in memory until the page is closed or reloaded (Android may discard a background tab, which asks again).
    - (b) Copy the linked files into the browser's own storage: when you link a file, Crate copies it into IndexedDB or the origin private file system (OPFS, `navigator.storage.getDirectory()`, which is separate from the folder pickers; Brave Android support needs checking). It then plays any time with no pick. Costs phone storage (a 3-minute MP3 is about 4–8 MB, a FLAC 20–40 MB), counts against the site's quota (`navigator.storage.persist()` is already requested), and is lost with the site data; not in backups. Fits "only keep songs", which keeps it small.
    - (c) A mix: copy only hard keeps (or a size cap) and use (a) for the rest.
    - Open: whether (b) or (c) is worth it after using (a) for a while.
- BM25 song similarity: a cheap text distance as a middle option between plain artist matching (`artistKey`) and description embeddings. Score songs against each other with BM25 over title, artist, channel and tags (maybe the description start), all computed in plain JS: no model download, no worker, instant on the phone.
  - Could fill in wherever embeddings are used today, for songs without an embedding or when you don't want to load the 30 MB model: description picks in `fill()` (README "Sampling"), "Similar" list order `groupList` (README "List order"), and duel pairing (README "Duel").
  - Needs the text kept: the description (`item.x`) is deleted after embedding today, so tags and description would have to be stored (short) for BM25 to use them.
  - Open question: a third slider next to `gArt`/`gDesc`, or BM25 as the automatic fallback inside the description pick.
- Think about: how to track featured artists (and other artist signals) for song counting and for recommendation. Today each song counts for one artist only: `artistKey` keeps the first artist and throws away "feat.", "ft.", "x", "&" and the like (README "Sampling"), so a song by A ft. B adds nothing to B in the Artists view (v2.22, README "Artists"), in the weekly history (`Item.w`, README "Listening history") or in a future year review.
  - Counting, open options: (a) store all artists per song (e.g. `item.arts`, main artist first) and count a song fully for each, (b) count it fully for the main artist and as a "feature" for the others (separate column or a lighter share in the Artists view), (c) leave counting as is and only list features on the artist detail page. Also open: does Drop artist or the "Drop?" suggestion include songs where the artist is only featured (probably not), and should parsing reuse the v2.23 "by Channel ft. X" rules.
  - Recommendation, open options: use the per-artist outcomes (keep/drop share, plays, weeks listened) as signals in `fill()` next to `gArt`/`gDesc`, use featured artists as "related artists" for Discover and LLM-boosted Discover (items above) instead of or next to the playlist search, and let BM25 similarity (item above) match on all artists, not just the first.
  - Data: featured names come only from titles, so they need the same normalising as `artistKey`; existing songs could be re-parsed from their stored titles once, no backfill from YouTube needed.
- Sleep mode: play for a fixed time (sleep timer, e.g. 30 or 60 min), then stop. While it's on, a song's final play (the one that would reach `max` and retire it, README "Play counting and the play limit") isn't counted, since you may be asleep and can't soft keep or soft drop during it (v2.25 `retiredNow`) or hear the last-play announcement. The song stays in rotation and gets its final play later, awake.
  - Open: whether earlier (non-final) plays still count during sleep mode, or none do; stop right at the time or at the end of the current song (maybe fading out); whether to skip the chime and announcement while it's on; and whether sleep plays go into the weekly history (`Item.w`, README "Listening history") and the year review (item above).
  - Related: hotness for keep songs (item above), plays while asleep aren't deliberate, so they shouldn't heat or cool a song.
- Manual splitting of long videos (built in v2.36, README "Long videos (mixes)" → Split by hand; what's left is at the end of this item): split a mix into pieces by hand when there's no usable tracklist. Today splitting only works from timestamps in the description (`parseChapters()`, README "Long videos (mixes)"), so mixes with no timestamps, a tracklist only in the comments, or wrong timestamps can't be split.
  - Idea: mark split points while listening (e.g. a "Split here" chip on the card, like "End song here" from v2.18) and/or type or paste timestamps by hand. Each piece then becomes a normal split part (`VIDEOID@start`, `s`/`e`), so rounds, mix order (`orderParts()`) and undo split work as they do now.
  - Numbering (agreed): pieces are numbered by position in the video, not by when you tapped. Splitting piece 2 makes it 2 and 3, and every later piece moves up one (`part`/`parts` rewritten on all parts of the video). Safe for the data: everything per song (plays, soft keeps/drops, status, hotness `h`, weekly history `w`, `mx`, embeddings) hangs on the item id `VIDEOID@start`, and `part`/`parts` are only shown ("Part 2 of 5"), so renumbering changes nothing stored.
  - Data rule for a new split point inside a piece: the left half keeps the old id (same start), so it keeps all its plays, keeps and hotness, with `e` and `d` shortened; the right half is a new item `VIDEOID@<split second>` starting at 0 plays.
  - Local files (Keeps → Local): playing a piece is easy (the `<audio>` element can start at `currentTime = s` and the 1 s ticker stops it at `e`), and the same key rule would work (`<folder name>/<path>@start`, so hotness in `S.lh` could follow it). But today local files have no `S.items` entry: no plays, no history, not in rounds, only in the Mix in keeps pool as whole files. So splitting local files needs the "per-file entries" step from the local files item first; until then a piece could only exist as a mixed-in keep. A local mix also has no description, so only by-hand split points (or a pasted tracklist / a `.cue` file next to it) would work.
  - Built in v2.36: "Split…" chip with Split here and a typed/pasted tracklist, for YouTube and local files (local pieces in `S.ls`, plays in `S.lt`). Names come from the tracklist, otherwise "<title> · from m:ss". Undo split on a whole video split by hand gives its counts back.
  - Still open: typing a name for one piece without the list, a `.cue` file next to a local mix, whether you can move a split point afterwards (moving a piece's start changes its id, so its data would have to be moved to the new id), and whether it also corrects an automatic split with bad timestamps.

## Done

- v2.36: Split by hand (Split here or a typed tracklist) for YouTube mixes and local files; plays and weekly history for local files
- v2.30: Hotness: full plays of a keep warm it (+0.25 vs −1 per early skip); hotness distribution chart in Settings → Mix in keeps
- v2.29: Hotness for keeps: skipping a keep cools it, playing it on purpose (cover tap in Keeps, ▶ on a local file) heats it; Mix in keeps picks the hottest 100× as often as the coldest (local files too)
- v2.28: Local files play in Mix in keeps (as hard keeps, weight 1), picked once per session ("Pick again to play")
- v2.27: Local tab in Keeps: register music folders and list their audio files (first step of local files for keep songs)
- v2.26: Keep suggestions weighted down in Mix in keeps (hard keep 1, keep suggestion 0.1 per song)
- v2.22: Artists view in Library (stats per artist, artist drop with a suggestion tag) and weekly listening history
- v2.19: Mixed play for keep and the current rotating short list (Settings → Mix in keeps)
- v2.18: Song end time to skip video outros ("End song here" on the play card)
- v2.17: Reorder current round list (hold a song in the strip, then drag it)
- v2.15: Set artist by hand (tap the channel line of a song in Library or Keeps)
- v2.11: Keeping the order of song splits in the rotating short list
- v2.11: Play now pushing out the least heard song; a second Play now no longer pushes out the first
- v2.11: Status announcement for soft drop and soft keep songs in the final play announcement
