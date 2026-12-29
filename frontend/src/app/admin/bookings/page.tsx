"use client";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/Loading";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import { AdminBooking } from "@/lib/types";

export default function AdminBookingsPage() {
  const { user, loading } = useAuth();
  const [rows, setRows] = useState<AdminBooking[] | null>(null);
  const [page, setPage] = useState(0);
  const pageSize = 50;
  function changePage(next: number) {
    setRows(null);
    setError("");
    setPage(next);
  }
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function check(row: AdminBooking, retry = false) {
    if (busy) return;
    if (retry && !confirm("Retry this verified failed refund?")) return;
    setBusy(row.id);
    setError("");
    try {
      const path = retry ? `admin/bookings/${row.id}/retry-refund` : `bookings/${row.id}/reconcile`;
      const result = await proxyFetch<Pick<AdminBooking, "status" | "payment_status" | "amount_paid" | "refund_amount">>(
        path, { method: "POST" }
      );
      setRows(current => current && current.map(item => item.id === row.id ? {
        ...item, status: result.status, payment_status: result.payment_status,
        amount_paid: result.amount_paid, refund_amount: result.refund_amount,
      } : item));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    if (user?.role !== "admin") return;
    const controller = new AbortController();
    proxyFetch<AdminBooking[]>(`admin/bookings?limit=${pageSize + 1}&offset=${page * pageSize}${status ? `&status=${status}` : ""}`, {signal: controller.signal})
      .then(setRows)
      .catch((e) => { if (!controller.signal.aborted) setError((e as Error).message); });
    return () => controller.abort();
  }, [user, status, page]);

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user || user.role !== "admin") return <main className="p-8">Admins only.</main>;

  return (
    <main className="p-8 max-w-full mx-auto">
      <Link href="/admin" className="text-sm underline">← Back to admin</Link>
      <div className="flex flex-wrap gap-3 items-center justify-between mt-3 mb-4">
        <h1 className="text-2xl font-bold">All bookings</h1>
        <select disabled={!!busy} aria-label="Booking status" value={status} onChange={(e) => { changePage(0); setStatus(e.target.value); }} className="border rounded px-3 py-2">
          <option value="">All bookings</option>
          <option value="booked">Booked</option>
          <option value="cancelled">Cancelled</option>
          <option value="pending">Pending checkouts</option>
          <option value="expired">Expired checkouts</option>
        </select>
      </div>
      {error && <p role="alert" className="text-red-600 text-sm mb-2">{error} <a href="">Reload</a></p>}

      <div className="records">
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
              <th className="p-2">Refund amount</th>
              <th className="p-2">Recovery</th>
            </tr>
          </thead>
          <tbody>
            {!rows && !error && <tr><td colSpan={9}><Skeleton label="Loading bookings…"/></td></tr>}
            {rows?.length === 0 && (
              <tr><td colSpan={9} className="p-3 text-gray-600">No bookings.</td></tr>
            )}
            {rows?.slice(0, pageSize).map((r) => (
              <tr key={r.id} className="border-t">
                <td data-label="Ref" className="p-2">{r.id.slice(0, 8).toUpperCase()}</td>
                <td data-label="User" className="p-2">{r.user_name}<br /><span className="text-gray-500">{r.user_email}</span></td>
                <td data-label="Trek" className="p-2">{r.trek_name}</td>
                <td data-label="Dates" className="p-2">{r.start_date} → {r.end_date}</td>
                <td data-label="People" className="p-2">{r.participant_count}</td>
                <td data-label="Status" className="p-2 capitalize">{r.status}<br /><span className="payment-code" data-attention={/refund_|unknown|reconciliation|failed/.test(r.payment_status)}>{r.payment_status}</span></td>
                <td data-label="Paid" className="p-2">₹{r.amount_paid}</td>
                <td data-label="Refund amount" className="p-2">₹{r.refund_amount}</td>
                <td data-label="Recovery" className="p-2">
                  {(r.status === "pending" || r.status === "expired" || r.payment_status.startsWith("refund_")) &&
                    <button disabled={!!busy} onClick={() => check(r)} className="underline">
                      {busy === r.id ? "Checking…" : "Check provider"}
                    </button>}
                  {r.payment_status === "refund_failed" &&
                    <button disabled={!!busy} onClick={() => check(r, true)} className="block underline text-red-700">
                      Retry failed refund
                    </button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <nav aria-label="Booking pages" className="flex gap-5">
        {page > 0 && <button disabled={!!busy} onClick={() => changePage(page - 1)}>Previous</button>}
        {rows && rows.length > pageSize && <button disabled={!!busy} onClick={() => changePage(page + 1)}>Next</button>}
      </nav>
    </main>
  );
}
