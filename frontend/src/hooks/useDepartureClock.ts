import { useEffect, useState } from "react";
import type { Batch } from "@/lib/types";

// Match booking_rules.departure_datetime irrespective of the traveller's timezone.
export function departureTime(day: string) {
  const time = Date.parse(`${day}T06:00:00+05:30`);
  return Number.isFinite(time) && new Date(time).toISOString().slice(0, 10) === day ? time : NaN;
}

export function hasValidPrice(batch: Batch) {
  return batch.approved_free ? batch.price === 0 : Number.isFinite(batch.price) && batch.price >= 1;
}

export function canBook(batch: Batch, now = Date.now()) {
  return departureTime(batch.start_date) > now && batch.seats_available > 0 && hasValidPrice(batch);
}

export function useDepartureClock(initialTime?: number) {
  const [now, setNow] = useState(() => initialTime ?? Date.now());
  useEffect(() => {
    // Wake at the daily cutoff, including after a tab has been suspended.
    let timer: number;
    function refresh() {
      window.clearTimeout(timer);
      const current = Date.now();
      setNow(current);
      const cutoff = departureTime(new Date(current).toISOString().slice(0, 10));
      const next = cutoff > current ? cutoff : cutoff + 86_400_000;
      timer = window.setTimeout(refresh, next - current);
    }
    refresh();
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);
  return now;
}
