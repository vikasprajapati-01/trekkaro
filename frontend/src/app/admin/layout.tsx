"use client";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";

export default function AdminLayout({children}: {children: React.ReactNode}) {
  const {user, loading, error} = useAuth();
  if (loading) return <main className="wrap">Checking access…</main>;
  if (error || user?.role !== "admin") return <main role="alert" className="wrap">
    {error ? "Could not check your session." : "Administrator access required."}
  </main>;
  return <>
    <nav aria-label="Administration" className="wrap flex gap-5 flex-wrap pt-5 underline">
      <Link href="/admin">Manage treks</Link>
      <Link href="/admin/bookings">Bookings</Link>
      <Link href="/admin/planned-treks">Review plans</Link>
    </nav>
    {children}
  </>;
}
