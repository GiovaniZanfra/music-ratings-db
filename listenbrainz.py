"""Read the user's listening history from ListenBrainz.

The listens endpoint is public: no API key or token is needed to read a
user's history. Docs: https://listenbrainz.readthedocs.io/en/latest/users/api/core.html
"""
import time

import requests

from config import LISTENBRAINZ_USER

URL = "https://api.listenbrainz.org/1"
PAGE_SIZE = 1000  # the API's maximum per request
MAX_PAGES = 10    # safety cap: at most 10k listens per run
MAX_RETRIES = 5


def _get(path, params):
    """GET with retries on rate limiting (429) and server errors (5xx).

    Any other failure raises with ListenBrainz's own error message, so the
    Action log says why instead of just the status code.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(f"{URL}{path}", params=params, timeout=30)
        except requests.RequestException as e:
            if attempt == MAX_RETRIES:
                raise
            print(f"  ListenBrainz request failed ({e}); retrying...")
            time.sleep(2 ** attempt)
            continue

        retryable = response.status_code == 429 or response.status_code >= 500
        if retryable and attempt < MAX_RETRIES:
            wait = int(response.headers.get("X-RateLimit-Reset-In", 2 ** attempt)) + 1
            print(f"  ListenBrainz HTTP {response.status_code}; retrying in {wait}s...")
            time.sleep(wait)
            continue

        if not response.ok:
            raise RuntimeError(
                f"ListenBrainz {path} failed: HTTP {response.status_code}: "
                f"{response.text[:300]}"
            )
        return response.json()


def fetch_listens_since(min_ts):
    """Every listen newer than `min_ts` (unix seconds), newest first.

    Pages backwards from the newest listen with `max_ts`, so nothing between
    `min_ts` and now is skipped, however much was listened to in between.
    """
    listens = []
    max_ts = None
    for _ in range(MAX_PAGES):
        params = {"count": PAGE_SIZE}
        if max_ts is not None:
            params["max_ts"] = max_ts
        page = _get(f"/user/{LISTENBRAINZ_USER}/listens", params)["payload"]["listens"]
        if not page:
            return listens

        for listen in page:
            if listen["listened_at"] <= min_ts:
                return listens
            listens.append(listen)

        if len(page) < PAGE_SIZE:
            return listens
        max_ts = page[-1]["listened_at"]

    print(f"  Stopped after {MAX_PAGES * PAGE_SIZE} listens (MAX_PAGES); older ones skipped.")
    return listens


def parse_listen(listen):
    """Flatten a ListenBrainz listen into the fields the sheet needs."""
    meta = listen.get("track_metadata") or {}
    info = meta.get("additional_info") or {}
    mapping = meta.get("mbid_mapping") or {}

    # Spotify listens come in as artist_name "A, B, C" plus an artist_names
    # list. Use the primary artist, which is what Spotify used to scrobble to
    # Last.fm, so artists/albums already in the sheet keep the same IDs.
    artist_names = info.get("artist_names") or []
    if artist_names:
        artist = artist_names[0]
    else:
        # Imported Spotify history has no artist_names, only the joined name
        # and one Spotify ID per artist. Split only when the counts agree, so
        # "Tyler, The Creator" (a single ID) stays whole.
        artist = meta.get("artist_name") or ""
        parts = artist.split(", ")
        spotify_ids = info.get("spotify_artist_ids") or []
        if len(spotify_ids) > 1 and len(parts) == len(spotify_ids):
            artist = parts[0]

    duration = 0
    try:
        if info.get("duration_ms"):
            duration = int(info["duration_ms"]) // 1000
        elif info.get("duration"):
            duration = int(info["duration"])  # some clients send seconds
    except (TypeError, ValueError):
        duration = 0

    return {
        "artist": (artist or "").strip(),
        "track": (meta.get("track_name") or "").strip(),
        "album": (meta.get("release_name") or "").strip(),
        "listened_at": listen["listened_at"],
        "duration": duration,
        # Sent by the player, or matched by ListenBrainz itself. Only a hint:
        # musicbrainz.fetch_album() checks it against the album name.
        "release_mbid": info.get("release_mbid") or mapping.get("release_mbid"),
    }
