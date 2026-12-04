# Crate backlog

Ideas for potential features. Nothing here is decided or scheduled yet.

- A playlist feature (including local songs)
- Playing all keep songs
- Artist drop: Crate suggests dropping an artist when it looks like you don't like their songs. Dropping an artist drops all of their songs that aren't keep or soft keep.
  - Suggest it when an artist reaches 10 drops before getting any keep or soft keep. A soft drop counts as half a drop.
  - Also suggest it when an artist has at least one keep or soft keep but a keep to drop ratio worse than 1 to 10. Soft keeps and soft drops count as half on each side.
- Set artist by hand: for songs whose title and channel are too messy for `artistKey` (e.g. "der-Todesritter-Jan-Hegenberg" on the Alexander Aizawa channel).
  - Where (no new buttons): tap the artist/channel line of a song row in Library or Keeps. A small inline field opens, prefilled with the current artist and suggesting existing artist names (so picking one also merges the song into that group). Empty field = back to automatic.
  - Stored per song as an override (e.g. `Item.a`) that `artistKey`/`artistName` use first, so grouping, artist picks and Discover follow it. Kept in backups.
  - Later, only if one-by-one is too slow: tap a group header in "By artist" to merge the whole group into another artist (an alias map artist → artist).

## Done

- v2.11: Keeping the order of song splits in the rotating short list
- v2.11: Play now pushing out the least heard song; a second Play now no longer pushes out the first
- v2.11: Status announcement for soft drop and soft keep songs in the final play announcement
