import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";
import { refreshTokens, setAuthCookies, Tokens } from "@/lib/server-auth";

export async function GET(req: NextRequest) {
  let access = req.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  let newTokens: Tokens | null = null;

  if (!access) {
    newTokens = await refreshTokens(req.cookies.get(REFRESH_TOKEN_COOKIE)?.value);
    access = newTokens?.access_token;
  }
  if (!access) {
    return NextResponse.json({ error: "Not authenticated" }, { status: 401 });
  }

  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${access}` },
  });
  if (!res.ok) {
    return NextResponse.json({ error: "Not authenticated" }, { status: 401 });
  }

  const response = NextResponse.json(await res.json());
  if (newTokens) setAuthCookies(response, newTokens);
  return response;
}