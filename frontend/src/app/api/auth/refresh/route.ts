import { NextRequest, NextResponse } from "next/server";
import { refreshTokens, setAuthCookies, unavailable } from "@/lib/server-auth";

export async function POST(req: NextRequest) {
  try {
    const tokens = await refreshTokens(req);
    if (!tokens) return NextResponse.json({ error: "Refresh failed" }, { status: 401 });
    const response = NextResponse.json({ message: "Refreshed" });
    setAuthCookies(response, tokens);
    return response;
  } catch {
    return unavailable();
  }
}
