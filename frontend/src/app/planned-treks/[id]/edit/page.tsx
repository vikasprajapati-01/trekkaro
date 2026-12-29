"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { LoadError, PageSkeleton } from "@/components/Loading";
import Link from "next/link";
import PlanForm from "@/components/PlanForm";
import { proxyFetch } from "@/lib/client-api";
import { ItineraryStop, PlannedTrek } from "@/lib/types";

export default function EditPlanPage() {
  const { id } = useParams<{ id: string }>();
  const path = `planned-treks/${id}`;
  const [plan, setPlan] = useState<PlannedTrek>();
  const [editing, setEditing] = useState<ItineraryStop>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    proxyFetch<PlannedTrek>(path).then(setPlan).catch((e: Error) => setError(e.message));
  }, [path]);

  async function changeStop(stopId?: string, values?: FormData) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const data = values && Object.fromEntries(values);
      await proxyFetch(`${path}/stops${stopId ? "/" + stopId : ""}`, {
        method: !data ? "DELETE" : stopId ? "PUT" : "POST",
        body: data ? JSON.stringify({ ...data, order: Number(data.order), planned_date: data.planned_date || null }) : undefined,
      });
      setEditing(undefined);
      setPlan(await proxyFetch<PlannedTrek>(path));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!plan) return error ? <LoadError message={error}/> : <PageSkeleton label="Loading draft…"/>;
  if (plan.status !== "draft") return <main className="p-6">Only your own drafts can be edited.</main>;
  return <main className="mx-auto max-w-2xl p-6">
    <Link href="/planned-treks/my" className="underline">Back to my plans</Link>
    <h1 className="text-3xl font-semibold my-6">Edit draft</h1>
    <PlanForm initial={plan} onSave={setPlan} />
    <h2 className="text-xl font-semibold mt-10">Itinerary</h2>
    <ol className="itinerary">
      {plan.stops.map(s => <li key={s.id} className="flex flex-wrap gap-3 py-4">
        <div className="grow">{s.order}. {s.location} {s.planned_date}<p>{s.notes}</p></div>
        <button disabled={busy} className="underline" onClick={() => setEditing(s)}>Edit</button>
        <button disabled={busy} className="underline text-red-700" onClick={() => { if (confirm("Remove this stop?")) void changeStop(s.id); }}>Remove</button>
      </li>)}
    </ol>
    {error && <p role="alert">{error}</p>}
    <form key={editing?.id ?? plan.stops.length} className="grid gap-3 plan-form mt-4"
      onSubmit={e => { e.preventDefault(); void changeStop(editing?.id, new FormData(e.currentTarget)); }}>
      <label>Stop number<input type="number" name="order" min={1} defaultValue={editing?.order ?? Math.max(0, ...plan.stops.map(s => s.order)) + 1} required /></label>
      <label>Location<input name="location" defaultValue={editing?.location} required /></label>
      <label>Date (optional)<input name="planned_date" type="date" defaultValue={editing?.planned_date ?? ""} /></label>
      <label>Notes (optional)<input name="notes" defaultValue={editing?.notes ?? ""} /></label>
      <button disabled={busy} className="bg-gray-900 text-white py-3 rounded">{busy ? "Saving…" : editing ? "Update stop" : "Add stop"}</button>
      {editing && <button type="button" onClick={() => setEditing(undefined)}>Cancel edit</button>}
    </form>
  </main>;
}
