"use client";
import { createContext, createElement, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { User } from "@/lib/types";

type SessionState = {
  user: User | null; loading: boolean; error: boolean;
  verificationEmail: string; setVerificationEmail: (email: string) => void;
};

const initialSession: SessionState = {
  user: null, loading: true, error: false, verificationEmail: "", setVerificationEmail: () => {},
};
const Session = createContext<SessionState>(initialSession);
const subscribe = () => () => {};

// A streamed section may hydrate after /me resolves. Its first render must
// match the server markup before it reads the current client session.
export function useAuth() {
  const session = useContext(Session);
  const hydrated = useSyncExternalStore(subscribe, () => true, () => false);
  return hydrated ? session : initialSession;
}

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
