"use client";
import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "@/components/Loading";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import { Batch, Trek } from "@/lib/types";
import TrekForm, { TrekFormValues } from "@/components/TrekForm";

const emptyBatch = { start_date: "", end_date: "", price: "", seats_total: "", guide_name: "" };

export default function AdminTrekPage() {
  const { id } = useParams<{ id: string }>();
  const { user, loading } = useAuth();
  const [trek, setTrek] = useState<Trek | null>(null);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [editing, setEditing] = useState<Batch | null>(null);
  const [batchForm, setBatchForm] = useState(emptyBatch);
  const [error, setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [notice,setNotice] = useState("");
  const [saved, setSaved] = useState(false);

  const load = useCallback((signal?: AbortSignal) =>
    Promise.all([
      proxyFetch<Trek>(`treks/${id}`, { signal }),
      proxyFetch<Batch[]>(`admin/treks/${id}/batches`, { signal }),
    ]).then(([t, b]) => {
      setTrek(t);
      setBatches(b);
    }).catch((e: Error) => { if (!signal?.aborted) setError(e.message); }), [id]);

  useEffect(() => {
    if (user?.role !== "admin") return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, load]);

  async function updateTrek(values: TrekFormValues) {
    await proxyFetch(`admin/treks/${id}`, { method: "PUT", body: JSON.stringify(values) });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  }

  async function addBatch(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      await proxyFetch(editing ? `admin/batches/${editing.id}` : `admin/treks/${id}/batches`, {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          start_date: batchForm.start_date,
          end_date: batchForm.end_date,
          price: editing?.approved_free && Number(batchForm.price) === 0 ? undefined : Number(batchForm.price),
          seats_total: Number(batchForm.seats_total),
          guide_name: batchForm.guide_name || null,
        }),
      });
      setNotice(editing ? "Batch updated." : "Batch added.");
      setEditing(null);
      setBatchForm(emptyBatch);
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteBatch(batchId: string) {
    if (busy || !confirm("Delete this batch?")) return;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      await proxyFetch(`admin/batches/${batchId}`, { method: "DELETE" });
      setNotice("Batch deleted.");
      if (editing?.id === batchId) { setEditing(null); setBatchForm(emptyBatch); }
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user || user.role !== "admin") return <main className="p-8">Admins only.</main>;

  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(new Date());
  const input = "border rounded px-3 py-2";
  const setB = (key: keyof typeof emptyBatch) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setBatchForm({ ...batchForm, [key]: e.target.value });

  return (
    <main className="p-8 max-w-5xl mx-auto">
      <Link href="/admin" className="text-sm underline">← Back to treks</Link>
      {error && <p role="alert" className="text-red-600 text-sm mt-2">{error}</p>}
      {!trek ? (
        error ? null : <Skeleton label="Loading departures…"/>
      ) : (
        <div className="grid md:grid-cols-2 gap-8 mt-4">
          <section>
            <h1 className="text-2xl font-bold mb-4">Edit trek</h1>
            <TrekForm initial={trek} submitLabel="Save changes" onSubmit={updateTrek} />
            {saved && <p className="text-green-700 text-sm mt-2" role="status">Saved.</p>}
          </section>

          <section>
            <h2 className="text-xl font-semibold mb-4">Batches</h2>
            <ul className="flex flex-col gap-2 mb-6">
              {batches.length === 0 && <li className="text-sm text-gray-600">No batches yet.</li>}
              {batches.map((b) => (
                <li key={b.id} className="border rounded p-3 text-sm flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium">
                      {b.start_date} → {b.end_date}
                      {b.end_date < today && <span className="ml-2 text-gray-500">(ended)</span>}
                    </p>
                    <p className="text-gray-600">
                      ₹{b.price} · {b.seats_available}/{b.seats_total} seats left
                      {b.guide_name ? ` · ${b.guide_name}` : ""}
                    </p>
                  </div>
                  <a href="#batch" className="underline p-2" onClick={() => {
                    setEditing(b);
                    setBatchForm({ ...b, guide_name: b.guide_name ?? "", price: String(b.price), seats_total: String(b.seats_total) });
                  }}>Edit</a>
                  <button disabled={busy} onClick={() => deleteBatch(b.id)} className="text-red-600">Delete</button>
                </li>
              ))}
            </ul>

            <p role="status">{notice}</p>
            <h3 id="batch" className="font-semibold mb-2">{editing ? "Edit batch" : "Add batch"}</h3>
            <form onSubmit={addBatch} className="flex flex-col gap-3">
              <label>Start date<input aria-label="Start date" type="date" value={batchForm.start_date} onChange={setB("start_date")} className={input} required /></label>
              <label>End date<input aria-label="End date" type="date" value={batchForm.end_date} onChange={setB("end_date")} className={input} required /></label>
              <label>Price (₹)<input type="number" min={editing?.approved_free ? 0 : 1} step="0.01" aria-label="Price (₹)" placeholder="Price (₹)" value={batchForm.price} onChange={setB("price")} className={input} required /></label>
              <label>Total seats<input type="number" min={1} aria-label="Total seats" placeholder="Total seats" value={batchForm.seats_total} onChange={setB("seats_total")} className={input} required /></label>
              <label>Guide name (optional)<input aria-label="Guide name (optional)" placeholder="Guide name (optional)" value={batchForm.guide_name} onChange={setB("guide_name")} className={input} /></label>
              <button disabled={busy} type="submit" className="bg-gray-900 text-white rounded py-2">{busy ? "Updating…" : editing ? "Save batch" : "Add batch"}</button>
              {editing && <button type="button" onClick={() => { setEditing(null); setBatchForm(emptyBatch); }}>Cancel edit</button>}
            </form>
          </section>
        </div>
      )}
    </main>
  );
}
