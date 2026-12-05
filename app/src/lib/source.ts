import "server-only";
import { NextResponse } from "next/server";
import { GoogleError } from "./google";
import { mockAlbums, mockLibrary, mockRating } from "./mock";
import { readAlbums, readLibrary, writeRating } from "./sheet";

// The real sheet, or made-up data when MOCK_SHEET=1 (local preview).
const mock = process.env.MOCK_SHEET === "1";

export const source = {
  library: mock ? async () => mockLibrary() : readLibrary,
  albums: mock ? async () => mockAlbums() : readAlbums,
  rate: mock ? async (...args: Parameters<typeof mockRating>) => mockRating(...args) : writeRating,
};

export function errorResponse(e: unknown) {
  const status = e instanceof GoogleError ? e.status : 500;
  const message = e instanceof Error ? e.message : "Erro inesperado.";
  console.error(e);
  return NextResponse.json({ error: message }, { status });
}
