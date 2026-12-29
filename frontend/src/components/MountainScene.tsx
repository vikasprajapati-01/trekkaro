"use client";

import Image from "next/image";
import { useEffect, useRef } from "react";

export default function MountainScene() {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const target = canvas.current;
    if (!target) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false;
    let dispose: (() => void) | undefined;
    let pending = false;
    let mounted = true;
    const eligible = () => mounted && visible && !document.hidden && !reduced.matches;
    async function update() {
      if (reduced.matches) {
        dispose?.();
        dispose = undefined;
      }
      if (!target || !eligible() || pending || dispose) return;
      pending = true;
      try {
        const {mountLandscape} = await import("./landscape");
        if (eligible()) dispose = mountLandscape(target);
      } catch {
        target.classList.remove("ready");
      } finally {
        pending = false;
      }
    }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      void update();
    });
    observer.observe(target);
    reduced.addEventListener("change",update);
    document.addEventListener("visibilitychange",update);
    return () => {
      mounted = false;
      observer.disconnect();
      reduced.removeEventListener("change",update);
      document.removeEventListener("visibilitychange",update);
      dispose?.();
    };
  },[]);
  return <div className="scene" aria-hidden="true">
    <Image fill src="/summit.webp" sizes="100vw" alt="" unoptimized preload/>
    <canvas ref={canvas}/>
  </div>;
}
