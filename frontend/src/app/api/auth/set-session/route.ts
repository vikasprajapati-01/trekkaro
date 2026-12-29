import { NextRequest, NextResponse } from "next/server";
import { appOrigin } from "@/lib/origin";
import { authPost, setAuthCookies } from "@/lib/server-auth";
import { googleCookieOptions } from "@/lib/auth-cookies";

export async function GET(req: NextRequest) {
  const code = req.nextUrl.searchParams.get("code");
  const verifier = req.cookies.get("google_verifier")?.value;
  const failure = new URL("/login?error=google_auth_failed", appOrigin(req));
  let response = NextResponse.redirect(failure, 303);
  if (code && verifier) {
    try {
      const res = await authPost("google/exchange", { code, verifier }, req);
      if (res.ok) {
        const tokens = await res.json();
        response = NextResponse.redirect(new URL("/dashboard", appOrigin(req)), 303);
        setAuthCookies(response, tokens);
      }
    } catch {
      response = NextResponse.redirect(failure, 303);
    }
  }
  response.cookies.set("google_verifier", "", { ...googleCookieOptions, maxAge: 0 });
  response.headers.set("Cache-Control", "no-store");
  response.headers.set("Referrer-Policy", "no-referrer");
  return response;
}
