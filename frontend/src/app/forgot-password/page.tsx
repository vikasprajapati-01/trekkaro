"use client";
import { useState } from "react";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    const result = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    }).catch(() => null);
    setBusy(false);
    if (result?.ok) setSent(true);
    else setError(result?.status === 429 ? "Too many requests. Please wait a minute." : "Could not request a reset. Please try again.");
  }

  if (sent) {
    return <main className="p-8 max-w-sm mx-auto" role="status">If you use a password to sign in, check your inbox for a reset link.</main>;
  }

  return (
    <main className="p-8 max-w-sm mx-auto">
      <h1 className="text-2xl font-bold mb-6">Forgot password</h1>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        {error && <p role="alert">{error}</p>}
        <label htmlFor="email">Email</label>
        <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="border rounded px-3 py-2" required />
        <button disabled={busy} type="submit" className="bg-gray-900 text-white rounded py-2">{busy ? "Sending…" : "Send reset link"}</button>
      </form>
    </main>
  );
}
