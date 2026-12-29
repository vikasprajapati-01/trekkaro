export default function Loading() {
  return <main className="wrap" aria-busy="true">
    <p role="status">Loading…</p>
    <div className="bg-stone-200 h-10 w-2/3 my-6" />
    <div className="bg-stone-200 h-32" />
  </main>;
}
