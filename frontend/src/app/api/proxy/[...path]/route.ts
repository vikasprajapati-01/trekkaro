import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";
import { refreshTokens, setAuthCookies, clearAuthCookies, Tokens } from "@/lib/server-auth";

const API = process.env.NEXT_PUBLIC_API_URL;

function forward(req: NextRequest, path: string[], body: string | undefined, token?: string) {
  return fetch(`${API}/api/v1/${path.join("/")}${req.nextUrl.search}`, {
    method: req.method,
    headers: {
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body,
  });
}

async function handler(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  const body = ["GET", "HEAD"].includes(req.method) ? undefined : await req.text();
  const refreshCookie = req.cookies.get(REFRESH_TOKEN_COOKIE)?.value;

  let access = req.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  let newTokens: Tokens | null = null;
  let refreshFailed = false;

  if (!access) {
    newTokens = await refreshTokens(refreshCookie);
    refreshFailed = !newTokens;
    access = newTokens?.access_token;
  }

  let res = await forward(req, path, body, access);

  // token rejected by the backend: refresh once and retry
  if (res.status === 401 && !newTokens && !refreshFailed) {
    newTokens = await refreshTokens(refreshCookie);
    refreshFailed = !newTokens;
    if (newTokens) res = await forward(req, path, body, newTokens.access_token);
  }

  const text = await res.text();
  const response = new NextResponse(text || null, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("content-type") ?? "application/json" },
  });
  if (newTokens) setAuthCookies(response, newTokens);
  else if (refreshFailed) clearAuthCookies(response);
  return response;
}

export { handler as GET, handler as POST, handler as PUT, handler as DELETE };