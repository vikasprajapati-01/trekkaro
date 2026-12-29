"use client";
import { useEffect, useState } from "react";
import { PageSkeleton, LoadError } from "@/components/Loading";
import { CircleCheck } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { proxyFetch } from "@/lib/client-api";
import { BookingDetail } from "@/lib/types";

export default function BookingConfirmedPage() {
  const { id } = useParams<{ id: string }>();
  const [booking, setBooking] = useState<BookingDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    proxyFetch<BookingDetail>(`bookings/${id}`)
      .then(setBooking)
      .catch((e) => setError((e as Error).message));
  }, [id]);

  if (error) return <LoadError message={error}/>;
  if (!booking) return <PageSkeleton label="Checking confirmation…"/>;

  if (booking.status !== "booked") {
    return (
      <main className="p-8">
        <p role="alert">This booking is not confirmed (status: {booking.status}). Payment · {booking.payment_status.replaceAll("_"," ")}. <Link href={`/bookings/${id}`}>Check booking status</Link></p>
        <Link href="/treks" className="underline">Browse treks</Link>
      </main>
    );
  }

  return (
    <main className="booking max-w-2xl">
      <CircleCheck className="reveal mb-4 text-emerald-800" size={44}/>
      <h1 className="text-3xl font-bold text-green-700">Booking confirmed</h1>
      <p className="text-sm text-gray-600 mt-1">
        Reference: {booking.id.slice(0, 8).toUpperCase()}
      </p>

      <div className="panel mt-6 flex flex-col gap-2">
        <p className="text-xl font-semibold">{booking.trek_name}</p>
        <p className="text-gray-700">{booking.start_date} → {booking.end_date}</p>
        {booking.guide_name && <p className="text-sm text-gray-600">Guide: {booking.guide_name}</p>}
        <p className="text-sm">
          {booking.participant_count} participant{booking.participant_count > 1 ? "s" : ""}
        </p>
        <ul className="text-sm text-gray-700 list-disc pl-5">
          {booking.participants.map((p, i) => (
            <li key={i}>{p || `Participant ${i + 1}`}</li>
          ))}
        </ul>
        <p className="mt-2 font-medium">Amount paid: ₹{booking.amount_paid}</p>
        <p className="payment-line">Payment status · {booking.payment_status.replaceAll("_"," ")}</p>
        <Link className="see-all" href={`/bookings/${id}`}>View booking →</Link>
      </div>

      <div className="mt-6 actions text-sm">
        <Link href="/dashboard" className="action">Go to dashboard</Link>
        <Link href="/treks" className="underline">Browse more treks</Link>
      </div>
    </main>
  );
}
