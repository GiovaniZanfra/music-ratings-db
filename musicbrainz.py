"""Album metadata from MusicBrainz: tracklist (with durations), release year
and genres.

Free and keyless. The only rules are about 1 request per second and a
descriptive User-Agent: https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting
"""
import re
import time

import requests

from config import MUSICBRAINZ_USER_AGENT

URL = "https://musicbrainz.org/ws/2"
MIN_INTERVAL = 1.1  # seconds between requests
MAX_RETRIES = 5
MAX_GENRES = 5
SEARCH_LIMIT = 25
MAX_SAME_NAME = 8  # same-named albums compared by tracklist (2 requests each)
RELEASE_INC = "recordings release-groups genres artist-credits"

_last_request = 0.0
_album_cache = {}
_original_cache = {}
_artist_genre_cache = {}
_song_album_cache = {}

# "type" is the release group's primary type: "Album", "Single", "EP", ...
EMPTY_ALBUM = {"tracks": [], "genre": "", "year": "", "type": ""}

# An album a single's song is taken from is a plain album: not a
# compilation, live record, remix album, DJ mix or demos.
_NOT_THE_ALBUM = {"Compilation", "Live", "Remix", "DJ-mix", "Demo"}


class MusicBrainzUnavailable(Exception):
    """MusicBrainz kept failing (down, busy, network). Unlike "not found",
    this says nothing about the album, so callers must not treat it as empty."""


def _get(path, **params):
    """Rate-limited GET. Returns the JSON body, or None when there is no such
    thing (404, bad query). Raises MusicBrainzUnavailable when MusicBrainz
    keeps refusing (it answers 503 when it is busy)."""
    global _last_request
    params["fmt"] = "json"
    headers = {"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"}

    for attempt in range(1, MAX_RETRIES + 1):
        wait = _last_request + MIN_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()

        try:
            response = requests.get(f"{URL}/{path}", params=params, headers=headers, timeout=20)
        except requests.RequestException as e:
            print(f"    MusicBrainz request failed ({e}); retrying...")
            time.sleep(2 ** attempt)
            continue

        if response.status_code in (429, 503) or response.status_code >= 500:
            time.sleep(2 ** attempt)
            continue
        if not response.ok:  # 400 (bad query), 404 (unknown MBID), ...
            return None
        return response.json()

    raise MusicBrainzUnavailable(f"{path}: no answer after {MAX_RETRIES} attempts")


# --- Title normalisation ---------------------------------------------------
# Streaming services decorate titles ("Song - Remastered 2009",
# "Album (Deluxe Edition)", "Song (feat. X)") that MusicBrainz keeps out of
# its titles. These strip such trailing decorations, one at a time.

# A suffix naming one of these marks a different recording or album, never
# a mere edition: it is kept.
_NOT_AN_EDITION = (r"live|ao\ vivo|acoustic|ac[úu]stic\w*|instrumental|remix\w*|dub|demos?"
                   r"|taylor\W?s")

_TRACK_SUFFIX = re.compile(
    r"""(?:
        \s+[-–]\s*(?![^-–()\[\]]*\b(?:%(not)s)\b)[^-–()\[\]]*\b(?:remaster\w*|album\ version)\b[^-–()\[\]]*  # - Remastered 2009
      | \s*[(\[](?![^()\[\]]*\b(?:%(not)s)\b)[^()\[\]]*\b(?:remaster\w*|album\ version)\b[^()\[\]]*[)\]]   # (Album Version)
      | \s*[(\[]\s*(?:feat|ft|featuring)\b\.?[^()\[\]]*[)\]]                # (feat. X)
    )\s*$""" % {'not': _NOT_AN_EDITION},
    re.IGNORECASE | re.VERBOSE,
)

_ALBUM_SUFFIX = re.compile(
    r"""\s*(?:
        [-–]\s*[^-–()\[\]]*\b(?:remaster(?:ed)?|deluxe|edition|expanded|anniversary|bonus)\b[^-–()\[\]]*
      | [(\[][^()\[\]]*\b(?:remaster(?:ed)?|deluxe|edition|expanded|anniversary|bonus)\b[^()\[\]]*[)\]]
    )\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

_ANY_TRAILING_PARENS = re.compile(r"\s*[(\[][^()\[\]]*[)\]]\s*$")


def _strip_all(pattern, title):
    previous = None
    while title and title != previous:
        previous = title
        title = pattern.sub("", title).strip()
    return title or previous or ""


def base_track_title(title):
    """'Come Together - Remastered 2009' -> 'Come Together'."""
    return _strip_all(_TRACK_SUFFIX, title or "")


def base_album_title(title):
    """'Abbey Road (Super Deluxe Edition)' -> 'Abbey Road'."""
    return _strip_all(_ALBUM_SUFFIX, title or "")


def normalize(text):
    """Lowercase, no punctuation, single spaces: for comparing names, not for IDs."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", text or "")).strip().lower()


def _loose(title):
    """Album title with every trailing (...) / [...] / version suffix removed."""
    return normalize(_strip_all(_ANY_TRAILING_PARENS, base_album_title(title)))


# Edition decorations only: what tells two names of ONE album apart. Unlike
# _loose() (good enough to search MusicBrainz, where songs and years then
# pick the album), "(Vol. 2)", "(1974)", "(Live)", "(Taylor's Version)" or
# "(Instrumental Version)" are kept: those name different albums.
_EDITION_WORDS = (r"remaster\w*|deluxe|edition|edi[çc][ãa]o|expanded|anniversary|anivers[áa]rio"
                  r"|bonus|legacy|archive|box\ set|reissue")
_EDITION_SUFFIX = re.compile(
    r"""(?:
        \s+[-–]\s*(?![^-–()\[\]]*\b(?:%(not)s)\b)[^-–()\[\]]*\b(?:%(words)s)\b[^-–()\[\]]*
      | \s*[(\[](?![^()\[\]]*\b(?:%(not)s)\b)[^()\[\]]*\b(?:%(words)s)\b[^()\[\]]*[)\]]
    )\s*$""" % {'words': _EDITION_WORDS, 'not': _NOT_AN_EDITION},
    re.IGNORECASE | re.VERBOSE,
)


def album_match_key(title):
    """Same key for every edition's name of one album, for matching names
    in the sheet: 'The Idiot (Deluxe)' ~ 'The Idiot', 'Preste atenção' ~
    'Preste Atenção'; but 'Racional (Vol 1)' != 'Racional (Vol 2)'."""
    return normalize(_strip_all(_EDITION_SUFFIX, title or ""))


# --- Lookups ---------------------------------------------------------------

def compute_decade(year):
    """Turn a 4-digit year string into a decade label, e.g. '1997' -> '1990s'."""
    if not year:
        return ""
    try:
        return f"{(int(year) // 10) * 10}s"
    except ValueError:
        return ""


def _escape(value):
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _credit_names(entity):
    """'Sufjan Stevens & Angelo De Augustine': join phrases carry their own spaces."""
    return "".join(
        part.get("name", "") + part.get("joinphrase", "")
        for part in entity.get("artist-credit", [])
    )


def _artist_matches(artist, entity):
    """The name as credited on the album ('Eno') or the artist's own ('Brian Eno')."""
    wanted = normalize(artist)
    if not wanted:
        return False
    credits = entity.get("artist-credit", [])
    names = [_credit_names(entity), " ".join((c.get("artist") or {}).get("name", "") for c in credits)]
    names += [(c.get("artist") or {}).get("name", "") for c in credits]
    return any(
        name and (wanted in name or name in wanted)
        for name in map(normalize, names)
    )


def _track_key(title):
    return re.sub(r"[\W_]+", "", base_track_title(title).lower())


def _title_candidates(album):
    """The name as given, then without version decorations, then without any
    trailing parentheses."""
    candidates = []
    for title in (album, base_album_title(album), _strip_all(_ANY_TRAILING_PARENS, album)):
        if title and title not in candidates:
            candidates.append(title)
    return candidates


def _find_release_group(artist, album, year=None, known_tracks=()):
    """Best matching release group (the album as a work, all its editions),
    or None.

    With a `year`, only groups first released that year (or one year either
    side) count, so "Roberto Carlos (1971)" doesn't land on another of his
    self-titled albums. Several left (Tim Maia has eight albums called "Tim
    Maia") and `known_tracks` given: the one whose original tracklist shares
    the most of those songs. Otherwise prefers an exact title, a plain album
    (not an EP, single, compilation or live record) and the earliest release.
    """
    for title in _title_candidates(album):
        query = (f'releasegroup:"{_escape(title)}" AND '
                 f'(artist:"{_escape(artist)}" OR artistname:"{_escape(artist)}")')
        data = _get("release-group", query=query, limit=SEARCH_LIMIT)
        if not data:
            continue

        matches = []
        for group in data.get("release-groups", []):
            if _loose(group.get("title")) != _loose(album):
                continue
            if not _artist_matches(artist, group):
                continue
            first = group.get("first-release-date") or ""
            distance = 0
            if year:
                try:
                    distance = abs(int(first[:4]) - int(year))
                except ValueError:
                    continue
                if distance > 1:
                    continue
            rank = (
                distance,
                normalize(group.get("title")) != normalize(album),
                group.get("primary-type") != "Album",
                bool(group.get("secondary-types")),
                first or "9999",
                -int(group.get("score", 0)),
            )
            matches.append((rank, group))

        if matches:
            ranked = [group for _, group in sorted(matches, key=lambda match: match[0])]
            if len(ranked) > 1 and known_tracks:
                by_tracks = _pick_by_tracks(ranked, known_tracks)
                if by_tracks:
                    return by_tracks
            return ranked[0]
    return None


def _pick_by_tracks(groups, known_tracks):
    """The group whose original tracklist shares the most songs with
    `known_tracks`, or None when none shares any."""
    wanted = {_track_key(t) for t in known_tracks if t}
    best, best_overlap = None, 0
    for group in groups[:MAX_SAME_NAME]:
        release = _original_release(group["id"]) or {}
        names = {_track_key(track.get("title", ""))
                 for medium in release.get("media", []) for track in medium.get("tracks", [])}
        overlap = len(wanted & names)
        if overlap > best_overlap:
            best, best_overlap = group, overlap
    return best


def _original_release(group_id):
    """The group's earliest official release, with tracklist: the original
    edition rather than a reissue with bonus tracks. Cached per run."""
    if group_id not in _original_cache:
        release_id = None
        for params in ({"status": "official"}, {}):
            data = _get("release", **{"release-group": group_id, "limit": 100, **params}) or {}
            releases = data.get("releases") or []
            if releases:
                release_id = min(releases, key=lambda r: (r.get("date") or "9999", r["id"]))["id"]
                break
        _original_cache[group_id] = _get(f"release/{release_id}", inc=RELEASE_INC) if release_id else None
    return _original_cache[group_id]


def _genres_text(genres):
    ranked = sorted(genres, key=lambda g: (-g.get("count", 0), g.get("name", "")))
    return ", ".join(g["name"] for g in ranked[:MAX_GENRES])


def _artist_genres(release):
    """Fallback when the album itself has no genres: the main artist's."""
    credits = release.get("artist-credit") or []
    artist_id = (credits[0].get("artist") or {}).get("id") if credits else None
    if not artist_id:
        return ""
    if artist_id not in _artist_genre_cache:
        data = _get(f"artist/{artist_id}", inc="genres") or {}
        _artist_genre_cache[artist_id] = _genres_text(data.get("genres") or [])
    return _artist_genre_cache[artist_id]


def _parse_release(release):
    release_group = release.get("release-group") or {}
    year = (release_group.get("first-release-date") or release.get("date") or "")[:4]

    genre = _genres_text(release_group.get("genres") or release.get("genres") or [])
    if not genre:
        genre = _artist_genres(release)

    tracks = []
    for medium in release.get("media", []):
        for track in medium.get("tracks", []):
            length = track.get("length") or (track.get("recording") or {}).get("length")
            tracks.append({
                "name": track.get("title", "").strip(),
                "duration": int(length) // 1000 if length else 0,
            })

    return {"tracks": tracks, "genre": genre, "year": year,
            "type": release_group.get("primary-type") or ""}


def _group_summary(group):
    """Genre and year of a release group, without its tracklist."""
    data = _get(f"release-group/{group['id']}", inc="genres") or {}
    genre = _genres_text(data.get("genres") or [])
    if not genre:
        genre = _artist_genres(group)
    year = (data.get("first-release-date") or group.get("first-release-date") or "")[:4]
    return {"tracks": [], "genre": genre, "year": year, "type": group.get("primary-type") or ""}


def album_kind(artist, album, known_tracks=()):
    """{"type": "Album" / "Single" / "EP" / ..., "year": "2023"} of the
    album on MusicBrainz, or None when MusicBrainz doesn't know it. Usually
    one search: an album and a single of the same name ("Pink" by Boris)
    give the album."""
    group = _find_release_group(artist, album, known_tracks=known_tracks)
    if group is None:
        return None
    return {"type": group.get("primary-type") or "",
            "year": (group.get("first-release-date") or "")[:4]}


def _year(date):
    try:
        return int((date or "")[:4])
    except ValueError:
        return None


def album_of_song(artist, title, year=None):
    """The album a song (usually a single's) is on: {"album": title,
    "year": "2023"}, or None when MusicBrainz knows no such album yet.

    Only official releases of the artist's own plain albums count, not
    compilations, live records or another artist's release. Several (an old
    song on a new album, a re-recording): the first one from `year` (the
    single's) or one year before, else the earliest."""
    key = (normalize(artist), _track_key(title), str(year or ""))
    if key in _song_album_cache:
        return _song_album_cache[key]

    wanted = _track_key(title)
    song = base_track_title(title)
    query = (f'recording:"{_escape(song)}" AND '
             f'(artist:"{_escape(artist)}" OR artistname:"{_escape(artist)}") '
             f'AND primarytype:album AND status:official')
    data = _get("recording", query=query, limit=SEARCH_LIMIT) or {}

    albums = {}  # release group id -> (first year seen, releases, title)
    for recording in data.get("recordings", []):
        if _track_key(recording.get("title", "")) != wanted or not _artist_matches(artist, recording):
            continue
        for release in recording.get("releases", []):
            group = release.get("release-group") or {}
            if (group.get("primary-type") != "Album"
                    or _NOT_THE_ALBUM & set(group.get("secondary-types") or ())
                    or release.get("status", "Official") != "Official"
                    # a release credited to someone else: "Various Artists"
                    or ("artist-credit" in release and not _artist_matches(artist, release))):
                continue
            first, count, _ = albums.get(group.get("id"), (None, 0, None))
            when = _year(release.get("date"))
            if when is not None and (first is None or when < first):
                first = when
            albums[group.get("id")] = (first, count + 1, group.get("title") or release.get("title"))

    result = None
    if albums:
        single_year = _year(str(year or ""))

        def rank(item):
            first, count, _ = item
            before = single_year is not None and first is not None and first < single_year - 1
            return (before, first if first is not None else 9999, -count)

        first, _, name = min(albums.values(), key=rank)
        result = {"album": name, "year": str(first) if first else ""}
    _song_album_cache[key] = result
    return result


def fetch_album(artist, album, release_mbid=None, year=None, with_tracks=True, known_tracks=()):
    """Tracklist, genre, release year and type ("Album", "Single", ...) of
    an album.

    `release_mbid` (from a listen) is used when its title matches `album`:
    that is the edition actually played. Otherwise the album is searched by
    name (and `year`, when known) and the tracklist comes from its original
    edition. `known_tracks` (song titles already known to be on the album)
    picks between same-named albums. `with_tracks=False` skips the tracklist
    (fewer requests).

    Returns empty values when MusicBrainz doesn't know the album, and raises
    MusicBrainzUnavailable when it can't be asked. Cached per run.
    """
    cache_key = (normalize(artist), normalize(album), str(year or ""), with_tracks)
    if release_mbid:
        # The edition played is cached apart from the album found by name: a
        # single "Pink" and the album "Pink" it comes from share a name.
        mbid_key = cache_key + (release_mbid,)
        if mbid_key not in _album_cache:
            release = _get(f"release/{release_mbid}", inc=RELEASE_INC)
            # ListenBrainz sometimes maps a track to a compilation it is also on.
            matches = release and _loose(release.get("title")) == _loose(album)
            _album_cache[mbid_key] = _parse_release(release) if matches else None
        if _album_cache[mbid_key] is not None:
            return _album_cache[mbid_key]
    if cache_key in _album_cache:
        return _album_cache[cache_key]

    group = _find_release_group(artist, album, year, known_tracks)
    if group is None:
        result = dict(EMPTY_ALBUM)
    elif with_tracks:
        release = _original_release(group["id"])
        result = _parse_release(release) if release else _group_summary(group)
    else:
        result = _group_summary(group)

    _album_cache[cache_key] = result
    return result
