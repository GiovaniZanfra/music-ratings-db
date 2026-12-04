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
RELEASE_INC = "recordings release-groups genres artist-credits"

_last_request = 0.0
_album_cache = {}
_artist_genre_cache = {}

EMPTY_ALBUM = {"tracks": [], "genre": "", "year": ""}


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

_TRACK_SUFFIX = re.compile(
    r"""\s*(?:
        [-–]\s*[^-–()\[\]]*\b(?:remaster(?:ed)?|album\ version)\b[^-–()\[\]]*  # - Remastered 2009
      | [(\[][^()\[\]]*\b(?:remaster(?:ed)?|album\ version)\b[^()\[\]]*[)\]]   # (Album Version)
      | [(\[]\s*(?:feat|ft|featuring)\b\.?[^()\[\]]*[)\]]                # (feat. X)
    )\s*$""",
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


def album_match_key(title):
    """Same key for every edition's name: 'The Idiot (Deluxe)' ~ 'The Idiot'."""
    return _loose(title)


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
    wanted, credited = normalize(artist), normalize(_credit_names(entity))
    return bool(wanted) and (wanted in credited or credited in wanted)


def _title_candidates(album):
    """The name as given, then without version decorations, then without any
    trailing parentheses."""
    candidates = []
    for title in (album, base_album_title(album), _strip_all(_ANY_TRAILING_PARENS, album)):
        if title and title not in candidates:
            candidates.append(title)
    return candidates


def _find_release_group(artist, album, year=None):
    """Best matching release group (the album as a work, all its editions),
    or None.

    With a `year`, only groups first released that year (or one year either
    side) count, so "Roberto Carlos (1971)" doesn't land on another of his
    self-titled albums. Then prefers an exact title, the album type and the
    earliest release.
    """
    for title in _title_candidates(album):
        query = f'releasegroup:"{_escape(title)}" AND artist:"{_escape(artist)}"'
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
                first or "9999",
                -int(group.get("score", 0)),
            )
            matches.append((rank, group))

        if matches:
            return min(matches, key=lambda match: match[0])[1]
    return None


def _original_release_id(group_id):
    """The group's earliest official release: the original tracklist rather
    than a reissue with bonus tracks."""
    for params in ({"status": "official"}, {}):
        data = _get("release", **{"release-group": group_id, "limit": 100, **params}) or {}
        releases = data.get("releases") or []
        if releases:
            return min(releases, key=lambda r: (r.get("date") or "9999", r["id"]))["id"]
    return None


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

    return {"tracks": tracks, "genre": genre, "year": year}


def _group_summary(group):
    """Genre and year of a release group, without its tracklist."""
    data = _get(f"release-group/{group['id']}", inc="genres") or {}
    genre = _genres_text(data.get("genres") or [])
    if not genre:
        genre = _artist_genres(group)
    year = (data.get("first-release-date") or group.get("first-release-date") or "")[:4]
    return {"tracks": [], "genre": genre, "year": year}


def fetch_album(artist, album, release_mbid=None, year=None, with_tracks=True):
    """Tracklist, genre and release year of an album.

    `release_mbid` (from a listen) is used when its title matches `album`:
    that is the edition actually played. Otherwise the album is searched by
    name (and `year`, when known) and the tracklist comes from its original
    edition. `with_tracks=False` skips the tracklist (fewer requests).

    Returns empty values when MusicBrainz doesn't know the album, and raises
    MusicBrainzUnavailable when it can't be asked. Cached per run.
    """
    cache_key = (normalize(artist), normalize(album), str(year or ""), with_tracks)
    if cache_key in _album_cache:
        return _album_cache[cache_key]

    result = None
    if release_mbid:
        release = _get(f"release/{release_mbid}", inc=RELEASE_INC)
        # ListenBrainz sometimes maps a track to a compilation it is also on.
        if release and _loose(release.get("title")) == _loose(album):
            result = _parse_release(release)

    if result is None:
        group = _find_release_group(artist, album, year)
        if group is None:
            result = dict(EMPTY_ALBUM)
        elif with_tracks:
            release_id = _original_release_id(group["id"])
            release = _get(f"release/{release_id}", inc=RELEASE_INC) if release_id else None
            result = _parse_release(release) if release else _group_summary(group)
        else:
            result = _group_summary(group)

    _album_cache[cache_key] = result
    return result
