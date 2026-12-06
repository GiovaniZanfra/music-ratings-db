import type { Album, AlbumRow, Library, Track } from "./types";

/** Lowercase, no accents or punctuation: for search and loose matching. */
export function fold(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s]/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** Short stable id for an album (cyrb53 hash of artist + name). */
export function albumId(artist: string, name: string): string {
  const str = `${artist}\u0000${name}`;
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < str.length; i++) {
    const ch = str.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}

const avg = (xs: number[]) => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null);

/**
 * Albums as the Albums tab lists them: tracks grouped by artist + album
 * name, joined with that tab's row (scores, genre, year) by the same names.
 */
export function buildAlbums(lib: Library): Album[] {
  const rows = new Map<string, AlbumRow>();
  const loose = new Map<string, AlbumRow>();
  for (const a of lib.albums) {
    rows.set(`${a.artist}\u0000${a.album}`, a);
    loose.set(`${fold(a.artist)}\u0000${fold(a.album)}`, a);
  }

  const groups = new Map<string, Track[]>();
  for (const t of lib.tracks) {
    const key = `${t.artist}\u0000${t.album}`;
    const g = groups.get(key);
    if (g) g.push(t);
    else groups.set(key, [t]);
  }

  const albums: Album[] = [];
  for (const [key, tracks] of groups) {
    const { artist, album: name } = tracks[0];
    const row = rows.get(key) ?? loose.get(`${fold(artist)}\u0000${fold(name)}`);
    const ratings = tracks.map((t) => t.rating).filter((r): r is number => r !== null);
    const played = tracks.map((t) => t.lastPlayed).filter((p): p is number => p !== null);
    const raw = row?.raw ?? null;
    const final = row?.final ?? null;
    albums.push({
      id: albumId(artist, name),
      artist,
      name,
      tracks,
      rated: ratings.length,
      total: tracks.length,
      raw,
      final,
      score: final ?? raw,
      trackAvg: avg(ratings),
      notes: row?.notes ?? "",
      genres: (row?.genre ?? "").split(",").map((g) => g.trim()).filter(Boolean),
      year: row?.year ?? null,
      decade: row?.decade ?? "",
      lastPlayed: played.length ? Math.max(...played) : null,
      lastRow: Math.max(...tracks.map((t) => t.row)),
    });
  }
  return albums;
}

/** Newest first: last listen, or the last time it was rated in this app. */
export function recency(a: Album, ratedAt: Record<string, number>): number {
  return Math.max(a.lastPlayed ?? 0, Math.floor((ratedAt[a.id] ?? 0) / 1000));
}

export const byRecency = (ratedAt: Record<string, number>) => (a: Album, b: Album) =>
  recency(b, ratedAt) - recency(a, ratedAt) || b.lastRow - a.lastRow;

export const isComplete = (a: Album) => a.rated === a.total;

/** Closest to done first: fewest tracks left, then most of it rated, then most recent. */
export const byNearlyComplete = (ratedAt: Record<string, number>) => (a: Album, b: Album) =>
  a.total - a.rated - (b.total - b.rated) || b.rated / b.total - a.rated / a.total || byRecency(ratedAt)(a, b);

/**
 * Newest added first. add_albums.py appends to the end of the Music tab, so
 * the sheet row is the order the albums came in (unless the sheet is re-sorted).
 */
export const byAdded = (a: Album, b: Album) => b.lastRow - a.lastRow;

// --- Formatting (pt-BR) ---------------------------------------------------

const one = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const upTo1 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const int = new Intl.NumberFormat("pt-BR");

export const fmtScore = (n: number | null) => (n === null ? "–" : one.format(n));
export const fmtRating = (n: number | null) => (n === null ? "–" : upTo1.format(n));
export const fmtInt = (n: number) => int.format(n);
export const fmtPct = (n: number) => `${Math.round(n * 100)}%`;

export function fmtDuration(seconds: number): string {
  if (!seconds) return "";
  const m = Math.floor(seconds / 60);
  return `${m}:${String(Math.round(seconds % 60)).padStart(2, "0")}`;
}

export function fmtHours(seconds: number): string {
  const h = seconds / 3600;
  return h >= 10 ? `${int.format(Math.round(h))} h` : `${upTo1.format(h)} h`;
}

export function fmtLength(seconds: number): string {
  const m = Math.round(seconds / 60);
  if (m < 60) return `${m} min`;
  return m % 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m / 60} h`;
}

export function fmtAgo(ms: number): string {
  const s = Math.max(0, (Date.now() - ms) / 1000);
  if (s < 60) return "agora";
  if (s < 3600) return `há ${Math.floor(s / 60)} min`;
  if (s < 86400) return `há ${Math.floor(s / 3600)} h`;
  const d = Math.floor(s / 86400);
  return d === 1 ? "ontem" : `há ${d} dias`;
}

export function scaleValues(min: number, max: number, step: number): number[] {
  const out: number[] = [];
  for (let v = min; v <= max + 1e-9; v += step) out.push(Math.round(v * 10) / 10);
  return out;
}
