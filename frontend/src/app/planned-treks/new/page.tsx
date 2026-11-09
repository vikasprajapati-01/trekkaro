"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

export default function NewPlannedTrekPage() {
  const router = useRouter();
  const [f, setF] = useState({
    name: "", description: "", region: "", start_point: "", end_point: "",
    planned_start_date: "", planned_end_date: "", difficulty: "Moderate",
    expected_cost: "", participant_count: "1", notes: "", visibility: "private",
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setF((prev) => ({ ...prev, [k]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const pt = await proxyFetch<PlannedTrek>("planned-treks/", {
        method: "POST",
        body: JSON.stringify({
          ...f,
          expected_cost: parseFloat(f.expected_cost),
          participant_count: parseInt(f.participant_count),
          participant_names: [],
        }),
      });
      router.push(`/planned-treks/${pt.id}/edit`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create plan");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="p-8 max-w-xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">New Trek Plan</h1>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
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
          {saving ? "Creating..." : "Create plan"}
        </button>
      </form>
    </main>
  );
}