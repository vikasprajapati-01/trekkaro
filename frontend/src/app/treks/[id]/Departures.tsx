"use client";

import Link from "next/link";
import { canBook, departureTime, hasValidPrice, useDepartureClock } from "@/hooks/useDepartureClock";
import type { Batch } from "@/lib/types";

type Props = { trekId: string; batches: Batch[]; initialTime: number };

export default function Departures({ trekId, batches, initialTime }: Props) {
  const now = useDepartureClock(initialTime);
  const upcoming = batches.filter(batch => departureTime(batch.start_date) > now);
  return upcoming.length === 0 ? (
    <p className="text-sm text-gray-600">No upcoming batches.</p>
  ) : (
    <ul className="flex flex-col gap-3">
      {upcoming.map((b) => (
        <li key={b.id} className="py-4 border-t border-stone-200 flex flex-wrap gap-3 items-center justify-between">
          <div>
            <p className="font-medium">{b.start_date} → {b.end_date}</p>
            <p className="text-sm text-gray-600">
              {!hasValidPrice(b) ? "Price unavailable" : b.approved_free ? "Free community trek" : `₹${b.price.toLocaleString("en-IN")} per person`} · {b.seats_available} of {b.seats_total} seats left
              {b.guide_name ? ` · Guide: ${b.guide_name}` : ""}
            </p>
          </div>
          {!hasValidPrice(b) ? (
            <span className="text-sm">Unavailable</span>
          ) : canBook(b, now) ? (
            <Link
              onClick={event => {
                if (!canBook(b)) event.preventDefault();
              }}
              prefetch={false} href={`/treks/${trekId}/book/${b.id}`}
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
  );
}
