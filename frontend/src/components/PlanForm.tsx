"use client";

import { useState } from "react";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek } from "@/lib/types";

export default function PlanForm({ initial, onSave }: {
  initial?: PlannedTrek; onSave: (plan: PlannedTrek) => void;
}) {
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    const input = Object.fromEntries(new FormData(event.currentTarget));
    const names = String(input.participant_names).split("\n").map(n => n.trim()).filter(Boolean);
    if (names.length > Number(input.participant_count)) {
      setMessage("There are more names than participants. Check your group size.");
      return;
    }
    setSaving(true);
    setMessage("");
    try {
      const plan = await proxyFetch<PlannedTrek>(`planned-treks/${initial?.id ?? ""}`, {
        method: initial ? "PUT" : "POST",
        body: JSON.stringify({ ...input, participant_names: names, participant_count: Number(input.participant_count),
          expected_cost: Number(input.expected_cost), notes: input.notes || null }),
      });
      setMessage("Draft saved.");
      onSave(plan);
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} className="plan-form grid gap-4">
      <h2>Route details</h2>
      <label>Plan name<input name="name" required defaultValue={initial?.name} /></label>
      <label>Region<input name="region" required defaultValue={initial?.region} /></label>
      <label>Description<textarea name="description" required defaultValue={initial?.description} /></label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label>Start point<input name="start_point" required defaultValue={initial?.start_point} /></label>
        <label>End point<input name="end_point" required defaultValue={initial?.end_point} /></label>
        <label>Start date<input type="date" name="planned_start_date" required defaultValue={initial?.planned_start_date} /></label>
        <label>End date<input type="date" name="planned_end_date" required defaultValue={initial?.planned_end_date} /></label>
        <label>Difficulty<select name="difficulty" defaultValue={initial?.difficulty ?? "Moderate"}>
          {["Easy", "Moderate", "Hard", "Extreme"].map(level => <option key={level}>{level}</option>)}
        </select></label>
        <label>Visibility<select name="visibility" defaultValue={initial?.visibility ?? "private"}>
          <option value="private">Private</option><option value="public">Public</option>
        </select></label>
        <label>Expected cost per person (₹)<input name="expected_cost" type="number" min="0" step="0.01" required defaultValue={initial?.expected_cost} /></label>
        <label>Group size<input name="participant_count" type="number" min="1" max="1000" required defaultValue={initial?.participant_count ?? 1} /></label>
      </div>
      <p className="text-sm">Enter ₹0 to request a free community trek. An admin must approve it before anyone can book.</p>
      <h2 className="mt-4">Your group</h2>
      <label>Participant names (optional, one per line)
        <textarea name="participant_names" defaultValue={initial?.participant_names.join("\n")} />
      </label>
      <label>Private notes<textarea name="notes" defaultValue={initial?.notes ?? ""} /></label>
      <p className="text-sm">Keep personal details out of the description. Admins can see all details when you submit for review.</p>
      <p role="status">{message}</p>
      <button disabled={saving} className="rounded bg-gray-900 text-white py-3">
        {saving ? "Saving…" : initial ? "Save changes" : "Create draft"}
      </button>
    </form>
  );
}
