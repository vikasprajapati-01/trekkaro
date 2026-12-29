"use client";
import Link from "next/link";
import Image from "next/image";
import { ArrowUpRight, CalendarDays, Heart, MapPin } from "lucide-react";
import { useState } from "react";
import { useResource } from "@/hooks/useResource";
import { useAuth } from "@/hooks/useAuth";
import type { CatalogueTrek, WishlistTrek } from "@/lib/types";
import SaveTrek from "./SaveTrek";

const date = new Intl.DateTimeFormat("en-IN", { day:"numeric", month:"short", year:"numeric", timeZone:"UTC" });
const covers = ["/daylight.webp","/summit.webp","/dawn.webp"];

export default function TrekCards({treks}:{treks:CatalogueTrek[]}) {
  const {user,loading,error} = useAuth();
  const {data,retry} = useResource<WishlistTrek[]>(user ? "wishlist" : null);
  const [changes,setChanges] = useState<Record<string,boolean>>({});
  return <>
    {(error || data === null) && <p role="alert">Wishlist unavailable. {user && <button onClick={retry}>Retry</button>}</p>}
    <div className="trek-grid">
      {treks.map((trek,i)=><article key={trek.id} className="trek-card">
        <div className="cover">
          <Image alt="" src={covers[i%covers.length]} sizes="(max-width: 640px) 100vw, (max-width: 960px) 50vw, 33vw" fill/>
          {!loading && !error && (!user ?
            <Link href={`/login?redirect=/treks/${trek.id}`} prefetch={false} className="heart" aria-label="Sign in to save" aria-description={trek.name}><Heart size={20}/></Link> :
            data && <SaveTrek id={trek.id} name={trek.name} saved={changes[trek.id] ?? data.some(t=>t.trek_id === trek.id)}
              onChange={value=>setChanges(old=>({...old,[trek.id]:value}))}/>)}
        </div>
        <div className="card-body">
          <p><MapPin size={16}/>{trek.region}</p>
          <h3><Link prefetch={false} href={`/treks/${trek.id}`}>{trek.name}</Link><ArrowUpRight size={20}/></h3>
          <p>{trek.duration_days} {trek.duration_days === 1 ? "day" : "days"} · {trek.difficulty}</p>
          <div className="row">
            <div><p><CalendarDays size={16}/><time dateTime={trek.next_departure}>{date.format(new Date(trek.next_departure))}</time></p>
              <p>{trek.available_seats > 0 ? "Places available" : "Sold out"}</p></div>
            <strong>{trek.from_price > 0 ? `From ₹${trek.from_price.toLocaleString("en-IN")}` : "Free option"}</strong>
          </div>
        </div>
      </article>)}
    </div>
  </>;
}
