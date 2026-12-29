import ModerateReview from "@/components/ModerateReview";
import Suggestions from "@/components/Suggestions";
import Link from "next/link";
import { cache } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { notFound } from "next/navigation";
import { TrekDetail, Review } from "@/lib/types";
import TrekDetailClient from "./TrekDetailClient";

type Props = { params: Promise<{ id: string }> };

// Share the catalogue read between metadata and page rendering for this request.
const trekDetails = cache((id: string) => apiFetch<TrekDetail>(`/api/v1/treks/${id}`));

export async function generateMetadata({ params }: Props) {
  const { id } = await params;
  const trek = await trekDetails(id).catch(() => null);
  return { title: trek?.name || "Trek details" };
}

export default async function TrekDetailPage({ params }: Props) {
  const { id } = await params;
  let trek: TrekDetail;
  try {
    trek = await trekDetails(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  const reviews = await apiFetch<Review[]>(`/api/v1/reviews/${id}`).catch(() => null);

  return (
    <main className="p-8 max-w-2xl mx-auto">
      <h1 className="text-3xl font-bold">{trek.name}</h1>
      <p className="text-gray-600 mt-1">{trek.region} · {trek.difficulty} · {trek.season ?? "Season unavailable"}</p>
      <p className="mt-4">{trek.description}</p>
      <div className="mt-4 flex gap-4 text-sm text-gray-700">
        <span>{trek.duration_days} days</span>
        <span>{trek.altitude == null ? "Altitude unavailable" : `${trek.altitude}m altitude`}</span>
      </div>

      <TrekDetailClient trekId={id} />

      <section className="mt-8">
        <h2 className="text-xl font-semibold mb-3">Upcoming batches</h2>
        {trek.batches.length === 0 ? (
          <p className="text-sm text-gray-600">No upcoming batches.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {trek.batches.map((b) => (
              <li key={b.id} className="border rounded-lg p-4 flex flex-wrap gap-3 items-center justify-between">
                <div>
                  <p className="font-medium">{b.start_date} → {b.end_date}</p>
                  <p className="text-sm text-gray-600">
                    {b.approved_free ? "Free community trek" : b.price >= 1 ? `₹${b.price} per person` : "Price unavailable"} · {b.seats_available} of {b.seats_total} seats left
                    {b.guide_name ? ` · Guide: ${b.guide_name}` : ""}
                  </p>
                </div>
                {b.price < 1 && !b.approved_free ? (
                  <span className="text-sm">Unavailable</span>
                ) : b.seats_available > 0 ? (
                  <Link
                    prefetch={false} href={`/treks/${trek.id}/book/${b.id}`}
                    className="bg-gray-900 text-white text-sm rounded px-4 py-2 hover:bg-gray-700"
                  >
                    Book
                  </Link>
                ) : (
                  <span className="text-sm text-red-600">Sold out</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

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
      <Suggestions exclude={id} />
    </main>
  );
}
