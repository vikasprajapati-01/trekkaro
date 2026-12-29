import type { NextRequest } from "next/server";

export function appOrigin(req: NextRequest) {
  if (process.env.TREKKARO_OFFLINE_TEST === "1") return "http://127.0.0.1:18766";
  const origin = process.env.APP_ORIGIN;
  if (!origin && process.env.NODE_ENV === "production") throw new Error("APP_ORIGIN is required");
  return origin ? new URL(origin).origin : req.nextUrl.origin;
}

export function sameOriginAction(req: NextRequest) {
  const site = req.headers.get("sec-fetch-site");
  return (!site || site === "same-origin") && req.headers.get("origin") === appOrigin(req);
}
