"use client";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { useResource } from "@/hooks/useResource";
import type { Trek } from "@/lib/types";
import { Skeleton } from "./Loading";

export default function Suggestions({exclude}:{exclude?:string}) {
  const {user,loading,error} = useAuth();
  const {data,retry} = useResource<Trek[]>(user ? "treks/recommended" : null);
  const other = data?.filter(t=>t.id !== exclude).slice(0,3);
  if (loading || error) return null;
  return <section className={exclude ? "mt-10" : "wrap suggestions"}>
    <h2 className={exclude ? "mb-4" : "display mb-6"}>{user ? "Recommended for you" : "Looking for inspiration?"}</h2>
    {!user ? <div className="actions"><Link className="outline-action" href="/treks?sort=duration&available=true">Browse shorter treks</Link>
      <Link href="/login" className="see-all">Log in for personal picks →</Link></div> :
      data === null ? <p role="alert">Recommendations unavailable. <button onClick={retry}>Retry</button></p> :
      !other ? <Skeleton label="Loading suggestions…"/> : !other.length ? <p>No more open treks right now.</p> :
      <ul>{other.map(t=><li key={t.id} className="row border-t py-4">
        <Link className="see-all" prefetch={false} href={`/treks/${t.id}`}>{t.name} ↗</Link>
        <span>{t.region} · {t.difficulty}</span><p className="muted text-sm">{t.reason}</p>
      </li>)}</ul>}
  </section>;
}
