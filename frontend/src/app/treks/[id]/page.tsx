import { Suspense } from "react";
import { Skeleton } from "@/components/Loading";
import Image from "next/image";
import ModerateReview from "@/components/ModerateReview";
import Suggestions from "@/components/Suggestions";
import Link from "next/link";
import { cache } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { notFound } from "next/navigation";
import { TrekDetail, Review } from "@/lib/types";
import TrekDetailClient from "./TrekDetailClient";
import Departures from "./Departures";

type Props = { params: Promise<{ id: string }> };

// Share the catalogue read between metadata and page rendering for this request.
const trekDetails = cache(async (id: string) => {
  const trek = await apiFetch<TrekDetail>(`/api/v1/treks/${id}`);
  return { ...trek, fetchedAt: Date.now() };
});

export async function generateMetadata({ params }: Props) {
  const { id } = await params;
  const trek = await trekDetails(id).catch(() => null);
  return { title: trek?.name || "Trek details" };
}

export default async function TrekDetailPage({ params }: Props) {
  const { id } = await params;
  let trek: Awaited<ReturnType<typeof trekDetails>>;
  try {
    trek = await trekDetails(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  return <main className="detail">
    <header className="detail-hero">
      <Image src="/dawn.webp" alt="" fill priority sizes="100vw"/>
      <Link className="underline" href="/treks">← Explore treks</Link>
      <h1>{trek.name}</h1>
      <p>{trek.region} · {trek.difficulty} · {trek.duration_days} days</p>
    </header>
    <div className="layout-grid">
      <aside id="departures" className="panel">
        <h2 className="mb-5">Upcoming departures</h2>
        <Departures trekId={trek.id} batches={trek.batches} initialTime={trek.fetchedAt}/>

        <p className="muted text-sm mt-5">Choose a departure to set your group size and review the total before booking.</p>
      </aside>
      <div className="overview">
        <h2>About the trek</h2>
        <p className="mt-4 whitespace-pre-line">{trek.description}</p>
        <p className="my-5 muted">{trek.season ?? "Season unavailable"} · {trek.altitude == null ? "Altitude unavailable" : `${trek.altitude} m altitude`}</p>
        <TrekDetailClient trekId={id}/>
        <Suspense fallback={<Skeleton label="Loading reviews…"/>}><Reviews id={id}/></Suspense>
        <Suggestions exclude={id}/>
      </div>
    </div>
  </main>;
}

async function Reviews({id}:{id:string}) {
  const reviews = await apiFetch<Review[]>(`/api/v1/reviews/${id}`).catch(() => null);
  return (
      <section className="mt-10">
        <h2 className="text-xl font-semibold mb-3">
          Reviews {reviews && reviews.length > 0 && `(${reviews.length}) · ${(reviews.reduce((sum, r) => sum + r.rating, 0) / reviews.length).toFixed(1)} / 5`}
        </h2>
        {!reviews ? <p role="alert">Could not load reviews.</p> : reviews.length === 0 ? (
          <p className="text-sm text-gray-600">No reviews yet.</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {reviews.map((r) => (
              <li key={r.id} className="border rounded-lg p-4">
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-medium">{"★".repeat(r.rating)}{"☆".repeat(5 - r.rating)}</span>
                </div>
                {r.text && <p className="text-sm text-gray-700">{r.text}</p>}
                <p className="text-xs text-gray-400 mt-1">{r.created_at.slice(0, 10)}</p>
                <ModerateReview id={r.id} />
              </li>
            ))}
          </ul>
        )}
      </section>
  );
}
