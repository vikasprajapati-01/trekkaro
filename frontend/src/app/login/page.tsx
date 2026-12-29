"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";

function LoginForm() {
  const params = useSearchParams();
  const { setVerificationEmail } = useAuth();
  const reason = params.get("error");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(
    reason === "use_existing_login" ? "Use your original sign-in method for this email." :
    reason === "google_auth_failed" ? "Google sign-in failed. Please start again." :
    reason === "logout_incomplete" ? "Cookies cleared. Could not confirm server sign-out." : ""
  );

  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }).catch(() => null);
    setBusy(false);
    if (!res) return setError("Could not connect. Please try again.");
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      setError(data.detail || "Login failed");
      return;
    }
    const redirect = params.get("redirect");
    const target = redirect && /^\/(?!\/)[a-zA-Z0-9_/-]*$/.test(redirect) ? redirect : "/dashboard";
    window.location.href = target;
  }

  return (
    <main className="p-8 max-w-sm mx-auto">
      <h1 className="text-2xl font-bold mb-6">Login</h1>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <label>Email<input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required className="w-full border rounded px-3 py-2" /></label>
        <label>Password<input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required className="w-full border rounded px-3 py-2" /></label>
        {error && <p role="alert" className="text-red-600 text-sm">{error}</p>}
        <button disabled={busy} type="submit" className="bg-gray-900 text-white rounded py-2">Login</button>
      </form>
      <a href="/api/auth/google" className="block text-center mt-4 border rounded py-2">
        Continue with Google
      </a>
      <p className="text-sm mt-4 text-center">
        <a href="/forgot-password" className="underline">Forgot password?</a>
      </p>
      <p className="mt-4 text-center text-sm">
        <Link className="underline" href="/register">Create an account</Link>{" · "}
        <Link className="underline" href="/verify-otp" onClick={() => setVerificationEmail(email)}>Verify email</Link>
      </p>
    </main>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}
