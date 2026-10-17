"use client";
import { useAuth } from "@/hooks/useAuth";
// import { useRouter } from "next/navigation";
import Link from "next/link";

export default function DashboardPage() {
  const { user, loading } = useAuth();
  // const router = useRouter();

    async function handleLogout() {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.href = "/login";
    }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user) return <main className="p-8">Not logged in.</main>;

  return (
    <main className="p-8">
      <h1 className="text-2xl font-bold">Welcome, {user.name}</h1>
      <p className="text-gray-600">{user.email}</p>
      {user.role === "admin" && <Link href="/admin" className="underline block mt-2">Admin panel</Link>}
      <button onClick={handleLogout} className="mt-4 bg-gray-900 text-white rounded px-4 py-2">Logout</button>
    </main>
  );
}