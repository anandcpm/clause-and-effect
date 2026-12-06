import clsx from "clsx";
import { BarChart3, BookOpen, ClipboardCheck, Database, FlaskConical, Home, Menu, MessageSquare, Moon, Search, Sparkles, Sun, Trophy, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { api } from "../lib/api";
import type { Health } from "../lib/types";
import { Logo, LogoMark } from "./Logo";
import { PersonaSwitcher } from "./PersonaSwitcher";
import { PhaseBadge } from "./ui";

const NAV: { to: string; label: string; icon: typeof Home; live?: boolean; phase?: number }[] = [
  { to: "/", label: "Home", icon: Home, live: true },
  { to: "/assistant", label: "AI Assistant", icon: MessageSquare, live: true },
  { to: "/search", label: "Enterprise Search", icon: Search, live: true },
  { to: "/knowledge", label: "Knowledge Hub", icon: BookOpen, live: true },
  { to: "/stories", label: "Customer Stories", icon: Trophy, live: true },
  { to: "/sources", label: "Data Sources", icon: Database, live: true },
  { to: "/playground", label: "Better Call AI", icon: FlaskConical, live: true },
  { to: "/observability", label: "Observability", icon: BarChart3, live: true },
  { to: "/evals", label: "Evaluations", icon: ClipboardCheck, live: true },
];

function ThemeToggle() {
  const [dark, setDark] = useState(document.documentElement.classList.contains("dark"));
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);
  return (
    <button className="btn-ghost !p-2" onClick={() => setDark(!dark)} aria-label="Toggle theme" title="Toggle light / dark">
      {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  );
}

function Sidebar({ onClose }: { onClose?: () => void }) {
  return (
    <>
      <div className="flex items-center justify-between px-4 py-5">
        <Logo />
        {onClose && <button className="btn-ghost !p-2" onClick={onClose} aria-label="Close menu"><X className="h-5 w-5" /></button>}
      </div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3">
        {NAV.map(({ to, label, icon: Icon, live, phase }) => (
          <NavLink key={to} to={to} end={to === "/"}
            className={({ isActive }) => clsx(
              "flex items-center gap-2.5 rounded-lg px-2.5 py-2.5 text-sm transition-colors lg:py-2",
              isActive ? "bg-white font-medium text-indigo-700 shadow-sm ring-1 ring-zinc-200 dark:bg-zinc-800 dark:text-indigo-300 dark:ring-zinc-700"
                : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800/60",
              !live && "opacity-70")}>
            <Icon className="h-4 w-4" />
            <span className="flex-1">{label}</span>
            {!live && phase && <PhaseBadge phase={phase} />}
          </NavLink>
        ))}
      </nav>
      <div className="m-3 mb-[max(0.75rem,env(safe-area-inset-bottom))] rounded-lg border border-zinc-200 p-3 text-[11px] leading-relaxed text-zinc-500 dark:border-zinc-800">
        <div className="mb-1 flex items-center gap-1 font-medium text-zinc-700 dark:text-zinc-300"><Sparkles className="h-3 w-3" />Demo environment</div>
        All company data is <b>synthetic</b>. Access control is <b>simulated</b>.
      </div>
    </>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<Health>();
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => { api.health().then(setHealth).catch(() => {}); }, []);
  useEffect(() => setMenuOpen(false), [pathname]); // close the phone menu after navigating
  const model = health && (health.budget_exhausted ? "Daily AI budget reached · offline mode" : health.offline_mode ? "Offline demo mode" : health.llm_model);
  return (
    <div className="flex h-full">
      {/* Desktop: fixed sidebar. Phones and tablets: slide-in menu behind the ☰ button. */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-zinc-200 bg-zinc-50/60 lg:flex dark:border-zinc-800 dark:bg-zinc-900/40">
        <Sidebar />
      </aside>
      {menuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-zinc-900/40" onClick={() => setMenuOpen(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white pt-[env(safe-area-inset-top)] shadow-xl dark:bg-zinc-900">
            <Sidebar onClose={() => setMenuOpen(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-zinc-200 px-3 pt-[env(safe-area-inset-top)] box-content sm:gap-3 sm:px-6 dark:border-zinc-800">
          <button className="btn-ghost !p-2 lg:hidden" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <NavLink to="/" className="lg:hidden" aria-label="Home"><LogoMark size={28} /></NavLink>
          <div className="flex-1" />
          {health && !["local", "prod"].includes(health.environment) && (
            <span className="chip !border-fuchsia-300 font-semibold uppercase !text-fuchsia-700 dark:!text-fuchsia-300"
              title="A test environment: its data and settings are separate from production.">{health.environment}</span>
          )}
          {health && (
            <span title={health.budget_exhausted ? "Today's AI budget for this shared demo is used up, so answers come from the offline extractive model until midnight UTC."
              : `LLM: ${health.llm_provider}/${health.llm_model} · Embeddings: ${health.embedding_provider}/${health.embedding_model}`}
              className={clsx("chip min-w-0", health.offline_mode ? "!border-amber-300 !text-amber-700 dark:!text-amber-300" : "!border-emerald-300 !text-emerald-700 dark:!text-emerald-300")}>
              <span className={clsx("h-1.5 w-1.5 shrink-0 rounded-full", health.offline_mode ? "bg-amber-500" : "bg-emerald-500")} />
              <span className={clsx("truncate", health.offline_mode && "hidden sm:inline")}>{model}</span>
              {health.offline_mode && <span className="sm:hidden">Offline</span>}
            </span>
          )}
          <PersonaSwitcher />
          <ThemeToggle />
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
