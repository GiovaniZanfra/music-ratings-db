import "server-only";
import type { AlbumRow, Library, RatingRequest, Track } from "./types";

// Made-up data for running the app without the real sheet (MOCK_SHEET=1).
// Writes only change this in-memory copy.

function rng(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

const ARTISTS = [
  "Lua Vermelha", "The Paper Kites Club", "Marisa Duarte", "Orquestra Invisível", "Neon Harbor", "Os Mutantes do Bairro",
  "Clara Nunes Trio", "Velvet Static", "Joãozinho Sete Cordas", "Pale Fountain", "Kiko Ventura", "Glass Animals Jr",
  "Banda Maré Alta", "Sundial", "Tom Rocha", "Ana Lume", "Midnight Choir", "Quarteto Fantasma", "Ruído Branco", "Low Tide",
];
const WORDS = [
  "Noite", "Azul", "Mar", "Sol", "Cidade", "Vento", "Ouro", "Lua", "Silêncio", "Fogo", "Rio", "Neon", "Sonho", "Tempo",
  "Chuva", "Estrada", "Velvet", "Echo", "Glass", "River", "Golden", "Static", "Summer", "Ghost", "Morning", "Wild",
];
const GENRES = [
  "mpb", "rock", "indie rock", "samba", "bossa nova", "jazz", "post-punk", "electronic", "folk", "hip hop", "soul",
  "dream pop", "art rock", "funk", "psychedelic rock", "ambient",
];

let library: Library | null = null;

function build(): Library {
  const r = rng(42);
  const pick = <T,>(xs: T[]) => xs[Math.floor(r() * xs.length)];
  const now = Math.floor(Date.now() / 1000);
  const tracks: Track[] = [];
  const albums: AlbumRow[] = [];
  let row = 2;

  const n = Number(process.env.MOCK_ALBUMS) || 140; // MOCK_ALBUMS=1700 is about the real sheet's size
  for (let a = 0; a < n; a++) {
    const artist = ARTISTS[a % ARTISTS.length];
    const album = `${pick(WORDS)} ${pick(WORDS)}${r() < 0.2 ? " (Ao Vivo)" : ""}`;
    if (albums.some((x) => x.artist === artist && x.album === album)) continue;
    const year = 1965 + Math.floor(r() ** 0.7 * 61);
    const artistId = `artist_${artist.toLowerCase().replace(/\W+/g, "")}`;
    const albumId = `${artistId.slice(0, 10)}_${album.toLowerCase().replace(/\W+/g, "").slice(0, 20)}`;
    const n = 7 + Math.floor(r() * 9);
    const quality = 2 + r() * 2.5;
    const state = r(); // fully rated / partly / not yet
    const listened = a > n - 40 || r() < 0.6;
    const base = now - Math.floor(((n - a) / n) * 400 * 86400) - Math.floor(r() * 86400 * 5);

    const ratings: number[] = [];
    for (let t = 0; t < n; t++) {
      const rated = state < 0.65 || (state < 0.85 && t < n * r());
      const rating = rated ? Math.max(0, Math.min(5, Math.round((quality + (r() - 0.5) * 2) * 4) / 4)) : null;
      if (rating !== null) ratings.push(rating);
      tracks.push({
        row: row++, artistId, albumId, artist, album,
        name: `${pick(WORDS)}${r() < 0.5 ? " " + pick(WORDS).toLowerCase() : ""}`,
        duration: 120 + Math.floor(r() * 300),
        rating,
        lastPlayed: listened && r() < 0.7 ? base + t * 240 : null,
        notes: r() < 0.04 ? "favorita do disco" : "",
      });
    }
    const avg = ratings.length ? ratings.reduce((s, x) => s + x, 0) / ratings.length : null;
    albums.push({
      artist, album, raw: avg, final: avg,
      notes: r() < 0.08 ? "ouvir de novo com fone" : "",
      genre: [pick(GENRES), pick(GENRES)].filter((g, i, xs) => xs.indexOf(g) === i).join(", "),
      year, decade: `${Math.floor(year / 10) * 10}s`,
    });
  }
  return { scale: { min: 0, max: 5, step: 0.25 }, tracks, albums, fetchedAt: Date.now() };
}

export function mockLibrary(): Library {
  library ??= build();
  return { ...library, fetchedAt: Date.now() };
}

export function mockAlbums(): AlbumRow[] {
  return mockLibrary().albums;
}

export function mockRating(req: RatingRequest): { row: number } {
  const lib = mockLibrary();
  const track = lib.tracks.find((t) => t.row === req.row && t.name === req.track);
  if (!track) throw new Error("Música não encontrada.");
  track.rating = req.rating;
  const album = library!.albums.find((a) => a.artist === track.artist && a.album === track.album);
  if (album) {
    const rs = lib.tracks.filter((t) => t.artist === track.artist && t.album === track.album && t.rating !== null);
    const avg = rs.length ? rs.reduce((s, t) => s + (t.rating as number), 0) / rs.length : null;
    album.raw = avg;
    album.final = avg;
  }
  return { row: track.row };
}
