import { NextRequest } from "next/server";
import { authenticatedRequest } from "@/lib/server-auth";
import { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";

export function GET(req: NextRequest) {
  if (!req.cookies.has(ACCESS_TOKEN_COOKIE) && !req.cookies.has(REFRESH_TOKEN_COOKIE)) {
    return Response.json(null, {headers: {"Cache-Control": "private, no-store"}});
  }
  return authenticatedRequest(req, "auth/me");
}
