import { NextResponse } from "next/server";
import { errorResponse, source } from "@/lib/source";
import type { RatingRequest } from "@/lib/types";

export const dynamic = "force-dynamic";

function parse(body: any): RatingRequest | null {
  if (!body || typeof body !== "object") return null;
  const { row, artistId, albumId, track, rating } = body;
  if (!Number.isInteger(row) || row < 2) return null;
  if (typeof artistId !== "string" || typeof albumId !== "string" || typeof track !== "string" || !track) return null;
  if (rating !== null && (typeof rating !== "number" || !Number.isFinite(rating) || rating < 0 || rating > 100)) return null;
  return { row, artistId, albumId, track, rating };
}

/** Set (or clear, with rating: null) one track's rating on the Music tab. */
export async function POST(request: Request) {
  const req = parse(await request.json().catch(() => null));
  if (!req) return NextResponse.json({ error: "Pedido inválido." }, { status: 400 });
  try {
    return NextResponse.json(await source.rate(req));
  } catch (e) {
    return errorResponse(e);
  }
}
