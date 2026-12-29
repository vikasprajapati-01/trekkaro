"use client";
import { useEffect, useState } from "react";
import { PageSkeleton, LoadError } from "@/components/Loading";
import ConfirmDialog from "@/components/ConfirmDialog";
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
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    proxyFetch<BookingDetail>(`bookings/${id}`)
      .then(setBooking)
      .catch((e) => setError((e as Error).message));
  }, [id]);

  async function cancel() {
    if (!booking || cancelling || booking.cancel_refund_percent == null) return;
    setCancelling(true);
    setError("");
    try {
      const updated = await proxyFetch<BookingDetail>(
        `bookings/${id}/cancel?expected_refund_percent=${booking.cancel_refund_percent}`, { method: "POST" }
      );
      setBooking(updated);
      setConfirming(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCancelling(false);
    }
  }

  async function checkPayment() {
    setChecking(true);
    setError("");
    try {
      setBooking(await proxyFetch<BookingDetail>(`bookings/${id}/reconcile`, { method: "POST" }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setChecking(false);
    }
  }

  if (!booking) {
    return error ? <LoadError message={error}/> : <PageSkeleton label="Checking booking status…"/>;
  }

  const refund = booking.cancel_refund_amount ?? 0;
  const free = booking.payment_status === "free";
  const processed = ["refunded", "partially_refunded"].includes(booking.payment_status);

  return (
    <main className="booking max-w-2xl">
      <Link href="/dashboard" className="text-sm underline">← My bookings</Link>
      <h1 className="text-2xl font-bold mt-3">{booking.trek_name}</h1>
      <p className="text-gray-600">{booking.start_date} → {booking.end_date}</p>
      <p className="text-sm text-gray-500 mt-1">Reference: {booking.id.slice(0, 8).toUpperCase()}</p>

      <div className="panel mt-6 flex flex-col gap-2 text-sm">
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
        <p className="font-medium">{free ? "Free community booking" : `Amount paid ₹${booking.amount_paid}`}</p>
        {!free && <p className="payment-line" role="status">Payment status · {booking.payment_status.replaceAll("_", " ")}</p>}
        {booking.status === "cancelled" && !free && (
          <p>{processed ? "Refund processed" : "Refund amount under review"} · {money(booking.refund_amount)}</p>
        )}
        {booking.status === "expired" && <p>Checkout expired. A verified late charge qualifies for a full refund.</p>}
        {["order_unknown", "reconciliation_required", "capture_time_unknown", "refund_unknown", "refund_failed"].includes(booking.payment_status) &&
          <p role="alert">This payment needs review. Keep your reference and contact the organizer before paying again.</p>}
        {!free && !processed && booking.status !== "booked" && (
          <>
            <p>If your account was debited, check the status before paying again. Keep your booking reference for support.</p>
            <button onClick={checkPayment} disabled={checking} className="border rounded py-2">
              {checking ? "Checking…" : "Check payment or refund"}
            </button>
          </>
        )}
      </div>

      {error && !confirming && <p role="alert" className="mt-3">{error}</p>}

      {booking.status === "booked" && booking.can_cancel && (
        <button
          aria-haspopup="dialog" onClick={() => setConfirming(true)}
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
        <ConfirmDialog title="Cancel this booking?" busy={cancelling} onClose={()=>setConfirming(false)}>
          {error && <p role="alert">{error} <a href="">Reload booking</a></p>}
          {free ? <p>Your seats will be released. No payment was taken.</p> : <>
          <p className="text-sm">
            Your quoted refund is <strong>{money(refund)}</strong> ({booking.cancel_refund_percent}%) to your
            original payment method. {money(booking.amount_paid - refund)} is non-refundable.
          </p>
          <p className="text-xs text-gray-600">
            Cancel at least 12 hours before departure for a 90% refund, or later before departure for 80%.
            Cancellation closes at 06:00 IST on the start date.
          </p>
          </>}
          <div className="actions">
            <button
              onClick={cancel}
              disabled={cancelling}
              className="bg-red-600 text-white rounded px-4 py-2 disabled:opacity-50"
            >
              {cancelling ? "Cancelling..." : "Yes, cancel booking"}
            </button>
            <button data-initial-focus disabled={cancelling} onClick={() => setConfirming(false)} className="border rounded px-4 py-2">
              Keep booking
            </button>
          </div>
        </ConfirmDialog>
      )}
    </main>
  );
}
