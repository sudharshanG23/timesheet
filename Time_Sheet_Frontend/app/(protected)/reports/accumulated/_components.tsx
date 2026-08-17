"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  BarChart3,
  ChevronDown,
  Download,
  FileSpreadsheet,
  FileText,
  FolderKanban,
  LayoutDashboard,
  Loader2,
  Search,
  Users2,
  X,
  type LucideIcon,
} from "lucide-react";
import {
  Line,
  LineChart,
  ResponsiveContainer,
} from "recharts";
import type { Project, User } from "@/types/api";
import type { AccumulatedDetailKpi, ReportExportFormat } from "@/services/reports";

export type SelectOption = {
  id: string;
  name: string;
};

export type LookupState = {
  projects: SelectOption[];
  users: SelectOption[];
};

export const EMPTY_LOOKUPS: LookupState = {
  projects: [],
  users: [],
};

export const CHART_COLORS = ["#3B82F6", "#14B8A6", "#22C55E", "#F97316", "#A855F7", "#EF4444", "#06B6D4"];

export function lookupItems<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[];
  if (
    value &&
    typeof value === "object" &&
    "items" in value &&
    Array.isArray((value as { items?: unknown }).items)
  ) {
    return (value as { items: T[] }).items;
  }
  return [];
}

export function toISODate(date: Date) {
  return date.toISOString().slice(0, 10);
}

export function firstDayOfCurrentMonth() {
  const now = new Date();
  return toISODate(new Date(now.getFullYear(), now.getMonth(), 1));
}

export function numberIds(values: (string | number)[]) {
  return values.map((value) => Number(value)).filter((value) => Number.isFinite(value));
}

export function buildProjectOptions(projects: Project[]): SelectOption[] {
  return projects
    .map((project) => ({
      id: String(project.id),
      name: String(project.name || project.code || project.id),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function buildUserOptions(users: User[]): SelectOption[] {
  return users
    .map((user) => ({
      id: String(user.id),
      name: String(user.full_name || user.name || user.email || user.id),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function getInitials(name: string) {
  return name
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .toUpperCase()
    .slice(0, 2) || "?";
}

export function formatHours(value: number) {
  const safe = Number.isFinite(value) ? Math.max(0, value) : 0;
  const hours = Math.floor(safe);
  const minutes = Math.round((safe - hours) * 60);
  if (minutes === 60) return `${hours + 1}h`;
  if (minutes === 0) return `${hours.toLocaleString()}h`;
  return `${hours.toLocaleString()}h ${minutes}m`;
}

export function formatPercent(value: number) {
  return `${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}%`;
}

export function formatDate(value?: string | null) {
  if (!value) return "-";
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function formatKpiValue(kpi: AccumulatedDetailKpi) {
  if (typeof kpi.value === "string") return kpi.value;
  if (kpi.kind === "hours") return formatHours(kpi.value);
  if (kpi.kind === "percent") return formatPercent(kpi.value);
  if (kpi.kind === "currency") {
    return kpi.value.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 2 });
  }
  return Number(kpi.value || 0).toLocaleString();
}

export function Sparkline({ values }: { values: number[] }) {
  const data = values.length > 0 ? values.map((value, index) => ({ index, value })) : [{ index: 0, value: 0 }];
  return (
    <div className="h-8 w-24">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 2, bottom: 4, left: 2 }}>
          <Line type="monotone" dataKey="value" stroke="#22C55E" strokeWidth={1.8} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function AccumulatedReportNav({
  active,
  detailLabel,
}: {
  active: "dashboard" | "search" | "projects" | "users" | "detail";
  detailLabel?: string;
}) {
  const searchParams = useSearchParams();
  const query = searchParams.toString();
  const querySuffix = query ? `?${query}` : "";
  const itemClass = (selected: boolean) =>
    `inline-flex h-9 items-center gap-2 rounded-lg px-3 text-sm font-semibold transition ${
      selected ? "bg-blue-600 text-white shadow-sm" : "border border-foreground/10 text-foreground/65 hover:bg-foreground/[0.05]"
    }`;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Link href={`/reports/accumulated${querySuffix}`} className={itemClass(active === "dashboard")}>
        <LayoutDashboard size={15} />
        Dashboard
      </Link>
      <Link href={`/reports/accumulated/search${querySuffix}`} className={itemClass(active === "search")}>
        <Search size={15} />
        Search Report
      </Link>
      <Link href={`/reports/accumulated/projects${querySuffix}`} className={itemClass(active === "projects")}>
        <FolderKanban size={15} />
        Project Based Report
      </Link>
      <Link href={`/reports/accumulated/users${querySuffix}`} className={itemClass(active === "users")}>
        <Users2 size={15} />
        User Based Report
      </Link>
      {active === "detail" ? (
        <span className={itemClass(true)}>
          <BarChart3 size={15} />
          {detailLabel || "Single View"}
        </span>
      ) : null}
    </div>
  );
}

export function FilterMultiSelect({
  label,
  allLabel,
  options,
  selectedIds,
  onChange,
  loading,
  searchPlaceholder,
}: {
  label: string;
  allLabel: string;
  options: SelectOption[];
  selectedIds: string[];
  onChange: (ids: string[]) => void;
  loading: boolean;
  searchPlaceholder: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return undefined;
    const onOutsideClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onOutsideClick);
    return () => document.removeEventListener("mousedown", onOutsideClick);
  }, [open]);

  const selectedSet = useMemo(() => new Set(selectedIds.map(String)), [selectedIds]);
  const filteredOptions = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return options;
    return options.filter((option) => option.name.toLowerCase().includes(normalized));
  }, [options, query]);

  const triggerText = useMemo(() => {
    if (loading) return `Loading ${label.toLowerCase()}...`;
    if (selectedIds.length === 0) return allLabel;
    if (selectedIds.length === 1) {
      return options.find((option) => option.id === String(selectedIds[0]))?.name ?? "1 selected";
    }
    return `${selectedIds.length} selected`;
  }, [allLabel, label, loading, options, selectedIds]);

  const toggle = (id: string) => {
    if (selectedSet.has(id)) {
      onChange(selectedIds.filter((selectedId) => selectedId !== id));
      return;
    }
    onChange([...selectedIds, id]);
  };

  return (
    <div ref={ref} className="relative min-w-0">
      <label className="mb-1.5 block text-xs font-medium text-foreground/60">{label}</label>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="flex h-10 w-full items-center justify-between gap-2 rounded-lg border border-foreground/15 bg-background px-3 text-left text-sm text-foreground outline-none transition hover:border-foreground/25 focus:border-blue-500/50"
      >
        <span className="truncate text-foreground/80">{triggerText}</span>
        <ChevronDown size={14} className={`shrink-0 text-foreground/45 transition ${open ? "rotate-180" : ""}`} />
      </button>

      {open ? (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl">
          <div className="border-b border-foreground/10 p-2">
            <div className="relative">
              <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-foreground/35" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={searchPlaceholder}
                className="h-9 w-full rounded-lg border border-foreground/10 bg-foreground/[0.03] pl-8 pr-8 text-sm text-foreground outline-none placeholder:text-foreground/35 focus:border-blue-500/50"
                autoFocus
              />
              {query ? (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-foreground/35 transition hover:text-foreground/70"
                >
                  <X size={13} />
                </button>
              ) : null}
            </div>
          </div>

          <div className="max-h-64 overflow-y-auto py-1">
            <button
              type="button"
              onClick={() => onChange([])}
              className="flex w-full items-center gap-3 px-3 py-2 text-left text-sm transition hover:bg-foreground/[0.05]"
            >
              <input
                type="checkbox"
                checked={selectedIds.length === 0}
                readOnly
                className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
              />
              <span className={selectedIds.length === 0 ? "font-semibold text-blue-500" : "text-foreground/75"}>{allLabel}</span>
            </button>

            {filteredOptions.length === 0 ? (
              <p className="px-3 py-6 text-center text-xs text-foreground/45">No matches found.</p>
            ) : (
              filteredOptions.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => toggle(option.id)}
                  className="flex w-full items-center gap-3 px-3 py-2 text-left text-sm transition hover:bg-foreground/[0.05]"
                >
                  <input
                    type="checkbox"
                    checked={selectedSet.has(option.id)}
                    readOnly
                    className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                  />
                  <span className="min-w-0 flex-1 truncate text-foreground/75">{option.name}</span>
                </button>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function ExportMenu({
  exporting,
  onExport,
}: {
  exporting: ReportExportFormat | null;
  onExport: (format: ReportExportFormat) => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return undefined;
    const onOutsideClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onOutsideClick);
    return () => document.removeEventListener("mousedown", onOutsideClick);
  }, [open]);

  const options: Array<{ format: ReportExportFormat; label: string; Icon: LucideIcon }> = [
    { format: "xlsx", label: "Excel", Icon: FileSpreadsheet },
    { format: "csv", label: "CSV", Icon: FileText },
    { format: "pdf", label: "PDF", Icon: Download },
  ];

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        disabled={exporting !== null}
        className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-blue-500/40 bg-background px-4 text-sm font-semibold text-blue-500 transition hover:bg-blue-500/5 disabled:opacity-60"
      >
        {exporting ? <Loader2 size={15} className="animate-spin" /> : <Download size={15} />}
        Export
        <ChevronDown size={14} className={open ? "rotate-180 transition" : "transition"} />
      </button>
      {open ? (
        <div className="absolute right-0 top-full z-40 mt-2 min-w-36 overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl">
          {options.map(({ format, label, Icon }) => (
            <button
              key={format}
              type="button"
              onClick={() => {
                setOpen(false);
                onExport(format);
              }}
              className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-foreground/70 transition hover:bg-foreground/[0.05] hover:text-foreground"
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function DetailKpiCard({ kpi }: { kpi: AccumulatedDetailKpi }) {
  const toneClass = {
    default: "bg-blue-500/10 text-blue-500",
    success: "bg-emerald-500/10 text-emerald-500",
    warning: "bg-amber-500/10 text-amber-500",
    danger: "bg-red-500/10 text-red-500",
  }[kpi.tone] ?? "bg-blue-500/10 text-blue-500";

  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${toneClass}`}>
          <BarChart3 size={18} />
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-foreground/50">{kpi.label}</p>
          <p className="mt-1 truncate text-lg font-bold text-foreground">{formatKpiValue(kpi)}</p>
        </div>
      </div>
    </div>
  );
}

export function StatusBadge({ value }: { value?: string | null }) {
  const normalized = (value || "pending").toLowerCase();
  const tone = normalized.includes("approved") || normalized.includes("active")
    ? "bg-emerald-500/10 text-emerald-600"
    : normalized.includes("reject") || normalized.includes("denied")
    ? "bg-red-500/10 text-red-500"
    : "bg-amber-500/10 text-amber-600";

  return (
    <span className={`inline-flex h-6 items-center rounded-full px-2 text-xs font-semibold capitalize ${tone}`}>
      {(value || "pending").replaceAll("_", " ")}
    </span>
  );
}

export function LoadingPanel() {
  return (
    <div className="flex items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 shadow-sm">
      <Loader2 size={28} className="animate-spin text-blue-500" />
    </div>
  );
}

export function EmptyPanel({ title, description }: { title: string; description: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 text-center shadow-sm">
      <BarChart3 size={44} className="mb-3 text-foreground/20" />
      <p className="text-sm font-semibold text-foreground/65">{title}</p>
      <p className="mt-1 max-w-md text-xs text-foreground/40">{description}</p>
    </div>
  );
}
