"use client";

import { useEffect, useState } from "react";
import { proxyFetch } from "@/lib/client-api";

// Each section owns its request so a slow or failed read cannot block its siblings.
export function useResource<T>(path: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{path:string; attempt:number; data:T | null}>();
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const finish = (data:T | null) => {
      if (!controller.signal.aborted) setResult({path, attempt, data});
    };
    proxyFetch<T>(path, {signal:controller.signal}).then(finish, () => finish(null));
    return () => controller.abort();
  }, [path, attempt]);
  return {
    data: result?.path === path && result.attempt === attempt ? result.data : undefined,
    retry: () => setAttempt(n => n + 1),
  };
}
