import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE, accessCookieOptions, refreshCookieOptions } from "@/lib/auth-cookies";

export async function POST(req: NextRequest) {
  const { access_token, refresh_token } = await req.json();
  if (!access_token || !refresh_token) {
    return NextResponse.json({ error: "Missing tokens" }, { status: 400 });
  }
  const response = NextResponse.json({ message: "Session set" });
  response.cookies.set(ACCESS_TOKEN_COOKIE, access_token, accessCookieOptions);
  response.cookies.set(REFRESH_TOKEN_COOKIE, refresh_token, refreshCookieOptions);
  return response;
}