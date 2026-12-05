"""Merge duplicate albums on the Music tab, by the rule run.py now uses.

Two spellings of one artist's album are the same album when they share the
ArtistID and album_match_key() ("Preste atenção" ~ "Preste Atenção",
"Masterpiece" ~ "Masterpiece (2023 Remaster)"). Each spelling of an album
(AlbumID + AlbumName + ArtistName) is a "variant", and each variant is its
own row on the Albums tab.

For every album with more than one variant:
- A variant is kept as it is when any of its songs has a Rating or Notes on
  the Music tab, or its Albums row has a RawScore, FinalScore or Notes typed
  in. Those are never touched.
- The other variants are merged into the kept one (the first rated variant,
  else the one that appears first in the sheet, which is what run.py
  matches new listens against). A song the kept variant already has loses
  its duplicate row, after its newest LastPlayed and highest PlayCount are
  carried over; any other song is renamed into the kept variant. Their
  Albums row is deleted, after its Genre/ReleaseYear/Decade fill the kept
  row's empty cells.

The Albums tab's AlbumName/ArtistName are a formula listing Music's albums
in order of first appearance, while the columns next to them are typed-in
cells. So the merge deletes the matching Albums rows in the same request as
the Music rows, keeping every score next to its album; and it refuses to run
when the Albums tab is not in the order this expects.

Prints what it would do with --dry-run.
"""
import argparse
from collections import OrderedDict

from gspread.utils import ValueRenderOption

from config import ALBUM_EXTRA_COLUMNS, SHEET_ALBUMS, SHEET_MUSIC
from musicbrainz import album_match_key
from run import base_key
from sheets import open_spreadsheet

ALBUM_PROTECTED_COLUMNS = ('RawScore', 'FinalScore', 'Notes')


class LayoutMismatch(Exception):
    pass


def to_int(value):
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def album_list(music_rows, col):
    """(AlbumName, ArtistName) in order of first appearance: what the Albums
    tab's formula shows for these Music rows."""
    seen = OrderedDict()
    for row in music_rows:
        if row[col['AlbumName']]:
            seen.setdefault((row[col['AlbumName']], row[col['ArtistName']]), None)
    return list(seen)


def plan(music, albums_formulas):
    """Work out the merge. `music` and `albums_formulas` are the tabs' values
    (header row first; Albums read with formulas, not their results).

    Returns (cell_updates, music_rows_to_delete, albums_rows_to_delete,
    expected_album_list, report). Row numbers are 1-based sheet rows."""
    header, rows = music[0], music[1:]
    col = {name: header.index(name) for name in
           ('ArtistID', 'ArtistName', 'AlbumID', 'AlbumName', 'TrackName',
            'Rating', 'LastPlayed', 'Notes', 'PlayCount')}
    width = len(header)
    rows = [r + [''] * (width - len(r)) for r in rows]

    a_header = albums_formulas[0]
    a_rows = albums_formulas[1:]
    listed = [(r[0], r[1] if len(r) > 1 else '') for r in a_rows if r and r[0]]
    expected_now = album_list(rows, col)
    if listed != expected_now:
        first = next((i for i, (x, y) in enumerate(zip(listed, expected_now)) if x != y),
                     min(len(listed), len(expected_now)))
        raise LayoutMismatch(
            f"The {SHEET_ALBUMS} tab does not list the {SHEET_MUSIC} tab's albums in "
            f"order of first appearance (first difference at {SHEET_ALBUMS} row "
            f"{first + 2}: {listed[first:first + 1]} vs {expected_now[first:first + 1]}). "
            "Not touching anything: deleting rows could move scores to other albums.")
    album_row = {key: i + 2 for i, key in enumerate(listed)}  # Albums tab row number
    a_col = {name: a_header.index(name) for name in a_header if name}

    def a_cell(key, name):
        row = a_rows[album_row[key] - 2]
        i = a_col.get(name)
        return row[i] if i is not None and i < len(row) else ''

    # Group rows: album -> variant -> row indexes (0-based in `rows`)
    groups = OrderedDict()
    for i, r in enumerate(rows):
        if not r[col['AlbumName']]:
            continue
        match = album_match_key(r[col['AlbumName']])
        if not match:
            continue
        variant = (r[col['AlbumID']], r[col['AlbumName']], r[col['ArtistName']])
        groups.setdefault((r[col['ArtistID']], match), OrderedDict()) \
              .setdefault(variant, []).append(i)

    updates = {}        # (row_index, column_index) -> new value
    delete_music = set()
    delete_albums = set()
    album_fill = {}     # (albums_row, column_name) -> value
    report = []

    for _, variants in groups.items():
        if len(variants) < 2:
            continue

        def protected(variant):
            idx = variants[variant]
            if any(rows[i][col['Rating']].strip() or rows[i][col['Notes']].strip() for i in idx):
                return True
            key = (variant[1], variant[2])
            return any(a_cell(key, name).strip() and not a_cell(key, name).startswith('=')
                       for name in ALBUM_PROTECTED_COLUMNS)

        rated = [v for v in variants if protected(v)]
        kept = rated[0] if rated else next(iter(variants))
        kept_first = variants[kept][0]
        merged, skipped = [], []

        for variant, idx in variants.items():
            if variant == kept:
                continue
            if variant in rated:
                skipped.append((variant, "has ratings/notes"))
                continue
            kept_songs = {base_key(rows[i][col['ArtistID']], kept[0], rows[i][col['TrackName']]): i
                          for i in variants[kept]}
            renames = [i for i in idx
                       if base_key(rows[i][col['ArtistID']], kept[0], rows[i][col['TrackName']])
                       not in kept_songs]
            if any(i < kept_first for i in renames):
                # Renaming a row above the kept album's first row would move
                # the album up the Albums list, away from its scores.
                skipped.append((variant, "has songs above the kept album; merge it by hand"))
                continue

            n_deleted = 0
            for i in idx:
                song = base_key(rows[i][col['ArtistID']], kept[0], rows[i][col['TrackName']])
                target = kept_songs.get(song)
                if target is None:
                    updates[(i, col['AlbumID'])] = kept[0]
                    updates[(i, col['AlbumName'])] = kept[1]
                    updates[(i, col['ArtistName'])] = kept[2]
                    kept_songs[song] = i
                    continue
                for name, better in (('LastPlayed', max), ('PlayCount', max)):
                    mine = to_int(updates.get((target, col[name]), rows[target][col[name]]))
                    theirs = to_int(rows[i][col[name]])
                    if theirs is not None and (mine is None or better(mine, theirs) != mine):
                        updates[(target, col[name])] = str(theirs)
                delete_music.add(i)
                n_deleted += 1

            a_from, a_to = album_row[(variant[1], variant[2])], album_row[(kept[1], kept[2])]
            for name in ALBUM_EXTRA_COLUMNS:
                if name in a_col and not a_cell((kept[1], kept[2]), name) \
                        and (a_to, name) not in album_fill and a_cell((variant[1], variant[2]), name):
                    album_fill[(a_to, name)] = a_cell((variant[1], variant[2]), name)
            delete_albums.add(a_from)
            merged.append((variant, n_deleted, len(idx) - n_deleted))

        if merged or skipped:
            report.append((kept, bool(rated), merged, skipped))

    if 2 in delete_albums:
        raise LayoutMismatch(f"Would delete {SHEET_ALBUMS} row 2, where its formula lives.")

    # What the Albums tab should list afterwards, to check the result.
    after = []
    for i, r in enumerate(rows):
        if i in delete_music:
            continue
        r = list(r)
        for (j, c), value in updates.items():
            if j == i:
                r[c] = value
        after.append(r)
    expected_after = album_list(after, col)
    survivors = [key for key in listed if album_row[key] not in delete_albums]
    if expected_after != survivors:
        raise LayoutMismatch("Internal check failed: the merge would reorder the "
                             f"{SHEET_ALBUMS} tab. Nothing written.")

    cell_updates = [(i + 2, c + 1, v) for (i, c), v in sorted(updates.items()) if i not in delete_music]
    cell_updates += [(row, a_col[name] + 1, v, SHEET_ALBUMS) for (row, name), v in album_fill.items()]
    return (cell_updates, sorted(i + 2 for i in delete_music), sorted(delete_albums),
            expected_after, report)


def cell_request(sheet_id, row, column, value):
    return {'updateCells': {
        'range': {'sheetId': sheet_id, 'startRowIndex': row - 1, 'endRowIndex': row,
                  'startColumnIndex': column - 1, 'endColumnIndex': column},
        'rows': [{'values': [{'userEnteredValue': {'stringValue': str(value)}}]}],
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


def diagnose(music, albums, raw_albums):
    """Print how the Albums tab differs from what plan() expects."""
    header = music[0]
    col = {name: header.index(name) for name in ('AlbumName', 'ArtistName')}
    rows = [r + [''] * (len(header) - len(r)) for r in music[1:]]
    mine = album_list(rows, col)
    theirs = [(r[0], r[1] if len(r) > 1 else '') for r in albums[1:] if r and r[0]]
    print(f"Albums header: {raw_albums[0]}")
    for c in range(len(raw_albums[0])):
        cells = [(i + 1, r[c]) for i, r in enumerate(raw_albums) if len(r) > c and str(r[c]).startswith('=')]
        if cells:
            print(f"  column {c + 1}: {len(cells)} formula(s), first {cells[:2]}")
    hypotheses = {}
    by_name, by_lower = OrderedDict(), OrderedDict()
    for r in rows:
        if r[col['AlbumName']]:
            by_name.setdefault(r[col['AlbumName']], r[col['ArtistName']])
            by_lower.setdefault(r[col['AlbumName']].lower(), (r[col['AlbumName']], r[col['ArtistName']]))
    hypotheses['unique album name'] = list(by_name.items())
    hypotheses['unique album name, any case'] = list(by_lower.values())
    pairs_lower = OrderedDict()
    for r in rows:
        if r[col['AlbumName']]:
            pairs_lower.setdefault((r[col['AlbumName']].lower(), r[col['ArtistName']].lower()),
                                   (r[col['AlbumName']], r[col['ArtistName']]))
    hypotheses['unique album+artist, any case'] = list(pairs_lower.values())
    theirs_ = [(r[0], r[1] if len(r) > 1 else '') for r in albums[1:] if r and r[0]]
    for name, h in hypotheses.items():
        names_ok = [a for a, _ in h] == [a for a, _ in theirs_]
        first = next((i for i, (x, y) in enumerate(zip(theirs_, h)) if x != y), None)
        print(f"  hypothesis {name!r}: {len(h)} albums, names match={names_ok}, "
              f"pairs match={h == theirs_}, first difference at row {None if first is None else first + 2}"
              + (f": {theirs_[first]} vs {h[first]}" if first is not None else ""))
    print(f"{len(theirs)} albums listed, {len(mine)} expected; "
          f"{len(set(theirs) - set(mine))} only on Albums, {len(set(mine) - set(theirs))} only expected.")
    print("  only on Albums:", sorted(set(theirs) - set(mine))[:15])
    print("  only expected: ", sorted(set(mine) - set(theirs))[:15])
    first = next((i for i, (x, y) in enumerate(zip(theirs, mine)) if x != y), None)
    if first is not None:
        print(f"From Albums row {first + 2}:")
        for i in range(first, min(first + 8, max(len(theirs), len(mine)))):
            a = theirs[i] if i < len(theirs) else None
            b = mine[i] if i < len(mine) else None
            print(f"  row {i + 2}: albums={a}  expected={b}")
        where = {k: i for i, k in enumerate(mine)}
        pos = [where.get(k) for k in theirs[first:first + 30]]
        print(f"  their next albums sit at these expected positions: {pos}")
    print(f"Music rows: {len(rows)}; header: {header}")


def main():
    parser = argparse.ArgumentParser(description="Merge duplicate albums on the Music tab.")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print what would be merged without touching the sheet.")
    args = parser.parse_args()

    ss = open_spreadsheet()
    ws_music = ss.worksheet(SHEET_MUSIC)
    ws_albums = ss.worksheet(SHEET_ALBUMS)
    music = ws_music.get_all_values()
    albums = ws_albums.get_all_values(value_render_option=ValueRenderOption.formula)
    # The formula itself sits in A2: read what it shows for columns A:B.
    shown = ws_albums.get_all_values()
    raw_albums = [list(r) for r in albums]
    for i, row in enumerate(albums):
        row[:2] = (shown[i] + ['', ''])[:2] if i < len(shown) else ['', '']

    try:
        updates, music_deleted, albums_deleted, expected, report = plan(music, albums)
    except LayoutMismatch:
        diagnose(music, albums, raw_albums)
        raise
    print_report(report, len(updates), music_deleted, albums_deleted)
    if args.dry_run or not (updates or music_deleted or albums_deleted):
        if args.dry_run:
            print("Dry run: nothing written to the sheet.")
        return

    requests = [cell_request(ws_albums.id if len(u) == 4 else ws_music.id, *u[:3]) for u in updates]
    requests += delete_requests(ws_music.id, music_deleted)
    requests += delete_requests(ws_albums.id, albums_deleted)
    ss.batch_update({'requests': requests})  # one request: all or nothing
    print("Written.")

    listed = [(r[0], r[1] if len(r) > 1 else '') for r in ws_albums.get_all_values()[1:] if r and r[0]]
    if listed != expected:
        print(f"WARNING: the {SHEET_ALBUMS} tab does not show the expected albums after the "
              "merge; check that scores are next to the right albums (File > Version history "
              "can undo it).")
    else:
        print(f"Checked: the {SHEET_ALBUMS} tab lists the albums as expected.")


if __name__ == "__main__":
    main()
