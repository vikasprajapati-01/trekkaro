import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { PublicPlannedTrek } from "@/lib/types";

export default async function PublicPlannedTreksPage() {
  let treks: PublicPlannedTrek[];
  try {
    treks = await apiFetch<PublicPlannedTrek[]>("/api/v1/planned-treks/public");
  } catch {
    return <main className="p-8" role="alert">Community plans could not be loaded. Please try again later.</main>;
  }

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <div className="flex flex-wrap gap-4 items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Community Trek Plans</h1>
        <Link href="/planned-treks/my" className="text-sm underline">My plans</Link>
      </div>

      {treks.length === 0 ? (
        <p className="text-sm text-gray-600">No public plans yet.</p>
      ) : (
        <ul className="flex flex-col gap-4">
          {treks.map((t) => (
            <li key={t.id} className="border rounded-lg p-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-semibold">{t.name}</p>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {t.region} · {t.difficulty}
                  </p>
                  <p className="text-xs text-gray-500 mt-1">♥ {t.likes_count} likes</p>
                </div>
                <Link href={`/planned-treks/${t.id}`} className="text-sm underline shrink-0 ml-4">View</Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
