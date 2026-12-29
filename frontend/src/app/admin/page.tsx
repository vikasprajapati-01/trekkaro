"use client";
import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "@/components/Loading";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import { Trek } from "@/lib/types";
import TrekForm, { TrekFormValues } from "@/components/TrekForm";

export default function AdminPage() {
  const { user, loading } = useAuth();
  const [treks, setTreks] = useState<Trek[] | null>(null);
  const [error, setError] = useState("");
  const [deleting,setDeleting] = useState("");
  const [message,setMessage] = useState("");
  const [formKey, setFormKey] = useState(0);

  const loadTreks = useCallback((signal?: AbortSignal) =>
    proxyFetch<Trek[]>("admin/treks", { signal }).then(setTreks)
      .catch((e: Error) => { if (!signal?.aborted) setError(e.message); }), []);

  useEffect(() => {
    if (user?.role !== "admin") return;
    const controller = new AbortController();
    void loadTreks(controller.signal);
    return () => controller.abort();
  }, [user, loadTreks]);

  async function createTrek(values: TrekFormValues) {
    await proxyFetch("admin/treks", { method: "POST", body: JSON.stringify(values) });
    setMessage("Trek created.");
    setFormKey((k) => k + 1); // remounts the form, which clears it
    await loadTreks();
  }

  async function deleteTrek(id: string) {
    if (deleting || !confirm("Delete this trek?")) return;
    setDeleting(id);
    setError("");
    setMessage("");
    try {
      await proxyFetch(`admin/treks/${id}`, { method: "DELETE" });
      setMessage("Trek deleted.");
      await loadTreks();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setDeleting("");
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user || user.role !== "admin") return <main className="p-8">Admins only.</main>;

  return (
    <main className="p-8 max-w-full mx-auto grid md:grid-cols-2 gap-8">
      <section>
        <h1 className="text-2xl font-bold mb-4">Treks</h1>
        <Link href="/admin/bookings" className="underline text-sm block mb-3">View all bookings</Link>
        <p role="status">{message}</p>
        {error && <p role="alert" className="text-red-600 text-sm mb-2">{error}</p>}
        <ul className="flex flex-col gap-2">
          {!treks && !error && <li><Skeleton label="Loading treks…"/></li>}
          {treks?.length === 0 && <li>No treks yet.</li>}
          {treks?.map((t) => (
            <li key={t.id} className="border rounded p-3 row">
              <div>
                <p className="font-medium">{t.name}</p>
                <p className="text-sm text-gray-600">{t.region} · {t.difficulty}</p>
                <p className="text-sm">AI index · {t.embedding_status ?? "unknown"}</p>
              </div>
              <div className="flex gap-3 text-sm">
                <Link href={`/admin/treks/${t.id}`} className="underline">Manage</Link>
                <button disabled={!!deleting} onClick={() => deleteTrek(t.id)} className="text-red-600">{deleting === t.id ? "Deleting…" : "Delete"}</button>
              </div>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <h2 className="text-xl font-semibold mb-4">Add trek</h2>
        <TrekForm key={formKey} submitLabel="Create trek" onSubmit={createTrek} />
      </section>
    </main>
  );
}
