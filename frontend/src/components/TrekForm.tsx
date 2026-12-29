"use client";
import { useState } from "react";

export interface TrekFormValues {
  name: string;
  description: string;
  difficulty: string;
  altitude: number | null;
  duration_days: number;
  season: string | null;
  region: string;
  tags: string | null;
}

interface Props {
  initial?: Partial<Omit<TrekFormValues, "tags" | "altitude" | "season">> & {
    tags?: string | null; altitude?: number | null; season?: string | null;
  };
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
    if (saving) return;
    setError("");
    setSaving(true);
    try {
      await onSubmit({
        ...f,
        tags: f.tags.trim() || null,
        altitude: f.altitude ? Number(f.altitude) : null,
        season: f.season.trim() || null,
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
      <label>Name<input aria-label="Name" placeholder="Name" value={f.name} onChange={set("name")} className={input} required /></label>
      <label>Description<textarea aria-label="Description" placeholder="Description" value={f.description} onChange={set("description")} className={input} required /></label>
      <label>Difficulty<select aria-label="Difficulty" value={f.difficulty} onChange={set("difficulty")} className={input}>
        <option>Easy</option>
        <option>Moderate</option>
        <option>Hard</option>
        <option>Extreme</option>
      </select></label>
      <label>Altitude (m)<input type="number" min={0} aria-label="Altitude (m)" placeholder="Altitude (m)" value={f.altitude} onChange={set("altitude")} className={input} required={!initial} /></label>
      <label>Duration (days)<input type="number" min={1} aria-label="Duration (days)" placeholder="Duration (days)" value={f.duration_days} onChange={set("duration_days")} className={input} required /></label>
      <label>Season (e.g. Autumn)<input aria-label="Season (e.g. Autumn)" placeholder="Season (e.g. Autumn)" value={f.season} onChange={set("season")} className={input} required={!initial} /></label>
      <label>Region<input aria-label="Region" placeholder="Region" value={f.region} onChange={set("region")} className={input} required /></label>
      <label>Tags (comma separated)<input aria-label="Tags (comma separated)" placeholder="Tags (comma separated)" value={f.tags} onChange={set("tags")} className={input} /></label>
      {error && <p role="alert" className="text-red-600 text-sm">{error}</p>}
      <button type="submit" disabled={saving} className="bg-gray-900 text-white rounded py-2 disabled:opacity-50">
        {saving ? "Saving..." : submitLabel}
      </button>
    </form>
  );
}
