"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

export function Pagination({
  current,
  total,
  onChange,
}: {
  current: number;
  total: number;
  onChange: (page: number) => void;
}) {
  if (total <= 1) return null;

  const getPages = (): (number | " ")[] => {
    if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
    const pages: (number | " ")[] = [1];
    if (current > 3) pages.push(" ");
    for (let p = Math.max(2, current - 1); p <= Math.min(total - 1, current + 1); p++) {
      pages.push(p);
    }
    if (current < total - 2) pages.push(" ");
    pages.push(total);
    return pages;
  };

  const btnBase =
    "inline-flex h-8 min-w-[2rem] items-center justify-center rounded-lg px-2 text-xs font-medium transition";

  return (
    <div className="flex items-center justify-center gap-1">
      <button
        type="button"
        onClick={() => onChange(current - 1)}
        disabled={current === 1}
        className={`${btnBase} text-foreground/50 hover:bg-foreground/[0.06] hover:text-foreground disabled:opacity-30`}
        aria-label="Previous page"
      >
        <ChevronLeft size={14} />
      </button>

      {getPages().map((p, i) =>
        p === " " ? (
          <span key={`ellipsis-${i}`} className="px-1 text-xs text-foreground/30"> </span>
        ) : (
          <button
            key={p}
            type="button"
            onClick={() => onChange(p as number)}
            className={`${btnBase} ${
              current === p
                ? "bg-blue-600 text-white shadow-sm"
                : "text-foreground/60 hover:bg-foreground/[0.06] hover:text-foreground"
            }`}
          >
            {p}
          </button>
        ),
      )}

      <button
        type="button"
        onClick={() => onChange(current + 1)}
        disabled={current === total}
        className={`${btnBase} text-foreground/50 hover:bg-foreground/[0.06] hover:text-foreground disabled:opacity-30`}
        aria-label="Next page"
      >
        <ChevronRight size={14} />
      </button>
    </div>
  );
}
