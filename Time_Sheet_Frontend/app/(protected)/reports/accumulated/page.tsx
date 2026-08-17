"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BarChart3,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  Clock3,
  Download,
  FileSpreadsheet,
  FileText,
  FolderKanban,
  Gauge,
  Loader2,
  PieChart as PieChartIcon,
  RefreshCcw,
  Search,
  TrendingDown,
  TrendingUp,
  Users2,
  X,
  type LucideIcon,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getProjects } from "@/services/projects";
import {
  downloadAccumulatedReport,
  searchAccumulatedReport,
  type AccumulatedProjectBreakdown,
  type AccumulatedProjectSummaryRow,
  type AccumulatedReportRequest,
  type AccumulatedReportResponse,
  type AccumulatedTopUser,
  type AccumulatedTrendBucket,
  type AccumulatedUserSummaryRow,
  type ReportExportFormat,
} from "@/services/reports";
import { getUsers } from "@/services/users";
import type { Project, User } from "@/types/api";
import { AccumulatedReportNav } from "./_components";
import { readAccumulatedReportCache, writeAccumulatedReportCache } from "./_report-session-cache";
import { subscribeToMetricChanges } from "@/services/metricRevision";

type SelectOption = {
  id: string;
  name: string;
};

type LookupState = {
  projects: SelectOption[];
  users: SelectOption[];
};

const EMPTY_LOOKUPS: LookupState = {
  projects: [],
  users: [],
};

const CHART_COLORS = ["#3B82F6", "#14B8A6", "#22C55E", "#F97316", "#A855F7", "#EF4444", "#06B6D4"];

function lookupItems<T>(value: unknown): T[] {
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

function toISODate(date: Date) {
  return date.toISOString().slice(0, 10);
}

function firstDayOfCurrentMonth() {
  const now = new Date();
  return toISODate(new Date(now.getFullYear(), now.getMonth(), 1));
}

function numberIds(values: (string | number)[]) {
  return values.map((value) => Number(value)).filter((value) => Number.isFinite(value));
}

function formatHours(value: number) {
  const safe = Number.isFinite(value) ? Math.max(0, value) : 0;
  const hours = Math.floor(safe);
  const minutes = Math.round((safe - hours) * 60);
  if (minutes === 60) return `${hours + 1}h`;
  if (minutes === 0) return `${hours.toLocaleString()}h`;
  return `${hours.toLocaleString()}h ${minutes}m`;
}

function formatPercent(value: number) {
  return `${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}%`;
}

function formatDelta(value: number, mode: "percent" | "points" | "count") {
  if (mode === "count") {
    const sign = value > 0 ? "+" : "";
    return `${sign}${value.toLocaleString()}`;
  }
  const sign = value > 0 ? "+" : "";
  const suffix = mode === "points" ? " pts" : "%";
  return `${sign}${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}${suffix}`;
}

function buildProjectOptions(projects: Project[]): SelectOption[] {
  return projects
    .map((project) => ({
      id: String(project.id),
      name: String(project.name || project.code || project.id),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function buildUserOptions(users: User[]): SelectOption[] {
  return users
    .map((user) => ({
      id: String(user.id),
      name: String(user.full_name || user.name || user.email || user.id),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function getInitials(name: string) {
  return name
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .toUpperCase()
    .slice(0, 2) || "?";
}

function parseList(value: string | null) {
  return (value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function KpiCard({
  title,
  value,
  delta,
  deltaMode,
  Icon,
  color,
}: {
  title: string;
  value: string;
  delta: number;
  deltaMode: "percent" | "points" | "count";
  Icon: LucideIcon;
  color: "blue" | "green" | "orange" | "purple";
}) {
  const positive = delta >= 0;
  const colorClass = {
    blue: "bg-blue-500/10 text-blue-500",
    green: "bg-emerald-500/10 text-emerald-500",
    orange: "bg-amber-500/10 text-amber-500",
    purple: "bg-purple-500/10 text-purple-500",
  }[color];

  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${colorClass}`}>
          <Icon size={20} />
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-foreground/55">{title}</p>
          <p className="mt-1 truncate text-lg font-bold text-foreground">{value}</p>
          <div className={`mt-1 flex items-center gap-1 text-xs ${positive ? "text-emerald-500" : "text-red-500"}`}>
            {positive ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
            <span>{formatDelta(delta, deltaMode)}</span>
            <span className="text-foreground/45">vs previous period</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function Sparkline({ values }: { values: number[] }) {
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

function ExportMenu({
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

function FilterMultiSelect({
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

function FilterBand({
  lookups,
  lookupsLoading,
  startDate,
  endDate,
  selectedProjectIds,
  selectedUserIds,
  loading,
  onStartDateChange,
  onEndDateChange,
  onProjectChange,
  onUserChange,
  onSearch,
  onClear,
}: {
  lookups: LookupState;
  lookupsLoading: boolean;
  startDate: string;
  endDate: string;
  selectedProjectIds: string[];
  selectedUserIds: string[];
  loading: boolean;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
  onProjectChange: (value: string[]) => void;
  onUserChange: (value: string[]) => void;
  onSearch: () => void;
  onClear: () => void;
}) {
  return (
    <section className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-6">
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">Start Date</label>
          <input
            type="date"
            value={startDate}
            onChange={(event) => onStartDateChange(event.target.value)}
            className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground outline-none transition focus:border-blue-500/50"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">End Date</label>
          <input
            type="date"
            value={endDate}
            onChange={(event) => onEndDateChange(event.target.value)}
            className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground outline-none transition focus:border-blue-500/50"
          />
        </div>
        <FilterMultiSelect
          label="Projects"
          allLabel="All Projects"
          selectedIds={selectedProjectIds}
          onChange={onProjectChange}
          options={lookups.projects}
          loading={lookupsLoading}
          searchPlaceholder="Search projects..."
        />
        <FilterMultiSelect
          label="Users"
          allLabel="All Users"
          selectedIds={selectedUserIds}
          onChange={onUserChange}
          options={lookups.users}
          loading={lookupsLoading}
          searchPlaceholder="Search users..."
        />
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">Company Group</label>
          <select
            value="project"
            disabled
            className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground/75 outline-none"
          >
            <option value="project">Project</option>
          </select>
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">Employee Group</label>
          <select
            value="user"
            disabled
            className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground/75 outline-none"
          >
            <option value="user">User</option>
          </select>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onClear}
          className="inline-flex h-9 items-center gap-2 rounded-lg px-2 text-sm font-medium text-blue-500 transition hover:bg-blue-500/10"
        >
          <X size={14} />
          Clear Filters
        </button>
        <button
          type="button"
          onClick={onSearch}
          disabled={loading}
          className="inline-flex h-10 min-w-32 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
        >
          {loading ? <Loader2 size={15} className="animate-spin" /> : <Search size={15} />}
          Search
        </button>
      </div>
    </section>
  );
}

function SectionHeader({
  title,
  description,
  Icon,
}: {
  title: string;
  description: string;
  Icon: LucideIcon;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-blue-500/10 text-blue-500">
          <Icon size={20} />
        </div>
        <div>
          <h2 className="text-xl font-bold text-foreground">{title}</h2>
          <p className="mt-1 text-sm text-foreground/55">{description}</p>
        </div>
      </div>
    </div>
  );
}

function ProjectDonut({ data }: { data: AccumulatedProjectBreakdown[] }) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-foreground/45">
        No project hours found.
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-[220px_1fr]">
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="total_hours" nameKey="project_name" innerRadius={58} outerRadius={88} paddingAngle={1}>
              {data.map((item, index) => (
                <Cell key={item.project_id} fill={CHART_COLORS[index % CHART_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip formatter={(value) => formatHours(Number(value))} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="grid content-center gap-3">
        {data.slice(0, 7).map((item, index) => (
          <div key={item.project_id} className="flex items-center justify-between gap-3 text-sm">
            <div className="flex min-w-0 items-center gap-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: CHART_COLORS[index % CHART_COLORS.length] }} />
              <span className="truncate text-foreground/70">{item.project_name}</span>
            </div>
            <div className="shrink-0 text-right">
              <span className="font-semibold text-foreground/80">{formatHours(item.total_hours)}</span>
              <span className="ml-2 text-xs text-foreground/45">{formatPercent(item.percent)}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ProjectSummaryTable({
  rows,
  viewAllHref,
  buildDetailHref,
}: {
  rows: AccumulatedProjectSummaryRow[];
  viewAllHref: string;
  buildDetailHref: (projectId: number) => string;
}) {
  const visibleRows = rows.slice(0, 5);

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">Project Summary</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["#", "Project Name", "Total Hours", "Billable Hours", "Utilization", "Users", "Trend"].map((header) => (
                <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">
                  {header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {visibleRows.map((row) => (
              <tr key={row.project_id} className="transition hover:bg-foreground/[0.02]">
                <td className="px-4 py-3 text-xs text-foreground/60">{row.rank}</td>
                <td className="min-w-56 px-4 py-3 text-xs font-semibold">
                  <Link href={buildDetailHref(row.project_id)} className="text-foreground/80 transition hover:text-blue-500">
                    {row.project_name}
                  </Link>
                </td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.total_hours)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.billable_hours)}</td>
                <td className="px-4 py-3 text-xs font-semibold tabular-nums text-foreground/80">{formatPercent(row.utilization_percent)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{row.users}</td>
                <td className="px-4 py-2"><Sparkline values={row.trend} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 5 ? (
        <Link
          href={viewAllHref}
          className="flex h-10 w-full items-center justify-center border-t border-foreground/10 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
        >
          View More
        </Link>
      ) : null}
    </div>
  );
}

function TopUsers({ users }: { users: AccumulatedTopUser[] }) {
  const visibleUsers = users.slice(0, 5);
  const max = Math.max(...visibleUsers.map((user) => user.total_hours), 1);

  return (
    <div className="space-y-4">
      {visibleUsers.length === 0 ? (
        <div className="flex h-52 items-center justify-center text-sm text-foreground/45">
          No user hours found.
        </div>
      ) : (
        visibleUsers.map((user, index) => (
          <div key={user.user_id} className="grid grid-cols-[32px_minmax(90px,140px)_1fr_auto] items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-foreground/10 text-[10px] font-bold text-foreground/70">
              {getInitials(user.user_name)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-foreground/80">{user.user_name}</p>
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-foreground/[0.08]">
              <div
                className="h-full rounded-full bg-blue-500"
                style={{
                  width: `${Math.max(4, (user.total_hours / max) * 100)}%`,
                  backgroundColor: CHART_COLORS[index % CHART_COLORS.length],
                }}
              />
            </div>
            <span className="text-xs font-semibold tabular-nums text-foreground/70">{formatHours(user.total_hours)}</span>
          </div>
        ))
      )}
    </div>
  );
}

function UserSummaryTable({
  rows,
  viewAllHref,
  buildDetailHref,
}: {
  rows: AccumulatedUserSummaryRow[];
  viewAllHref: string;
  buildDetailHref: (userId: number) => string;
}) {
  const visibleRows = rows.slice(0, 5);

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">User Summary</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["#", "User Name", "Total Hours", "Billable Hours", "Utilization", "Projects", "Trend"].map((header) => (
                <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">
                  {header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {visibleRows.map((row) => (
              <tr key={row.user_id} className="transition hover:bg-foreground/[0.02]">
                <td className="px-4 py-3 text-xs text-foreground/60">{row.rank}</td>
                <td className="min-w-48 px-4 py-3 text-xs font-semibold">
                  <Link href={buildDetailHref(row.user_id)} className="text-foreground/80 transition hover:text-blue-500">
                    {row.user_name}
                  </Link>
                </td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.total_hours)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.billable_hours)}</td>
                <td className="px-4 py-3 text-xs font-semibold tabular-nums text-foreground/80">{formatPercent(row.utilization_percent)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{row.projects}</td>
                <td className="px-4 py-2"><Sparkline values={row.trend} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 5 ? (
        <Link
          href={viewAllHref}
          className="flex h-10 w-full items-center justify-center border-t border-foreground/10 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
        >
          View More
        </Link>
      ) : null}
    </div>
  );
}

function DashboardHoursTrend({ buckets }: { buckets: AccumulatedTrendBucket[] }) {
  const data = buckets.map((bucket) => ({
    label: bucket.label,
    total_hours: bucket.total_hours,
    billable_hours: bucket.billable_hours,
  }));

  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-bold text-foreground">Hours Trend</h3>
        <span className="rounded-lg border border-foreground/10 px-2 py-1 text-xs font-medium text-foreground/45">By period</span>
      </div>
      <div className="mt-4 h-64">
        {data.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 10, right: 18, bottom: 0, left: 0 }}>
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: "currentColor" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "currentColor" }} axisLine={false} tickLine={false} width={38} />
              <Tooltip formatter={(value) => formatHours(Number(value))} />
              <Area type="monotone" dataKey="total_hours" stroke="#2563EB" fill="#2563EB" fillOpacity={0.14} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-foreground/45">No trend data found.</div>
        )}
      </div>
    </div>
  );
}

function RecentProjectsTable({
  rows,
  viewAllHref,
  buildDetailHref,
}: {
  rows: AccumulatedProjectSummaryRow[];
  viewAllHref: string;
  buildDetailHref: (projectId: number) => string;
}) {
  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">Recent Projects</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["Project Name", "Total Hours", "Billable Hours", "Utilization", "Users", "Status", "Action"].map((header) => (
                <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {rows.slice(0, 5).map((row) => (
              <tr key={row.project_id} className="transition hover:bg-foreground/[0.02]">
                <td className="min-w-56 px-4 py-3 text-xs font-semibold">
                  <Link href={buildDetailHref(row.project_id)} className="text-foreground/80 transition hover:text-blue-500">
                    {row.project_name}
                  </Link>
                </td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.total_hours)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{formatHours(row.billable_hours)}</td>
                <td className="px-4 py-3 text-xs font-semibold tabular-nums text-foreground/80">{formatPercent(row.utilization_percent)}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">{row.users}</td>
                <td className="px-4 py-3">
                  <span className="inline-flex h-6 items-center rounded-full bg-emerald-500/10 px-2 text-xs font-semibold text-emerald-600">Active</span>
                </td>
                <td className="px-4 py-3">
                  <Link
                    href={buildDetailHref(row.project_id)}
                    className="inline-flex h-8 items-center justify-center rounded-lg border border-blue-500/30 px-3 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
                  >
                    View
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Link href={viewAllHref} className="flex h-10 w-full items-center justify-center border-t border-foreground/10 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5">
        View All Projects
      </Link>
    </div>
  );
}

function TopUsersOverview({
  users,
  viewAllHref,
  buildDetailHref,
}: {
  users: AccumulatedTopUser[];
  viewAllHref: string;
  buildDetailHref: (userId: number) => string;
}) {
  const visibleUsers = users.slice(0, 5);
  const max = Math.max(...visibleUsers.map((user) => user.total_hours), 1);

  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="mb-5 flex items-center justify-between gap-3">
        <h3 className="text-sm font-bold text-foreground">Top Users by Hours</h3>
        <Link href={viewAllHref} className="text-xs font-semibold text-blue-500 transition hover:text-blue-400">View All</Link>
      </div>
      <div className="space-y-4">
        {visibleUsers.length > 0 ? visibleUsers.map((user, index) => (
          <div key={user.user_id} className="grid grid-cols-[32px_minmax(92px,1fr)_minmax(120px,1.2fr)_auto] items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-foreground/10 text-[10px] font-bold text-foreground/70">
              {getInitials(user.user_name)}
            </div>
            <Link href={buildDetailHref(user.user_id)} className="min-w-0 truncate text-xs font-semibold text-foreground/80 transition hover:text-blue-500">
              {user.user_name}
            </Link>
            <div className="h-3 overflow-hidden rounded-full bg-foreground/[0.08]">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.max(4, (user.total_hours / max) * 100)}%`,
                  backgroundColor: CHART_COLORS[index % CHART_COLORS.length],
                }}
              />
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold tabular-nums text-foreground/70">{formatHours(user.total_hours)}</span>
              <Link
                href={buildDetailHref(user.user_id)}
                className="inline-flex h-7 items-center rounded-lg border border-blue-500/30 px-2 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
              >
                View
              </Link>
            </div>
          </div>
        )) : (
          <div className="flex h-52 items-center justify-center text-sm text-foreground/45">No user hours found.</div>
        )}
      </div>
    </div>
  );
}

function ReportOverviewDashboard({
  report,
  buildSearchHref,
  buildProjectDetailHref,
  buildUserDetailHref,
}: {
  report: AccumulatedReportResponse;
  buildSearchHref: (view: "projects" | "users" | "entries") => string;
  buildProjectDetailHref: (projectId: number) => string;
  buildUserDetailHref: (userId: number) => string;
}) {
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-foreground">Reports Overview</h2>
          <p className="mt-1 text-sm text-foreground/55">Overview of time and productivity across projects and users.</p>
        </div>
        <Link
          href={buildSearchHref("entries")}
          className="inline-flex h-10 items-center justify-center rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-500"
        >
          Search Report
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
        <KpiCard title="Total Hours" value={formatHours(report.company.kpis.total_hours)} delta={report.company.deltas.total_hours} deltaMode="percent" Icon={Clock3} color="blue" />
        <KpiCard title="Billable Hours" value={formatHours(report.company.kpis.billable_hours)} delta={report.company.deltas.billable_hours} deltaMode="percent" Icon={CheckCircle2} color="green" />
        <KpiCard title="Utilization" value={formatPercent(report.company.kpis.utilization_percent)} delta={report.company.deltas.utilization_percent} deltaMode="points" Icon={Gauge} color="orange" />
        <KpiCard title="Total Projects" value={String(report.company.kpis.total_projects)} delta={report.company.deltas.total_projects} deltaMode="count" Icon={FolderKanban} color="purple" />
        <KpiCard title="Total Users" value={String(report.employee.kpis.total_users)} delta={report.employee.deltas.total_users} deltaMode="count" Icon={Users2} color="blue" />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.95fr_0.82fr]">
        <DashboardHoursTrend buckets={report.company.trend_buckets} />
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between gap-3">
            <h3 className="text-sm font-bold text-foreground">Top Projects by Hours</h3>
            <Link href={buildSearchHref("projects")} className="text-xs font-semibold text-blue-500 transition hover:text-blue-400">View All</Link>
          </div>
          <ProjectDonut data={report.company.project_breakdown} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_0.72fr]">
        <RecentProjectsTable
          rows={report.company.summary_rows}
          viewAllHref={buildSearchHref("projects")}
          buildDetailHref={buildProjectDetailHref}
        />
        <TopUsersOverview
          users={report.employee.top_users}
          viewAllHref={buildSearchHref("users")}
          buildDetailHref={buildUserDetailHref}
        />
      </div>
    </section>
  );
}

function EmptyReport() {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 text-center shadow-sm">
      <BarChart3 size={44} className="mb-3 text-foreground/20" />
      <p className="text-sm font-semibold text-foreground/65">No accumulated report data found</p>
      <p className="mt-1 max-w-md text-xs text-foreground/40">Try a wider date range or relax the selected filters.</p>
    </div>
  );
}

function AccumulatedReportsPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryString = searchParams.toString();
  const initialProjectIds = parseList(searchParams.get("project_ids") || searchParams.get("project_id"));
  const initialUserIds = parseList(searchParams.get("user_ids") || searchParams.get("user_id"));
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [startDate, setStartDate] = useState(searchParams.get("start_date") || firstDayOfCurrentMonth());
  const [endDate, setEndDate] = useState(searchParams.get("end_date") || toISODate(new Date()));
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>(initialProjectIds);
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>(initialUserIds);
  const [report, setReport] = useState<AccumulatedReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<ReportExportFormat | null>(null);
  const [error, setError] = useState<string | null>(null);
  const hasAutoSearched = useRef(false);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);
    Promise.allSettled([
      getProjects({ limit: 500 }),
      getUsers({ limit: 500, sort_by: "name", sort_order: "asc" }),
    ])
      .then(([projectsResult, usersResult]) => {
        if (cancelled) return;
        setLookups({
          projects: projectsResult.status === "fulfilled" ? buildProjectOptions(lookupItems<Project>(projectsResult.value)) : [],
          users: usersResult.status === "fulfilled" ? buildUserOptions(lookupItems<User>(usersResult.value)) : [],
        });
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load filters.");
      })
      .finally(() => {
        if (!cancelled) setLookupsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const buildRequest = useCallback(
    (): AccumulatedReportRequest => ({
      start_date: startDate,
      end_date: endDate,
      project_ids: numberIds(selectedProjectIds),
      user_ids: numberIds(selectedUserIds),
      group_company_by: "project",
      group_employee_by: "user",
    }),
    [endDate, selectedProjectIds, selectedUserIds, startDate],
  );

  const syncUrl = useCallback(() => {
    const params = new URLSearchParams();
    params.set("start_date", startDate);
    params.set("end_date", endDate);
    if (selectedProjectIds.length > 0) params.set("project_ids", selectedProjectIds.join(","));
    if (selectedUserIds.length > 0) params.set("user_ids", selectedUserIds.join(","));
    router.replace(`/reports/accumulated?${params.toString()}`, { scroll: false });
  }, [endDate, router, selectedProjectIds, selectedUserIds, startDate]);

  const runSearch = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }
    setLoading(true);
    setError(null);
    syncUrl();
    try {
      const request = buildRequest();
      const nextReport = await searchAccumulatedReport(request);
      setReport(nextReport);
      writeAccumulatedReportCache(request, nextReport);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load accumulated report.");
    } finally {
      setLoading(false);
    }
  }, [buildRequest, endDate, startDate, syncUrl]);

  useEffect(() => subscribeToMetricChanges(() => {
    if (report) void runSearch();
  }), [report, runSearch]);

  useEffect(() => {
    if (lookupsLoading || hasAutoSearched.current) return;
    hasAutoSearched.current = true;
    const cachedReport = readAccumulatedReportCache(buildRequest());
    if (cachedReport) {
      setReport(cachedReport);
      return;
    }
    if (queryString) void runSearch();
  }, [buildRequest, lookupsLoading, queryString, runSearch]);

  const clearFilters = () => {
    setStartDate(firstDayOfCurrentMonth());
    setEndDate(toISODate(new Date()));
    setSelectedProjectIds([]);
    setSelectedUserIds([]);
    setReport(null);
    setError(null);
    router.replace("/reports/accumulated", { scroll: false });
  };

  const handleExport = async (format: ReportExportFormat) => {
    setExporting(format);
    setError(null);
    try {
      await downloadAccumulatedReport(buildRequest(), format);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export accumulated report.");
    } finally {
      setExporting(null);
    }
  };

  const hasData = Boolean(report && (report.company.summary_rows.length > 0 || report.employee.summary_rows.length > 0));
  const buildSearchHref = (view: "projects" | "users" | "entries") => {
    const params = new URLSearchParams();
    if (view === "entries") params.set("view", view);
    params.set("start_date", startDate);
    params.set("end_date", endDate);
    if (selectedProjectIds.length > 0) params.set("project_ids", selectedProjectIds.join(","));
    if (selectedUserIds.length > 0) params.set("user_ids", selectedUserIds.join(","));
    if (view === "projects") return `/reports/accumulated/projects?${params.toString()}`;
    if (view === "users") return `/reports/accumulated/users?${params.toString()}`;
    return `/reports/accumulated/search?${params.toString()}`;
  };
  const buildProjectDetailHref = (projectId: number) => {
    const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
    return `/reports/accumulated/project/${projectId}?${params.toString()}`;
  };
  const buildUserDetailHref = (userId: number) => {
    const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
    return `/reports/accumulated/user/${userId}?${params.toString()}`;
  };

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 pb-8">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold text-foreground">Accumulated Reports</h1>
          <p className="mt-1 max-w-2xl text-sm text-foreground/55">
            Company and employee time summaries across projects, users, utilization, and billable work.
          </p>
          <div className="mt-4">
            <AccumulatedReportNav active="dashboard" />
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void runSearch()}
            disabled={loading}
            className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-foreground/15 text-foreground/65 transition hover:bg-foreground/[0.05] disabled:opacity-60"
            title="Refresh"
          >
            {loading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCcw size={16} />}
          </button>
          <ExportMenu exporting={exporting} onExport={handleExport} />
        </div>
      </section>

      <FilterBand
        lookups={lookups}
        lookupsLoading={lookupsLoading}
        startDate={startDate}
        endDate={endDate}
        selectedProjectIds={selectedProjectIds}
        selectedUserIds={selectedUserIds}
        loading={loading}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        onProjectChange={setSelectedProjectIds}
        onUserChange={setSelectedUserIds}
        onSearch={() => void runSearch()}
        onClear={clearFilters}
      />

      {error ? (
        <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-500">
          {error}
        </div>
      ) : null}

      {report && hasData ? (
        <ReportOverviewDashboard
          report={report}
          buildSearchHref={buildSearchHref}
          buildProjectDetailHref={buildProjectDetailHref}
          buildUserDetailHref={buildUserDetailHref}
        />
      ) : loading ? (
        <div className="flex items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 shadow-sm">
          <Loader2 size={28} className="animate-spin text-blue-500" />
        </div>
      ) : report ? (
        <EmptyReport />
      ) : (
        <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 text-center shadow-sm">
          <CalendarDays size={44} className="mb-3 text-foreground/20" />
          <p className="text-sm font-semibold text-foreground/65">Choose filters and search</p>
          <p className="mt-1 max-w-md text-xs text-foreground/40">Accumulated company and employee report sections will appear here.</p>
        </div>
      )}
    </div>
  );
}

export default function AccumulatedReportsPage() {
  return (
    <Suspense fallback={null}>
      <AccumulatedReportsPageContent />
    </Suspense>
  );
}
