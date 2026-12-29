"use client";
import { Heart, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { proxyFetch } from "@/lib/client-api";

export default function SaveTrek({id, name, saved, onChange}: {
  id:string; name:string; saved:boolean; onChange:(saved:boolean) => void;
}) {
  const [busy,setBusy] = useState(false);
  const [failed,setFailed] = useState(false);
  async function toggle() {
    if (busy) return;
    setBusy(true);
    setFailed(false);
    try {
      await proxyFetch(`wishlist/${id}`, {method:saved ? "DELETE" : "POST"});
      onChange(!saved);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return <div className="save-control">
    <button className="heart" type="button" aria-pressed={saved} disabled={busy} onClick={toggle}
      aria-label={`${busy ? "Saving" : saved ? "Remove from wishlist" : "Add to wishlist"} · ${name}`}>
      {busy ? <LoaderCircle className="animate-spin" size={20}/> : <Heart size={20} fill={saved ? "currentColor" : "none"}/>}
    </button>
    {failed && <p role="alert">Couldn’t save. Try again.</p>}
  </div>;
}
