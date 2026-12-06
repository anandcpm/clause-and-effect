import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Source } from "../lib/types";

/** Turn [1] / [1, 2] markers into links the renderer swaps for citation chips. */
const linkify = (text: string) =>
  text.replace(/\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\](?!\()/g, (_, nums: string) =>
    nums.split(",").map((n) => `[${n.trim()}](#cite-${n.trim()})`).join(""));

export function AnswerMarkdown({ text, sources, onCite }: { text: string; sources: Source[]; onCite: (s: Source) => void }) {
  return (
    <div className="prose prose-sm prose-zinc max-w-none dark:prose-invert prose-p:my-2 prose-ul:my-2 prose-li:my-0.5">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={{
        a: ({ href, children }) => {
          if (href?.startsWith("#cite-")) {
            const src = sources.find((s) => s.n === Number(href.slice(6)));
            return (
              <button onClick={() => src && onCite(src)} title={src ? `${src.title} — ${src.heading ?? ""}` : "Unknown source"}
                className="mx-0.5 inline-grid h-[18px] min-w-[18px] -translate-y-px place-items-center rounded-md bg-indigo-100 px-1 align-middle text-[10px] font-semibold text-indigo-700 no-underline hover:bg-indigo-200 dark:bg-indigo-500/20 dark:text-indigo-300">
                {children}
              </button>
            );
          }
          return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
        },
      }}>{linkify(text)}</ReactMarkdown>
    </div>
  );
}
