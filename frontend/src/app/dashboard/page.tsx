"use client";
import { useAuth } from "@/hooks/useAuth";
import { useRouter } from "next/navigation";

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  }

  if (loading) return <main className="p-8">Loading...</main>;
  if (!user) return <main className="p-8">Not logged in.</main>;

  return (
    <main className="p-8">
      <h1 className="text-2xl font-bold">Welcome, {user.name}</h1>
      <p className="text-gray-600">{user.email}</p>
      <button onClick={handleLogout} className="mt-4 bg-gray-900 text-white rounded px-4 py-2">Logout</button>
    </main>
  );
}