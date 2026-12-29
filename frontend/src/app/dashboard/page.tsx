"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, CalendarDays, Heart, MapPinned, Compass, LogOut } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useResource } from "@/hooks/useResource";
import { Skeleton } from "@/components/Loading";
import SaveTrek from "@/components/SaveTrek";
import type { BookingDetail, PlannedTrek, Trek, WishlistTrek, TrekDetail } from "@/lib/types";
import DashboardLoading from "./loading";

const date = new Intl.DateTimeFormat("en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const format = (value:string) => date.format(new Date(value));
const uncertain = (b:BookingDetail) => b.status === "pending" ||
  /unknown|failed|reconciliation|^refund_/.test(b.payment_status);

function Retry({children, retry}:{children:React.ReactNode; retry:()=>void}) {
  return <p role="alert">{children} <button className="underline" onClick={retry}>Retry</button></p>;
}

function NextJourney({booking:b}:{booking?:BookingDetail}) {
  const {data:trek} = useResource<TrekDetail>(b?.trek_id ? `treks/${b.trek_id}` : null);
  return <section className="journey">
    <Image src="/roopkund.jpg" sizes="(max-width: 900px) 100vw, 62vw" alt="" fill priority />
    <p className="eyebrow"><CalendarDays size={16}/>{b ? "Next adventure" : "Explore the mountains"}</p>
    <h2 className="display">{b?.trek_name ?? "Where will you go next?"}</h2>
    {b ? <>
      <p>{format(b.start_date)} – {format(b.end_date)}</p>
      <p>{trek && `${trek.region} · ${trek.duration_days} days · `}{b.participant_count} {b.participant_count === 1 ? "participant" : "participants"}</p>
      <dl className="journey-status">
        <div><dt>Booking</dt><dd>{b.status}</dd></div>
        <div><dt>Payment</dt><dd>{b.payment_status.replaceAll("_"," ")}</dd></div>
      </dl>
      <Link className="action" href={`/bookings/${b.id}`}>View booking <ArrowRight size={18}/></Link>
    </> : <>
      <p>No upcoming confirmed treks. Compare open departures and find a date that fits.</p>
      <Link className="action" href="/treks?available=true">See open dates <ArrowRight size={18}/></Link>
    </>}
  </section>;
}

function Bookings() {
  const {data, retry} = useResource<BookingDetail[]>("bookings");
  const [filter,setFilter] = useState("All");
  if (data === undefined) return <>
    <Skeleton label="Checking upcoming treks…" height={260}/>
    <Skeleton label="Loading booking history…" height={150}/>
  </>;
  if (!data) return <Retry retry={retry}>Booking history unavailable. Check your bookings before starting a new payment.</Retry>;
  const today = new Intl.DateTimeFormat("sv-SE", {timeZone:"Asia/Kolkata"}).format(new Date());
  const filters: Record<string,(b:BookingDetail)=>boolean> = {
    All: () => true,
    Upcoming: b => b.status === "booked" && b.start_date >= today,
    Completed: b => b.status === "booked" && b.end_date < today,
    Pending: b => b.status === "pending",
    Cancelled: b => b.status === "cancelled",
    Refunds: b => b.payment_status.includes("refund"),
  };
  const next = data.filter(filters.Upcoming).sort((a,b) => a.start_date.localeCompare(b.start_date))[0];
  const attention = data.filter(uncertain);
  const visible = data.filter(filters[filter]);
  return <>
    {!!attention.length && <section className="attention">
      <h2>Needs attention</h2>
      {attention.map(b => <Link key={b.id} href={`/bookings/${b.id}`}>
        <span>{b.trek_name} · {b.payment_status.replaceAll("_"," ")}</span>
        <strong>Check status →</strong>
      </Link>)}
    </section>}
    <NextJourney booking={next}/>
    {!!data.length && <section>
      <div className="section-heading"><h2>My bookings</h2>
        <select aria-label="Filter bookings" value={filter} onChange={e=>setFilter(e.target.value)}>
          {Object.keys(filters).map(key=><option key={key}>{key}</option>)}
        </select>
      </div>
      {!visible.length && <p role="status">No bookings in this view.</p>}
      <ul>{visible.map(b=><li className="history-row" key={b.id}>
        <div><h3>{b.trek_name}</h3><p className="muted">{format(b.start_date)} – {format(b.end_date)} · {b.participant_count} {b.participant_count === 1 ? "person" : "people"}</p></div>
        <span className="status-tag" data-tone={uncertain(b) ? "pending" : b.status}>{b.status} · {b.payment_status.replaceAll("_"," ")}</span>
        <Link className="see-all" href={`/bookings/${b.id}`}>View <ArrowRight size={16}/></Link>
      </li>)}</ul>
    </section>}
  </>;
}

function SavedTrek({trek}:{trek:WishlistTrek}) {
  const [saved,setSaved] = useState(true);
  const [check,setCheck] = useState(false);
  const {data,retry} = useResource<TrekDetail>(check ? `treks/${trek.trek_id}` : null);
  const open = data?.batches.filter(b=>b.seats_available && (b.approved_free || b.price >= 1));
  return <li className="compact-trek">
    <Image width={64} height={64} src="/summit.webp" alt=""/>
    <div>
      <Link href={`/treks/${trek.trek_id}`} prefetch={false}><strong>{trek.name}</strong></Link>
      <p>{trek.region} · {trek.difficulty} {trek.season}</p>
      {!saved ? <p role="status">Removed from wishlist</p> : !check ?
        <button className="underline" onClick={()=>setCheck(true)}>Price &amp; availability</button> :
        data === null ? <Retry retry={retry}>Unavailable.</Retry> :
        <p role="status">{!open ? "Checking…" : !open.length ? "No open dates" :
          `From ₹${Math.min(...open.map(b=>b.price))} · ${open.length} open departure${open.length === 1 ? "" : "s"}`}</p>}
    </div>
    <SaveTrek id={trek.trek_id} name={trek.name} saved={saved} onChange={setSaved}/>
  </li>;
}

function SideSection<T>({title, icon, path, empty, children}:{
  title:string; icon:React.ReactNode; path:string; empty:React.ReactNode; children:(items:T[])=>React.ReactNode;
}) {
  const {data,retry} = useResource<T[]>(path);
  return <section>
    <h2>{icon}{title}</h2>
    {data === undefined ? <Skeleton label={`Loading ${title}…`} height={56}/> :
      !data ? <Retry retry={retry}>Couldn’t load this section.</Retry> :
      data.length ? <ul>{children(data)}</ul> : <div className="muted">{empty}</div>}
  </section>;
}

export default function DashboardPage() {
  const {user,loading,error} = useAuth();
  const [leaving,setLeaving] = useState(false);
  const [failed,setFailed] = useState(false);
  async function logout() {
    setLeaving(true);
    const result = await fetch("/api/auth/logout", {method:"POST"}).catch(()=>null);
    if (!result) { setLeaving(false); setFailed(true); return; }
    window.location.href = result.ok ? "/login" : "/login?error=logout_incomplete";
  }

  if (loading) return <DashboardLoading/>;
  if (!user || error) return <main><p role="alert">{error ? "Could not check your session." : "Your session has ended."} <a href="/login?redirect=/dashboard">Log in</a></p></main>;
  return <main className="dashboard">
    <header className="section-heading">
      <div><p className="eyebrow">My journeys</p><h1>Welcome, {user.name}</h1>
        <p className="muted mt-2">Manage your departures, saved trails and group plans.</p>
      </div>
      <div className="actions"><Link href="/treks" className="action">Explore treks <ArrowRight size={18}/></Link>
        <Link href="/planned-treks/my" className="outline-action">My trek plans</Link>
      </div>
    </header>
    <div className="layout-grid">
      <div className="journeys"><Bookings/></div>
      <aside>
        <SideSection<WishlistTrek> title="My wishlist" path="wishlist" icon={<Heart/>}
          empty={<>Save a trek with the heart on any <Link href="/treks" className="underline">catalogue card</Link>.</>}>
          {items=>items.map(t=><SavedTrek key={t.trek_id} trek={t}/>)}
        </SideSection>
        <SideSection<Trek> title="Recommended for you" path="treks/recommended" icon={<Compass/>}
          empty="Book or save a trek to get personalised recommendations.">
          {items=>items.map(t=><li key={t.id} className="compact-trek">
            <Image src="/daylight.webp" width={64} height={64} alt=""/>
            <div><strong>{t.name}</strong><p>{t.region} · {t.difficulty} {t.season}</p><p>{t.reason}</p></div>
            <Link prefetch={false} href={`/treks/${t.id}`} className="see-all">View</Link>
          </li>)}
        </SideSection>
        <SideSection<PlannedTrek> title="Community plans" path="planned-treks/my" icon={<MapPinned/>}
          empty={<Link href="/planned-treks/new" className="underline">Start a group itinerary</Link>}>
          {items=>items.map(t=><li className="row" key={t.id}>
            <Link className="underline" href={`/planned-treks/${t.id}${t.status === "draft" ? "/edit" : ""}`}>
              {t.status === "draft" && "Edit · "}{t.name}
            </Link>
            <span className="status-tag" data-tone={t.status}>{t.status}</span>
          </li>)}
        </SideSection>
        <section>
          <p>{user.email}</p>
          <div className="actions">
            <Link href="/planned-treks" className="underline">Community plans</Link>
            {user.role === "admin" && <>
              <Link href="/admin" className="underline">Admin panel</Link>
              <Link href="/admin/planned-treks" className="underline">Review submissions</Link>
            </>}
            <button className="actions" disabled={leaving} onClick={logout}><LogOut size={16}/>{leaving ? "Signing out…" : "Logout"}</button>
          </div>
          {failed && <p role="alert">Sign-out failed. Please retry.</p>}
        </section>
      </aside>
    </div>
  </main>;
}
