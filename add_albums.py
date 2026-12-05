"""Add whole albums to the Music tab: one row per track, with the tracklist
from MusicBrainz, like the album tracks filled in from listens (no rating,
no play). The Albums tab picks them up by itself, and enrich_albums.py fills
in their genre and year.

Albums come as "Artist - Album (Year)", one per line or separated by ";".
The year is optional but picks the right one among same-named albums. They
are read from the ALBUMS environment variable and from any text files given:

    ALBUMS="Wire - 154 (1979); Beach House - 7 (2018)" python add_albums.py --dry-run
"""
import argparse
import os
import re

from config import MUSIC_HEADERS, SHEET_MUSIC
from musicbrainz import MusicBrainzUnavailable, album_match_key, fetch_album
from run import base_key, get_album_info, get_artist_info, get_existing_data
from sheets import open_spreadsheet, setup_worksheet

ENTRY = re.compile(r"^(?P<artist>.+?)\s+[-–]\s+(?P<album>.+?)(?:\s*\((?P<year>\d{4})\))?$")


def parse_albums(text):
    """[(artist, album, year or None), ...] from "Artist - Album (Year)" lines."""
    entries = []
    for chunk in re.split(r"[\n;]+", text):
        # Lines pasted into a one-line box can arrive glued together
        # ("... (1997)Bob Dylan - ..."): split after each "(YYYY)".
        for piece in re.split(r"(?<=\(\d{4}\))\s*(?=\S)", chunk):
            piece = piece.strip()
            if not piece:
                continue
            match = ENTRY.match(piece)
            if not match:
                print(f"Skipping {piece!r}: expected 'Artist - Album (Year)'.")
                continue
            entries.append((match["artist"].strip(), match["album"].strip(), match["year"]))
    return entries


def add_albums(ws_music, entries, dry_run=False):
    existing = get_existing_data(ws_music)
    new_rows = []
    missing = []

    for artist, album, year in entries:
        label = f"{artist} - {album}" + (f" ({year})" if year else "")
        try:
            info = fetch_album(artist, album, year=year)
        except MusicBrainzUnavailable as e:
            print(f"{label}: skipped, MusicBrainz unavailable ({e})")
            missing.append(label)
            continue
        if not info['tracks']:
            print(f"{label}: not found on MusicBrainz, nothing added")
            missing.append(label)
            continue

        artist_info = get_artist_info(artist)
        known = existing['albums'].get((artist_info['id'], album_match_key(album)))
        if known:  # already in the sheet, maybe under another edition's name
            album_info = {'id': known[0], 'name': known[1]}
        else:
            album_info = get_album_info(artist_info['id'], album)

        added = 0
        for track in info['tracks']:
            track_key = (artist_info['id'], album_info['id'], track['name'])
            track_base = base_key(artist_info['id'], album_info['id'], track['name'])
            if track_key in existing['tracks'] or track_base in existing['base']:
                continue
            new_rows.append([
                artist_info['id'],
                artist_info['name'],
                album_info['id'],
                album_info['name'],
                track['name'],
                track['duration'],
                '',  # Rating
                '',  # LastPlayed: not listened yet
                '',  # Notes
                '',  # PlayCount
            ])
            existing['tracks'].add(track_key)
            existing['base'].add(track_base)
            added += 1

        where = f" (already in the sheet as {known[1]!r})" if known else ""
        print(f"{label}: MusicBrainz {info['year'] or '?'}, {len(info['tracks'])} tracks, "
              f"{added} new{where}")

    if dry_run:
        for row in new_rows:
            print("  would add:", row)
        print(f"Dry run: would add {len(new_rows)} track(s); nothing written.")
    elif new_rows:
        ws_music.append_rows(new_rows)
        print(f"Added {len(new_rows)} track(s).")
    else:
        print("Nothing to add.")

    if missing:
        print(f"Not added ({len(missing)}): " + "; ".join(missing))


def main():
    parser = argparse.ArgumentParser(description="Add whole albums to the Music tab.")
    parser.add_argument('files', nargs='*', help="Text files with 'Artist - Album (Year)' lines.")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print the rows that would be added without touching the sheet.")
    args = parser.parse_args()

    text = os.environ.get("ALBUMS", "")
    for path in args.files:
        with open(path, encoding="utf-8") as f:
            text += "\n" + f.read()

    entries = parse_albums(text)
    if not entries:
        print("No albums given.")
        return

    ss = open_spreadsheet()
    add_albums(setup_worksheet(ss, SHEET_MUSIC, MUSIC_HEADERS), entries, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
