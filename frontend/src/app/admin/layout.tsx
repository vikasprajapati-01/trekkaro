"use client";
import { usePathname } from "next/navigation";
import { Skeleton } from "@/components/Loading";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";

export default function AdminLayout({children}: {children: React.ReactNode}) {
  const path=usePathname();
  const {user, loading, error} = useAuth();
  if (loading) return <main className="grid gap-6">
    <Skeleton label="Checking access…" height={36}/>
    <div className="grid md:grid-cols-2 gap-8">
      <Skeleton label="Loading records…" height={240}/>
      <Skeleton label="Loading controls…" height={540}/>
    </div>
  </main>;
  if (error || user?.role !== "admin") return <main role="alert" className="wrap">
    {error ? "Could not check your session." : "Administrator access required."}
  </main>;
  return <div className="admin">
    <nav aria-label="Administration" className="wrap actions">
      {[["/admin","Manage treks"],["/admin/bookings","Bookings"],["/admin/planned-treks","Review plans"]].map(([href,title])=>
        <Link key={href} href={href} aria-current={path===href ? "page":undefined}>{title}</Link>)}
    </nav>
    {children}
  </div>;
}
