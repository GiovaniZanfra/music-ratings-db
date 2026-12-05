import "server-only";
import { google, GoogleError } from "./google";
import type { AlbumRow, Library, RatingRequest, Scale, Track } from "./types";

// The same spreadsheet and tabs the Python ingestion uses (see ../config.py).
const SPREADSHEET_NAME = process.env.SPREADSHEET_NAME || "music_db_ratings";
const SHEET_MUSIC = "Music";
const SHEET_ALBUMS = "Albums";
const API = "https://sheets.googleapis.com/v4/spreadsheets";

let spreadsheetId: string | null = process.env.SPREADSHEET_ID || null;

async function sheetId(): Promise<string> {
  if (spreadsheetId) return spreadsheetId;
  const q = `name = '${SPREADSHEET_NAME}' and mimeType = 'application/vnd.google-apps.spreadsheet' and trashed = false`;
  const data = await google<{ files: { id: string }[] }>(
    `https://www.googleapis.com/drive/v3/files?q=${encodeURIComponent(q)}&fields=files(id)` +
      "&supportsAllDrives=true&includeItemsFromAllDrives=true",
  );
  if (!data.files?.length) {
    throw new GoogleError(404, `Planilha "${SPREADSHEET_NAME}" não encontrada (ou não compartilhada com a conta de serviço).`);
  }
  spreadsheetId = data.files[0].id;
  return spreadsheetId;
}

type Cell = string | number | boolean | null | undefined;

async function batchGet(ranges: string[]): Promise<Cell[][][]> {
  const params = new URLSearchParams({ valueRenderOption: "UNFORMATTED_VALUE", majorDimension: "ROWS" });
  for (const r of ranges) params.append("ranges", r);
  const data = await google<{ valueRanges: { values?: Cell[][] }[] }>(
    `${API}/${await sheetId()}/values:batchGet?${params}`,
  );
  return data.valueRanges.map((v) => v.values ?? []);
}

// --- Parsing cells --------------------------------------------------------

const text = (v: Cell) => (v === null || v === undefined ? "" : String(v)).trim();

function num(v: Cell): number | null {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  const s = text(v).replace(",", ".");
  if (!s) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null; // "#DIV/0!" and friends -> null
}

function columns(header: Cell[], wanted: string[]): Record<string, number> {
  const names = header.map(text);
  const out: Record<string, number> = {};
  for (const w of wanted) out[w] = names.indexOf(w);
  return out;
}

function colLetter(index0: number): string {
  let n = index0 + 1;
  let s = "";
  while (n > 0) {
    const m = (n - 1) % 26;
    s = String.fromCharCode(65 + m) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

const MUSIC_COLUMNS = [
  "ArtistID", "ArtistName", "AlbumID", "AlbumName", "TrackName", "Duration", "Rating", "LastPlayed", "Notes",
];

function parseTracks(values: Cell[][]): Track[] {
  if (!values.length) return [];
  const c = columns(values[0], MUSIC_COLUMNS);
  for (const name of ["ArtistID", "AlbumID", "TrackName", "Rating"]) {
    if (c[name] < 0) throw new GoogleError(500, `A aba ${SHEET_MUSIC} não tem a coluna ${name}.`);
  }
  const get = (row: Cell[], name: string) => (c[name] >= 0 ? row[c[name]] : undefined);
  const tracks: Track[] = [];
  values.slice(1).forEach((row, i) => {
    const name = text(get(row, "TrackName"));
    if (!name) return;
    const played = num(get(row, "LastPlayed"));
    tracks.push({
      row: i + 2,
      artistId: text(get(row, "ArtistID")),
      albumId: text(get(row, "AlbumID")),
      artist: text(get(row, "ArtistName")),
      album: text(get(row, "AlbumName")),
      name,
      duration: num(get(row, "Duration")) ?? 0,
      rating: num(get(row, "Rating")),
      lastPlayed: played && played > 0 ? played : null,
      notes: text(get(row, "Notes")),
    });
  });
  return tracks;
}

function decadeOf(year: number | null): string {
  return year ? `${Math.floor(year / 10) * 10}s` : "";
}

function parseAlbums(values: Cell[][]): AlbumRow[] {
  if (!values.length) return [];
  const c = columns(values[0], ["AlbumName", "ArtistName", "RawScore", "FinalScore", "Notes", "Genre", "ReleaseYear", "Decade"]);
  // enrich_albums.py relies on the first two columns being album and artist.
  if (c.AlbumName < 0) c.AlbumName = 0;
  if (c.ArtistName < 0) c.ArtistName = 1;
  const get = (row: Cell[], name: string) => (c[name] >= 0 ? row[c[name]] : undefined);
  const albums: AlbumRow[] = [];
  for (const row of values.slice(1)) {
    const album = text(get(row, "AlbumName"));
    if (!album) continue;
    const year = num(get(row, "ReleaseYear"));
    albums.push({
      album,
      artist: text(get(row, "ArtistName")),
      raw: num(get(row, "RawScore")),
      final: num(get(row, "FinalScore")),
      notes: text(get(row, "Notes")),
      genre: text(get(row, "Genre")),
      year: year ? Math.round(year) : null,
      decade: text(get(row, "Decade")) || decadeOf(year),
    });
  }
  return albums;
}

/** The rating scale: 1-10 in whole steps unless the sheet or env says otherwise. */
function scaleFor(tracks: Track[]): Scale {
  const env = (k: string) => (process.env[k] ? Number(process.env[k]) : null);
  const ratings = tracks.map((t) => t.rating).filter((r): r is number => r !== null);
  const halves = ratings.some((r) => !Number.isInteger(r));
  return {
    min: env("RATING_MIN") ?? (ratings.some((r) => r === 0) ? 0 : 1),
    max: env("RATING_MAX") ?? 10,
    step: env("RATING_STEP") ?? (halves ? 0.5 : 1),
  };
}

// --- Public API -----------------------------------------------------------

export async function readLibrary(): Promise<Library> {
  const [music, albums] = await batchGet([SHEET_MUSIC, SHEET_ALBUMS]);
  const tracks = parseTracks(music);
  return { scale: scaleFor(tracks), tracks, albums: parseAlbums(albums), fetchedAt: Date.now() };
}

export async function readAlbums(): Promise<AlbumRow[]> {
  const [albums] = await batchGet([SHEET_ALBUMS]);
  return parseAlbums(albums);
}

const sameTrack = (t: Track, r: RatingRequest) =>
  t.artistId === r.artistId && t.albumId === r.albumId && t.name === r.track.trim();

/**
 * Write one track's rating. The row number comes from the client's copy of
 * the sheet, so it is checked first: if rows moved since (someone sorted the
 * tab), the track is looked up again by ArtistID + AlbumID + TrackName.
 */
export async function writeRating(req: RatingRequest): Promise<{ row: number }> {
  const [header, row] = await batchGet([`${SHEET_MUSIC}!1:1`, `${SHEET_MUSIC}!${req.row}:${req.row}`]);
  const ratingCol = (header[0] ?? []).map(text).indexOf("Rating");
  if (ratingCol < 0) throw new GoogleError(500, `A aba ${SHEET_MUSIC} não tem a coluna Rating.`);

  let target = req.row;
  const atRow = parseTracks([header[0] ?? [], row[0] ?? []])[0];
  if (!atRow || !sameTrack(atRow, req)) {
    const [music] = await batchGet([SHEET_MUSIC]);
    const found = parseTracks(music).find((t) => sameTrack(t, req));
    if (!found) throw new GoogleError(409, "Essa música não está mais na planilha. Atualize o app.");
    target = found.row;
  }

  const range = encodeURIComponent(`${SHEET_MUSIC}!${colLetter(ratingCol)}${target}`);
  const base = `${API}/${await sheetId()}/values/${range}`;
  if (req.rating === null) {
    await google(`${base}:clear`, { method: "POST", body: "{}" });
  } else {
    // RAW + a JSON number stores a number whatever the sheet's locale is.
    await google(`${base}?valueInputOption=RAW`, {
      method: "PUT",
      body: JSON.stringify({ values: [[req.rating]] }),
    });
  }
  return { row: target };
}
