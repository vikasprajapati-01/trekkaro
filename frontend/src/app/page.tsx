import { Suspense } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowDown, ArrowRight, MapPin, Mountain, Route, Search } from "lucide-react";
import { apiFetch, catalogue } from "@/lib/api";
import type { PublicPlannedTrek } from "@/lib/types";
import { CardSkeletons, Skeleton } from "@/components/Loading";
import Suggestions from "@/components/Suggestions";
import TrekCards from "@/components/TrekCard";
import MountainScene from "@/components/MountainScene";

async function Departures() {
  const result = await catalogue(new URLSearchParams({available:"true", sort:"departure", limit:"3"})).catch(()=>null);
  if (!result) return <p role="alert">We couldn’t load departures. <a href="">Try again</a></p>;
  return result.treks.length ? <TrekCards treks={result.treks}/> :
    <p className="empty">No open departures right now. <Link href="/planned-treks">Explore community plans</Link></p>;
}

async function PublicPlans() {
  const plans = await apiFetch<PublicPlannedTrek[]>("/api/v1/planned-treks/public").catch(()=>null);
  if (!plans) return <p role="alert">Plans unavailable. <Link href="/planned-treks">Retry</Link></p>;
  return <ul>{plans.slice(0,3).map(plan=><li key={plan.id}>
    <Link href={`/planned-treks/${plan.id}`} className="row py-3 border-t">
      <strong>{plan.name}</strong><span>{plan.region} · {plan.difficulty} ↗</span>
    </Link>
  </li>)}</ul>;
}

export default function Home() {
  return <main className="home">
    <section className="hero">
      <MountainScene/>
      <div className="wrap hero-inner">
        <div className="hero-copy">
          <p className="eyebrow"><Mountain size={20}/> Trekking in India</p>
          <h1>Find your next<br/><em>summit.</em></h1>
          <p className="intro">Discover mountain trails, compare departures and book your next trek.</p>
          <div className="actions">
            <Link className="action" href="/treks">Explore treks <ArrowRight size={19}/></Link>
            <Link className="glass action" href="/planned-treks/new"><Route size={18}/> Plan a trek</Link>
          </div>
        </div>
        <div className="hero-tools row">
          <form className="search" action="/treks" role="search">
            <MapPin size={22}/>
            <label>Destination<input type="search" placeholder="Trek name or region" name="q" maxLength={100}/></label>
            <label>Difficulty<select name="difficulty">
              <option value="">All levels</option>
              {["Easy","Moderate","Hard","Extreme"].map(level=><option key={level}>{level}</option>)}
            </select></label>
            <button className="action" aria-label="Search"><Search size={20}/><span>Search</span></button>
          </form>
          <a href="#departures" className="scroll-link">Scroll to discover <ArrowDown size={18}/></a>
        </div>
      </div>
    </section>
    <section id="departures" className="wrap departures">
      <div className="section-heading">
        <div><p className="eyebrow">Open for booking</p><h2 className="display">Upcoming departures</h2></div>
        <Link className="see-all" href="/treks">All treks <ArrowRight size={20}/></Link>
      </div>
      <Suspense fallback={<CardSkeletons/>}><Departures/></Suspense>
    </section>
    <section className="explore-band">
      <div className="wrap layout-grid">
        <div className="explore-photo">
          <Image src="/roopkund.jpg" fill sizes="(max-width: 760px) 100vw, 54vw" alt="A hiker on the Roopkund trail looking across a mountain valley"/>
          <span>Roopkund trail · Uttarakhand</span>
        </div>
        <div>
          <p className="eyebrow">Choose your pace</p>
          <h2 className="display">Find your kind of trail</h2>
          {["Easy","Moderate","Hard","Extreme"].map(level=><Link className="row" key={level}
            href={`/treks?difficulty=${level}`}>{level} treks <ArrowRight size={18}/></Link>)}
        </div>
      </div>
    </section>
    <Suggestions/>
    <section className="wrap community-feature layout-grid">
      <div><p className="eyebrow">Community routes</p>
        <h2 className="display">Plan a trek together</h2>
        <p className="muted my-5">Sketch a route, add stops and record who’s coming. Keep it private or share it with the community.</p>
        <Link className="action" href="/planned-treks/new">Start a plan <ArrowRight size={18}/></Link>
      </div>
      <div><Suspense fallback={<Skeleton label="Loading public plans…"/>}><PublicPlans/></Suspense>
        <Link className="see-all" href="/planned-treks">Browse community plans <ArrowRight size={18}/></Link>
      </div>
    </section>
  </main>;
}
