"use client";
import { useEffect, useState } from "react";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

type Submission = Pick<PlannedTrek, "id" | "name" | "region" | "difficulty" | "description" |
  "planned_start_date" | "planned_end_date" | "expected_cost" | "participant_count"> & {stop_count: number};

export default function AdminPlannedTreksPage() {
  const [treks, setTreks] = useState<Submission[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    proxyFetch<Submission[]>("admin/planned-treks")
      .then(setTreks)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleApprove(id: string, free: boolean) {
    if (!confirm(free ? "Publish this community trek with free booking?" : "Publish this paid trek?")) return;
    setBusy(true);
    try {
      const res = await proxyFetch<{ detail: string; trek_id: string }>(`admin/planned-treks/${id}/approve?approve_free=${free}`, { method: "POST" });
      alert(`Approved. Official trek ID: ${res.trek_id}`);
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Approve failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleReject(id: string) {
    if (!confirm("Reject this plan?")) return;
    setBusy(true);
    try {
      await proxyFetch(`admin/planned-treks/${id}/reject`, { method: "POST" });
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Reject failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">Planned Trek Reviews</h1>
      {error ? <p role="alert">{error}</p> : treks.length === 0 ? (
        <p className="text-sm text-gray-600">No plans awaiting review.</p>
      ) : (
        <ul className="flex flex-col gap-4">
          {treks.map((t) => (
            <li key={t.id} className="border rounded-lg p-4">
              <p className="font-semibold">{t.name}</p>
              <p className="text-sm text-gray-600 mt-0.5">
                {t.region} · {t.difficulty} · {t.planned_start_date} → {t.planned_end_date}
              </p>
              <p className="text-sm text-gray-600">
                Expected cost: ₹{t.expected_cost} · {t.participant_count} participant{t.participant_count > 1 ? "s" : ""}
              </p>
              <p className="text-sm text-gray-500 mt-1">{t.description}</p>
              {t.stop_count > 0 && (
                <p className="text-sm text-gray-600 mt-1">{t.stop_count} itinerary stop{t.stop_count > 1 ? "s" : ""}</p>
              )}
              <div className="flex flex-wrap gap-3 mt-3">
                <button disabled={busy} onClick={() => handleApprove(t.id, t.expected_cost === 0)} className="bg-green-700 text-white text-sm rounded px-4 py-1.5">
                  {t.expected_cost === 0 ? "Approve as free trek" : "Approve"}
                </button>
                <button disabled={busy} onClick={() => handleReject(t.id)} className="bg-red-600 text-white text-sm rounded px-4 py-1.5">Reject</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
