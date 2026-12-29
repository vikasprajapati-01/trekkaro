"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek, PublicPlannedTrek } from "@/lib/types";

type Plan = PublicPlannedTrek | PlannedTrek;

export default function PlannedTrekDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [trek, setTrek] = useState<Plan | null>(null);
  const [liked, setLiked] = useState(false);
  const [loggedIn, setLoggedIn] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    proxyFetch<Plan>(`planned-treks/${id}`)
      .then(async (plan) => {
        setTrek(plan);
        if (plan.visibility !== "public" || ("status" in plan && plan.status === "rejected")) return;
        const me = await fetch("/api/auth/me");
        if (me.status === 401) return;
        if (!me.ok) throw new Error("Unable to check session.");
        if (!(await me.json())) return;
        const result = await proxyFetch<{ liked: boolean }>(`planned-treks/${id}/like`);
        setLiked(result.liked);
        setLoggedIn(true);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  async function toggleLike() {
    if (!trek) return;
    const method = liked ? "DELETE" : "POST";
    setBusy(true);
    setError("");
    try {
      const result = await proxyFetch<{ liked: boolean; likes_count: number }>(`planned-treks/${id}/like`, { method });
      setLiked(result.liked);
      setTrek({ ...trek, likes_count: result.likes_count });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!trek) return <main className="p-8 text-gray-600" role="alert">{error || "Trek not found."}</main>;

  return (
    <main className="p-8 max-w-2xl mx-auto">
      <h1 className="text-3xl font-bold">{trek.name}</h1>
      {error && <p role="alert">{error}</p>}
      <p className="text-gray-600 mt-1">{trek.region} · {trek.difficulty}</p>
      {"user_id" in trek && <p className="text-sm text-gray-500 mt-1">
        {trek.planned_start_date} → {trek.planned_end_date} · {trek.participant_count} participant{trek.participant_count > 1 ? "s" : ""}
      </p>}
      <p className="mt-4">{trek.description}</p>
      {"user_id" in trek && <p className="text-sm text-gray-600 mt-2">
        Start: {trek.start_point} · End: {trek.end_point}
      </p>}
      <p className="text-sm text-gray-600 mt-1">Expected cost: ₹{trek.expected_cost}</p>
      {"user_id" in trek && trek.notes && <p className="text-sm text-gray-500 mt-2 italic">{trek.notes}</p>}

      {loggedIn && trek.visibility === "public" && (!("status" in trek) || trek.status !== "rejected") && (
        <button disabled={busy} aria-pressed={liked} onClick={toggleLike} className="mt-4 flex items-center gap-2 border rounded-lg px-4 py-2 text-sm hover:bg-gray-50">
          <span className="text-lg">{liked ? "♥" : "♡"}</span>
          {trek.likes_count} {liked ? "Unlike" : "Like"}
        </button>
      )}

      {"user_id" in trek && trek.stops.length > 0 && (
        <section className="mt-8">
          <h2 className="text-xl font-semibold mb-3">Itinerary</h2>
          <ol className="flex flex-col gap-3">
            {trek.stops.map((s) => (
              <li key={s.id} className="border-l-4 border-gray-300 pl-4">
                <p className="font-medium text-sm">Stop {s.order}: {s.location}</p>
                {s.notes && <p className="text-xs text-gray-500">{s.notes}</p>}
                {s.planned_date && <p className="text-xs text-gray-400">{s.planned_date}</p>}
              </li>
            ))}
          </ol>
        </section>
      )}
    </main>
  );
}
