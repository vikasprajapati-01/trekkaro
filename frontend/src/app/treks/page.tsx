import Link from "next/link";
import { catalogue } from "@/lib/api";
import TrekCard from "@/components/TrekCard";

const pageSize = 12;
export const metadata = { title: "Explore treks" };

export default async function TreksPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const raw = await searchParams;
  const params = new URLSearchParams();
  for (const field of ["q", "region", "difficulty", "min_price", "max_price", "max_days", "available", "sort"]) {
    const value = raw[field];
    if (typeof value === "string" && value.trim()) params.set(field, value.trim());
  }
  const page = Math.max(1, Math.min(100000, parseInt(String(raw.page), 10) || 1));
  const href = (n: number) => `/treks?${params}&page=${n}`;
  const result = await catalogue(new URLSearchParams({
    ...Object.fromEntries(params), offset: String((page - 1) * pageSize), limit: String(pageSize),
  })).catch(() => null);
  const field = (name: string) => params.get(name) ?? "";
  return <main className="wrap catalogue">
    <p className="eyebrow">Trek catalogue</p>
    <h1>Explore treks</h1>
    <form className="plan-form filters" key={params.toString()} action="/treks">
      <label>Trek or region<input name="q" type="search" placeholder="Search trails" maxLength={100} defaultValue={field("q")} /></label>
      <label>Region<input name="region" maxLength={80} placeholder="Any region" defaultValue={field("region")} /></label>
      <label>Difficulty<select name="difficulty" defaultValue={field("difficulty")}>
        <option value="">All levels</option>
        {["Easy", "Moderate", "Hard", "Extreme"].map(level => <option key={level}>{level}</option>)}
      </select></label>
      <label>Sort by<select name="sort" defaultValue={field("sort") || "name"}>
        <option value="name">Name</option><option value="departure">Soonest departure</option>
        <option value="duration">Shortest first</option><option value="price">Lowest price</option>
      </select></label>
      <label>Min ₹<input type="number" step="0.01" name="min_price" min="0" defaultValue={field("min_price")} /></label>
      <label>Max ₹<input type="number" step="0.01" name="max_price" min="0" defaultValue={field("max_price")} /></label>
      <label>Max days<input type="number" name="max_days" min="1" defaultValue={field("max_days")} /></label>
      <label className="available"><input type="checkbox" name="available" value="true" defaultChecked={field("available") === "true"} /> Open seats only</label>
      <div className="flex items-center gap-5">
        <button className="action">Apply filters</button><Link className="underline" href="/treks">Clear</Link>
      </div>
    </form>
    {!result ? <p role="alert">Unable to load treks. Check your filters or <Link href="/treks">start again</Link>.</p> :
      <>
        <p className="mb-5">{result.total} {result.total === 1 ? "trek" : "treks"} found</p>
        {result.treks.map(trek => <TrekCard key={trek.id} trek={trek} />)}
        {!result.treks.length && <p>No treks match this page. <Link href="/treks">Clear filters</Link></p>}
        <nav aria-label="Pages" className="flex gap-4 mt-6">
          {page > 1 && <Link href={href(page - 1)}>← Previous</Link>}
          {result.total > pageSize && <span>Page {page}</span>}
          {page * pageSize < result.total && <Link href={href(page + 1)}>Next →</Link>}
        </nav>
      </>}
  </main>;
}
