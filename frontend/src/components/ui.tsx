import clsx from "clsx";
import { Info } from "lucide-react";
import type { ReactNode } from "react";
import { SENSITIVITY_LABEL } from "../lib/format";

export function Tip({ text, children }: { text: string; children?: ReactNode }) {
  return (
    // tabIndex: phones have no hover, so a tap focuses the icon and shows the tip.
    <span className="group relative inline-flex items-center gap-1 outline-none" tabIndex={0}>
      {children}
      <Info className="h-3.5 w-3.5 cursor-help text-zinc-400" />
      <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-2 hidden w-64 max-w-[calc(100vw-2rem)] -translate-x-1/2 rounded-lg bg-zinc-900 px-3 py-2 text-xs font-normal leading-relaxed text-white shadow-lg group-hover:block group-focus:block dark:bg-zinc-700">
        {text}
      </span>
    </span>
  );
}

export function SensitivityBadge({ value }: { value: string }) {
  const cls = {
    company: "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300",
    department: "bg-sky-50 text-sky-700 ring-sky-600/20 dark:bg-sky-500/10 dark:text-sky-300",
    confidential: "bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300",
    privileged: "bg-violet-50 text-violet-700 ring-violet-600/20 dark:bg-violet-500/10 dark:text-violet-300",
  }[value] ?? "";
  return <span className={clsx("whitespace-nowrap rounded-md px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset", cls)}>{SENSITIVITY_LABEL[value] ?? value}</span>;
}

export function StatusPill({ status }: { status: string }) {
  const cls = {
    indexed: "bg-emerald-500", processing: "bg-amber-500 animate-pulse",
    pending: "bg-zinc-400 animate-pulse", failed: "bg-rose-500",
  }[status] ?? "bg-zinc-400";
  return (
    <span className="inline-flex items-center gap-1.5 text-xs capitalize text-zinc-600 dark:text-zinc-300">
      <span className={clsx("h-2 w-2 rounded-full", cls)} />{status}
    </span>
  );
}

export function PhaseBadge({ phase }: { phase: number }) {
  return <span className="rounded-full bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">P{phase}</span>;
}

export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: string; right?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-zinc-500">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700">{children}</div>;
}
