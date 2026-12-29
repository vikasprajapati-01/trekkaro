"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";

export default function ModerateReview({id}: {id: string}) {
  const { user } = useAuth();
  const router = useRouter();
  const [busy,setBusy] = useState(false);
  const [error, setError] = useState("");
  if (user?.role !== "admin") return null;
  return <><button disabled={busy} className="text-sm text-red-700 underline" onClick={async () => {
    if (!confirm("Permanently remove this review?")) return;
    setBusy(true);
    try {
      await proxyFetch(`admin/reviews/${id}`, {method: "DELETE"});
      router.refresh();
    } catch { setBusy(false); setError("Could not remove review."); }
  }}>{busy ? "Removing…" : "Remove review"}</button>{error && <p role="alert">{error}</p>}</>;
}
