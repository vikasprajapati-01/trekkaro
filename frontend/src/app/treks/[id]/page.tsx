import Link from "next/link";
import { apiFetch, ApiError } from "@/lib/api";
import { notFound } from "next/navigation";
import { TrekDetail } from "@/lib/types";

export default async function TrekDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let trek: TrekDetail;
  try {
    trek = await apiFetch<TrekDetail>(`/api/v1/treks/${id}`);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const today = new Date().toISOString().slice(0, 10);

  return (
    <main className="p-8 max-w-2xl mx-auto">
      <h1 className="text-3xl font-bold">{trek.name}</h1>
      <p className="text-gray-600 mt-1">{trek.region} · {trek.difficulty} · {trek.season}</p>
      <p className="mt-4">{trek.description}</p>
      <div className="mt-4 flex gap-4 text-sm text-gray-700">
        <span>{trek.duration_days} days</span>
        <span>{trek.altitude}m altitude</span>
      </div>

      <section className="mt-8">
        <h2 className="text-xl font-semibold mb-3">Upcoming batches</h2>
        {trek.batches.length === 0 ? (
          <p className="text-sm text-gray-600">No upcoming batches.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {trek.batches.map((b) => (
              <li key={b.id} className="border rounded-lg p-4 flex items-center justify-between">
                <div>
                  <p className="font-medium">{b.start_date} → {b.end_date}</p>
                  <p className="text-sm text-gray-600">
                    ₹{b.price} per person · {b.seats_available} of {b.seats_total} seats left
                    {b.guide_name ? ` · Guide: ${b.guide_name}` : ""}
                  </p>
                </div>
                {b.start_date < today ? (
                  <span className="text-sm text-gray-500">Departed</span>
                ) : b.seats_available > 0 ? (
                  <Link
                    href={`/treks/${trek.id}/book/${b.id}`}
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
    </main>
  );
}