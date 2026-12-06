export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#6366f1" /><stop offset="1" stopColor="#a855f7" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill="url(#lg)" />
      <text x="32" y="47" textAnchor="middle" fontFamily="Georgia, 'Times New Roman', serif" fontSize="44" fontWeight="700" fill="#fff">&amp;</text>
    </svg>
  );
}

export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <div className="leading-tight">
        <div className="text-[15px] font-semibold tracking-tight">Clause <span className="font-serif text-indigo-600 dark:text-indigo-400">&amp;</span> Effect</div>
        <div className="text-[11px] text-zinc-500">Every clause counts.</div>
      </div>
    </div>
  );
}
