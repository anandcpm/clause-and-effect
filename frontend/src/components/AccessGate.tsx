import { Lock } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../lib/api";
import { Logo } from "./Logo";

/** Shared-password sign-in for a hosted demo. When the server has no ACCESS_PASSWORD set
 *  (local use) it renders the app straight away. */
export function AccessGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<"checking" | "locked" | "open">("checking");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.authStatus().then((s) => setState(s.authenticated ? "open" : "locked")).catch(() => setState("open"));
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try { await api.login(password); setState("open"); }
    catch (err: any) { setError(err.message); }
    finally { setBusy(false); }
  };

  if (state === "open") return <>{children}</>;
  if (state === "checking") return null;
  return (
    <div className="grid h-full place-items-center bg-zinc-50 p-4 dark:bg-zinc-950">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-5 p-7">
        <Logo />
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold"><Lock className="h-4 w-4" />Sign in to the demo</h1>
          <p className="mt-1 text-sm text-zinc-500">Enter the password you were given. All company data in this demo is synthetic.</p>
        </div>
        <input className="input w-full" type="password" autoFocus autoComplete="current-password" placeholder="Demo password"
          value={password} onChange={(e) => setPassword(e.target.value)} aria-label="Demo password" />
        {error && <p className="text-sm text-rose-600">{error}</p>}
        <button className="btn-primary w-full justify-center" disabled={!password || busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </div>
  );
}
