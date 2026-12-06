# Crate backlog

Ideas for potential features. Nothing here is decided or scheduled yet.

- A playlist feature (including local songs)
  - Smart mood search: pick songs for what you feel like right now, e.g. chill, pushy/aggressive, rap, metal, or background music (lofi, instrumental, no vocals).
  - Open question: how to implement it. Possible routes: the description embeddings Crate already has (similarity to a mood text), BM25 over title, artist, channel and tags (backlog item below), an LLM tagging songs by mood (like LLM-boosted Discover), or mood tags set by hand.
- Playing all keep songs
- Artist drop suggestion as a prompt: v2.22 shows a "Drop?" tag in Library → Artists; Crate could also offer it on its own (e.g. a toast after the drop that crosses the line).
- Year review (Spotify-style): top artists and songs of the year, plays per week or month, new artists discovered, keeps of the year. Weekly plays are recorded since v2.22 (`Item.w`, README "Listening history").
  - Open: soft keeps and soft drops still have no date, so "decisions per week" isn't possible yet; a per-week counter for them would be cheap.
- LLM-boosted Discover: send the keep songs (artist and title) to an LLM and get back 10 to 20 smart YouTube searches based on the library (similar artists, genres, moods), then run them through the existing Discover search.
  - Crate is browser-only, so you paste your own LLM API key once in Settings; it's stored only on the phone, like the YouTube key. Gemini's free tier is a likely fit.
- Local files for keep songs: link a keep song to a local audio file (bought digitally, an EP, a ripped CD) so Crate plays that file instead of loading YouTube.
  - Linking a file to a keep entry by hand is a must, because CD rips will often have slightly different names.
  - Nice to have: register music folders and let Crate scan them now and then for exact name matches.
  - Crate is browser-only, so it can only reach files you grant it: a folder picked via the File System Access API (support on Android Brave needs checking) or files picked each time. Related to the playlist item above.
- BM25 song similarity: a cheap text distance as a middle option between plain artist matching (`artistKey`) and description embeddings. Score songs against each other with BM25 over title, artist, channel and tags (maybe the description start), all computed in plain JS: no model download, no worker, instant on the phone.
  - Could fill in wherever embeddings are used today, for songs without an embedding or when you don't want to load the 30 MB model: description picks in `fill()` (README "Sampling"), "Similar" list order `groupList` (README "List order"), and duel pairing (README "Duel").
  - Needs the text kept: the description (`item.x`) is deleted after embedding today, so tags and description would have to be stored (short) for BM25 to use them.
  - Open question: a third slider next to `gArt`/`gDesc`, or BM25 as the automatic fallback inside the description pick.

## Done

- v2.22: Artists view in Library (stats per artist, artist drop with a suggestion tag) and weekly listening history
- v2.19: Mixed play for keep and the current rotating short list (Settings → Mix in keeps)
- v2.18: Song end time to skip video outros ("End song here" on the play card)
- v2.17: Reorder current round list (hold a song in the strip, then drag it)
- v2.15: Set artist by hand (tap the channel line of a song in Library or Keeps)
- v2.11: Keeping the order of song splits in the rotating short list
- v2.11: Play now pushing out the least heard song; a second Play now no longer pushes out the first
- v2.11: Status announcement for soft drop and soft keep songs in the final play announcement
