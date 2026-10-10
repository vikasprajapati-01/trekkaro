import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE,
  accessCookieOptions, refreshCookieOptions,
} from "@/lib/auth-cookies";

export interface Tokens {
  access_token: string;
  refresh_token: string;
}

export async function refreshTokens(refreshToken?: string): Promise<Tokens | null> {
  if (!refreshToken) return null;
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!res.ok) return null;
  return res.json();
}

export function setAuthCookies(response: NextResponse, tokens: Tokens) {
  response.cookies.set(ACCESS_TOKEN_COOKIE, tokens.access_token, accessCookieOptions);
  response.cookies.set(REFRESH_TOKEN_COOKIE, tokens.refresh_token, refreshCookieOptions);
}

export function clearAuthCookies(response: NextResponse) {
  response.cookies.delete(ACCESS_TOKEN_COOKIE);
  response.cookies.delete(REFRESH_TOKEN_COOKIE);
}