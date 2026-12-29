"use client";
import { useEffect, useRef, useState } from "react";
import { LoadError, Skeleton } from "@/components/Loading";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { canBook, useDepartureClock } from "@/hooks/useDepartureClock";
import { proxyFetch } from "@/lib/client-api";
import { openCheckout } from "@/lib/razorpay";
import { BookingOrder, TrekDetail } from "@/lib/types";

export default function BookPage() {
  const { id, batchId } = useParams<{ id: string; batchId: string }>();
  const router = useRouter();
  const { user } = useAuth();

  const [trek, setTrek] = useState<TrekDetail | null>(null);
  const [count, setCount] = useState(1);
  const [names, setNames] = useState<string[]>([""]);
  const [error, setError] = useState("");
  const [paying, setPaying] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const checkout = useRef<{ body: string; key: string } | null>(null);
  const [bookingId, setBookingId] = useState("");

  useEffect(() => {
    proxyFetch<TrekDetail>(`treks/${id}`)
      .then(setTrek)
      .catch((e) => setError((e as Error).message));
  }, [id]);

  const batch = trek?.batches.find((b) => b.id === batchId);
  const now = useDepartureClock();

  function changeCount(value: number) {
    if (!batch) return;
    const n = Math.max(1, Math.min(Math.trunc(value) || 1, 1000, batch.seats_available));
    setCount(n);
    setNames((prev) => Array.from({ length: n }, (_, i) => prev[i] ?? ""));
  }

  function changeName(index: number, value: string) {
    setNames((prev) => prev.map((n, i) => (i === index ? value : n)));
  }

  async function pay() {
    if (!trek || !batch || paying || bookingId || !canBook(batch)) return;
    setError("");
    setPaying(true);
    try {
      const details = {
        batch_id: batch.id, participant_count: count, participant_names: names.map((n) => n.trim()),
        expected_total_paise: Math.round(batch.price * 100) * count,
        expected_start_date: batch.start_date, expected_end_date: batch.end_date,
      };
      const body = JSON.stringify(details);
      if (checkout.current?.body !== body) checkout.current = { body, key: crypto.randomUUID() };
      const order = await proxyFetch<BookingOrder | { free: true; booking_id: string }>("bookings/", {
        method: "POST",
        body: JSON.stringify({ ...details, checkout_key: checkout.current.key }),
      });
      setBookingId(order.booking_id);
      if ("free" in order) {
        router.push(`/bookings/${order.booking_id}/confirmed`);
        return;
      }
      if (!canBook(batch)) return;

      await openCheckout({
        key: order.razorpay_key_id,
        amount: order.amount_paise,
        currency: order.currency,
        order_id: order.razorpay_order_id,
        name: "Trekkaro",
        description: `${trek.name} · ${batch.start_date}`,
        prefill: { name: user?.name, email: user?.email },
        onSuccess: async (response) => {
          setVerifying(true);
          try {
            const result = await proxyFetch<{ status: string }>(`bookings/${order.booking_id}/verify-payment`, {
              method: "POST",
              body: JSON.stringify(response),
            });
            router.push(`/bookings/${order.booking_id}${result.status === "booked" ? "/confirmed" : ""}`);
          } catch (e) {
            setError((e as Error).message);
            setPaying(false);
          }
        },
        onDismiss: () => {
          setError("Checkout closed. Check your payment status before trying again.");
          setPaying(false);
        },
        onFailure: (message) => {
          setError(message);
          setPaying(false);
        },
      });
    } catch (e) {
      setError((e as Error).message);
      setPaying(false);
    }
  }

  if (!trek) {
    return error ? <LoadError message={error}/> : <main className="checkout">
      <Skeleton label="Checking availability…" height={72}/>
      <div className="layout-grid mt-6"><Skeleton label="Loading participants…" height={240}/><Skeleton label="Checking price…" height={340}/></div>
    </main>;
  }
  if (!batch || !canBook(batch, now)) {
    return (
      <main className="p-8">
        <p>This batch is no longer available.</p>
        <Link prefetch={false} href={`/treks/${id}`} className="underline">Back to trek</Link>
      </main>
    );
  }

  const total = Math.round(batch.price * 100) * count / 100;

  return (
    <main className="checkout">
      <Link prefetch={false} href={`/treks/${id}`} className="text-sm underline">← Back to trek</Link>
      <h1 className="mt-4">Review your booking</h1>
      <div className="layout-grid mt-8">
      <section className="panel flex flex-col gap-3">
        <h2>Who’s coming?</h2>
        <p className="muted mb-2">{batch.seats_available} seats left on this departure</p>
        <label htmlFor="count" className="text-sm font-medium">Number of participants</label>
        <input
          id="count" type="number" disabled={paying || !!bookingId}
          min={1}
          max={Math.min(batch.seats_available, 1000)}
          value={count}
          onChange={(e) => changeCount(Number(e.target.value))}
          className="border rounded px-3 py-2"
        />

        <p className="text-sm font-medium mt-2">Participant names (optional)</p>
        {names.map((n, i) => (
          <label key={i}>Participant {i+1}
          <input maxLength={150} disabled={paying || !!bookingId}
            value={n}
            onChange={(e) => changeName(i, e.target.value)}
            className="border rounded px-3 py-2"
          /></label>
        ))}
      </section>
      <aside className="panel">
        <p className="eyebrow">Booking summary</p>
        <h2>{trek.name}</h2>
        <p className="muted mt-2">{trek.region} · {trek.duration_days} days</p>
        <p className="my-3">{batch.start_date} → {batch.end_date}</p>
        <p className="border-y border-stone-200 py-4">₹{batch.price} per person × {count}</p>

      <p className="mt-6 text-lg font-semibold">Total: ₹{total}</p>
      {!batch.approved_free && <p className="mt-2 text-sm text-gray-700">
        Seats are confirmed after payment verification. Departure is at 06:00 IST.
        Cancel at least 12 hours before departure for a 90% refund, or later before departure for 80%.
        Cancellations close at departure.
      </p>}
      {error && <p role="alert" className="text-red-600 text-sm mt-2">{error}</p>}
      {bookingId && <Link className="block mt-3 underline" href={`/bookings/${bookingId}`}>Check booking status</Link>}
      <button
        onClick={pay}
        disabled={paying || !!bookingId}
        className="mt-4 w-full bg-gray-900 text-white rounded py-2 disabled:opacity-50"
      >
        {paying ? verifying ? "Confirming payment…" : batch.approved_free ? "Booking…" : "Opening checkout…" : bookingId ? "Check booking status above" : batch.approved_free ? "Confirm free booking" : `Pay ₹${total}`}
      </button>
      </aside>
      </div>
    </main>
  );
}
