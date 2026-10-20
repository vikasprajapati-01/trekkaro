"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import { AdminBooking } from "@/lib/types";

export default function AdminBookingsPage() {
  const { user, loading } = useAuth();
  const [rows, setRows] = useState<AdminBooking[]>([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (user?.role !== "admin") return;
    proxyFetch<AdminBooking[]>(`admin/bookings${status ? `?status=${status}` : ""}`)
      .then(setRows)
      .catch((e) => setError((e as Error).message));
  }, [user, status]);

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user || user.role !== "admin") return <main className="p-8">Admins only.</main>;

  return (
    <main className="p-8 max-w-6xl mx-auto">
      <Link href="/admin" className="text-sm underline">← Back to admin</Link>
      <div className="flex items-center justify-between mt-3 mb-4">
        <h1 className="text-2xl font-bold">All bookings</h1>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="border rounded px-3 py-2">
          <option value="">Booked + cancelled</option>
          <option value="booked">Booked</option>
          <option value="cancelled">Cancelled</option>
          <option value="pending">Pending (unpaid checkouts)</option>
        </select>
      </div>
      {error && <p className="text-red-600 text-sm mb-2">{error}</p>}

      <div className="overflow-x-auto">
        <table className="w-full text-sm border">
          <thead className="text-left bg-gray-100 text-gray-900">
            <tr>
              <th className="p-2">Ref</th>
              <th className="p-2">User</th>
              <th className="p-2">Trek</th>
              <th className="p-2">Dates</th>
              <th className="p-2">People</th>
              <th className="p-2">Status</th>
              <th className="p-2">Paid</th>
              <th className="p-2">Refunded</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr><td colSpan={8} className="p-3 text-gray-600">No bookings.</td></tr>
            )}
            {rows.map((r) => (
              <tr key={r.id} className="border-t">
                <td className="p-2">{r.id.slice(0, 8).toUpperCase()}</td>
                <td className="p-2">{r.user_name}<br /><span className="text-gray-500">{r.user_email}</span></td>
                <td className="p-2">{r.trek_name}</td>
                <td className="p-2">{r.start_date} → {r.end_date}</td>
                <td className="p-2">{r.participant_count}</td>
                <td className="p-2 capitalize">{r.status}<br /><span className="text-gray-500">{r.payment_status}</span></td>
                <td className="p-2">₹{r.amount_paid}</td>
                <td className="p-2">₹{r.refund_amount}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}