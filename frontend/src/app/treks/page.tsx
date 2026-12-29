import Link from "next/link";
import { Suspense } from "react";
import { catalogue } from "@/lib/api";
import TrekCards from "@/components/TrekCard";
import { CardSkeletons } from "@/components/Loading";
import Filters from "./Filters";

const pageSize = 12;
export const metadata = {title:"Explore treks"};

async function Results({params,page}:{params:URLSearchParams; page:number}) {
  const href = (n:number) => `/treks?${new URLSearchParams({...Object.fromEntries(params), page:String(n)})}`;
  if (params.has("max_price") && Number(params.get("min_price")) > Number(params.get("max_price"))) {
    return <p role="alert">Maximum price must be at least the minimum price.</p>;
  }
  const result = await catalogue(new URLSearchParams({
    ...Object.fromEntries(params), offset:String((page-1)*pageSize), limit:String(pageSize),
  })).catch(()=>null);
  if (!result) return <p role="alert">Unable to load treks. Check your filters, <a href={href(page)}>retry</a> or <Link href="/treks">start again</Link>.</p>;
  return <>
    <p className="mb-5 font-bold" role="status">{result.total} {result.total===1 ? "trek" : "treks"} found</p>
    {result.treks.length ? <TrekCards treks={result.treks}/> :
      <div className="panel empty">{params.size || page>1 ? "No treks match this page." : "No upcoming departures yet."} <Link href="/treks">Clear filters</Link> or <Link href="/planned-treks">browse community plans</Link>.</div>}
    <nav aria-label="Pages" className="actions mt-6">
      {page>1 && <Link className="outline-action" href={href(page-1)}>← Previous</Link>}
      {result.total>pageSize && <span>Page {page}</span>}
      {page*pageSize<result.total && <Link className="outline-action" href={href(page+1)}>Next →</Link>}
    </nav>
  </>;
}

export default async function TreksPage({searchParams}:PageProps<"/treks">) {
  const raw = await searchParams;
  const params = new URLSearchParams();
  for (const field of ["q","region","difficulty","min_price","max_price","max_days","available","sort"]) {
    const value = raw[field];
    if (typeof value !== "string" || !value.trim()) continue;
    if (field === "available") {
      if (["true","1","yes","on","y","t"].includes(value.trim().toLowerCase())) params.set(field,"true");
    } else params.set(field,value.trim());
  }
  const page = Math.max(1,Math.min(100000,parseInt(String(raw.page),10)||1));
  return <main className="catalogue">
    <p className="eyebrow">Trek catalogue</p>
    <h1>Explore treks</h1>
    <Filters key={params.toString()} query={params.toString()}/>
    <Suspense fallback={<CardSkeletons/>}><Results params={params} page={page}/></Suspense>
  </main>;
}
