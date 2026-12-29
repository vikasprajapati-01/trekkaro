import Suggestions from "@/components/Suggestions";
import Image from "next/image";
import Link from "next/link";
import { catalogue } from "@/lib/api";
import TrekCard from "@/components/TrekCard";

export default async function Home() {
  const featured = await catalogue(new URLSearchParams({
    available: "true", sort: "departure", limit: "4",
  })).catch(() => null);
  return <main className="home">
    <section className="hero">
      <Image src="/roopkund.jpg" alt="A hiker on the Roopkund trail looking across a mountain valley" fill preload sizes="100vw" />
      <div className="wrap hero-inner">
        <p className="eyebrow">Trekking in India</p>
        <h1>Find your<br />next trail.</h1>
        <p className="intro">Explore routes, compare dates and book a place<br className="wide" /> on your next trek.</p>
        <form action="/treks" className="search" role="search">
          <svg width="22" height="22" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>
          </svg>
          <input name="q" type="search" placeholder="Trek name or region" aria-label="Trek name or region" maxLength={100} />
          <button>Search <span aria-hidden="true">→</span></button>
        </form>
        <p className="photo-label">Roopkund trail · Uttarakhand</p>
      </div>
    </section>
    <section className="wrap departures">
      <div className="section-heading">
        <div><p className="eyebrow">Open for booking</p><h2>Upcoming departures</h2></div>
        <Link className="see-all" href="/treks">All treks <span aria-hidden="true">↗</span></Link>
      </div>
      {!featured ? <p role="alert">We couldn’t load departures. <Link href="/">Try again</Link></p> :
        featured.treks.length ? featured.treks.map(trek => <TrekCard key={trek.id} trek={trek} />) :
          <p>No open departures right now. <Link href="/planned-treks">Explore community plans</Link></p>}
    </section>
    <Suggestions />
    <section className="planning">
      <div className="wrap planning-inner">
        <div>
          <p className="eyebrow">Community routes</p>
          <h2>Have a trail in mind?</h2>
          <p>Sketch a route, add stops and record who’s coming. Keep it private or share it with the community.</p>
          <Link className="see-all" href="/planned-treks/new">Plan a trek →</Link>
        </div>
        <ol>
          <li>Choose a route and departure.</li>
          <li>Add your group and review the total.</li>
          <li>Check confirmation in your dashboard.</li>
        </ol>
      </div>
    </section>
  </main>;
}
