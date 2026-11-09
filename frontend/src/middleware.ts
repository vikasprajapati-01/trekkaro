import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";
import { refreshTokens, setAuthCookies } from "@/lib/server-auth";

export async function middleware(req: NextRequest) {
  if (req.cookies.get(ACCESS_TOKEN_COOKIE)?.value) {
    return NextResponse.next();
  }

  // Access cookie expired: try a silent refresh before giving up
  const tokens = await refreshTokens(req.cookies.get(REFRESH_TOKEN_COOKIE)?.value);
  if (tokens) {
    // update the request too, so the page rendering right now sees the new cookies
    req.cookies.set(ACCESS_TOKEN_COOKIE, tokens.access_token);
    req.cookies.set(REFRESH_TOKEN_COOKIE, tokens.refresh_token);
    const response = NextResponse.next({ request: { headers: req.headers } });
    setAuthCookies(response, tokens);
    return response;
  }

  const loginUrl = new URL("/login", req.url);
  loginUrl.searchParams.set("redirect", req.nextUrl.pathname);
  return NextResponse.redirect(loginUrl);
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/admin/:path*",
    "/treks/:id/book/:batchId",
    "/bookings/:path*",
    "/planned-treks/my/:path*",
    "/planned-treks/new",
    "/planned-treks/:id/edit",
  ],
};