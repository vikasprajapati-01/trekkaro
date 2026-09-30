import { apiFetch } from "@/lib/api";
import { Trek } from "@/lib/types";

export default async function TrekDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const trek = await apiFetch<Trek>(`/api/v1/treks/${id}`);

  return (
    <main className="p-8 max-w-2xl mx-auto">
      <h1 className="text-3xl font-bold">{trek.name}</h1>
      <p className="text-gray-600 mt-1">{trek.region} · {trek.difficulty} · {trek.season}</p>
      <p className="mt-4">{trek.description}</p>
      <div className="mt-4 flex gap-4 text-sm text-gray-700">
        <span>{trek.duration_days} days</span>
        <span>{trek.altitude}m altitude</span>
      </div>
    </main>
  );
}