import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { configureApi, post } from "../lib/api";

export type Role = "guest" | "host";
export interface Session {
  token: string;
  expiresAt: number; // epoch ms
  user: { id: string; role: Role };
}

interface AuthValue {
  session: Session | null;
  /** True until the stored session has been read, so guards do not flash the login page. */
  loading: boolean;
  login: (email: string, password: string, role: Role) => Promise<Session>;
  logout: () => void;
}

const STORAGE_KEY = "airbnb-prototype.session";
const AuthContext = createContext<AuthValue | null>(null);

function readStored(): Session | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const stored = JSON.parse(raw) as Session;
    return stored.expiresAt > Date.now() ? stored : null;
  } catch {
    return null; // storage can be unavailable (private mode); the app then simply asks for a login
  }
}

function writeStored(session: Session | null): void {
  try {
    if (session) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore: the session still works in memory
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  const tokenRef = useRef<string | null>(null);

  const logout = useCallback(() => {
    tokenRef.current = null;
    writeStored(null);
    setSession(null);
  }, []);

  useEffect(() => {
    configureApi({ getToken: () => tokenRef.current, onUnauthorized: logout });
    const stored = readStored();
    tokenRef.current = stored?.token ?? null;
    setSession(stored);
    setLoading(false);
  }, [logout]);

  // Sign out by itself when the token expires, so the user is never stuck on a page that only returns 401.
  useEffect(() => {
    if (!session) return;
    const timer = setTimeout(logout, Math.max(session.expiresAt - Date.now(), 0));
    return () => clearTimeout(timer);
  }, [session, logout]);

  const login = useCallback(async (email: string, password: string, role: Role) => {
    const { data } = await post<{ token: string; expires_in: number; user: { id: string; role: Role } }>(
      "/auth/login",
      { email, password, role },
    );
    const next: Session = { token: data.token, expiresAt: Date.now() + data.expires_in * 1000, user: data.user };
    tokenRef.current = next.token;
    writeStored(next);
    setSession(next);
    return next;
  }, []);

  const value = useMemo(() => ({ session, loading, login, logout }), [session, loading, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}

/** Where each role lands after signing in. */
export function homeFor(role: Role): string {
  return role === "host" ? "/host" : "/";
}
