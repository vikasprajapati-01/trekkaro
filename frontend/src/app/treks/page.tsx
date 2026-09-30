import { apiFetch } from "@/lib/api";
import { Trek } from "@/lib/types";
import TrekCard from "@/components/TrekCard";

export default async function TreksPage() {
  const treks = await apiFetch<Trek[]>("/api/v1/treks/");

  return (
    <main className="p-8">
      <h1 className="text-2xl font-bold mb-6">Treks</h1>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {treks.map((trek) => (
          <TrekCard key={trek.id} trek={trek} />
        ))}
      </div>
    </main>
  );
}