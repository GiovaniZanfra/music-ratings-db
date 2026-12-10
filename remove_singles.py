"""Take singles off the Music tab: "albums" that are one song released on
its own ("mangetout", "Six-Pack"), because the player named the release it
played. run.py now sends such listens to the album the song is on; this
clears the ones already in the sheet.

MusicBrainz says what is a single: every album with at most MAX_TRACKS
songs on the Music tab is looked up, and those it calls a Single go. An
album and a single of the same name ("Pink" by Boris) count as the album;
EPs stay. Names MusicBrainz doesn't know are left alone.

For each song of a single:
- when the same song (same artist, same title once "- Remastered" or
  "(feat. X)" is dropped) is on one of the artist's albums in the sheet, its
  plays go there: the newest LastPlayed, the PlayCounts added up, and its
  Rating and Notes when the album's song has none (a different one there is
  kept, and printed);
- otherwise the song leaves the sheet, and the album MusicBrainz has it on,
  if any, is printed as a line for add_albums.

Rows go from Music and Albums in one request, as in dedupe_albums.py: the
Albums row of a name that disappears from Music goes with it, so every score
stays next to its album (a single's own score goes too, and is printed). A
single whose removal would reorder the Albums tab (its name also used by an
album further down) is left alone.

The albums MusicBrainz knows that have at most MAX_TRACKS songs in the sheet
are printed too, as add_albums lines: some only got the songs listened to
("Nothing's About to Happen to Me", 2 of its songs).

Prints what it would do with --dry-run.
"""
import argparse
from collections import OrderedDict

from config import ALBUM_EXTRA_COLUMNS, SHEET_ALBUMS, SHEET_MUSIC
from dedupe_albums import LayoutMismatch, album_names, check_no_cell_refs, read_tabs, to_int, write
from musicbrainz import MusicBrainzUnavailable, album_kind, album_of_song, normalize
from run import base_key
from sheets import open_spreadsheet

MAX_TRACKS = 5  # albums with more songs in the sheet are not looked up
MAX_CONSECUTIVE_ERRORS = 5  # MusicBrainz is probably down: stop


def columns(header):
    return {name: header.index(name) for name in
            ('ArtistID', 'ArtistName', 'AlbumID', 'AlbumName', 'TrackName',
             'Rating', 'LastPlayed', 'Notes', 'PlayCount')}


def variants(music):
    """(ArtistID, AlbumID, AlbumName) -> row indexes (0-based, header
    excluded), in order of first appearance."""
    header, rows = music[0], music[1:]
    col = columns(header)
    out = OrderedDict()
    for i, r in enumerate(rows):
        r = r + [''] * (len(header) - len(r))
        if r[col['AlbumName']]:
            out.setdefault((r[col['ArtistID']], r[col['AlbumID']], r[col['AlbumName']]), []).append(i)
    return out


def number(value):
    """A rating as the sheet shows it ("3,5" in a Brazilian sheet) as a number."""
    try:
        n = float(str(value).strip().replace(',', '.'))
    except ValueError:
        return None
    return int(n) if n.is_integer() else n


def plan(music, albums, singles):
    """Work out the removal of `singles` ((ArtistID, AlbumID, AlbumName)
    keys of variants()). `music` and `albums` as in dedupe_albums.plan().

    Returns (cell_updates, music_rows_to_delete, albums_rows_to_delete,
    expected_album_names, report); row numbers are 1-based sheet rows. The
    report has one (single, artist, moved, gone, notes) entry per single:
    moved = [(song, album it went to)], gone = [songs leaving the sheet],
    notes = what else to know (a rating lost, a score on Albums...); moved
    is None for a single left alone."""
    header, rows = music[0], music[1:]
    col = columns(header)
    rows = [r + [''] * (len(header) - len(r)) for r in rows]
    name_col = col['AlbumName']

    a_header, a_rows = albums[0], albums[1:]
    listed = [r[0] for r in a_rows if r and r[0]]
    if listed != album_names(rows, name_col):
        raise LayoutMismatch(
            f"The {SHEET_ALBUMS} tab does not list the {SHEET_MUSIC} tab's album names in "
            "order of first appearance. Not touching anything: deleting rows could move "
            "scores to other albums.")
    album_row = {name: i + 2 for i, name in enumerate(listed)}

    groups = variants(music)
    song = lambda i: base_key(rows[i][col['ArtistID']], '', rows[i][col['TrackName']])
    # Where each song is on the albums that stay: the artist's album with the
    # most songs in the sheet (the full album rather than a stray track).
    staying = sorted((v for v in groups if v not in singles), key=lambda v: -len(groups[v]))
    home = {}
    for v in staying:
        for i in groups[v]:
            home.setdefault(song(i), i)

    updates = {}   # (row index, column index) -> new value
    deleted = set()
    report = []

    for v, idx in groups.items():
        if v not in singles:
            continue
        artist = rows[idx[0]][col['ArtistName']]
        v_updates, moved, gone, notes = {}, [], [], []

        def current(i, column):
            key = (i, col[column])
            return v_updates.get(key, updates.get(key, rows[i][col[column]]))

        for i in idx:
            track = rows[i][col['TrackName']]
            target = home.get(song(i))
            if target is None:
                gone.append(track)
                if rows[i][col['Rating']].strip():
                    notes.append(f"{track!r} had rating {rows[i][col['Rating']].strip()}, "
                                 "on no album in the sheet")
                if rows[i][col['Notes']].strip():
                    notes.append(f"{track!r} had notes {rows[i][col['Notes']].strip()!r}, "
                                 "on no album in the sheet")
                continue

            mine, theirs = to_int(current(target, 'LastPlayed')), to_int(rows[i][col['LastPlayed']])
            if theirs is not None and (mine is None or theirs > mine):
                v_updates[(target, col['LastPlayed'])] = str(theirs)
            mine, theirs = to_int(current(target, 'PlayCount')), to_int(rows[i][col['PlayCount']])
            if theirs:
                v_updates[(target, col['PlayCount'])] = str((mine or 0) + theirs)
            for column in ('Rating', 'Notes'):
                theirs = rows[i][col[column]].strip()
                mine = str(current(target, column)).strip()
                if not theirs or theirs == mine:
                    continue
                if mine:
                    notes.append(f"{track!r}: {column} {theirs!r} on the single, the album's "
                                 f"{mine!r} kept")
                elif column == 'Rating' and number(theirs) is not None:
                    v_updates[(target, col[column])] = number(theirs)
                else:
                    v_updates[(target, col[column])] = rows[i][col[column]]
            moved.append((track, rows[target][name_col]))

        # The names that stay must stay in the same order.
        all_deleted = deleted | set(idx)
        after = album_names(rows, name_col, all_deleted)
        remaining = set(after)
        if after != [n for n in listed if n in remaining]:
            report.append((v, artist, None, [], [f"removing it would reorder the {SHEET_ALBUMS} "
                                                 "tab; remove it by hand"]))
            continue
        updates.update(v_updates)
        deleted = all_deleted

        if v[2] not in remaining:  # its Albums row goes: say what was typed there
            row = a_rows[album_row[v[2]] - 2]
            typed = [f"{a_header[c] if c < len(a_header) else c}={cell.strip()}"
                     for c, cell in enumerate(row)
                     if c >= 2 and cell.strip() and not cell.startswith('=')
                     and (c >= len(a_header) or a_header[c] not in ALBUM_EXTRA_COLUMNS)]
            if typed:
                notes.append(f"its {SHEET_ALBUMS} row had " + ", ".join(typed))
        report.append((v, artist, moved, gone, notes))

    expected = album_names(rows, name_col, deleted)
    remaining = set(expected)
    delete_albums = sorted(album_row[n] for n in listed if n not in remaining)
    if 2 in delete_albums:
        raise LayoutMismatch(f"Would delete {SHEET_ALBUMS} row 2, where its formulas live.")

    cell_updates = [(i + 2, c + 1, value) for (i, c), value in sorted(updates.items())
                    if i not in deleted]
    return cell_updates, sorted(i + 2 for i in deleted), delete_albums, expected, report


def print_report(report, n_updates, music_deleted, albums_deleted):
    removed = [entry for entry in report if entry[2] is not None]
    for (_, _, name), artist, moved, gone, notes in report:
        if moved is None:
            print(f"keep    {artist} - {name}: {notes[0]}")
            continue
        print(f"single  {artist} - {name}")
        for track, album in moved:
            print(f"          {track!r} -> plays moved to the album {album!r}")
        for track in gone:
            print(f"          {track!r} -> leaves the sheet (no album with it in the sheet)")
        for note in notes:
            print(f"          note: {note}")
    print(f"\n{len(removed)} single(s) to remove: {len(music_deleted)} {SHEET_MUSIC} row(s) "
          f"deleted, {n_updates} cell(s) updated, {len(albums_deleted)} {SHEET_ALBUMS} row(s) "
          f"deleted. {len(report) - len(removed)} left alone.")


def album_line(artist, album, year):
    return f"{artist} - {album}" + (f" ({year})" if year else "")


def classify(music):
    """Ask MusicBrainz about every album with at most MAX_TRACKS songs:
    (singles, short_albums, unknown). singles: variants() keys; short_albums:
    add_albums lines of the albums and EPs; unknown: names MusicBrainz
    doesn't know."""
    header, rows = music[0], music[1:]
    col = columns(header)
    small = [(v, idx) for v, idx in variants(music).items() if len(idx) <= MAX_TRACKS]
    print(f"{len(small)} album(s) with at most {MAX_TRACKS} songs in the sheet; asking "
          "MusicBrainz which are singles...")

    singles, short_albums, unknown, errors = set(), [], [], 0
    for v, idx in small:
        artist = rows[idx[0]][col['ArtistName']]
        tracks = [rows[i][col['TrackName']] for i in idx]
        try:
            kind = album_kind(artist, v[2], known_tracks=tracks)
        except MusicBrainzUnavailable as e:
            errors += 1
            print(f"  {artist} - {v[2]}: skipped, MusicBrainz unavailable ({e})")
            if errors >= MAX_CONSECUTIVE_ERRORS:
                print("MusicBrainz looks down; stopping without changing anything.")
                raise SystemExit(1)
            continue
        errors = 0
        if kind is None:
            unknown.append(album_line(artist, v[2], ''))
        elif kind['type'] == 'Single':
            singles.add(v)
        elif kind['type'] in ('Album', 'EP'):
            short_albums.append(album_line(artist, v[2], kind['year']))
    return singles, short_albums, unknown


def print_add_albums_lines(report, short_albums, unknown):
    # Songs leaving the sheet: the album they are on, to add it if wanted.
    lines = {}  # (artist, album) -> line: one per album, whichever edition's year
    for _, artist, moved, gone, _ in report:
        for track in gone if moved is not None else ():
            try:
                found = album_of_song(artist, track)
            except MusicBrainzUnavailable:
                continue
            if found:
                lines.setdefault((normalize(artist), normalize(found['album'])),
                                 album_line(artist, found['album'], found['year']))
    lines = list(lines.values())
    if lines:
        print(f"\nAlbums those songs are on, for add_albums if wanted ({len(lines)}):")
        print("; ".join(lines))
    if short_albums:
        print(f"\nAlbums (not singles) with at most {MAX_TRACKS} songs in the sheet: maybe "
              f"incomplete. add_albums fills in only the missing songs ({len(short_albums)}):")
        print("; ".join(short_albums))
    if unknown:
        print(f"\nNot on MusicBrainz, left alone ({len(unknown)}): " + "; ".join(unknown))


def main():
    parser = argparse.ArgumentParser(description="Remove singles from the Music tab.")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print what would be removed without touching the sheet.")
    args = parser.parse_args()

    ss = open_spreadsheet()
    ws_music, ws_albums, music, albums = read_tabs(ss)
    check_no_cell_refs(ss)

    singles, short_albums, unknown = classify(music)
    updates, music_deleted, albums_deleted, expected, report = plan(music, albums, singles)
    print()
    print_report(report, len(updates), music_deleted, albums_deleted)
    print_add_albums_lines(report, short_albums, unknown)

    if args.dry_run or not (updates or music_deleted or albums_deleted):
        if args.dry_run:
            print("\nDry run: nothing written to the sheet.")
        return
    write(ss, ws_music, ws_albums, updates, music_deleted, albums_deleted, expected)


if __name__ == "__main__":
    main()
