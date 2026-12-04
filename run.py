import re
import time
from collections import Counter
from datetime import datetime, timezone

from config import MUSIC_HEADERS, SHEET_MUSIC
from listenbrainz import fetch_listens_since, parse_listen
from musicbrainz import base_track_title, fetch_album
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
    """Same song regardless of '- Remastered 2009' / '(feat. X)' suffixes, so
    the streaming service's title and MusicBrainz's title don't both get a row."""
    return (artist_id, album_id, clean_name(base_track_title(track_name)))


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
    }

    for row in ws_music.get_all_records():
        # get_all_records turns numeric-looking cells into ints (a track
        # called "1979"), so compare as strings.
        artist_id, album_id, track_name = (
            str(row['ArtistID']), str(row['AlbumID']), str(row['TrackName'])
        )
        existing['tracks'].add((artist_id, album_id, track_name))
        existing['base'].add(base_key(artist_id, album_id, track_name))
        existing['last_played'] = max(existing['last_played'], to_timestamp(row['LastPlayed']))

    return existing


def upload_data(ws_music):
    """Main function to process and upload data"""
    existing = get_existing_data(ws_music)
    since = (existing['last_played'] or int(time.time())) - LOOKBACK_SECONDS
    since_text = datetime.fromtimestamp(since, timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

    listens = []
    for raw in fetch_listens_since(since):  # newest first
        listen = parse_listen(raw)
        if not listen['artist'] or not listen['track'] or not listen['album']:
            continue
        artist_info = get_artist_info(listen['artist'])
        album_info = get_album_info(artist_info['id'], listen['album'])
        listen['artist_info'] = artist_info
        listen['album_info'] = album_info
        listen['key'] = (artist_info['id'], album_info['id'], listen['track'])
        listens.append(listen)
    print(f"Read {len(listens)} listen(s) from ListenBrainz since {since_text}.")

    play_counts = Counter(listen['key'] for listen in listens)
    new_tracks = []

    for listen in listens:
        try:
            artist_info, album_info = listen['artist_info'], listen['album_info']
            track_name = listen['track']
            track_key = listen['key']
            track_base = base_key(artist_info['id'], album_info['id'], track_name)

            # Skip existing tracks
            if track_key in existing['tracks'] or track_base in existing['base']:
                continue

            # Album tracklist, from MusicBrainz (genre/release year are
            # album-level and live on the Albums tab, not here -- see
            # enrich_albums.py)
            album = fetch_album(listen['artist'], listen['album'], listen['release_mbid'])

            duration = listen['duration']
            if not duration:
                duration = next(
                    (t['duration'] for t in album['tracks']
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
                play_counts[track_key]
            ])
            existing['tracks'].add(track_key)
            existing['base'].add(track_base)

            # Add the rest of the album (playcount left blank: not listened)
            for album_track in album['tracks']:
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

    # Batch add new tracks
    if new_tracks:
        # Sort by timestamp to keep recent plays first
        new_tracks.sort(key=lambda x: x[7] or "0", reverse=True)
        ws_music.append_rows(new_tracks)

    print(f"Added {len(new_tracks)} new tracks")


if __name__ == "__main__":
    ss = open_spreadsheet()
    upload_data(setup_worksheet(ss, SHEET_MUSIC, MUSIC_HEADERS))
