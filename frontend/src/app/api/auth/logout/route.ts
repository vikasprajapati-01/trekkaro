import { NextRequest, NextResponse } from "next/server";
import { REFRESH_TOKEN_COOKIE } from "@/lib/auth-cookies";
import { authPost, clearAuthCookies, unavailable } from "@/lib/server-auth";

export async function POST(req: NextRequest) {
  const refresh_token = req.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  const revoked = !refresh_token || await authPost("logout", { refresh_token }, req)
    .then((res) => res.ok).catch(() => false);
  const response = revoked ? NextResponse.json({ message: "Logged out" }) : unavailable();
  clearAuthCookies(response);
  return response;
}
