"use client";
import { useEffect, useState } from "react";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

export default function AdminPlannedTreksPage() {
  const [treks, setTreks] = useState<PlannedTrek[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    proxyFetch<PlannedTrek[]>("admin/planned-treks")
      .then(setTreks)
      .catch(() => setTreks([]))
      .finally(() => setLoading(false));
  }, []);

  async function handleApprove(id: string) {
    try {
      const res = await proxyFetch<{ detail: string; trek_id: string }>(`admin/planned-treks/${id}/approve`, { method: "POST" });
      alert(`Approved. Official trek ID: ${res.trek_id}`);
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Approve failed");
    }
  }

  async function handleReject(id: string) {
    if (!confirm("Reject this plan?")) return;
    try {
      await proxyFetch(`admin/planned-treks/${id}/reject`, { method: "POST" });
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Reject failed");
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">Planned Trek Reviews</h1>
      {treks.length === 0 ? (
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
              {t.stops.length > 0 && (
                <p className="text-xs text-gray-400 mt-1">{t.stops.length} itinerary stop{t.stops.length > 1 ? "s" : ""}</p>
              )}
              <div className="flex gap-3 mt-3">
                <button onClick={() => handleApprove(t.id)} className="bg-green-700 text-white text-sm rounded px-4 py-1.5">Approve</button>
                <button onClick={() => handleReject(t.id)} className="bg-red-600 text-white text-sm rounded px-4 py-1.5">Reject</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}