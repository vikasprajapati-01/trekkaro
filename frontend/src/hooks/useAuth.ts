"use client";
import { createContext, createElement, useContext, useEffect, useState, type ReactNode } from "react";
import { User } from "@/lib/types";

const Session = createContext<{
  user: User | null; loading: boolean; error: boolean;
  verificationEmail: string; setVerificationEmail: (email: string) => void;
}>({
  user: null, loading: true, error: false, verificationEmail: "", setVerificationEmail: () => {},
});

export function useAuth() { return useContext(Session); }

export function SessionProvider({ children }: {children: ReactNode}) {
  const [user, setUser] = useState<User | null>(null);
  const [verificationEmail, setVerificationEmail] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/auth/me", { signal: controller.signal })
      .then((res) => {
        if (res.status === 401) return null;
        if (!res.ok) throw new Error("Session unavailable");
        return res.json();
      })
      .then(setUser)
      .catch(() => { if (!controller.signal.aborted) setError(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  return createElement(Session.Provider, { value: { user, loading, error, verificationEmail, setVerificationEmail } }, children);
}
