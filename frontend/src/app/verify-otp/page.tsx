"use client";
import { AccountForm } from "@/components/AccountForm";
import { PageSkeleton } from "@/components/Loading";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";

function VerifyOtpInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { verificationEmail, setVerificationEmail } = useAuth();
  const [email, setEmail] = useState(verificationEmail);
  const [otp, setOtp] = useState("");
  const [busy, setBusy] = useState<"send" | "verify" | null>(null);
  const [message, setMessage] = useState("");
  const [seconds, setSeconds] = useState(params.get("sent") === "1" ? 60 : 0);

  useEffect(() => {
    if (!seconds) return;
    const timer = setTimeout(() => setSeconds(seconds - 1), 1000);
    return () => clearTimeout(timer);
  }, [seconds]);

  async function submit(resend: boolean) {
    if (busy) return;
    setBusy(resend ? "send" : "verify");
    setMessage("");
    try {
      const res = await fetch(resend ? "/api/auth/resend-otp" : "/api/auth/verify-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(resend ? { email } : { email, otp }),
      });
      const data = await res.json();
      if (!res.ok) {
        if (res.status === 429) setSeconds(Number(res.headers.get("Retry-After")) || 60);
        setMessage(data.detail || "Verification failed. Please retry.");
      } else if (resend) {
        setOtp("");
        setSeconds(60);
        setMessage(data.message);
      } else {
        setVerificationEmail("");
        router.replace("/login");
      }
    } catch {
      setMessage("Could not reach the server. Please try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <AccountForm title="Verify your email" intro="Enter the latest six-digit code. Each code expires after ten minutes.">
      <form onSubmit={(event) => { event.preventDefault(); void submit(false); }} className="grid gap-3">
        <label htmlFor="email">Email</label>
        <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="border rounded px-3 py-2" required />
        <label htmlFor="otp">Verification code</label>
        <input id="otp" inputMode="numeric" pattern="[0-9]{6}" autoComplete="one-time-code" maxLength={6}
          value={otp} onChange={(e) => setOtp(e.target.value)} className="border rounded px-3 py-2" required />
        <p role="status" className="text-sm">{message}</p>
        <button disabled={!!busy} className="bg-gray-900 text-white rounded py-2">{busy === "verify" ? "Verifying…" : "Verify"}</button>
        <button type="button" disabled={!!busy || !email || seconds > 0} onClick={() => submit(true)}
          className="py-2 underline disabled:opacity-60">
          {busy === "send" ? "Sending…" : seconds > 0 ? `Resend in ${seconds}s` : "Send a new code"}
        </button>
      </form>
    </AccountForm>
  );
}

export default function VerifyOtpPage() {
  return <Suspense fallback={<PageSkeleton/>}><VerifyOtpInner /></Suspense>;
}
