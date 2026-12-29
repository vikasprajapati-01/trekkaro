"use client";
import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/useAuth";
import { PageSkeleton, LoadError } from "@/components/Loading";
import { useParams } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { PlannedTrek, PublicPlannedTrek } from "@/lib/types";

type Plan = PublicPlannedTrek | PlannedTrek;

export default function PlannedTrekDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [trek, setTrek] = useState<Plan | null>(null);
  const [liked, setLiked] = useState(false);
  const {user} = useAuth();
  const [known, setKnown] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    proxyFetch<Plan>(`planned-treks/${id}`)
      .then(setTrek)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    if (!user || !trek || trek.visibility !== "public" || ("status" in trek && trek.status === "rejected") || known) return;
    const controller = new AbortController();
    proxyFetch<{liked:boolean}>(`planned-treks/${id}/like`, {signal:controller.signal})
      .then(result=>{setLiked(result.liked); setKnown(true);})
      .catch(()=>{if (!controller.signal.aborted) setError("Could not check likes.");});
    return ()=>controller.abort();
  },[user,trek,id,known]);

  async function toggleLike() {
    if (!trek || busy) return;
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

  if (loading) return <PageSkeleton label="Loading plan…"/>;
  if (!trek) return <LoadError message={error || "Plan unavailable."}/>;

  return (
    <main className="p-8 max-w-2xl mx-auto">
      <p className="eyebrow">Community · {trek.visibility} {"status" in trek && ` · ${trek.status}`}</p>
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

      {user && known && trek.visibility === "public" && (!("status" in trek) || trek.status !== "rejected") && (
        <button disabled={busy} aria-pressed={liked} onClick={toggleLike} className="mt-4 flex items-center gap-2 border rounded-lg px-4 py-2 text-sm hover:bg-gray-50">
          <span className="text-lg">{liked ? "♥" : "♡"}</span>
          {trek.likes_count} {busy ? "Saving…" : liked ? "Unlike" : "Like"}
        </button>
      )}

      {"user_id" in trek && trek.stops.length > 0 && (
        <section className="mt-8">
          <h2 className="text-xl font-semibold mb-3">Itinerary</h2>
          <ol className="itinerary">
            {trek.stops.map((s) => (
              <li key={s.id} className="py-3">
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
