import { NextRequest, NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE,
  accessCookieOptions, refreshCookieOptions,
} from "./auth-cookies";

export const API = process.env.TREKKARO_OFFLINE_TEST === "1" ? "http://127.0.0.1:18765" : process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

interface Tokens {
  access_token: string;
  refresh_token: string;
}

export function setAuthCookies(response: NextResponse, tokens: Tokens) {
  response.cookies.set(ACCESS_TOKEN_COOKIE, tokens.access_token, accessCookieOptions);
  response.cookies.set(REFRESH_TOKEN_COOKIE, tokens.refresh_token, refreshCookieOptions);
}

export function clearAuthCookies(response: NextResponse) {
  response.cookies.delete(ACCESS_TOKEN_COOKIE);
  response.cookies.delete(REFRESH_TOKEN_COOKIE);
}

function clientHeaders(req: NextRequest): Headers {
  const headers = new Headers({ "Content-Type": "application/json" });
  const secret = process.env.PROXY_SHARED_SECRET;
  const name = process.env.TRUSTED_CLIENT_IP_HEADER;
  const address = name && req.headers.get(name);
  if (secret && address && !address.includes(",")) {
    headers.set("X-Trek-Proxy-Key", secret);
    headers.set("X-Trek-Client-IP", address);
  }
  return headers;
}

export function unavailable() {
  return NextResponse.json({ detail: "Service temporarily unavailable. Please retry." }, { status: 503 });
}

export function authPost(path: string, body: unknown, req: NextRequest) {
  return fetch(`${API}/api/v1/auth/${path}`, {
    method: "POST", headers: clientHeaders(req), body: JSON.stringify(body),
    redirect: "error", cache: "no-store", signal: AbortSignal.timeout(15000),
  });
}

// Share only an in-flight request within this server process. Never cache a
// resolved credential or clear another request's freshly rotated cookies.
const pending = new Map<string, Promise<Tokens | null>>();

export async function refreshTokens(req: NextRequest): Promise<Tokens | null> {
  const token = req.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!token) return null;
  const existing = pending.get(token);
  if (existing) return existing;
  const operation = authPost("refresh", { refresh_token: token }, req).then(async (res) => {
    if (res.status === 401) return null;
    if (!res.ok) throw new Error("Refresh unavailable");
    return res.json() as Promise<Tokens>;
  });
  pending.set(token, operation);
  try {
    return await operation;
  } finally {
    pending.delete(token);
  }
}

function responseHeaders(res: Response) {
  const headers = new Headers({ "Cache-Control": "private, no-store" });
  for (const name of ["content-type", "retry-after"]) {
    const value = res.headers.get(name);
    if (value) headers.set(name, value);
  }
  return headers;
}

export function authHandler(path: string) {
  return async (req: NextRequest) => {
    if (!req.headers.get("content-type")?.startsWith("application/json")) {
      return NextResponse.json({ detail: "JSON required" }, { status: 415 });
    }
    try {
      const res = await authPost(path, await req.json(), req);
      const data = await res.json();
      if (path === "login" && res.ok) {
        const response = NextResponse.json({ message: "Logged in" });
        setAuthCookies(response, data);
        return response;
      }
      // FastAPI validation errors may echo sensitive inputs.
      if (res.status === 422) {
        return NextResponse.json({ detail: "Check the fields and try again." }, { status: 422 });
      }
      return NextResponse.json(data, { status: res.status, headers: responseHeaders(res) });
    } catch {
      return unavailable();
    }
  };
}

export async function authenticatedRequest(req: NextRequest, path: string) {
  const access = req.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  const body = ["GET", "HEAD"].includes(req.method) ? undefined : await req.text();
  function forward(token?: string) {
    const headers = clientHeaders(req);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    const collection = ["bookings", "wishlist", "treks", "planned-treks", "chat"].includes(path);
    const endpoint = collection ? path + "/" : path;
    return fetch(`${API}/api/v1/${endpoint}${req.nextUrl.search}`, {
      redirect: "error",
      method: req.method, headers, body, cache: "no-store", signal: AbortSignal.timeout(30000),
    });
  }

  let rotated: Tokens | null = null;
  try {
    if (!access) rotated = await refreshTokens(req);
    let res = await forward(rotated?.access_token ?? access);
    if (access && res.status === 401) {
      rotated = await refreshTokens(req);
      if (rotated) res = await forward(rotated.access_token);
    }
    const response = new NextResponse(res.body, { status: res.status, headers: responseHeaders(res) });
    if (rotated) setAuthCookies(response, rotated);
    return response;
  } catch {
    const response = unavailable();
    if (rotated) setAuthCookies(response, rotated);
    return response;
  }
}
