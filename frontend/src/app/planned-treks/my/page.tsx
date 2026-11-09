"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

const statusColor: Record<string, string> = {
  draft: "bg-gray-100 text-gray-700",
  submitted: "bg-yellow-100 text-yellow-800",
  approved: "bg-green-100 text-green-800",
  rejected: "bg-red-100 text-red-700",
};

export default function MyPlannedTreksPage() {
  const [treks, setTreks] = useState<PlannedTrek[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    proxyFetch<PlannedTrek[]>("planned-treks/my")
      .then(setTreks)
      .catch(() => setTreks([]))
      .finally(() => setLoading(false));
  }, []);

  async function handleDelete(id: string) {
    if (!confirm("Delete this plan?")) return;
    try {
      await proxyFetch(`planned-treks/${id}`, { method: "DELETE" });
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Delete failed");
    }
  }

  async function handleSubmit(id: string) {
    try {
      const updated = await proxyFetch<PlannedTrek>(`planned-treks/${id}/submit`, { method: "POST" });
      setTreks((prev) => prev.map((t) => (t.id === id ? updated : t)));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Submit failed");
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">My Trek Plans</h1>
        <Link href="/planned-treks/new" className="bg-gray-900 text-white text-sm rounded px-4 py-2">
          + New plan
        </Link>
      </div>

      {treks.length === 0 ? (
        <p className="text-sm text-gray-600">No plans yet.</p>
      ) : (
        <ul className="flex flex-col gap-4">
          {treks.map((t) => (
            <li key={t.id} className="border rounded-lg p-4">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="font-semibold">{t.name}</p>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {t.region} · {t.difficulty} · {t.planned_start_date} → {t.planned_end_date}
                  </p>
                  <span className={`inline-block mt-1 text-xs rounded px-2 py-0.5 capitalize ${statusColor[t.status] ?? ""}`}>
                    {t.status}
                  </span>
                </div>
                <div className="flex gap-2 shrink-0 flex-wrap justify-end">
                  <Link href={`/planned-treks/${t.id}`} className="text-sm underline">View</Link>
                  {t.status === "draft" && (
                    <>
                      <Link href={`/planned-treks/${t.id}/edit`} className="text-sm underline">Edit</Link>
                      <button onClick={() => handleSubmit(t.id)} className="text-sm underline text-blue-700">Submit</button>
                      <button onClick={() => handleDelete(t.id)} className="text-sm underline text-red-600">Delete</button>
                    </>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}