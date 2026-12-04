import argparse
import time

import gspread

from config import ALBUM_EXTRA_COLUMNS, SHEET_ALBUMS, SHEET_MUSIC
from musicbrainz import MusicBrainzUnavailable, compute_decade, fetch_album, normalize
from sheets import ensure_headers, open_spreadsheet, write_batch

WRITE_BATCH_CELLS = 300  # cells buffered between sheet writes
MAX_CONSECUTIVE_ERRORS = 5  # MusicBrainz is probably down: stop, retry next run


def parse_args():
    parser = argparse.ArgumentParser(
        description="Fill in Genre/ReleaseYear/Decade on the existing Albums tab "
                     "(columns appended after whatever is already there). Only empty "
                     "cells are written: values already in the sheet are never "
                     "replaced or cleared, unless --refresh."
    )
    parser.add_argument(
        '--refresh', action='store_true',
        help="Look up every album, not just incomplete ones, and make the three "
             "columns exactly what MusicBrainz says: replace other values, and "
             "clear them when MusicBrainz doesn't know the album."
    )
    parser.add_argument(
        '--dry-run', action='store_true',
        help="Print what would be written without touching the sheet."
    )
    parser.add_argument(
        '--limit', type=int, default=None,
        help="Only process this many pending (not-yet-enriched) rows."
    )
    parser.add_argument(
        '--max-minutes', type=float, default=None,
        help="Stop looking albums up after this many minutes; the rest stays "
             "pending for the next run."
    )
    return parser.parse_args()


def album_songs(ss):
    """(artist, album) -> song titles on the Music tab, to tell apart
    same-named albums ("Tim Maia" 1970 vs 1971 vs ...)."""
    rows = ss.worksheet(SHEET_MUSIC).get_all_values()
    if not rows:
        return {}
    header = rows[0]
    artist_i, album_i, track_i = (header.index(c) for c in ('ArtistName', 'AlbumName', 'TrackName'))
    songs = {}
    for row in rows[1:]:
        if len(row) > max(artist_i, album_i, track_i):
            songs.setdefault((normalize(row[artist_i]), normalize(row[album_i])), []).append(row[track_i])
    return songs


def main():
    args = parse_args()
    ss = open_spreadsheet()

    ws_albums = ss.worksheet(SHEET_ALBUMS)
    current_headers = ws_albums.row_values(1)
    if all(col in current_headers for col in ALBUM_EXTRA_COLUMNS):
        headers = current_headers
    else:
        headers = current_headers + ALBUM_EXTRA_COLUMNS
    ensure_headers(ws_albums, headers)

    genre_col = headers.index('Genre') + 1  # 1-based
    year_col = headers.index('ReleaseYear') + 1
    decade_col = headers.index('Decade') + 1

    values = ws_albums.get_all_values()
    songs = album_songs(ss)

    def cell(row, col_1based):
        idx0 = col_1based - 1
        return row[idx0] if idx0 < len(row) else ''

    pending_rows = []  # (row_number, artist_name, album_name, [genre, year, decade])
    for i, row in enumerate(values[1:], start=2):
        album_name = row[0] if len(row) > 0 else ''
        artist_name = row[1] if len(row) > 1 else ''
        if not album_name:
            continue

        current = [cell(row, genre_col), cell(row, year_col), cell(row, decade_col)]
        if all(current) and not args.refresh:
            continue

        pending_rows.append((i, artist_name, album_name, current))

    # New albums land at the bottom (the tab follows the Music tab's order):
    # do them first, so a backlog of old rows never delays today's albums.
    pending_rows.reverse()
    total_pending = len(pending_rows)
    if args.limit is not None:
        pending_rows = pending_rows[:args.limit]
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None

    mode = "refresh: every album, MusicBrainz values only" if args.refresh else "fill empty cells"
    print(f"{total_pending} album row(s) to look at ({mode}); processing up to "
          f"{len(pending_rows)} now, newest first"
          + (f", for at most {args.max_minutes:g} min." if deadline else "."))

    lookups = 0
    errors = 0
    consecutive_errors = 0
    processed = 0
    filled_rows = 0
    filled_cells = 0
    batch = []

    def flush():
        if batch and not args.dry_run:
            write_batch(ws_albums, batch)
        batch.clear()

    for row_number, artist_name, album_name, current in pending_rows:
        if deadline and time.monotonic() > deadline:
            print("Time limit reached; the remaining rows stay pending for the next run.")
            break

        genre, year, decade = current
        if args.refresh or not genre or not year:  # a missing Decade alone comes from the year
            try:
                album = fetch_album(
                    artist_name, album_name, with_tracks=False,
                    known_tracks=songs.get((normalize(artist_name), normalize(album_name)), ()),
                )
            except MusicBrainzUnavailable as e:
                errors += 1
                consecutive_errors += 1
                print(f"  row {row_number}: {artist_name} - {album_name} -> skipped, "
                      f"MusicBrainz unavailable ({e})")
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    print("MusicBrainz looks down; stopping. The rest stays for the next run.")
                    break
                continue
            consecutive_errors = 0
            lookups += 1
            if args.refresh:
                genre, year, decade = album['genre'], album['year'], ''
            else:
                genre = genre or album['genre']
                year = year or album['year']
        decade = decade or compute_decade(year)

        if args.refresh:  # every cell that differs, clearing included
            wanted = lambda old, new: old != new
        else:             # only empty cells, never clearing
            wanted = lambda old, new: not old and new
        updates = [
            (col, name, new)
            for col, name, old, new in (
                (genre_col, 'Genre', current[0], genre),
                (year_col, 'ReleaseYear', current[1], year),
                (decade_col, 'Decade', current[2], decade),
            )
            if wanted(old, new)
        ]
        processed += 1
        print(f"  row {row_number}: {artist_name} - {album_name} -> "
              + (", ".join(f"{name}={new!r}" for _, name, new in updates)
                 or ("unchanged" if any((genre, year)) else "nothing found")))

        for col, _, new in updates:
            batch.append({'range': gspread.utils.rowcol_to_a1(row_number, col),
                          'values': [[new]]})
        if updates:
            filled_rows += 1
            filled_cells += len(updates)
        if len(batch) >= WRITE_BATCH_CELLS:
            flush()

    flush()

    print(f"\n{processed} row(s) processed ({lookups} MusicBrainz album lookup(s), "
          f"{errors} skipped because MusicBrainz was unavailable); "
          f"{filled_rows} row(s) got {filled_cells} cell(s) written.")
    if args.dry_run:
        print("Dry run: nothing written to the sheet.")


if __name__ == "__main__":
    main()
