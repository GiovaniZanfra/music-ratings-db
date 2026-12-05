import { NextResponse } from "next/server";
import { errorResponse, source } from "@/lib/source";

export const dynamic = "force-dynamic";

/** Every track of the Music tab and every row of the Albums tab. */
export async function GET() {
  try {
    return NextResponse.json(await source.library(), { headers: { "cache-control": "no-store" } });
  } catch (e) {
    return errorResponse(e);
  }
}
