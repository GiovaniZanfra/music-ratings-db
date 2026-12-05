// Shapes shared by the API routes (server) and the screens (client).

/** One row of the Music tab. */
export type Track = {
  row: number; // 1-based sheet row, used to write the rating back
  artistId: string;
  albumId: string;
  artist: string;
  album: string;
  name: string;
  duration: number; // seconds, 0 when unknown
  rating: number | null;
  lastPlayed: number | null; // unix seconds of the last listen, null for tracks never listened
  notes: string;
};

/** One row of the Albums tab (its scores are formulas over the track ratings). */
export type AlbumRow = {
  artist: string;
  album: string;
  raw: number | null;
  final: number | null;
  notes: string;
  genre: string;
  year: number | null;
  decade: string;
};

export type Scale = { min: number; max: number; step: number };

export type Library = {
  scale: Scale;
  tracks: Track[];
  albums: AlbumRow[];
  fetchedAt: number; // ms
};

export type RatingRequest = {
  row: number;
  artistId: string;
  albumId: string;
  track: string;
  rating: number | null;
};

/** An album as the screens use it: tracks joined with the Albums tab. */
export type Album = {
  id: string;
  artist: string;
  name: string;
  tracks: Track[];
  rated: number;
  total: number;
  raw: number | null;
  final: number | null;
  score: number | null; // final, else raw
  trackAvg: number | null;
  notes: string;
  genres: string[];
  year: number | null;
  decade: string;
  lastPlayed: number | null; // unix seconds
  lastRow: number;
};
