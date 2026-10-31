"use client";
import { Suspense } from "react";
import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

function VerifyOtpInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [otp, setOtp] = useState("");
  const [error, setError] = useState("");
  const email = searchParams.get("email") || "";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    const res = await fetch("/api/auth/verify-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, otp }),
    });
    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Verification failed");
      return;
    }
    router.push("/login");
  }

  return (
    <main className="p-8 max-w-sm mx-auto">
      <h1 className="text-2xl font-bold mb-2">Verify your email</h1>
      <p className="text-sm text-gray-600 mb-6">Code sent to {email}</p>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <input placeholder="6-digit code" value={otp} onChange={(e) => setOtp(e.target.value)} className="border rounded px-3 py-2" required />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button type="submit" className="bg-gray-900 text-white rounded py-2">Verify</button>
      </form>
    </main>
  );
}

export default function VerifyOtpPage() {
  return <Suspense><VerifyOtpInner /></Suspense>;
}