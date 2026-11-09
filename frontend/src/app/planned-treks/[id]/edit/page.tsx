"use client";
import { useEffect, useState } from "react";
import { useRouter, useParams } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

export default function EditPlannedTrekPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [trek, setTrek] = useState<PlannedTrek | null>(null);
  const [f, setF] = useState({
    name: "", description: "", region: "", start_point: "", end_point: "",
    planned_start_date: "", planned_end_date: "", difficulty: "Moderate",
    expected_cost: "", participant_count: "1", notes: "", visibility: "private",
  });
  const [stopLocation, setStopLocation] = useState("");
  const [stopNotes, setStopNotes] = useState("");
  const [stopDate, setStopDate] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    proxyFetch<PlannedTrek>(`planned-treks/${id}`)
      .then((pt) => {
        setTrek(pt);
        setF({
          name: pt.name, description: pt.description, region: pt.region,
          start_point: pt.start_point, end_point: pt.end_point,
          planned_start_date: pt.planned_start_date, planned_end_date: pt.planned_end_date,
          difficulty: pt.difficulty, expected_cost: String(pt.expected_cost),
          participant_count: String(pt.participant_count), notes: pt.notes ?? "",
          visibility: pt.visibility,
        });
      })
      .catch(() => router.push("/planned-treks/my"));
  }, [id, router]);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setF((prev) => ({ ...prev, [k]: e.target.value }));

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const updated = await proxyFetch<PlannedTrek>(`planned-treks/${id}`, {
        method: "PUT",
        body: JSON.stringify({
          ...f,
          expected_cost: parseFloat(f.expected_cost),
          participant_count: parseInt(f.participant_count),
        }),
      });
      setTrek(updated);
      setError("");
      alert("Saved!");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function handleAddStop(e: React.FormEvent) {
    e.preventDefault();
    if (!trek) return;
    const nextOrder = (trek.stops.length > 0 ? Math.max(...trek.stops.map((s) => s.order)) : 0) + 1;
    try {
      const updated = await proxyFetch<PlannedTrek>(`planned-treks/${id}`, { method: "GET" });
      const stop = await proxyFetch(`planned-treks/${id}/stops`, {
        method: "POST",
        body: JSON.stringify({
          order: nextOrder,
          location: stopLocation,
          notes: stopNotes || null,
          planned_date: stopDate || null,
        }),
      });
      setTrek({ ...updated, stops: [...updated.stops, stop as typeof updated.stops[0]] });
      setStopLocation(""); setStopNotes(""); setStopDate("");
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to add stop");
    }
  }

  async function handleDeleteStop(stopId: string) {
    if (!trek) return;
    try {
      await proxyFetch(`planned-treks/${id}/stops/${stopId}`, { method: "DELETE" });
      setTrek({ ...trek, stops: trek.stops.filter((s) => s.id !== stopId) });
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to delete stop");
    }
  }

  if (!trek) return <main className="p-8">Loading...</main>;
  if (trek.status !== "draft") {
    return (
      <main className="p-8 max-w-xl mx-auto">
        <p className="text-gray-600">This plan is {trek.status} and cannot be edited.</p>
        <button onClick={() => router.back()} className="mt-4 underline text-sm">Go back</button>
      </main>
    );
  }

  return (
    <main className="p-8 max-w-xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">Edit Trek Plan</h1>

      <form onSubmit={handleSave} className="flex flex-col gap-4 mb-10">
        {[
          { label: "Name", key: "name" },
          { label: "Region", key: "region" },
          { label: "Start point", key: "start_point" },
          { label: "End point", key: "end_point" },
        ].map(({ label, key }) => (
          <div key={key}>
            <label className="block text-sm font-medium mb-1">{label}</label>
            <input value={(f as Record<string,string>)[key]} onChange={set(key)} className="border rounded px-3 py-2 w-full" required />
          </div>
        ))}
        <div>
          <label className="block text-sm font-medium mb-1">Description</label>
          <textarea value={f.description} onChange={set("description")} className="border rounded px-3 py-2 w-full h-24 resize-none" required />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">Start date</label>
            <input type="date" value={f.planned_start_date} onChange={set("planned_start_date")} className="border rounded px-3 py-2 w-full" required />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">End date</label>
            <input type="date" value={f.planned_end_date} onChange={set("planned_end_date")} className="border rounded px-3 py-2 w-full" required />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">Difficulty</label>
            <select value={f.difficulty} onChange={set("difficulty")} className="border rounded px-3 py-2 w-full">
              {["Easy", "Moderate", "Hard", "Extreme"].map((d) => <option key={d}>{d}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Visibility</label>
            <select value={f.visibility} onChange={set("visibility")} className="border rounded px-3 py-2 w-full">
              <option value="private">Private</option>
              <option value="public">Public</option>
            </select>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">Expected cost (₹)</label>
            <input type="number" min="0" value={f.expected_cost} onChange={set("expected_cost")} className="border rounded px-3 py-2 w-full" required />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Participants</label>
            <input type="number" min="1" value={f.participant_count} onChange={set("participant_count")} className="border rounded px-3 py-2 w-full" required />
          </div>
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">Notes (optional)</label>
          <textarea value={f.notes} onChange={set("notes")} className="border rounded px-3 py-2 w-full h-20 resize-none" />
        </div>
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button type="submit" disabled={saving} className="bg-gray-900 text-white rounded py-2 disabled:opacity-50">
          {saving ? "Saving..." : "Save changes"}
        </button>
      </form>

      <section className="border-t pt-6">
        <h2 className="text-lg font-semibold mb-4">Itinerary stops ({trek.stops.length})</h2>
        {trek.stops.length > 0 && (
          <ul className="flex flex-col gap-2 mb-4">
            {trek.stops.map((s) => (
              <li key={s.id} className="border rounded p-3 flex items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-medium">Stop {s.order}: {s.location}</p>
                  {s.notes && <p className="text-xs text-gray-500">{s.notes}</p>}
                  {s.planned_date && <p className="text-xs text-gray-400">{s.planned_date}</p>}
                </div>
                <button onClick={() => handleDeleteStop(s.id)} className="text-xs text-red-600 underline shrink-0">Remove</button>
              </li>
            ))}
          </ul>
        )}
        <form onSubmit={handleAddStop} className="flex flex-col gap-2">
          <input placeholder="Location *" value={stopLocation} onChange={(e) => setStopLocation(e.target.value)} className="border rounded px-3 py-2 text-sm" required />
          <input placeholder="Notes (optional)" value={stopNotes} onChange={(e) => setStopNotes(e.target.value)} className="border rounded px-3 py-2 text-sm" />
          <input type="date" value={stopDate} onChange={(e) => setStopDate(e.target.value)} className="border rounded px-3 py-2 text-sm" />
          <button type="submit" className="bg-gray-800 text-white text-sm rounded py-2">Add stop</button>
        </form>
      </section>

      <div className="mt-6">
        <button onClick={() => router.push("/planned-treks/my")} className="text-sm underline">← Back to my plans</button>
      </div>
    </main>
  );
}