"use client";
import { AccountForm, Password } from "@/components/AccountForm";
import { PageSkeleton } from "@/components/Loading";
import { Suspense, useState, useSyncExternalStore } from "react";
import { useRouter, useSearchParams } from "next/navigation";

function onFragmentChange(listener: () => void) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

function ResetPasswordInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const fragment = useSyncExternalStore(onFragmentChange, () => window.location.hash, () => null);
  // Allow links issued just before the move to fragments to finish their one-hour lifetime.
  const token = new URLSearchParams(fragment?.slice(1)).get("token") || searchParams.get("token");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");

  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (busy || !token) return;
    setError("");
    if (newPassword !== confirmation) return setError("Passwords do not match.");
    setBusy(true);
    const res = await fetch("/api/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, new_password: newPassword }),
    }).catch(() => null);
    if (!res?.ok) setBusy(false);
    if (!res) return setError("Could not connect. Please try again.");
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      setError(data.detail || "Reset failed");
      return;
    }
    router.replace("/login");
  }

  if (fragment === null) return <PageSkeleton label="Checking link…"/>;
  if (!token) return <AccountForm title="Reset password"><p role="alert">The reset link is incomplete.</p>
    <a href="/forgot-password" className="underline">Request another link</a></AccountForm>;
  return (
    <AccountForm title="Reset password" intro="Choose a new password for your account.">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <p>Use at least 8 characters and at most 72 UTF-8 bytes.</p>
        <Password id="password" label="New password" value={newPassword} onChange={setNewPassword}/>
        <Password id="confirm" label="Confirm password" value={confirmation} onChange={setConfirmation}/>
        {error && <p role="alert" className="text-red-600 text-sm">{error}</p>}
        <button disabled={busy} type="submit" className="bg-gray-900 text-white rounded py-2">{busy ? "Resetting…" : "Reset password"}</button>
      </form>
      <a href="/forgot-password" className="underline">Request a new link</a>
    </AccountForm>
  );
}

export default function ResetPasswordPage() {
  return <Suspense fallback={<PageSkeleton/>}><ResetPasswordInner /></Suspense>;
}
