import Link from "next/link";
import type { CatalogueTrek } from "@/lib/types";

const date = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export default function TrekCard({ trek }: { trek: CatalogueTrek }) {
  return <article className="trek-row">
    <time dateTime={trek.next_departure}>{date.format(new Date(trek.next_departure))}</time>
    <div>
      <h3><Link prefetch={false} href={`/treks/${trek.id}`}>{trek.name}</Link></h3>
      <p>{trek.region} · {trek.duration_days} {trek.duration_days === 1 ? "day" : "days"} · {trek.difficulty}</p>
    </div>
    <div className="trek-price">
      <strong>{trek.from_price > 0 ? `From ₹${trek.from_price.toLocaleString("en-IN")}` : "Free option"}</strong>
      <p>{trek.available_seats > 0 ? "Places available" : "Sold out"}</p>
    </div>
    <span className="arrow" aria-hidden="true">↗</span>
  </article>;
}
