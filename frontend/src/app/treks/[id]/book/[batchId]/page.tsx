"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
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

  useEffect(() => {
    proxyFetch<TrekDetail>(`treks/${id}`)
      .then(setTrek)
      .catch((e) => setError((e as Error).message));
  }, [id]);

  const batch = trek?.batches.find((b) => b.id === batchId);

  function changeCount(value: number) {
    if (!batch) return;
    const n = Math.max(1, Math.min(value || 1, batch.seats_available));
    setCount(n);
    setNames((prev) => Array.from({ length: n }, (_, i) => prev[i] ?? ""));
  }

  function changeName(index: number, value: string) {
    setNames((prev) => prev.map((n, i) => (i === index ? value : n)));
  }

  async function pay() {
    if (!trek || !batch) return;
    setError("");
    setPaying(true);
    try {
      const order = await proxyFetch<BookingOrder>("bookings/", {
        method: "POST",
        body: JSON.stringify({
          batch_id: batch.id,
          participant_count: count,
          participant_names: names.map((n) => n.trim()),
        }),
      });

      await openCheckout({
        key: order.razorpay_key_id,
        amount: order.amount_paise,
        currency: order.currency,
        order_id: order.razorpay_order_id,
        name: "Trek Platform",
        description: `${trek.name} · ${batch.start_date}`,
        prefill: { name: user?.name, email: user?.email },
        onSuccess: async (response) => {
          try {
            await proxyFetch(`bookings/${order.booking_id}/verify-payment`, {
              method: "POST",
              body: JSON.stringify(response),
            });
            router.push(`/bookings/${order.booking_id}/confirmed`);
          } catch (e) {
            setError((e as Error).message);
            setPaying(false);
          }
        },
        onDismiss: () => {
          setError("Payment was cancelled.");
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
    return <main className="p-8">{error ? <p className="text-red-600">{error}</p> : "Loading..."}</main>;
  }
  if (!batch) {
    return (
      <main className="p-8">
        <p>This batch is no longer available.</p>
        <Link href={`/treks/${id}`} className="underline">Back to trek</Link>
      </main>
    );
  }

  const total = batch.price * count;

  return (
    <main className="p-8 max-w-lg mx-auto">
      <Link href={`/treks/${id}`} className="text-sm underline">← Back to trek</Link>
      <h1 className="text-2xl font-bold mt-3">{trek.name}</h1>
      <p className="text-gray-600">{batch.start_date} → {batch.end_date}</p>
      <p className="text-sm text-gray-600 mt-1">
        ₹{batch.price} per person · {batch.seats_available} seats left
      </p>

      <div className="mt-6 flex flex-col gap-3">
        <label className="text-sm font-medium">Number of participants</label>
        <input
          type="number"
          min={1}
          max={batch.seats_available}
          value={count}
          onChange={(e) => changeCount(Number(e.target.value))}
          className="border rounded px-3 py-2"
        />

        <p className="text-sm font-medium mt-2">Participant names (optional)</p>
        {names.map((n, i) => (
          <input
            key={i}
            placeholder={`Participant ${i + 1}`}
            value={n}
            onChange={(e) => changeName(i, e.target.value)}
            className="border rounded px-3 py-2"
          />
        ))}
      </div>

      <p className="mt-6 text-lg font-semibold">Total: ₹{total}</p>
      {error && <p className="text-red-600 text-sm mt-2">{error}</p>}
      <button
        onClick={pay}
        disabled={paying}
        className="mt-4 w-full bg-gray-900 text-white rounded py-2 disabled:opacity-50"
      >
        {paying ? "Processing..." : `Pay ₹${total}`}
      </button>
    </main>
  );
}