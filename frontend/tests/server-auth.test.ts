import assert from "node:assert/strict";
import test from "node:test";
import { NextRequest } from "next/server";
import { appOrigin, sameOriginAction } from "../src/lib/origin";
import { authenticatedRequest, authHandler } from "../src/lib/server-auth";

function request(cookie: string) {
  return new NextRequest("http://test.invalid/api/auth/me", { headers: { cookie } });
}

const tokens = { access_token: "new-access", refresh_token: "new-refresh" };

test("mutations require the configured origin and reject cross-site requests", () => {
  const origin = appOrigin(request(""));
  const action = (headers: Record<string, string>) => sameOriginAction(
    new NextRequest("http://test.invalid/api/auth/login", {method: "POST", headers})
  );
  assert.equal(action({origin}), true);
  assert.equal(action({origin, "sec-fetch-site": "same-origin"}), true);
  assert.equal(action({origin, "sec-fetch-site": "cross-site"}), false);
  assert.equal(action({origin: "https://example.org"}), false);
  assert.equal(action({}), false);
});

test("parallel requests share a refresh and both receive HTTP-only cookies", async (t) => {
  let refreshes = 0;
  t.mock.method(global, "fetch", async (url: string, init: RequestInit) => {
    if (url.endsWith("/refresh")) {
      refreshes++;
      return Response.json(tokens);
    }
    assert.equal(new Headers(init.headers).get("Authorization"), "Bearer new-access");
    return Response.json({ name: "Walker" });
  });
  const responses = await Promise.all([1, 2].map(() =>
    authenticatedRequest(request("refresh_token=old"), "auth/me")
  ));
  assert.equal(refreshes, 1);
  for (const response of responses) {
    assert.equal(response.status, 200);
    assert.equal(response.cookies.get("access_token")?.httpOnly, true);
    assert.equal(response.cookies.get("refresh_token")?.value, "new-refresh");
  }
});

test("a rejected access token triggers one retry", async (t) => {
  const calls: string[] = [];
  t.mock.method(global, "fetch", async (url: string, init: RequestInit) => {
    calls.push(new Headers(init.headers).get("Authorization") ?? "refresh");
    if (url.endsWith("/refresh")) return Response.json(tokens);
    return new Response(null, { status: calls.length === 1 ? 401 : 200 });
  });
  const res = await authenticatedRequest(request("access_token=old; refresh_token=valid"), "auth/me");
  assert.equal(res.status, 200);
  assert.deepEqual(calls, ["Bearer old", "refresh", "Bearer new-access"]);
});

test("transient refresh failures leave cookies intact", async (t) => {
  t.mock.method(global, "fetch", async () => new Response(null, { status: 503 }));
  const res = await authenticatedRequest(request("refresh_token=old"), "auth/me");
  assert.equal(res.status, 503);
  assert.equal(res.headers.has("set-cookie"), false);
});

test("Retry-After reaches both auth and proxied clients", async (t) => {
  t.mock.method(global, "fetch", async () =>
    Response.json({ detail: "Please wait" }, { status: 429, headers: { "Retry-After": "17" } }));
  const login = await authHandler("login")(new NextRequest("http://test.invalid/api/auth/login", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
  }));
  const chat = await authenticatedRequest(request("access_token=test"), "chat/");
  for (const res of [login, chat]) {
    assert.equal(res.status, 429);
    assert.equal(res.headers.get("Retry-After"), "17");
  }
});

test("collection requests use FastAPI's canonical path and reject redirects", async (t) => {
  t.mock.method(global, "fetch", async (url: string, init: RequestInit) => {
    assert.equal(init.redirect, "error");
    assert.equal(new URL(url).pathname, "/api/v1/bookings/");
    return Response.json([]);
  });
  assert.equal((await authenticatedRequest(request("access_token=test"), "bookings")).status, 200);
});
