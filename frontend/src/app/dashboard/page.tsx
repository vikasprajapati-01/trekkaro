"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import { BookingDetail, WishlistTrek, Trek } from "@/lib/types";

const badge: Record<string, string> = {
  booked: "bg-green-100 text-green-800",
  cancelled: "bg-gray-200 text-gray-700",
};

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const [bookings, setBookings] = useState<BookingDetail[]>([]);
  const [wishlist, setWishlist] = useState<WishlistTrek[]>([]);
  const [recommended, setRecommended] = useState<Trek[]>([]);
  const [dataLoading, setDataLoading] = useState(true);

  useEffect(() => {
    if (!user) return;

    Promise.all([
      proxyFetch<BookingDetail[]>("bookings/").catch(() => [] as BookingDetail[]),
      proxyFetch<WishlistTrek[]>("wishlist/").catch(() => [] as WishlistTrek[]),
      proxyFetch<Trek[]>("treks/recommended").catch(() => [] as Trek[]),
    ]).then(([b, w, r]) => {
      setBookings(b);
      setWishlist(w);
      setRecommended(r);
      setDataLoading(false);
    });
  }, [user]);

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/login";
  }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user) return <main className="p-8">Not logged in.</main>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold">Welcome, {user.name}</h1>
      <p className="text-gray-600">{user.email}</p>
      <div className="mt-2 flex gap-4 flex-wrap">
        <Link href="/planned-treks/my" className="underline text-sm">My trek plans</Link>
        <Link href="/planned-treks" className="underline text-sm">Community plans</Link>
        {user.role === "admin" && (
          <>
            <Link href="/admin" className="underline text-sm">Admin panel</Link>
            <Link href="/admin/planned-treks" className="underline text-sm">Review submissions</Link>
          </>
        )}
      </div>
      <button onClick={handleLogout} className="mt-4 bg-gray-900 text-white rounded px-4 py-2">
        Logout
      </button>

      <section className="mt-10">
        <h2 className="text-xl font-semibold mb-3">My bookings</h2>
        {dataLoading ? (
          <p className="text-sm text-gray-600">Loading...</p>
        ) : bookings.length === 0 ? (
          <p className="text-sm text-gray-600">
            No bookings yet. <Link href="/treks" className="underline">Browse treks</Link>
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {bookings.map((b) => (
              <li key={b.id} className="border rounded-lg p-4 flex items-center justify-between">
                <div>
                  <p className="font-medium">{b.trek_name}</p>
                  <p className="text-sm text-gray-600">
                    {b.start_date} → {b.end_date} · {b.participant_count} participant
                    {b.participant_count > 1 ? "s" : ""}
                  </p>
                  <span className={`inline-block mt-1 text-xs rounded px-2 py-0.5 capitalize ${badge[b.status] ?? ""}`}>
                    {b.status}
                  </span>
                </div>
                <Link href={`/bookings/${b.id}`} className="text-sm underline">View</Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-semibold mb-3">My wishlist</h2>
        {dataLoading ? (
          <p className="text-sm text-gray-600">Loading...</p>
        ) : wishlist.length === 0 ? (
          <p className="text-sm text-gray-600">
            Nothing saved yet. <Link href="/treks" className="underline">Browse treks</Link>
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {wishlist.map((t) => (
              <li key={t.trek_id} className="border rounded-lg p-4 flex items-center justify-between">
                <div>
                  <p className="font-medium">{t.name}</p>
                  <p className="text-sm text-gray-600">{t.region} · {t.difficulty} · {t.season}</p>
                </div>
                <Link href={`/treks/${t.trek_id}`} className="text-sm underline">View</Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-semibold mb-3">Recommended for you</h2>
        {dataLoading ? (
          <p className="text-sm text-gray-600">Loading...</p>
        ) : recommended.length === 0 ? (
          <p className="text-sm text-gray-600">
            Book or save a trek to get personalised recommendations.
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {recommended.map((t) => (
              <li key={t.id} className="border rounded-lg p-4 flex items-center justify-between">
                <div>
                  <p className="font-medium">{t.name}</p>
                  <p className="text-sm text-gray-600">{t.region} · {t.difficulty} · {t.season}</p>
                </div>
                <Link href={`/treks/${t.id}`} className="text-sm underline">View</Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}