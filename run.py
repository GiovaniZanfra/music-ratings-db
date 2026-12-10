import argparse
import re
import time
from collections import Counter
from datetime import datetime, timezone

from config import MUSIC_HEADERS, SHEET_MUSIC
from listenbrainz import fetch_listens_since, parse_listen
from musicbrainz import (MusicBrainzUnavailable, album_match_key, album_of_song, base_track_title,
                         fetch_album, normalize)
from sheets import open_spreadsheet, setup_worksheet

# Re-read listens from a week before the newest LastPlayed in the sheet, so
# listens submitted late (offline scrobbles, a failed run) still get in.
# Tracks already in the sheet are skipped, so re-reading costs nothing.
LOOKBACK_SECONDS = 7 * 24 * 3600


def clean_name(name):
    """Clean names for consistent comparison"""
    return re.sub(r'[^\w\s]', '', name).strip().lower() if name else ""


def get_artist_info(artist_name):
    """Get artist ID and name"""
    clean_artist = clean_name(artist_name)

    # Generate consistent artist ID
    return {
        'id': f"artist_{clean_artist[:30]}",
        'name': artist_name
    }


def get_album_info(artist_id, album_name):
    """Get album ID and name"""
    clean_album = clean_name(album_name)

    # Generate consistent album ID
    return {
        'id': f"{artist_id[:10]}_{clean_album[:20]}",
        'name': album_name
    }


def base_key(artist_id, album_id, track_name):
    """Same song regardless of '- Remastered 2009' / '(feat. X)' suffixes,
    spacing and punctuation ("Pipeline/Kill Time" vs "Pipeline / Kill Time"),
    so the streaming service's title and MusicBrainz's don't both get a row.
    Only for comparing: IDs still come from clean_name()."""
    squashed = re.sub(r'[\W_]+', '', base_track_title(str(track_name)).lower())
    return (artist_id, album_id, squashed)


def album_tracks(listen):
    """Tracklist of the listen's album, from MusicBrainz (cached per run).
    The songs listened to from it pick between same-named albums."""
    try:
        return fetch_album(listen['artist'], listen['album'], listen['release_mbid'],
                           known_tracks=listen.get('album_songs', ()))['tracks']
    except MusicBrainzUnavailable as e:
        print(f"  MusicBrainz unavailable for {listen['artist']} - {listen['album']}: {e}")
        return []


def to_timestamp(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def get_existing_data(ws_music):
    """Tracks already in the sheet (to prevent duplicates) and the newest
    LastPlayed timestamp (where to start reading listens from)."""
    existing = {
        'tracks': set(),  # (ArtistID, AlbumID, TrackName)
        'base': set(),    # (ArtistID, AlbumID, cleaned base title)
        'last_played': 0,
        'albums': {},     # (ArtistID, album_match_key(AlbumName)) -> (AlbumID, AlbumName)
        'artists': {},    # ArtistID -> ArtistName as first written in the sheet
    }

    # Names are read as text: numericise would turn "Infinity" into inf and
    # "1,000" into 1000, and those names are now written back for new rows.
    for row in ws_music.get_all_records(numericise_ignore=['all']):
        artist_id, album_id, track_name = (
            str(row['ArtistID']), str(row['AlbumID']), str(row['TrackName'])
        )
        existing['tracks'].add((artist_id, album_id, track_name))
        existing['base'].add(base_key(artist_id, album_id, track_name))
        existing['last_played'] = max(existing['last_played'], to_timestamp(row['LastPlayed']))
        existing['albums'].setdefault(
            (artist_id, album_match_key(str(row['AlbumName']))), (album_id, str(row['AlbumName']))
        )
        existing['artists'].setdefault(artist_id, str(row['ArtistName']))

    return existing


def same_album(existing, artist_id, known, album_name, track_names):
    """Is `album_name` another name of the sheet's album `known` (AlbumID,
    AlbumName)? Yes when the names differ only in case/punctuation, or when
    one of these songs is already in it. An edition suffix alone is not
    enough: "Roberto Carlos (1969 Remasterizado)" and the rated "Roberto
    Carlos" (1971) share a key but not songs."""
    if normalize(known[1]) == normalize(album_name):
        return True
    return any(base_key(artist_id, known[0], name) in existing['base'] for name in track_names)


def known_or_new(existing, artist_name, album_name, track_names):
    """Artist and album as the sheet already has them, else new ones.

    Players spell the same album differently ("Preste Atenção" / "Preste
    atenção", "Masterpiece" / "Masterpiece (2023 Remaster)"), and the Albums
    tab lists every distinct name. So a listen of an album already in the
    sheet -- under another edition's name, when it shares a song with it --
    reuses its AlbumID and AlbumName, and the artist keeps the name it was
    first written with. Albums first seen in this run are remembered too,
    so two spellings in one batch give one album."""
    artist_info = get_artist_info(artist_name)
    artist_info['name'] = existing['artists'].setdefault(artist_info['id'], artist_info['name'])

    match = album_match_key(album_name)
    known = existing['albums'].get((artist_info['id'], match)) if match else None
    if known and same_album(existing, artist_info['id'], known, album_name, track_names):
        return artist_info, {'id': known[0], 'name': known[1]}
    album_info = get_album_info(artist_info['id'], album_name)
    if match and not known:
        existing['albums'][(artist_info['id'], match)] = (album_info['id'], album_info['name'])
    return artist_info, album_info


def singles_to_albums(parsed, existing):
    """Listens of a single go to the album its song is on, and are dropped
    while the song is on no album yet. The sheet holds albums: a song heard
    as a single ("Six-Pack", before "Food for Worms" was out, or from a
    playlist) would otherwise be an album of one song, as Spotify names the
    release it played.

    Only releases not in the sheet yet are looked up (MusicBrainz says what
    is a single), and the answer is cached for the tracklist pass. When
    MusicBrainz doesn't answer, the listens stay as they came."""
    groups = {}
    for listen in parsed:
        groups.setdefault((listen['artist'], listen['album']), []).append(listen)

    dropped = set()
    for (artist, album), group in groups.items():
        artist_id = get_artist_info(artist)['id']
        if (artist_id, album_match_key(album)) in existing['albums']:
            continue
        try:
            info = fetch_album(artist, album, group[0]['release_mbid'],
                               known_tracks=[l['track'] for l in group])
            if info.get('type') != 'Single':
                continue
            targets = {l['track']: album_of_song(artist, l['track'], info.get('year')) for l in group}
        except MusicBrainzUnavailable as e:
            print(f"  MusicBrainz unavailable for {artist} - {album}: {e}")
            continue
        for track, target in targets.items():
            if target:
                print(f"  single {artist} - {album}: {track!r} goes to the album "
                      f"{target['album']!r} ({target['year'] or '?'})")
            else:
                print(f"  single {artist} - {album}: {track!r} left out, on no album on MusicBrainz yet")
        for listen in group:
            target = targets[listen['track']]
            if target:
                listen['album'], listen['release_mbid'] = target['album'], None
            else:
                dropped.add(id(listen))
    return [l for l in parsed if id(l) not in dropped]


def upload_data(ws_music, dry_run=False):
    """Main function to process and upload data"""
    existing = get_existing_data(ws_music)
    since = (existing['last_played'] or int(time.time())) - LOOKBACK_SECONDS
    since_text = datetime.fromtimestamp(since, timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

    parsed = [parse_listen(raw) for raw in fetch_listens_since(since)]  # newest first
    parsed = [l for l in parsed if l['artist'] and l['track'] and l['album']]
    parsed = singles_to_albums(parsed, existing)
    # Every song listened to from each album name in this batch: any one of
    # them already in the sheet ties the name to the sheet's album.
    batch_songs = {}
    for listen in parsed:
        batch_songs.setdefault((listen['artist'], listen['album']), []).append(listen['track'])

    listens = []
    for listen in parsed:
        artist_info, album_info = known_or_new(existing, listen['artist'], listen['album'],
                                               batch_songs[(listen['artist'], listen['album'])])
        listen['artist_info'] = artist_info
        listen['album_info'] = album_info
        listen['key'] = (artist_info['id'], album_info['id'], listen['track'])
        listens.append(listen)
    print(f"Read {len(listens)} listen(s) from ListenBrainz since {since_text}.")

    songs_by_album = {}
    for listen in listens:
        songs_by_album.setdefault(listen['album_info']['id'], []).append(listen['track'])
    for listen in listens:
        listen['album_songs'] = songs_by_album[listen['album_info']['id']]

    play_counts = Counter(listen['key'] for listen in listens)
    new_tracks = []
    new_albums = {}  # album_info['id'] -> listen, for the tracklist pass

    # Pass 1: every listened track that isn't in the sheet yet. Done before
    # filling in albums, so a song listened to in this batch always gets its
    # own row (with LastPlayed/PlayCount) instead of being taken for filler.
    for listen in listens:
        try:
            artist_info, album_info = listen['artist_info'], listen['album_info']
            track_name = listen['track']
            track_key = listen['key']
            track_base = base_key(artist_info['id'], album_info['id'], track_name)

            # Skip existing tracks
            if track_key in existing['tracks'] or track_base in existing['base']:
                continue

            duration = listen['duration']
            if not duration:
                duration = next(
                    (t['duration'] for t in album_tracks(listen)
                     if base_key(artist_info['id'], album_info['id'], t['name']) == track_base),
                    0,
                )

            new_tracks.append([
                artist_info['id'],
                artist_info['name'],
                album_info['id'],
                album_info['name'],
                track_name,
                duration,
                '',  # Empty rating
                str(listen['listened_at']),
                '',  # Notes
                str(play_counts[track_key])  # text, as the Last.fm version wrote it
            ])
            existing['tracks'].add(track_key)
            existing['base'].add(track_base)
            new_albums.setdefault(album_info['id'], listen)

        except Exception as e:
            print(f"Error processing track: {e}")
            continue

    # Pass 2: the rest of each album a new track came from, with the
    # tracklist from MusicBrainz (genre/release year are album-level and live
    # on the Albums tab, not here -- see enrich_albums.py)
    for listen in new_albums.values():
        try:
            artist_info, album_info = listen['artist_info'], listen['album_info']

            # Add the rest of the album (playcount left blank: not listened)
            for album_track in album_tracks(listen):
                album_track_key = (artist_info['id'], album_info['id'], album_track['name'])
                album_track_base = base_key(artist_info['id'], album_info['id'], album_track['name'])
                if album_track_key in existing['tracks'] or album_track_base in existing['base']:
                    continue

                new_tracks.append([
                    artist_info['id'],
                    artist_info['name'],
                    album_info['id'],
                    album_info['name'],
                    album_track['name'],
                    album_track['duration'],
                    '',  # Empty rating
                    '',  # No play timestamp
                    '',  # Notes
                    ''  # PlayCount unknown for filler tracks
                ])
                existing['tracks'].add(album_track_key)
                existing['base'].add(album_track_base)

        except Exception as e:
            print(f"Error processing track: {e}")
            continue

    # Sort by timestamp to keep recent plays first
    new_tracks.sort(key=lambda x: x[7] or "0", reverse=True)

    if dry_run:
        for row in new_tracks:
            print("  would add:", row)
        print(f"Dry run: would add {len(new_tracks)} new tracks; nothing written.")
        return

    # Batch add new tracks
    if new_tracks:
        ws_music.append_rows(new_tracks)

    print(f"Added {len(new_tracks)} new tracks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Append new listens to the Music tab.")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print the rows that would be added without touching the sheet.")
    args = parser.parse_args()

    ss = open_spreadsheet()
    upload_data(setup_worksheet(ss, SHEET_MUSIC, MUSIC_HEADERS), dry_run=args.dry_run)
