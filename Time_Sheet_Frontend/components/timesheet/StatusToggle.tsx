"use client";

interface StatusToggleProps {
  value: number | boolean;
  onChange: (next: number) => void;
  disabled?: boolean;
}

export function StatusToggle({ value, onChange, disabled = false }: StatusToggleProps) {
  const isActive = value === 1 || value === true;
  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        disabled={disabled}
        onClick={() => {
          const next = isActive ? 0 : 1;
          onChange(next);
        }}
        className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors duration-150 focus:outline-none disabled:opacity-50 ${
          isActive ? "bg-emerald-500" : "bg-foreground/20"
        }`}
      >
        <span
          className={`inline-flex h-3.5 w-3.5 transform rounded-full bg-white transition-transform duration-150 ${
            isActive ? "translate-x-4" : "translate-x-1"
          }`}
        />
      </button>
      <span className={`text-[11px] font-semibold transition-colors duration-150 ${isActive ? "text-emerald-400" : "text-red-400"}`}>
        {isActive ? "Active" : "Inactive"}
      </span>
    </div>
  );
}
