"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { BookingDetail } from "@/lib/types";

const money = (n: number) =>
  `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;

export default function BookingPage() {
  const { id } = useParams<{ id: string }>();
  const [booking, setBooking] = useState<BookingDetail | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    proxyFetch<BookingDetail>(`bookings/${id}`)
      .then(setBooking)
      .catch((e) => setError((e as Error).message));
  }, [id]);

  async function cancel() {
    setCancelling(true);
    setError("");
    try {
      const updated = await proxyFetch<BookingDetail>(`bookings/${id}/cancel`, { method: "POST" });
      setBooking(updated);
      setConfirming(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCancelling(false);
    }
  }

  if (!booking) {
    return <main className="p-8">{error ? <p className="text-red-600">{error}</p> : "Loading..."}</main>;
  }

  const refund = booking.cancel_refund_amount ?? 0;

  return (
    <main className="p-8 max-w-lg mx-auto">
      <Link href="/dashboard" className="text-sm underline">← My bookings</Link>
      <h1 className="text-2xl font-bold mt-3">{booking.trek_name}</h1>
      <p className="text-gray-600">{booking.start_date} → {booking.end_date}</p>
      <p className="text-sm text-gray-500 mt-1">Reference: {booking.id.slice(0, 8).toUpperCase()}</p>

      <div className="mt-6 border rounded-lg p-4 flex flex-col gap-2 text-sm">
        <p>
          Status: <span className="font-medium capitalize">{booking.status}</span>
        </p>
        {booking.guide_name && <p>Guide: {booking.guide_name}</p>}
        <p>{booking.participant_count} participant{booking.participant_count > 1 ? "s" : ""}</p>
        <ul className="list-disc pl-5 text-gray-700">
          {booking.participants.map((p, i) => (
            <li key={i}>{p || `Participant ${i + 1}`}</li>
          ))}
        </ul>
        <p className="font-medium">Amount paid: {money(booking.amount_paid)}</p>
        {booking.status === "cancelled" && (
          <p className="text-gray-700">Refunded: {money(booking.refund_amount)}</p>
        )}
      </div>

      {error && <p className="text-red-600 text-sm mt-3">{error}</p>}

      {booking.status === "booked" && booking.can_cancel && !confirming && (
        <button
          onClick={() => setConfirming(true)}
          className="mt-6 border border-red-600 text-red-600 rounded px-4 py-2"
        >
          Cancel booking
        </button>
      )}

      {booking.status === "booked" && !booking.can_cancel && (
        <p className="mt-6 text-sm text-gray-600">
          This trek has already departed, so the booking can no longer be cancelled.
        </p>
      )}

      {confirming && (
        <div className="mt-6 border border-red-300 rounded-lg p-4 flex flex-col gap-3">
          <p className="font-medium">Cancel this booking?</p>
          <p className="text-sm">
            You will be refunded <strong>{money(refund)}</strong> ({booking.cancel_refund_percent}%) to your
            original payment method. {money(booking.amount_paid - refund)} is non-refundable.
          </p>
          <p className="text-xs text-gray-600">
            Refund policy: 90% if you cancel more than 12 hours before departure, 80% within 12 hours of departure.
          </p>
          <div className="flex gap-3">
            <button
              onClick={cancel}
              disabled={cancelling}
              className="bg-red-600 text-white rounded px-4 py-2 disabled:opacity-50"
            >
              {cancelling ? "Cancelling..." : "Yes, cancel booking"}
            </button>
            <button onClick={() => setConfirming(false)} className="border rounded px-4 py-2">
              Keep booking
            </button>
          </div>
        </div>
      )}
    </main>
  );
}