"use client";
import { useState } from "react";
// import { useRouter } from "next/navigation";

export default function LoginPage() {
  // const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Login failed");
      return;
    }
    const redirect = new URLSearchParams(window.location.search).get("redirect");
    const target = redirect && redirect.startsWith("/") && !redirect.startsWith("//") ? redirect : "/dashboard";
    window.location.href = target;
  }

  return (
    <main className="p-8 max-w-sm mx-auto">
      <h1 className="text-2xl font-bold mb-6">Login</h1>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} className="border rounded px-3 py-2" required />
        <input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} className="border rounded px-3 py-2" required />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button type="submit" className="bg-gray-900 text-white rounded py-2">Login</button>
      </form>
      <a href={`${process.env.NEXT_PUBLIC_API_URL}/api/v1/auth/google/login`} className="block text-center mt-4 border rounded py-2">
        Continue with Google
      </a>
      <p className="text-sm mt-4 text-center">
        <a href="/forgot-password" className="underline">Forgot password?</a>
      </p>
    </main>
  );
}