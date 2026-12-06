"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { buildAlbums } from "@/lib/albums";
import type { Album, AlbumRow, Library, Track } from "@/lib/types";
import { isWire, pack, unpack, type WireLibrary } from "@/lib/wire";

// The whole sheet lives in memory (and in localStorage, so the app opens
// instantly and still shows something offline). Ratings are written one at
// a time, shown at once, and undone if the sheet refuses them.

const CACHE_KEY = "notas.library.v2"; // packed (lib/wire.ts)
const OLD_CACHE_KEYS = ["notas.library.v1"];
const RATED_KEY = "notas.ratedAt.v1";
const STALE_MS = 3 * 60 * 1000;
const RECENT_WRITE_MS = 60 * 1000;

type Status = "loading" | "ready" | "error";

type Ctx = {
  lib: Library | null;
  albums: Album[];
  byId: Map<string, Album>;
  status: Status;
  refreshing: boolean;
  error: string | null;
  saving: number;
  ratedAt: Record<string, number>;
  refresh: () => Promise<void>;
  rate: (track: Track, albumId: string, rating: number | null) => void;
  toast: string | null;
};

const LibraryContext = createContext<Ctx | null>(null);

export function useLibrary(): Ctx {
  const ctx = useContext(LibraryContext);
  if (!ctx) throw new Error("useLibrary outside LibraryProvider");
  return ctx;
}

const trackKey = (t: Pick<Track, "artistId" | "albumId" | "name">) => `${t.artistId}\u0000${t.albumId}\u0000${t.name}`;

function load<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function save(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage full or unavailable: the app still works, it just won't open offline.
  }
}

async function getJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { cache: "no-store", ...init });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `Erro ${res.status}`);
  return body as T;
}

export function LibraryProvider({ children }: { children: React.ReactNode }) {
  const [lib, setLib] = useState<Library | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(0);
  const [ratedAt, setRatedAt] = useState<Record<string, number>>({});
  const [toast, setToast] = useState<string | null>(null);

  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const recentWrites = useRef(new Map<string, { rating: number | null; at: number; id: number }>());
  const writeIds = useRef(0);
  const libRef = useRef<Library | null>(null);
  libRef.current = lib;
  const albumsTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const inFlight = useRef(0);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 4000);
  }, []);

  /** Ratings written in the last minute win over a fetch that may predate them. */
  const withRecentWrites = useCallback((data: Library): Library => {
    const now = Date.now();
    const recent = recentWrites.current;
    for (const [k, w] of recent) if (now - w.at > RECENT_WRITE_MS) recent.delete(k);
    if (!recent.size) return data;
    return {
      ...data,
      tracks: data.tracks.map((t) => {
        const w = recent.get(trackKey(t));
        return w && w.rating !== t.rating ? { ...t, rating: w.rating } : t;
      }),
    };
  }, []);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    try {
      const data = withRecentWrites(unpack(await getJSON<WireLibrary>("/api/library")));
      setLib(data);
      setStatus("ready");
      setError(null);
      save(CACHE_KEY, pack(data));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus((s) => (s === "loading" ? "error" : s));
    } finally {
      setRefreshing(false);
    }
  }, [withRecentWrites]);

  // Album scores are formulas in the sheet: re-read them once a burst of
  // ratings has settled.
  const refreshAlbumsSoon = useCallback(() => {
    if (albumsTimer.current) clearTimeout(albumsTimer.current);
    albumsTimer.current = setTimeout(async () => {
      if (inFlight.current > 0) return refreshAlbumsSoon();
      try {
        const { albums } = await getJSON<{ albums: AlbumRow[] }>("/api/albums");
        setLib((prev) => {
          if (!prev) return prev;
          const next = { ...prev, albums };
          save(CACHE_KEY, pack(next));
          return next;
        });
      } catch {
        // Scores stay as they were; the next full refresh catches up.
      }
    }, 1200);
  }, []);

  const rate = useCallback(
    (track: Track, albumId: string, rating: number | null) => {
      const key = trackKey(track);
      const previous = track.rating;
      // value undefined: keep the rating, only move the row.
      const patch = (value: number | null | undefined, row?: number) =>
        setLib((prev) => {
          if (!prev) return prev;
          const next = {
            ...prev,
            tracks: prev.tracks.map((t) =>
              trackKey(t) === key ? { ...t, rating: value === undefined ? t.rating : value, row: row ?? t.row } : t,
            ),
          };
          save(CACHE_KEY, pack(next));
          return next;
        });

      patch(rating);
      const id = ++writeIds.current;
      recentWrites.current.set(key, { rating, at: Date.now(), id });
      setRatedAt((prev) => {
        const next = { ...prev, [albumId]: Date.now() };
        save(RATED_KEY, next);
        return next;
      });

      inFlight.current++;
      setSaving((n) => n + 1);
      queue.current = queue.current.then(async () => {
        try {
          const { row } = await getJSON<{ row: number }>("/api/rating", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({
              row: track.row,
              artistId: track.artistId,
              albumId: track.albumId,
              track: track.name,
              rating,
            }),
          });
          if (recentWrites.current.get(key)?.id === id) recentWrites.current.set(key, { rating, at: Date.now(), id });
          if (row !== track.row) patch(undefined, row); // the sheet's rows had moved
        } catch (e) {
          // Undo only if no newer rating of the same track was made meanwhile.
          if (recentWrites.current.get(key)?.id === id) {
            recentWrites.current.delete(key);
            patch(previous);
          }
          showToast(`Não salvou “${track.name}”: ${e instanceof Error ? e.message : e}`);
        } finally {
          inFlight.current--;
          setSaving((n) => n - 1);
          refreshAlbumsSoon();
        }
      });
    },
    [refreshAlbumsSoon, showToast],
  );

  useEffect(() => {
    try {
      for (const k of OLD_CACHE_KEYS) localStorage.removeItem(k); // the unpacked copy, too big for ~20k tracks
    } catch {}
    const cached = load<WireLibrary>(CACHE_KEY);
    if (isWire(cached)) {
      setLib(unpack(cached));
      setStatus("ready");
    }
    setRatedAt(load<Record<string, number>>(RATED_KEY) ?? {});
    refresh();
  }, [refresh]);

  // Coming back to the app after a while: fetch the sheet again.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState !== "visible" || inFlight.current > 0) return;
      const current = libRef.current;
      if (!current || Date.now() - current.fetchedAt > STALE_MS) refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [refresh]);

  // Don't close the app with a rating still on its way.
  useEffect(() => {
    if (!saving) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [saving]);

  const albums = useMemo(() => (lib ? buildAlbums(lib) : []), [lib]);
  const byId = useMemo(() => new Map(albums.map((a) => [a.id, a])), [albums]);

  const value = useMemo(
    () => ({ lib, albums, byId, status, refreshing, error, saving, ratedAt, refresh, rate, toast }),
    [lib, albums, byId, status, refreshing, error, saving, ratedAt, refresh, rate, toast],
  );

  return <LibraryContext.Provider value={value}>{children}</LibraryContext.Provider>;
}
