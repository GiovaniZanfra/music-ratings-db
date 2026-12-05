# music-ratings-db

Keeps the `music_db_ratings` Google Sheet up to date with what I listen to
(GitHub Action `Update music sheet`, daily).

- `run.py`: reads new listens from [ListenBrainz](https://listenbrainz.org/user/giogio/)
  (user in `config.py`) and appends one row per track to the `Music` tab, plus
  the rest of each new album's tracklist from MusicBrainz.
- `enrich_albums.py`: fills empty `Genre`, `ReleaseYear` and `Decade` cells on
  the `Albums` tab from MusicBrainz (newest albums first, 60 minutes a night).
- `add_albums.py`: adds whole albums to the `Music` tab from a list.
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
- **dry_run**: print what would be written without saving anything.
