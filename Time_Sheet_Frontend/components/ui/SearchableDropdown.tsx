"use client";

import { createPortal } from "react-dom";
import { useCallback, useEffect, useRef, useState } from "react";

interface Option {
  id: string | number;
  name: string;
}

interface SearchableDropdownProps {
  label?: string;
  value: string | number | undefined | null;
  onChange: (value: string) => void;
  options: Option[];
  placeholder?: string;
  required?: boolean;
  error?: string;
  className?: string;
  disabled?: boolean;
}

export function SearchableDropdown({
  label,
  value,
  onChange,
  options,
  placeholder = "Select option",
  required,
  error,
  className = "",
  disabled = false,
}: SearchableDropdownProps) {
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [panelPosition, setPanelPosition] = useState<{
    left: number;
    width: number;
    top?: number;
    bottom?: number;
    openAbove: boolean;
    listMaxHeight: number;
  }>({
    left: 0,
    width: 0,
    top: 0,
    bottom: undefined,
    openAbove: false,
    listMaxHeight: 192,
  });
  const ref = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  const updatePanelPosition = useCallback(() => {
    if (!triggerRef.current) return;

    const rect = triggerRef.current.getBoundingClientRect();
    const viewportPadding = 12;
    const panelGap = 8;
    const availableBelow = window.innerHeight - rect.bottom - viewportPadding;
    const availableAbove = rect.top - viewportPadding;
    const openAbove = availableBelow < 220 && availableAbove > availableBelow;
    const availableSpace = openAbove ? availableAbove : availableBelow;
    const width = Math.min(rect.width, window.innerWidth - viewportPadding * 2);
    const left = Math.max(
      viewportPadding,
      Math.min(rect.left, window.innerWidth - width - viewportPadding),
    );
    const listMaxHeight = Math.max(80, Math.min(192, availableSpace - 56));

    setPanelPosition({
      left,
      width,
      top: openAbove ? undefined : rect.bottom + panelGap,
      bottom: openAbove ? window.innerHeight - rect.top + panelGap : undefined,
      openAbove,
      listMaxHeight,
    });
  }, []);

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      const target = e.target as Node;
      if (
        ref.current?.contains(target) ||
        panelRef.current?.contains(target)
      ) {
        return;
      }
      if (open) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;

    updatePanelPosition();

    const handleViewportChange = () => updatePanelPosition();
    window.addEventListener("resize", handleViewportChange);
    window.addEventListener("scroll", handleViewportChange, true);

    return () => {
      window.removeEventListener("resize", handleViewportChange);
      window.removeEventListener("scroll", handleViewportChange, true);
    };
  }, [open, updatePanelPosition]);

  const selectedObj = options.find((o) => String(o.id) === String(value));
  const filtered = options.filter((o) =>
    o.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className={`relative space-y-1 ${className}`} ref={ref}>
      {label && (
        <label className="text-xs font-medium text-foreground/70">
          {label} {required && <span className="text-red-400">*</span>}
        </label>
      )}
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        className={`flex w-full cursor-pointer items-center justify-between rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none transition hover:border-foreground/30 focus-within:border-blue-500/50 ${
          error ? "border-red-500" : "border-foreground/15"
        } ${disabled ? "cursor-not-allowed opacity-70 hover:border-foreground/15" : ""}`}
        onClick={() => {
          if (disabled) return;
          setOpen((current) => {
            const next = !current;
            if (!next) setSearch("");
            return next;
          });
        }}
      >
        <div
          className={`max-w-[90%] truncate ${
            selectedObj ? "text-foreground" : "text-foreground/30"
          }`}
        >
          {selectedObj ? selectedObj.name : placeholder}
        </div>
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>
      {error && <p className="mt-1 text-xs text-red-500">{error}</p>}
      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={panelRef}
              className="fixed z-[10050] flex flex-col overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl"
              style={{
                left: panelPosition.left,
                width: panelPosition.width,
                top: panelPosition.openAbove ? undefined : panelPosition.top,
                bottom: panelPosition.openAbove
                  ? panelPosition.bottom
                  : undefined,
              }}
            >
              <div className="shrink-0 border-b border-foreground/10 p-2">
                <input
                  type="text"
                  autoFocus
                  className="w-full rounded-md border border-foreground/10 bg-background px-2 py-1.5 text-xs text-foreground outline-none focus:border-blue-500/50"
                  placeholder="Type to search..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <div
                className="overflow-y-auto bg-background"
                style={{ maxHeight: panelPosition.listMaxHeight }}
              >
                {filtered.length === 0 && (
                  <div className="px-3 py-3 text-center text-xs text-foreground/50">
                    No results found
                  </div>
                )}
                {filtered.map((o) => (
                  <button
                    key={o.id}
                    type="button"
                    className="block w-full cursor-pointer px-3 py-2 text-left text-xs text-foreground transition hover:bg-foreground/5"
                    onClick={() => {
                      onChange(String(o.id));
                      setOpen(false);
                      setSearch("");
                    }}
                  >
                    {o.name}
                  </button>
                ))}
              </div>
            </div>,
            document.body,
          )
        : null}
    </div>
  );
}
