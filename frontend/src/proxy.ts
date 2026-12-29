import { NextRequest, NextResponse } from "next/server";
import { appOrigin, sameOriginAction } from "./lib/origin";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";

export function proxy(req: NextRequest) {
  if (req.nextUrl.pathname.startsWith("/api/")) {
    if (!["GET", "HEAD", "OPTIONS"].includes(req.method) && !sameOriginAction(req)) {
      return NextResponse.json({ detail: "Request origin rejected" }, { status: 403 });
    }
    return NextResponse.next();
  }
  // Only gate navigation here. Server API handlers own rotation and authorization.
  if (req.cookies.get(ACCESS_TOKEN_COOKIE)?.value || req.cookies.get(REFRESH_TOKEN_COOKIE)?.value) {
    return NextResponse.next();
  }

  const loginUrl = new URL("/login", appOrigin(req));
  loginUrl.searchParams.set("redirect", req.nextUrl.pathname);
  return NextResponse.redirect(loginUrl);
}

export const config = {
  matcher: [
    "/api/:path*",
    "/dashboard/:path*",
    "/admin/:path*",
    "/treks/:id/book/:batchId",
    "/bookings/:path*",
    "/planned-treks/my/:path*",
    "/planned-treks/new",
    "/planned-treks/:id/edit",
  ],
};
