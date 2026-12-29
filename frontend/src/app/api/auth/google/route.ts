import { createHash, randomBytes } from "node:crypto";
import { NextResponse } from "next/server";
import { API } from "@/lib/server-auth";
import { googleCookieOptions } from "@/lib/auth-cookies";

export function GET() {
  const verifier = randomBytes(32).toString("hex");
  const challenge = createHash("sha256").update(verifier).digest("hex");
  const url = new URL("/api/v1/auth/google/login", API);
  url.searchParams.set("challenge", challenge);
  const response = NextResponse.redirect(url);
  response.headers.set("Cache-Control", "no-store");
  response.cookies.set("google_verifier", verifier, googleCookieOptions);
  return response;
}
