"use client";

import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";

import { SlidersHorizontal, X } from "lucide-react";

const labels:Record<string,string> = {
  q:"Search", region:"Region", difficulty:"Difficulty", min_price:"Min ₹", max_price:"Max ₹", max_days:"Max days", available:"Open seats only",
};

export default function Filters({query}:{query:string}) {
  const router = useRouter();
  const drawer = useRef<HTMLDialogElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const [pending, start] = useTransition();
  const [priceError, setPriceError] = useState(false);
  const params = new URLSearchParams(query);
  const value = (key:string) => params.get(key) ?? "";
  function apply(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams();
    new FormData(event.currentTarget).forEach((entry,key)=>{
      if (typeof entry === "string" && entry.trim()) next.set(key,entry.trim());
    });
    if (next.has("max_price") && Number(next.get("min_price")) > Number(next.get("max_price"))) {
      setPriceError(true);
      event.currentTarget.querySelector<HTMLInputElement>('[name="max_price"]')?.focus();
      return;
    }
    drawer.current?.close();
    start(()=>router.push("/treks?"+next,{scroll:false}));
  }
  const fields = <>
    <label>Region<input name="region" maxLength={80} placeholder="Any region" defaultValue={value("region")}/></label>
    <label>Difficulty<select name="difficulty" defaultValue={value("difficulty")}>
      <option value="">All levels</option>
      {["Easy","Moderate","Hard","Extreme"].map(level=><option key={level}>{level}</option>)}
    </select></label>
    {["min_price","max_price","max_days"].map(key=><label key={key}>{labels[key]}
      <input name={key} type="number" min={key==="max_days"?1:0} step={key==="max_days"?1:0.01} defaultValue={value(key)} placeholder="Any"
        onChange={key==="max_days" ? undefined : ()=>setPriceError(false)}/>
    </label>)}
    <label className="available"><input name="available" type="checkbox" value="true" defaultChecked={value("available")==="true"}/> Open seats only</label>
  </>;
  const basic = <>
    <label>Trek or region<input name="q" type="search" placeholder="Search trails" maxLength={100} defaultValue={value("q")}/></label>
    <label>Sort by<select name="sort" defaultValue={value("sort") || "name"}>
      <option value="name">Name</option><option value="departure">Soonest departure</option>
      <option value="duration">Shortest first</option><option value="price">Lowest price</option>
    </select></label>
  </>;
  const submit = <div className="actions">
    {priceError && <p role="alert">Maximum price must be at least the minimum price.</p>}
    <button className="action" disabled={pending}>{pending ? "Updating…" : "Apply filters"}</button>
    <button className="underline" type="button" onClick={()=>{
      setPriceError(false);
      form.current?.reset();
      drawer.current?.querySelector("form")?.reset();
      drawer.current?.close();
      router.push("/treks");
    }}>Clear</button>
  </div>;
  return <div className="catalogue-controls" aria-busy={pending}>
    <form ref={form} action="/treks" className="filters panel" onSubmit={apply}>
      {basic}{fields}{submit}
      <button type="button" className="outline-action open-filters" onClick={()=>{
        setPriceError(false);
        drawer.current?.querySelector("form")?.reset();
        const search = drawer.current?.querySelector<HTMLInputElement>("input[name=q]");
        if (search && form.current) search.value=String(new FormData(form.current).get("q") ?? "");
        drawer.current?.showModal();
      }}><SlidersHorizontal size={18}/> Filters</button>
    </form>
    <dialog ref={drawer} aria-labelledby="filters-title" onClose={()=>setPriceError(false)}>
      <div className="section-heading"><h2 id="filters-title">Search &amp; filters</h2>
        <button aria-label="Close filters" onClick={()=>drawer.current?.close()}><X/></button></div>
      <form action="/treks" onSubmit={apply} className="grid gap-4">{basic}{fields}{submit}</form>
    </dialog>
    <div className="actions mt-4" aria-live="polite">
      {pending && <span>Refreshing results…</span>}
      {Array.from(params,([key,v])=>{
        if (!labels[key]) return null;
        const next=new URLSearchParams(params);
        next.delete(key);
        return <button type="button" key={key} disabled={pending}
          onClick={()=>start(()=>router.push("/treks?"+next,{scroll:false}))} className="chip" aria-label={`Remove ${labels[key]} ${v}`}>
          {labels[key]} {key!=="available" && v}<X size={16}/>
        </button>;
      })}
    </div>
  </div>;
}
