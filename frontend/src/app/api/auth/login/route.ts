import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE, accessCookieOptions, refreshCookieOptions } from "@/lib/auth-cookies";

export async function POST(req: NextRequest) {
  const body = await req.json();
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();

  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }

  const response = NextResponse.json({ message: "Logged in" });
  response.cookies.set(ACCESS_TOKEN_COOKIE, data.access_token, accessCookieOptions);
  response.cookies.set(REFRESH_TOKEN_COOKIE, data.refresh_token, refreshCookieOptions);
  return response;
}