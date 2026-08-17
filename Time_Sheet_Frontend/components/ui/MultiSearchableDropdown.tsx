"use client";

import { useCallback, useEffect, useRef, useState } from "react";

interface Option {
  id: string | number;
  name: string;
}

interface MultiSearchableDropdownProps {
  label?: string;
  value: (string | number)[];
  onChange: (value: (string | number)[]) => void;
  options: Option[];
  placeholder?: string;
  required?: boolean;
  error?: string;
  className?: string;
  disabled?: boolean;
}

export function MultiSearchableDropdown({
  label,
  value,
  onChange,
  options,
  placeholder = "Select option",
  required,
  error,
  className = "",
  disabled = false,
}: MultiSearchableDropdownProps) {
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const selectedObjs = options.filter((o) => value && value.some((v) => String(v) === String(o.id)));
  const filtered = options.filter(
    (o) =>
      o.name.toLowerCase().includes(search.toLowerCase()) &&
      !(value && value.some((v) => String(v) === String(o.id))) // hide already selected
  );

  const handleSelect = (id: string | number) => {
    const nextValue = [...(value || [])];
    if (!nextValue.some((v) => String(v) === String(id))) {
      nextValue.push(id);
    }
    onChange(nextValue);
    setSearch("");
    inputRef.current?.focus();
  };

  const handleRemove = (e: React.MouseEvent, id: string | number) => {
    e.stopPropagation();
    onChange((value || []).filter((v) => String(v) !== String(id)));
  };

  return (
    <div className={`relative space-y-1 ${className}`} ref={containerRef}>
      {label && (
        <label className="text-xs font-medium text-foreground/70">
          {label} {required && <span className="text-red-400">*</span>}
        </label>
      )}
      <div
        className={`flex min-h-[38px] w-full flex-wrap items-center gap-1.5 rounded-lg border bg-background px-2 py-1.5 text-sm text-foreground outline-none transition focus-within:border-blue-500/50 ${
          error ? "border-red-500" : "border-foreground/15"
        } ${disabled ? "cursor-not-allowed opacity-70" : "cursor-text"}`}
        onClick={() => {
          if (!disabled) {
            setOpen(true);
            inputRef.current?.focus();
          }
        }}
      >
        {selectedObjs.map((o) => (
          <span
            key={o.id}
            className="flex items-center gap-1 rounded bg-blue-100 px-2 py-0.5 text-xs text-blue-800 dark:bg-blue-900 dark:text-blue-200"
          >
            {o.name}
            {!disabled && (
              <button
                type="button"
                onClick={(e) => handleRemove(e, o.id)}
                className="ml-0.5 text-blue-600 hover:text-blue-900 dark:text-blue-400 dark:hover:text-blue-100"
              >
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M18 6L6 18M6 6l12 12" />
                </svg>
              </button>
            )}
          </span>
        ))}
        <input
          ref={inputRef}
          type="text"
          disabled={disabled}
          className="flex-1 bg-transparent px-1 min-w-[80px] text-sm outline-none placeholder:text-foreground/40 disabled:cursor-not-allowed"
          placeholder={selectedObjs.length === 0 ? placeholder : ""}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === "Backspace" && search === "" && selectedObjs.length > 0) {
              const last = selectedObjs[selectedObjs.length - 1];
              handleRemove(e as any, last.id);
            }
          }}
        />
      </div>
      {error && <p className="mt-1 text-xs text-red-500">{error}</p>}
      
      {open && !disabled && (
        <div className="absolute z-[10050] mt-1 max-h-48 w-full overflow-y-auto rounded-lg border border-foreground/10 bg-background shadow-2xl">
          {filtered.length === 0 ? (
            <div className="px-3 py-3 text-center text-xs text-foreground/50">No matching results</div>
          ) : (
            filtered.map((o) => (
              <button
                key={o.id}
                type="button"
                className="block w-full cursor-pointer px-3 py-2 text-left text-sm text-foreground transition hover:bg-foreground/5"
                onClick={(e) => {
                  e.preventDefault();
                  handleSelect(o.id);
                }}
              >
                {o.name}
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
