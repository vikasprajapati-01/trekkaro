"use client";

import { useRouter } from "next/navigation";
import PlanForm from "@/components/PlanForm";

export default function NewPlannedTrekPage() {
  const router = useRouter();
  return <main className="p-6 mx-auto max-w-2xl">
    <h1 className="text-3xl font-semibold mb-6">Plan your own trek</h1>
    <PlanForm onSave={plan => router.push(`/planned-treks/${plan.id}/edit`)} />
  </main>;
}
