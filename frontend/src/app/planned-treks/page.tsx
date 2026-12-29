import Image from "next/image";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { PublicPlannedTrek } from "@/lib/types";

export default async function PublicPlannedTreksPage() {
  let treks: PublicPlannedTrek[];
  try {
    treks = await apiFetch<PublicPlannedTrek[]>("/api/v1/planned-treks/public");
  } catch {
    return <main className="p-8" role="alert">Community plans could not be loaded. <a href="">Try again</a></main>;
  }

  return (
    <main className="community">
      <header className="detail-hero">
        <Image src="/daylight.webp" fill alt="" sizes="100vw" priority/>
        <p className="eyebrow">Community</p>
        <h1>Community trek plans</h1>
        <p className="my-4">Explore public routes or build an itinerary for your group.</p>
        <div className="actions"><Link href="/planned-treks/new" className="action">Plan a trek →</Link>
          <Link href="/planned-treks/my" className="underline">My plans</Link>
        </div>
      </header>
      <h2 className="mb-5">Public plans</h2>

      {treks.length === 0 ? (
        <p className="text-sm text-gray-600">No public plans yet.</p>
      ) : (
        <ul className="trek-grid">
          {treks.map((t) => (
            <li key={t.id} className="panel">
              <div className="flex items-start justify-between">
                <div>
                  <h3>{t.name}</h3><p className="line-clamp-3 my-2 text-sm">{t.description}</p>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {t.region} · {t.difficulty}
                  </p>
                  <p className="text-sm text-gray-500 mt-1">♥ {t.likes_count} likes</p>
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
