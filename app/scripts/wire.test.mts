// The packed library (src/lib/wire.ts): same data back, and small enough.
// Run from app/: npm test
import assert from "node:assert/strict";
import type { Library, Track } from "../src/lib/types";

const { pack, unpack, isWire } = await import("../src/lib/wire");

// ~20k tracks with realistic name lengths, like the real sheet (Dec 2026).
const words = "the of love night blue city dream fire river song light road heart summer ghost wild".split(" ");
let seed = 7;
const r = () => (seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296;
const w = (n: number) => Array.from({ length: n }, () => words[Math.floor(r() * words.length)]).join(" ");
const tracks: Track[] = [];
let row = 2;
for (let a = 0; a < 1700; a++) {
  const artist = w(2), album = w(3);
  const artistId = "artist_" + artist.replace(/ /g, "").slice(0, 30);
  const albumId = artistId.slice(0, 10) + "_" + album.replace(/ /g, "").slice(0, 20);
  for (let t = 0; t < 12; t++) {
    tracks.push({
      row: row++, artistId, albumId, artist, album, name: w(3), duration: 200 + Math.floor(r() * 200),
      rating: r() < 0.6 ? 7 + (r() < 0.2 ? 0.5 : 0) : null, lastPlayed: r() < 0.4 ? 1733000000 : null,
      notes: r() < 0.02 ? "nota" : "",
    });
  }
}
// A track whose album rows aren't contiguous in the sheet keeps its place.
tracks.push({ ...tracks[0], row: row++, name: "late addition" });

const lib: Library = { scale: { min: 1, max: 10, step: 0.5 }, tracks, albums: [], fetchedAt: 123 };
const wire = pack(lib);
assert.ok(isWire(JSON.parse(JSON.stringify(wire))));
assert.deepEqual(unpack(JSON.parse(JSON.stringify(wire))), lib, "round trip");

const before = JSON.stringify(lib).length / 1e6;
const after = JSON.stringify(wire).length / 1e6;
assert.ok(after < 1.5, `packed ${after.toFixed(2)} MB`);
console.log(`wire.test.mts: ${tracks.length} tracks, ${before.toFixed(2)} MB -> ${after.toFixed(2)} MB packed`);
