"""Merge duplicate albums on the Music tab, by the rule run.py now uses.

Two spellings of one artist's album are the same album when they share the
ArtistID and album_match_key() ("Preste atenção" ~ "Preste Atenção",
"Masterpiece" ~ "Masterpiece (2023 Remaster)") and, unless the names differ
only in case/punctuation, at least one song (so "Roberto Carlos (1969
Remasterizado)" is not taken for the 1971 "Roberto Carlos"). Each spelling
(AlbumID + AlbumName + ArtistName) is a "variant".

For every album with more than one variant:
- A variant is kept as it is when any of its songs has a Rating or Notes on
  the Music tab, or its row on the Albums tab has anything typed in besides
  Genre/ReleaseYear/Decade (RawScore, Notes...; formulas don't count). Those
  are never touched.
- The other variants are merged into the kept one (the first rated variant,
  else the one that appears first in the sheet). A song the kept variant already has loses
  its duplicate row, after its newest LastPlayed and highest PlayCount are
  carried over; any other song is renamed into the kept variant.

The Albums tab is keyed by album name: column A is
=UNIQUE(FILTER(Music!D2:D; ...)) (every distinct AlbumName, case-sensitive,
in order of first appearance) and column B looks the artist up, while the
columns next to them (scores, notes, genre...) are typed-in cells. So:
- when a merge makes a name disappear from Music, its Albums row is deleted
  in the same request (its Genre/ReleaseYear/Decade first fill the kept
  album's empty cells), keeping every score next to its album;
- a merge that would change the order of the names that stay is skipped;
- nothing runs if the Albums tab is not in the order this expects.

Prints what it would do with --dry-run.
"""
import argparse
import re
from collections import OrderedDict

from gspread.utils import ValueRenderOption

from config import ALBUM_EXTRA_COLUMNS, SHEET_ALBUMS, SHEET_MUSIC
from musicbrainz import album_match_key, normalize
from run import base_key
from sheets import open_spreadsheet



class LayoutMismatch(Exception):
    pass


def to_int(value):
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def album_names(rows, name_col, deleted=(), renamed=None):
    """Distinct AlbumName in order of first appearance -- what the Albums
    tab's column A shows -- with these rows deleted/renamed."""
    renamed = renamed or {}
    seen = OrderedDict()
    for i, r in enumerate(rows):
        if i in deleted:
            continue
        name = renamed.get(i, r[name_col])
        if name:
            seen.setdefault(name, None)
    return list(seen)


def plan(music, albums):
    """Work out the merge. `music` is the Music tab's values; `albums` the
    Albums tab's, with typed-in cells as typed (formulas, not results) and
    column A as shown. Header rows first.

    Returns (cell_updates, music_rows_to_delete, albums_rows_to_delete,
    expected_album_names, report). Row numbers are 1-based sheet rows."""
    header, rows = music[0], music[1:]
    col = {name: header.index(name) for name in
           ('ArtistID', 'ArtistName', 'AlbumID', 'AlbumName', 'TrackName',
            'Rating', 'LastPlayed', 'Notes', 'PlayCount')}
    rows = [r + [''] * (len(header) - len(r)) for r in rows]
    name_col = col['AlbumName']

    a_header, a_rows = albums[0], albums[1:]
    listed = [r[0] for r in a_rows if r and r[0]]
    if listed != album_names(rows, name_col):
        raise LayoutMismatch(
            f"The {SHEET_ALBUMS} tab does not list the {SHEET_MUSIC} tab's album names in "
            "order of first appearance. Not touching anything: deleting rows could move "
            "scores to other albums.")
    album_row = {name: i + 2 for i, name in enumerate(listed)}  # Albums tab row number
    a_col = {name: i for i, name in enumerate(a_header) if name}

    def a_cell(album_name, column):
        row = a_rows[album_row[album_name] - 2]
        i = a_col.get(column)
        return row[i] if i is not None and i < len(row) else ''

    # album -> variant -> row indexes (0-based in `rows`)
    groups = OrderedDict()
    for i, r in enumerate(rows):
        match = album_match_key(r[name_col]) if r[name_col] else ''
        if not match:
            continue
        variant = (r[col['AlbumID']], r[name_col], r[col['ArtistName']])
        groups.setdefault((r[col['ArtistID']], match), OrderedDict()) \
              .setdefault(variant, []).append(i)

    updates = {}      # (row_index, column_index) -> new value
    deleted = set()   # row indexes
    renamed = {}      # row index -> new AlbumName
    report = []

    def protected(variants, variant):
        if any(rows[i][col['Rating']].strip() or rows[i][col['Notes']].strip()
               for i in variants[variant]):
            return True
        # Anything typed in on its Albums row, past the AlbumName/ArtistName
        # formulas, other than what enrich_albums.py fills in.
        row = a_rows[album_row[variant[1]] - 2]
        return any(cell.strip() and not cell.startswith('=')
                   for c, cell in enumerate(row)
                   if c >= 2 and (c >= len(a_header) or a_header[c] not in ALBUM_EXTRA_COLUMNS))

    def value(i, column):
        return updates.get((i, col[column]), rows[i][col[column]])

    for variants in groups.values():
        if len(variants) < 2:
            continue
        rated = [v for v in variants if protected(variants, v)]
        kept = rated[0] if rated else next(iter(variants))
        song = lambda i: base_key(rows[i][col['ArtistID']], kept[0], rows[i][col['TrackName']])
        kept_songs = {song(i): i for i in variants[kept]}
        merged, skipped = [], []

        for variant, idx in variants.items():
            if variant == kept:
                continue
            if variant in rated:
                skipped.append((variant, "has ratings/notes"))
                continue
            if normalize(variant[1]) != normalize(kept[1]) and not any(song(i) in kept_songs for i in idx):
                skipped.append((variant, "no song in common with the kept album; check it by hand"))
                continue

            v_updates, v_deleted, v_renamed, v_songs = {}, set(), {}, {}
            for i in idx:
                target = kept_songs.get(song(i), v_songs.get(song(i)))
                if target is None:
                    v_updates[(i, col['AlbumID'])] = kept[0]
                    v_updates[(i, name_col)] = kept[1]
                    v_updates[(i, col['ArtistName'])] = kept[2]
                    v_renamed[i] = kept[1]
                    v_songs[song(i)] = i
                    continue
                for column in ('LastPlayed', 'PlayCount'):
                    mine = to_int(v_updates.get((target, col[column]), value(target, column)))
                    theirs = to_int(rows[i][col[column]])
                    if theirs is not None and (mine is None or theirs > mine):
                        v_updates[(target, col[column])] = str(theirs)
                v_deleted.add(i)

            # The names that stay must stay in the same order.
            all_deleted, all_renamed = deleted | v_deleted, {**renamed, **v_renamed}
            after = album_names(rows, name_col, all_deleted, all_renamed)
            remaining = set(after)
            if after != [n for n in listed if n in remaining]:
                skipped.append((variant, f"merging would reorder the {SHEET_ALBUMS} tab; merge it by hand"))
                continue

            updates.update(v_updates)
            deleted, renamed = all_deleted, all_renamed
            kept_songs.update(v_songs)
            merged.append((variant, len(v_deleted), len(v_renamed)))

        if merged or skipped:
            report.append((kept, bool(rated), merged, skipped))

    expected = album_names(rows, name_col, deleted, renamed)
    remaining = set(expected)
    delete_albums = {album_row[n] for n in listed if n not in remaining}
    if 2 in delete_albums:
        raise LayoutMismatch(f"Would delete {SHEET_ALBUMS} row 2, where its formulas live.")

    # Genre/ReleaseYear/Decade of a deleted Albums row fill the kept album's gaps.
    album_fill = {}
    for kept, _, merged, _ in report:
        for variant, _, _ in merged:
            if variant[1] in remaining or kept[1] not in remaining:
                continue
            for column in ALBUM_EXTRA_COLUMNS:
                if column in a_col and not a_cell(kept[1], column) \
                        and (album_row[kept[1]], column) not in album_fill and a_cell(variant[1], column):
                    album_fill[(album_row[kept[1]], column)] = a_cell(variant[1], column)

    cell_updates = [(i + 2, c + 1, v) for (i, c), v in sorted(updates.items()) if i not in deleted]
    cell_updates += [(row, a_col[column] + 1, v, SHEET_ALBUMS) for (row, column), v in album_fill.items()]
    return cell_updates, sorted(i + 2 for i in deleted), sorted(delete_albums), expected, report


def cell_request(sheet_id, row, column, value):
    """A number is written as a number (a rating), anything else as text."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        entered = {'numberValue': value}
    else:
        entered = {'stringValue': str(value)}
    return {'updateCells': {
        'range': {'sheetId': sheet_id, 'startRowIndex': row - 1, 'endRowIndex': row,
                  'startColumnIndex': column - 1, 'endColumnIndex': column},
        'rows': [{'values': [{'userEnteredValue': entered}]}],
        'fields': 'userEnteredValue',
    }}


def delete_requests(sheet_id, row_numbers):
    """deleteDimension requests for these 1-based rows, bottom first, with
    neighbouring rows joined into one range."""
    requests = []
    for row in sorted(row_numbers, reverse=True):
        last = requests[-1]['deleteDimension']['range'] if requests else None
        if last and last['startIndex'] == row:  # just above the previous range
            last['startIndex'] = row - 1
        else:
            requests.append({'deleteDimension': {'range': {
                'sheetId': sheet_id, 'dimension': 'ROWS',
                'startIndex': row - 1, 'endIndex': row}}})
    return requests


def print_report(report, n_updates, music_deleted, albums_deleted):
    def name(v):
        return f"{v[2]} - {v[1]}"
    for kept, rated, merged, skipped in report:
        print(f"{name(kept)}" + ("  [rated]" if rated else ""))
        for variant, deleted, renamed in merged:
            print(f"  merge  {name(variant)}: {deleted} duplicate song(s) removed, "
                  f"{renamed} moved into the kept album")
        for variant, why in skipped:
            print(f"  keep   {name(variant)}: {why}")
    print(f"\n{sum(len(m) for _, _, m, _ in report)} duplicate album(s) to merge: "
          f"{len(music_deleted)} {SHEET_MUSIC} row(s) deleted, {n_updates} cell(s) updated, "
          f"{len(albums_deleted)} {SHEET_ALBUMS} row(s) deleted. "
          f"{sum(len(s) for _, _, _, s in report)} variant(s) left alone.")


def read_tabs(ss):
    """(ws_music, ws_albums, music, albums): the Music tab's values, and the
    Albums tab's with typed-in cells as typed (formulas, not results) and
    columns A:B as shown, as plan() expects them."""
    ws_music = ss.worksheet(SHEET_MUSIC)
    ws_albums = ss.worksheet(SHEET_ALBUMS)
    music = ws_music.get_all_values()
    albums = ws_albums.get_all_values(value_render_option=ValueRenderOption.formula)
    # The formula itself sits in A2: read what it shows for columns A:B.
    shown = ws_albums.get_all_values()

    def text(v):  # typed-in numbers come back as numbers
        return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
    # Either read drops trailing rows it sees as empty: rows with only the
    # spilled names are missing from the formula read.
    albums += [[] for _ in range(len(shown) - len(albums))]
    albums = [[text(v) for v in row] for row in albums]
    for i, row in enumerate(albums):
        row[:2] = (shown[i] + ['', ''])[:2] if i < len(shown) else ['', '']
    return ws_music, ws_albums, music, albums


def check_no_cell_refs(ss):
    """Stop when a formula elsewhere points at one Albums cell below row 2:
    it would turn into #REF! or point at another album once rows are
    deleted."""
    refs = []
    for ws in ss.worksheets():
        if ws.title == SHEET_ALBUMS:
            continue
        for r, row in enumerate(ws.get_all_values(value_render_option=ValueRenderOption.formula), 1):
            for c, cell in enumerate(row, 1):
                if isinstance(cell, str) and cell.startswith('=') and any(
                        int(n) > 2 for n in re.findall(rf"{SHEET_ALBUMS}'?!\$?[A-Z]{{1,3}}\$?(\d+)", cell)):
                    refs.append(f"{ws.title}!R{r}C{c}: {cell[:80]}")
    if refs:
        print(f"Formulas on other tabs point at single {SHEET_ALBUMS} cells; deleting rows "
              f"would break them. Not touching anything:")
        for ref in refs[:20]:
            print("  " + ref)
        raise SystemExit(1)


def write(ss, ws_music, ws_albums, updates, music_deleted, albums_deleted, expected):
    """Cell updates and row deletions on both tabs in one request (all or
    nothing), then check the Albums tab lists `expected`."""
    requests = [cell_request(ws_albums.id if len(u) == 4 else ws_music.id, *u[:3]) for u in updates]
    requests += delete_requests(ws_music.id, music_deleted)
    requests += delete_requests(ws_albums.id, albums_deleted)
    ss.batch_update({'requests': requests})
    print("Written.")

    listed = [r[0] for r in ws_albums.get_all_values()[1:] if r and r[0]]
    if listed != expected:
        print(f"WARNING: the {SHEET_ALBUMS} tab does not show the expected albums after the "
              "change; check that scores are next to the right albums (File > Version history "
              "can undo it).")
    else:
        print(f"Checked: the {SHEET_ALBUMS} tab lists the albums as expected.")


def main():
    parser = argparse.ArgumentParser(description="Merge duplicate albums on the Music tab.")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print what would be merged without touching the sheet.")
    args = parser.parse_args()

    ss = open_spreadsheet()
    ws_music, ws_albums, music, albums = read_tabs(ss)
    check_no_cell_refs(ss)

    updates, music_deleted, albums_deleted, expected, report = plan(music, albums)
    print_report(report, len(updates), music_deleted, albums_deleted)
    if args.dry_run or not (updates or music_deleted or albums_deleted):
        if args.dry_run:
            print("Dry run: nothing written to the sheet.")
        return
    write(ss, ws_music, ws_albums, updates, music_deleted, albums_deleted, expected)


if __name__ == "__main__":
    main()
