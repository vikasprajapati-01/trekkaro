export function Skeleton({label, height = 120}: {label: string; height?: number}) {
  return <div className="skeleton" role="status">
    <p className="sr-only">{label}</p>
    <span style={{width:"45%",height:24}} />
    <span style={{height}} />
  </div>;
}

export function CardSkeletons() {
  return <div className="trek-grid">{[1,2,3].map(i =>
    <Skeleton key={i} label={i === 1 ? "Finding treks…" : ""} height={310} />)}</div>;
}

export function PageSkeleton({label = "Loading…"}: {label?:string}) {
  return <main className="max-w-4xl"><Skeleton label={label} height={340} /></main>;
}

export function LoadError({message}: {message:string}) {
  return <main className="max-w-xl"><p role="alert">{message} <a href="">Retry</a></p></main>;
}
