"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";

export default function RegisterPage() {
  const router = useRouter();
  const { setVerificationEmail } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");

  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (password !== confirmation) return setError("Passwords do not match.");
    setBusy(true);
    const res = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, name }),
    }).catch(() => null);
    setBusy(false);
    if (!res) return setError("Could not connect. Please try again.");
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      setError(data.detail || "Registration failed");
      return;
    }
    setVerificationEmail(email);
    router.replace("/verify-otp?sent=1");
  }

  return (
    <main className="p-8 max-w-sm mx-auto">
      <h1 className="text-2xl font-bold mb-6">Register</h1>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <label>Name<input placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} required className="w-full border rounded px-3 py-2" /></label>
        <label>Email<input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required className="w-full border rounded px-3 py-2" /></label>
        <label>Password<input type="password" placeholder="Password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} required className="w-full border rounded px-3 py-2" /></label>
        <p className="text-sm">Use at least 8 characters and at most 72 UTF-8 bytes.</p>
        <label>Confirm password<input className="w-full border rounded px-3 py-2" type="password" autoComplete="new-password" required value={confirmation} onChange={e => setConfirmation(e.target.value)} /></label>
        {error && <p role="alert" className="text-red-600 text-sm">{error}</p>}
        <button disabled={busy} type="submit" className="bg-gray-900 text-white rounded py-2">Register</button>
      </form>
      <Link className="mt-4 block underline" href="/verify-otp" onClick={() => setVerificationEmail(email)}>
        Already registered? Verify or request a new code
      </Link>
    </main>
  );
}
