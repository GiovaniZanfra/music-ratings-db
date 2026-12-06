# music-ratings-db

Keeps the `music_db_ratings` Google Sheet up to date with what I listen to
(GitHub Action `Update music sheet`, daily).

- `run.py`: reads new listens from [ListenBrainz](https://listenbrainz.org/user/giogio/)
  (user in `config.py`) and appends one row per track to the `Music` tab, plus
  the rest of each new album's tracklist from MusicBrainz. A song played
  from a single (MusicBrainz says what is one) goes to the album it is on,
  or is left out while it is on no album yet.
- `enrich_albums.py`: fills empty `Genre`, `ReleaseYear` and `Decade` cells on
  the `Albums` tab from MusicBrainz (newest albums first, 60 minutes a night).
- `add_albums.py`: adds whole albums to the `Music` tab from a list.
- `dedupe_albums.py`: merges different spellings of one album ("Preste
  atenção" / "Preste Atenção", "Masterpiece" / "Masterpiece (2023 Remaster)")
  into one, deleting the extra rows on `Music` and `Albums` together so album
  scores stay next to their album. Spellings with a rated song, or with a
  score or note on `Albums`, are left alone.
- `remove_singles.py`: takes singles ("albums" of one song, from before
  run.py sent them to their album) off `Music` and `Albums`. A song that is
  also on one of the artist's albums in the sheet hands its plays, rating
  and notes to it; the others leave the sheet, and the albums they are on
  are printed as `add_albums` lines. Also prints the albums with only a few
  songs in the sheet, to complete them with `add_albums`.
- `app/`: phone app (installable web app, Next.js on Vercel) to rate tracks and
  browse albums and stats; it writes only the `Rating` column. See `app/README.md`.

Neither API needs a key. ListenBrainz only sees what a player sends it: connect
Spotify (or another scrobbler) in the ListenBrainz settings, under
"Connect services". The only secret the Action needs is `GCP_SA_JSON`.

## Manual runs

Actions → Update music sheet → Run workflow, with:

- **add_albums**: albums to add with all their tracks, as
  `Artist - Album (Year)`, one per line or separated by `;` (the year picks
  the right one among same-named albums).
- **refresh_albums**: look every album up again and make `Genre`,
  `ReleaseYear` and `Decade` exactly what MusicBrainz says, clearing what it
  doesn't know. Takes about 2h30.
- **dedupe_albums**: merge duplicate spellings of the same album first (see
  `dedupe_albums.py`). Run it with **dry_run** first to see the list.
- **remove_singles**: remove singles (see `remove_singles.py`). Run it with
  **dry_run** first to see the list.
- **dry_run**: print what would be written without saving anything.
