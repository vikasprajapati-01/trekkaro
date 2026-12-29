"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/hooks/useAuth";

export function Brand() {
  return <Link href="/" className="brand">
    <svg aria-hidden="true" width="44" height="34" viewBox="0 0 48 36" fill="currentColor">
      <path d="M0 32 17 4l6 10-3 5-3-5L6 32zm12 0L30 2l18 30h-7L30 13 19 32zm13 0 6-10 6 10z"/>
    </svg>Trekkaro
  </Link>;
}

export default function Navigation() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLButtonElement>(null);
  const linksNav = useRef<HTMLElement>(null);
  useEffect(() => {
    if (open) linksNav.current?.querySelector("a")?.focus();
  }, [open]);
  const { user, loading, error } = useAuth();
  const links = [
    ["/treks", "Explore treks"], ["/planned-treks", "Community"], ["/planned-treks/new", "Plan a trek"],
    ...(user?.role === "admin" ? [["/admin", "Admin"]] : []),
  ];
  return <header className={pathname === "/" ? "topbar over-scene" : "topbar"}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }} onKeyDown={e => {
    if (open && e.key === "Escape") {
      setOpen(false);
      menu.current?.focus();
    }
  }}>
    <div className="wrap nav-row">
      <div onClickCapture={() => setOpen(false)}><Brand /></div>
      <nav ref={linksNav} id="main-links" className={open ? "open" : ""} aria-label="Main">
        {links.map(([href, title]) => <Link key={href} href={href} onClick={() => setOpen(false)}
          aria-current={pathname === href ? "page" : undefined}>{title}</Link>)}
      </nav>
      <Link className="account" prefetch={false} href={user || error ? "/dashboard" : "/login"} onClick={() => setOpen(false)}>
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
          <circle cx="12" cy="7" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>
        </svg>
        {loading || error ? "Account" : user ? "Dashboard" : "Log in"}
      </Link>
      <button ref={menu} className="menu" aria-expanded={open} aria-controls="main-links"
        aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen(!open)}>
        <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
          <path d={open ? "M5 5l14 14M19 5 5 19" : "M2 6h20M2 12h20M2 18h20"} />
        </svg>
      </button>
    </div>
  </header>;
}
