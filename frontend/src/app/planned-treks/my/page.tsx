"use client";
import { useEffect, useState } from "react";
import { PageSkeleton } from "@/components/Loading";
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
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState("");
  const [failure,setFailure] = useState("");

  useEffect(() => {
    proxyFetch<PlannedTrek[]>("planned-treks/my")
      .then(setTreks)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleDelete(id: string) {
    if (submitting || !confirm("Delete this plan?")) return;
    setSubmitting(id);
    setFailure("");
    try {
      await proxyFetch(`planned-treks/${id}`, { method: "DELETE" });
      setTreks((prev) => prev.filter((t) => t.id !== id));
    } catch (e: unknown) {
      setFailure(e instanceof Error ? e.message : "Delete failed");
    } finally {
      setSubmitting("");
    }
  }

  async function handleSubmit(id: string) {
    if (submitting) return;
    setSubmitting(id);
    setFailure("");
    try {
      const updated = await proxyFetch<PlannedTrek>(`planned-treks/${id}/submit`, { method: "POST" });
      setTreks((prev) => prev.map((t) => (t.id === id ? updated : t)));
    } catch (e: unknown) {
      setFailure(e instanceof Error ? e.message : "Submit failed");
    } finally {
      setSubmitting("");
    }
  }

  if (loading) return <PageSkeleton label="Loading your plans…"/>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <div className="section-heading">
        <h1 className="text-2xl font-bold">My Trek Plans</h1>
        <Link href="/planned-treks/new" className="bg-gray-900 text-white text-sm rounded px-4 py-2">
          + New plan
        </Link>
      </div>

      {failure && <p role="alert">{failure}</p>}
      {error ? <p role="alert">{error} <a href="">Retry</a></p> : treks.length === 0 ? (
        <p className="text-sm text-gray-600">No plans yet.</p>
      ) : (
        <ul className="flex flex-col gap-4">
          {treks.some(t => t.status === "draft") && <li className="text-sm text-gray-700">
            Submitting locks your draft. If approved, the trek name, description, region, difficulty,
            dates, price and capacity will appear in the catalogue, even for a private plan.
            Keep personal details in private notes and participant fields.
          </li>}
          {treks.map((t) => (
            <li key={t.id} className="border rounded-lg p-4">
              <div className="row">
                <div>
                  <p className="font-semibold">{t.name}</p>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {t.region} · {t.difficulty} · {t.planned_start_date} → {t.planned_end_date}
                  </p>
                  <span className={`inline-block mt-1 text-xs rounded px-2 py-0.5 capitalize ${statusColor[t.status] ?? ""}`}>
                    {t.status}
                  </span>
                </div>
                <div className="flex gap-2 flex-wrap justify-end">
                  <Link href={`/planned-treks/${t.id}`} className="text-sm underline">View</Link>
                  {t.status === "draft" && (
                    <>
                      <Link href={`/planned-treks/${t.id}/edit`} className="text-sm underline">Edit</Link>
                      <button disabled={!!submitting} onClick={() => handleSubmit(t.id)} className="text-sm underline text-blue-700">{submitting === t.id ? "Updating…" : "Submit"}</button>
                      <button disabled={!!submitting} onClick={() => handleDelete(t.id)} className="text-sm underline text-red-600">Delete</button>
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
