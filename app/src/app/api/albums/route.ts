import { NextResponse } from "next/server";
import { errorResponse, source } from "@/lib/source";

export const dynamic = "force-dynamic";

/** Only the Albums tab: its scores, recalculated by the sheet after a rating. */
export async function GET() {
  try {
    return NextResponse.json({ albums: await source.albums() }, { headers: { "cache-control": "no-store" } });
  } catch (e) {
    return errorResponse(e);
  }
}
