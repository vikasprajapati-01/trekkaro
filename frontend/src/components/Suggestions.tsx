"use client";
import { useAuth } from "@/hooks/useAuth";
import { proxyFetch } from "@/lib/client-api";
import type { Trek } from "@/lib/types";
import Link from "next/link";
import { useEffect, useState } from "react";

export default function Suggestions({ exclude }: {exclude?: string}) {
  const { user } = useAuth();
  const [items, setItems] = useState<Trek[] | null>();
  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    proxyFetch<Trek[]>("treks/recommended", { signal: controller.signal })
      .then(setItems).catch(() => { if (!controller.signal.aborted) setItems(null); });
    return () => controller.abort();
  }, [user]);
  if (!user) return null;
  const other = items?.filter(t => t.id !== exclude).slice(0, 3);
  return <section className={exclude ? "mt-10" : "wrap pb-12"}>
    <h2 className="text-xl font-semibold mb-3">Recommended for you</h2>
    {items === null ? <p role="alert">Recommendations unavailable.</p> :
      !other ? <p>Loading…</p> : !other.length ? <p>No more open treks right now.</p> :
        <ul className="flex flex-wrap gap-5">{other.map(t => <li key={t.id}>
          <Link className="underline" prefetch={false} href={`/treks/${t.id}`}>{t.name}</Link> · {t.region}<p className="text-sm">{t.reason}</p>
        </li>)}</ul>}
  </section>;
}
