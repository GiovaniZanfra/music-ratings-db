// Checks the Sheets code against a fake Google API (no network, no real key).
// Run from app/: npm test
import assert from "node:assert/strict";
import { generateKeyPairSync, createVerify } from "node:crypto";

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
process.env.GCP_SA_JSON = JSON.stringify({
  client_email: "bot@example.iam.gserviceaccount.com",
  private_key: privateKey.export({ type: "pkcs8", format: "pem" }),
});

const MUSIC = [
  ["ArtistID", "ArtistName", "AlbumID", "AlbumName", "TrackName", "Duration", "Rating", "LastPlayed", "Notes", "PlayCount"],
  ["artist_a", "A", "artist_a_x", "X", "One", 200, 7, "1733000000", "", "1"],
  ["artist_a", "A", "artist_a_x", "X", "Two", 180, "", "", "", ""],
  ["artist_a", "A", "artist_a_x", "X", 1979, 150, "8,5", "", "nice", ""], // numeric-looking title, comma decimal
];
const ALBUMS = [
  ["AlbumName", "ArtistName", "RawScore", "FinalScore", "Notes", "Genre", "ReleaseYear", "Decade"],
  ["X", "A", 7.75, "#DIV/0!", "", "rock, pop", 1999, ""],
];

const calls: { method: string; url: string; body?: any }[] = [];
let music = MUSIC.map((r) => [...r]);

globalThis.fetch = (async (input: any, init: any = {}) => {
  const url = String(input);
  const method = init.method ?? "GET";
  calls.push({ method, url, body: init.body && typeof init.body === "string" ? JSON.parse(init.body || "{}") : init.body });
  const json = (data: any, status = 200) => new Response(JSON.stringify(data), { status });

  if (url.startsWith("https://oauth2.googleapis.com/token")) {
    const assertion = (init.body as URLSearchParams).get("assertion")!;
    const [h, c, sig] = assertion.split(".");
    assert.ok(createVerify("RSA-SHA256").update(`${h}.${c}`).verify(publicKey, Buffer.from(sig, "base64url")), "JWT signature");
    const claims = JSON.parse(Buffer.from(c, "base64url").toString());
    assert.equal(claims.iss, "bot@example.iam.gserviceaccount.com");
    assert.match(claims.scope, /spreadsheets/);
    return json({ access_token: "tok", expires_in: 3600 });
  }
  assert.equal(init.headers?.authorization, "Bearer tok");
  if (url.startsWith("https://www.googleapis.com/drive/v3/files")) {
    assert.match(decodeURIComponent(url), /name = 'music_db_ratings'/);
    return json({ files: [{ id: "SID" }] });
  }
  if (url.startsWith("https://sheets.googleapis.com/v4/spreadsheets/SID/values:batchGet")) {
    const ranges = new URL(url).searchParams.getAll("ranges");
    return json({
      valueRanges: ranges.map((r) => {
        if (r === "Albums") return { values: ALBUMS };
        if (r === "Music") return { values: music };
        if (r === "Music!1:1") return { values: [music[0]] };
        const m = r.match(/^Music!(\d+):\1$/);
        if (m) return { values: music[Number(m[1]) - 1] ? [music[Number(m[1]) - 1]] : [] };
        throw new Error("unexpected range " + r);
      }),
    });
  }
  if (url.startsWith("https://sheets.googleapis.com/v4/spreadsheets/SID/values/")) return json({});
  throw new Error("unexpected call " + url);
}) as typeof fetch;

const { readLibrary, writeRating } = await import("../src/lib/sheet");

// --- read
const lib = await readLibrary();
assert.equal(lib.tracks.length, 3);
assert.deepEqual(lib.tracks[0], {
  row: 2, artistId: "artist_a", albumId: "artist_a_x", artist: "A", album: "X", name: "One",
  duration: 200, rating: 7, lastPlayed: 1733000000, notes: "",
});
assert.equal(lib.tracks[1].rating, null);
assert.equal(lib.tracks[1].lastPlayed, null);
assert.equal(lib.tracks[2].name, "1979");
assert.equal(lib.tracks[2].rating, 8.5);
assert.deepEqual(lib.scale, { min: 1, max: 10, step: 0.5 }, "half ratings in the sheet -> half steps");
assert.deepEqual(lib.albums[0], {
  album: "X", artist: "A", raw: 7.75, final: null, notes: "", genre: "rock, pop", year: 1999, decade: "1990s",
});

// --- write at the expected row
calls.length = 0;
assert.deepEqual(await writeRating({ row: 3, artistId: "artist_a", albumId: "artist_a_x", track: "Two", rating: 9 }), { row: 3 });
const put = calls.find((c) => c.method === "PUT")!;
assert.equal(decodeURIComponent(put.url), "https://sheets.googleapis.com/v4/spreadsheets/SID/values/Music!G3?valueInputOption=RAW");
assert.deepEqual(put.body, { values: [[9]] });
assert.equal(calls.filter((c) => c.url.includes("batchGet")).length, 1, "one read when the row is right");

// --- rows moved (someone sorted the tab): found again by its key
music = [MUSIC[0], MUSIC[3], MUSIC[1], MUSIC[2]];
calls.length = 0;
assert.deepEqual(await writeRating({ row: 3, artistId: "artist_a", albumId: "artist_a_x", track: "Two", rating: 6 }), { row: 4 });
assert.equal(decodeURIComponent(calls.find((c) => c.method === "PUT")!.url).split("values/")[1], "Music!G4?valueInputOption=RAW");

// --- numeric-looking title, and clearing
calls.length = 0;
await writeRating({ row: 2, artistId: "artist_a", albumId: "artist_a_x", track: "1979", rating: null });
const clear = calls.find((c) => c.method === "POST")!;
assert.equal(decodeURIComponent(clear.url), "https://sheets.googleapis.com/v4/spreadsheets/SID/values/Music!G2:clear");

// --- a track that is gone
await assert.rejects(
  writeRating({ row: 2, artistId: "artist_a", albumId: "artist_a_x", track: "Nope", rating: 5 }),
  (e: any) => e.status === 409,
);

console.log("sheet.test.mts: all checks passed");
