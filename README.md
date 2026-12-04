# music-ratings-db

Keeps the `music_db_ratings` Google Sheet up to date with what I listen to
(GitHub Action `Update music sheet`, daily).

- `run.py`: reads new listens from [ListenBrainz](https://listenbrainz.org/user/giogio/)
  (user in `config.py`) and appends one row per track to the `Music` tab, plus
  the rest of each new album's tracklist from MusicBrainz.
- `enrich_albums.py`: fills `Genre`, `ReleaseYear` and `Decade` on the `Albums`
  tab from MusicBrainz.

Neither API needs a key. ListenBrainz only sees what a player sends it: connect
Spotify (or another scrobbler) in the ListenBrainz settings, under
"Connect services". The only secret the Action needs is `GCP_SA_JSON`.
