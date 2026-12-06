import type { AlbumRow, Library, Scale, Track } from "./types";

// The library as sent by /api/library and kept in the phone's storage: tracks
// grouped by album, as arrays, so artist and album names aren't repeated on
// every track. A sheet of ~20k tracks is ~1 MB this way instead of ~4.5 MB,
// which is the most a Vercel function may return.

/** [row, name, duration, rating, lastPlayed, notes (only when not empty)] */
type PackedTrack = [number, string, number, number | null, number | null, string?];
/** [artistId, albumId, artist, album, tracks] */
type PackedGroup = [string, string, string, string, PackedTrack[]];

export type WireLibrary = { v: 2; scale: Scale; albums: AlbumRow[]; groups: PackedGroup[]; fetchedAt: number };

export function pack(lib: Library): WireLibrary {
  const groups = new Map<string, PackedGroup>();
  for (const t of lib.tracks) {
    const key = `${t.artistId}\u0000${t.albumId}\u0000${t.artist}\u0000${t.album}`;
    let g = groups.get(key);
    if (!g) {
      g = [t.artistId, t.albumId, t.artist, t.album, []];
      groups.set(key, g);
    }
    const p: PackedTrack = [t.row, t.name, t.duration, t.rating, t.lastPlayed];
    if (t.notes) p.push(t.notes);
    g[4].push(p);
  }
  return { v: 2, scale: lib.scale, albums: lib.albums, groups: [...groups.values()], fetchedAt: lib.fetchedAt };
}

export function unpack(w: WireLibrary): Library {
  const tracks: Track[] = [];
  for (const [artistId, albumId, artist, album, packed] of w.groups) {
    for (const [row, name, duration, rating, lastPlayed, notes] of packed) {
      tracks.push({ row, artistId, albumId, artist, album, name, duration, rating, lastPlayed, notes: notes ?? "" });
    }
  }
  tracks.sort((a, b) => a.row - b.row); // sheet order, as before packing
  return { scale: w.scale, albums: w.albums, tracks, fetchedAt: w.fetchedAt };
}

export const isWire = (x: unknown): x is WireLibrary =>
  !!x && typeof x === "object" && (x as WireLibrary).v === 2 && Array.isArray((x as WireLibrary).groups);
