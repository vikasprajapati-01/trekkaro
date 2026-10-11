"use client";
import { useState } from "react";

export interface TrekFormValues {
  name: string;
  description: string;
  difficulty: string;
  altitude: number;
  duration_days: number;
  season: string;
  region: string;
  tags: string;
}

interface Props {
    initial?: Partial<Omit<TrekFormValues, "tags">> & { tags?: string | null };
  submitLabel: string;
  onSubmit: (values: TrekFormValues) => Promise<void>;
}

export default function TrekForm({ initial, submitLabel, onSubmit }: Props) {
  const [f, setF] = useState({
    name: initial?.name ?? "",
    description: initial?.description ?? "",
    difficulty: initial?.difficulty ?? "Moderate",
    altitude: String(initial?.altitude ?? ""),
    duration_days: String(initial?.duration_days ?? ""),
    season: initial?.season ?? "",
    region: initial?.region ?? "",
    tags: initial?.tags ?? "",
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const set =
    (key: keyof typeof f) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
      setF({ ...f, [key]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await onSubmit({
        ...f,
        altitude: Number(f.altitude),
        duration_days: Number(f.duration_days),
      });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  const input = "border rounded px-3 py-2";

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <input placeholder="Name" value={f.name} onChange={set("name")} className={input} required />
      <textarea placeholder="Description" value={f.description} onChange={set("description")} className={input} required />
      <select value={f.difficulty} onChange={set("difficulty")} className={input}>
        <option>Easy</option>
        <option>Moderate</option>
        <option>Hard</option>
      </select>
      <input type="number" min={0} placeholder="Altitude (m)" value={f.altitude} onChange={set("altitude")} className={input} required />
      <input type="number" min={1} placeholder="Duration (days)" value={f.duration_days} onChange={set("duration_days")} className={input} required />
      <input placeholder="Season (e.g. Autumn)" value={f.season} onChange={set("season")} className={input} required />
      <input placeholder="Region" value={f.region} onChange={set("region")} className={input} required />
      <input placeholder="Tags (comma separated)" value={f.tags} onChange={set("tags")} className={input} />
      {error && <p className="text-red-600 text-sm">{error}</p>}
      <button type="submit" disabled={saving} className="bg-gray-900 text-white rounded py-2 disabled:opacity-50">
        {saving ? "Saving..." : submitLabel}
      </button>
    </form>
  );
}