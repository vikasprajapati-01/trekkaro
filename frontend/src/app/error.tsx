"use client";
export default function ErrorPage({reset}: {reset: () => void}) {
  return <main className="wrap">
    <h1>Page unavailable</h1>
    <p role="alert" className="my-5">We couldn’t load this page. Check your connection.</p>
    <button className="action" onClick={reset}>Try again</button>
  </main>;
}
