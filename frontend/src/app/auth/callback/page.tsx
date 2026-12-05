"use client";
import { Suspense } from "react";
import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

function AuthCallbackInner() {
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    const access_token = searchParams.get("access_token");
    const refresh_token = searchParams.get("refresh_token");

    if (!access_token || !refresh_token) {
      router.replace("/login?error=google_auth_failed");
      return;
    }

    fetch("/api/auth/set-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ access_token, refresh_token }),
    }).then((res) => {
      // Full page load so the middleware always sees the fresh cookies
      window.location.href = res.ok ? "/dashboard" : "/login?error=google_auth_failed";
    });
  }, [router, searchParams]);

  return <main className="p-8 text-center">Signing you in...</main>;
}

export default function AuthCallbackPage() {
  return <Suspense><AuthCallbackInner /></Suspense>;
}