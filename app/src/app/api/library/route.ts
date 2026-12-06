import { NextResponse } from "next/server";
import { errorResponse, source } from "@/lib/source";
import { pack } from "@/lib/wire";

export const dynamic = "force-dynamic";

/** Every track of the Music tab (packed, see lib/wire.ts) and every row of the Albums tab. */
export async function GET() {
  try {
    return NextResponse.json(pack(await source.library()), { headers: { "cache-control": "no-store" } });
  } catch (e) {
    return errorResponse(e);
  }
}
