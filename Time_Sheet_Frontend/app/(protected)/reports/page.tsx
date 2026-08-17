"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BarChart2,
  Building2,
  CalendarDays,
  ChevronDown,
  FileSpreadsheet,
  FileText,
  Loader2,
  Search,
  SlidersHorizontal,
  X,
  type LucideIcon,
} from "lucide-react";
import { apiGetAll } from "@/services/api";
import { getClients } from "@/services/clients";
import { getDepartments } from "@/services/departments";
import { getMilestones } from "@/services/milestones";
import { getProjects } from "@/services/projects";
import {
  downloadCatalogReport,
  getReportCatalog,
  REPORT_CATALOG_FALLBACK,
  searchCatalogReport,
  type GenericReportColumn,
  type GenericReportRequest,
  type GenericReportResponse,
  type ReportDefinition,
  type ReportExportFormat,
  type ReportFilterKey,
  type ReportModuleDefinition,
} from "@/services/reports";
import { getTeams, type Team } from "@/services/teams";
import { getUsers } from "@/services/users";
import type { Client, Department, Epic, Milestone, Project, Sprint, User } from "@/types/api";
import { subscribeToMetricChanges } from "@/services/metricRevision";

// motion/react is an optional dependency for animations.
// Lightweight inline fallbacks let the module compile without it.
// To enable real animations, run: npm install motion framer-motion
const motion = {
  div: (props: React.HTMLAttributes<HTMLDivElement> & { layout?: boolean; initial?: object; animate?: object; exit?: object; transition?: object }) => {
    const { layout: _l, initial: _i, animate: _a, exit: _e, transition: _t, ...rest } = props;
    return <div {...rest} />;
  },
  section: (props: React.HTMLAttributes<HTMLElement> & { layout?: boolean; initial?: object; animate?: object; exit?: object; transition?: object }) => {
    const { layout: _l, initial: _i, animate: _a, exit: _e, transition: _t, ...rest } = props;
    return <section {...rest} />;
  },
  span: (props: React.HTMLAttributes<HTMLSpanElement> & { layoutId?: string; transition?: object }) => {
    const { layoutId: _lid, transition: _t, ...rest } = props;
    return <span {...rest} />;
  },
};
function AnimatePresence({ children, mode: _mode }: { children: React.ReactNode; mode?: string }) {
  return <>{children}</>;
}

type LookupOption = {
  id: string;
  label: string;
  detail?: string | null;
};

type LookupState = {
  users: LookupOption[];
  projects: LookupOption[];
  clients: LookupOption[];
  teams: LookupOption[];
  departments: LookupOption[];
  sprints: LookupOption[];
  milestones: LookupOption[];
  epics: LookupOption[];
};

const EMPTY_LOOKUPS: LookupState = {
  users: [],
  projects: [],
  clients: [],
  teams: [],
  departments: [],
  sprints: [],
  milestones: [],
  epics: [],
};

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

function lookupCatalog(value: unknown): ReportModuleDefinition[] {
  if (
    value &&
    typeof value === "object" &&
    "modules" in value &&
    Array.isArray((value as { modules?: unknown }).modules)
  ) {
    return (value as { modules: ReportModuleDefinition[] }).modules;
  }
  if (Array.isArray(value)) return value as ReportModuleDefinition[];
  return REPORT_CATALOG_FALLBACK;
}

const EXPORT_OPTIONS: Array<{ format: ReportExportFormat; label: string; Icon: LucideIcon }> = [
  { format: "xlsx", label: "Excel", Icon: FileSpreadsheet },
];

const STATUS_OPTIONS: LookupOption[] = [
  { id: "todo", label: "To Do" },
  { id: "in_progress", label: "In Progress" },
  { id: "done", label: "Done" },
  { id: "completed", label: "Completed" },
  { id: "blocked", label: "Blocked" },
  { id: "submitted", label: "Submitted" },
  { id: "approved", label: "Approved" },
  { id: "rejected", label: "Rejected" },
  { id: "pending", label: "Pending" },
];

const INVOICE_STATUS_OPTIONS: LookupOption[] = [
  { id: "draft", label: "Draft" },
  { id: "sent", label: "Sent" },
  { id: "paid", label: "Paid" },
  { id: "overdue", label: "Overdue" },
];

function toISODate(date: Date) {
  return date.toISOString().slice(0, 10);
}

function firstDayOfCurrentMonth() {
  const now = new Date();
  return toISODate(new Date(now.getFullYear(), now.getMonth(), 1));
}

function numberIds(values: string[]) {
  return values.map((value) => Number(value)).filter((value) => Number.isFinite(value));
}

function formatValue(value: unknown, kind?: GenericReportColumn["kind"]) {
  if (value === null || value === undefined || value === "") return "-";
  if (kind === "number") {
    return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  if (kind === "percent") {
    return `${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}%`;
  }
  if (kind === "currency") {
    return Number(value || 0).toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function buildUserOptions(users: User[]): LookupOption[] {
  return users
    .map((user) => ({
      id: String(user.id),
      label: String(user.full_name || user.name || user.email || user.id),
      detail: user.email ? String(user.email) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildProjectOptions(projects: Project[]): LookupOption[] {
  return projects
    .map((project) => ({
      id: String(project.id),
      label: String(project.name || project.code || project.id),
      detail: project.client_name || project.code ? String(project.client_name || project.code) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildClientOptions(clients: Client[]): LookupOption[] {
  return clients
    .map((client) => ({
      id: String(client.id),
      label: String(client.name || client.client_id || client.id),
      detail: client.email || client.client_id ? String(client.email || client.client_id) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildDepartmentOptions(departments: Department[]): LookupOption[] {
  return departments
    .map((department) => ({
      id: String(department.id),
      label: String(department.name || department.id),
      detail: department.manager_name || department.category_name
        ? String(department.manager_name || department.category_name)
        : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildTeamOptions(teams: Team[]): LookupOption[] {
  return teams
    .map((team) => ({
      id: String(team.id),
      label: String(team.name || team.id),
      detail: team.lead?.full_name
        ? String(team.lead.full_name)
        : `${team.member_count ?? team.members?.length ?? 0} members`,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildSprintOptions(sprints: Sprint[]): LookupOption[] {
  return sprints
    .map((sprint) => ({
      id: String(sprint.id),
      label: String(sprint.name || sprint.id),
      detail: sprint.project_name || sprint.goal ? String(sprint.project_name || sprint.goal) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildMilestoneOptions(milestones: Milestone[]): LookupOption[] {
  return milestones
    .map((milestone) => ({
      id: String(milestone.id),
      label: String(milestone.name || milestone.id),
      detail: milestone.project_name || milestone.due_date ? String(milestone.project_name || milestone.due_date) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildEpicOptions(epics: Epic[]): LookupOption[] {
  return epics
    .map((epic) => ({
      id: String(epic.id),
      label: String(epic.name || epic.id),
      detail: epic.project_name || epic.status ? String(epic.project_name || epic.status) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function SearchableMultiSelect({
  label,
  allLabel,
  options,
  selectedIds,
  onChange,
  placeholder,
}: {
  label: string;
  allLabel: string;
  options: LookupOption[];
  selectedIds: string[];
  onChange: (ids: string[]) => void;
  placeholder: string;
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

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);
  const filteredOptions = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return options;
    return options.filter((option) =>
      `${option.label} ${option.detail ?? ""}`.toLowerCase().includes(normalized),
    );
  }, [options, query]);

  const triggerText = useMemo(() => {
    if (selectedIds.length === 0) return allLabel;
    if (selectedIds.length === 1) {
      return options.find((option) => option.id === selectedIds[0])?.label ?? "1 selected";
    }
    return `${selectedIds.length} selected`;
  }, [allLabel, options, selectedIds]);

  const toggle = (id: string) => {
    if (selectedSet.has(id)) onChange(selectedIds.filter((selectedId) => selectedId !== id));
    else onChange([...selectedIds, id]);
  };

  return (
    <div ref={ref} className="relative min-w-[220px] flex-1">
      <label className="mb-1.5 block text-xs font-medium text-foreground/60">{label}</label>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        suppressHydrationWarning
        className="flex h-10 w-full items-center justify-between gap-2 rounded-lg border border-foreground/15 bg-background px-3 text-left text-sm text-foreground/80 outline-none transition hover:border-foreground/25 focus:border-blue-500/40"
      >
        <span className="truncate">{triggerText}</span>
        <ChevronDown size={14} className={`shrink-0 text-foreground/40 transition ${open ? "rotate-180" : ""}`} />
      </button>

      <AnimatePresence>
        {open ? (
          <motion.div
            key="dropdown"
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.98 }}
            transition={{ type: "spring", stiffness: 360, damping: 30 }}
            className="absolute left-0 right-0 top-full z-40 mt-2 overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl"
          >
            <div className="border-b border-foreground/10 p-2">
              <div className="relative">
                <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-foreground/35" />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder={placeholder}
                  suppressHydrationWarning
                  className="w-full rounded-lg border border-foreground/10 bg-background py-1.5 pl-8 pr-8 text-xs text-foreground outline-none placeholder:text-foreground/35 focus:border-blue-500/40"
                  autoFocus
                />
                {query ? (
                  <button
                    type="button"
                    onClick={() => setQuery("")}
                    suppressHydrationWarning
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-foreground/35 transition hover:text-foreground/70"
                  >
                    <X size={12} />
                  </button>
                ) : null}
              </div>
            </div>

            <div className="max-h-64 overflow-y-auto py-1">
              <button
                type="button"
                onClick={() => onChange([])}
                suppressHydrationWarning
                className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs transition hover:bg-foreground/[0.05] ${
                  selectedIds.length === 0 ? "text-blue-500" : "text-foreground/70"
                }`}
              >
                {allLabel}
                {selectedIds.length === 0 ? <span className="text-[10px] font-semibold">Active</span> : null}
              </button>

              {filteredOptions.length === 0 ? (
                <p className="px-3 py-5 text-center text-xs text-foreground/40">No matches found.</p>
              ) : (
                filteredOptions.map((option) => (
                  <button
                    key={option.id}
                    type="button"
                    onClick={() => toggle(option.id)}
                    suppressHydrationWarning
                    className="flex w-full items-center gap-3 px-3 py-2 text-left transition hover:bg-foreground/[0.05]"
                  >
                    <input
                      type="checkbox"
                      checked={selectedSet.has(option.id)}
                      readOnly
                      suppressHydrationWarning
                      className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-xs font-medium text-foreground/80">{option.label}</span>
                      {option.detail ? <span className="block truncate text-[10px] text-foreground/40">{option.detail}</span> : null}
                    </span>
                  </button>
                ))
              )}
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

function ReportTabs({
  reports,
  activeReportId,
  onChange,
}: {
  reports: ReportDefinition[];
  activeReportId: string;
  onChange: (reportId: string) => void;
}) {
  return (
    <div className="overflow-x-auto border-b border-foreground/10">
      <div className="flex min-w-max items-center gap-1">
        {reports.map((report) => {
          const active = report.id === activeReportId;
          return (
            <button
              key={report.id}
              type="button"
              onClick={() => onChange(report.id)}
              suppressHydrationWarning
              className={`relative flex h-12 items-center gap-2 px-4 text-sm font-semibold transition ${
                active ? "text-blue-500" : "text-foreground/55 hover:text-foreground/80"
              }`}
            >
              <span>{report.title.replace(" Report", "")}</span>
              {active ? (
                <motion.span
                  layoutId="report-tab-indicator"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600"
                  transition={{ type: "spring", stiffness: 380, damping: 32 }}
                />
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function FilterBar({
  activeReport,
  lookups,
  lookupLoading,
  startDate,
  endDate,
  setStartDate,
  setEndDate,
  selectedUsers,
  setSelectedUsers,
  selectedProjects,
  setSelectedProjects,
  selectedClients,
  setSelectedClients,
  selectedTeams,
  setSelectedTeams,
  selectedDepartments,
  setSelectedDepartments,
  selectedSprints,
  setSelectedSprints,
  selectedMilestones,
  setSelectedMilestones,
  selectedEpics,
  setSelectedEpics,
  selectedStatuses,
  setSelectedStatuses,
  selectedInvoiceStatuses,
  setSelectedInvoiceStatuses,
  loading,
  onSearch,
}: {
  activeReport: ReportDefinition;
  lookups: LookupState;
  lookupLoading: boolean;
  startDate: string;
  endDate: string;
  setStartDate: (value: string) => void;
  setEndDate: (value: string) => void;
  selectedUsers: string[];
  setSelectedUsers: (ids: string[]) => void;
  selectedProjects: string[];
  setSelectedProjects: (ids: string[]) => void;
  selectedClients: string[];
  setSelectedClients: (ids: string[]) => void;
  selectedTeams: string[];
  setSelectedTeams: (ids: string[]) => void;
  selectedDepartments: string[];
  setSelectedDepartments: (ids: string[]) => void;
  selectedSprints: string[];
  setSelectedSprints: (ids: string[]) => void;
  selectedMilestones: string[];
  setSelectedMilestones: (ids: string[]) => void;
  selectedEpics: string[];
  setSelectedEpics: (ids: string[]) => void;
  selectedStatuses: string[];
  setSelectedStatuses: (ids: string[]) => void;
  selectedInvoiceStatuses: string[];
  setSelectedInvoiceStatuses: (ids: string[]) => void;
  loading: boolean;
  onSearch: () => void;
}) {
  const has = (key: ReportFilterKey) => activeReport.filter_keys.includes(key);

  return (
    <section className="rounded-lg border border-foreground/10 bg-background p-4">
      <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/45">
        <SlidersHorizontal size={13} />
        Filters
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {has("date_range") ? (
          <>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground/60">Start Date</label>
              <input
                type="date"
                value={startDate}
                onChange={(event) => setStartDate(event.target.value)}
                suppressHydrationWarning
                className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground/60">End Date</label>
              <input
                type="date"
                value={endDate}
                onChange={(event) => setEndDate(event.target.value)}
                suppressHydrationWarning
                className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
              />
            </div>
          </>
        ) : null}

        {has("users") ? (
          <SearchableMultiSelect
            label="Employees"
            allLabel={lookupLoading ? "Loading employees..." : "All Employees"}
            options={lookups.users}
            selectedIds={selectedUsers}
            onChange={setSelectedUsers}
            placeholder="Search employees..."
          />
        ) : null}
        {has("projects") ? (
          <SearchableMultiSelect
            label="Projects"
            allLabel={lookupLoading ? "Loading projects..." : "All Projects"}
            options={lookups.projects}
            selectedIds={selectedProjects}
            onChange={setSelectedProjects}
            placeholder="Search projects..."
          />
        ) : null}
        {has("clients") ? (
          <SearchableMultiSelect
            label="Clients"
            allLabel={lookupLoading ? "Loading clients..." : "All Clients"}
            options={lookups.clients}
            selectedIds={selectedClients}
            onChange={setSelectedClients}
            placeholder="Search clients..."
          />
        ) : null}
        {has("teams") ? (
          <SearchableMultiSelect
            label="Teams"
            allLabel={lookupLoading ? "Loading teams..." : "All Teams"}
            options={lookups.teams}
            selectedIds={selectedTeams}
            onChange={setSelectedTeams}
            placeholder="Search teams..."
          />
        ) : null}
        {has("departments") ? (
          <SearchableMultiSelect
            label="Departments"
            allLabel={lookupLoading ? "Loading departments..." : "All Departments"}
            options={lookups.departments}
            selectedIds={selectedDepartments}
            onChange={setSelectedDepartments}
            placeholder="Search departments..."
          />
        ) : null}
        {has("sprints") ? (
          <SearchableMultiSelect
            label="Sprints"
            allLabel={lookupLoading ? "Loading sprints..." : "All Sprints"}
            options={lookups.sprints}
            selectedIds={selectedSprints}
            onChange={setSelectedSprints}
            placeholder="Search sprints..."
          />
        ) : null}
        {has("milestones") ? (
          <SearchableMultiSelect
            label="Milestones"
            allLabel={lookupLoading ? "Loading milestones..." : "All Milestones"}
            options={lookups.milestones}
            selectedIds={selectedMilestones}
            onChange={setSelectedMilestones}
            placeholder="Search milestones..."
          />
        ) : null}
        {has("epics") ? (
          <SearchableMultiSelect
            label="Epics"
            allLabel={lookupLoading ? "Loading epics..." : "All Epics"}
            options={lookups.epics}
            selectedIds={selectedEpics}
            onChange={setSelectedEpics}
            placeholder="Search epics..."
          />
        ) : null}
        {has("statuses") ? (
          <SearchableMultiSelect
            label="Status"
            allLabel="All Statuses"
            options={STATUS_OPTIONS}
            selectedIds={selectedStatuses}
            onChange={setSelectedStatuses}
            placeholder="Search statuses..."
          />
        ) : null}
        {has("invoice_statuses") ? (
          <SearchableMultiSelect
            label="Invoice Status"
            allLabel="All Invoice Statuses"
            options={INVOICE_STATUS_OPTIONS}
            selectedIds={selectedInvoiceStatuses}
            onChange={setSelectedInvoiceStatuses}
            placeholder="Search invoice statuses..."
          />
        ) : null}

        <div className="flex items-end">
          <button
            type="button"
            onClick={onSearch}
            disabled={loading}
            suppressHydrationWarning
            className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
          >
            {loading ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
            Search
          </button>
        </div>
      </div>
    </section>
  );
}

function SummaryStrip({ report }: { report: GenericReportResponse }) {
  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {report.summary.slice(0, 4).map((item) => (
        <div key={item.label} className="rounded-lg border border-foreground/10 bg-background px-4 py-3">
          <p className="truncate text-xs text-foreground/45">{item.label}</p>
          <p className="mt-1 truncate text-xl font-bold text-foreground/90">{formatValue(item.value, typeof item.value === "number" ? "number" : "text")}</p>
        </div>
      ))}
    </section>
  );
}

function ChartBand({ report }: { report: GenericReportResponse }) {
  const chartItems = report.charts
    .map((item) => ({ ...item, numeric: Number(item.value || 0) }))
    .filter((item) => Number.isFinite(item.numeric))
    .slice(0, 8);
  const max = Math.max(...chartItems.map((item) => item.numeric), 1);
  if (chartItems.length === 0) return null;

  return (
    <section className="rounded-lg border border-foreground/10 bg-background p-4">
      <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/45">
        <BarChart2 size={13} />
        Quick View
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {chartItems.map((item) => (
          <div key={item.label} className="min-w-0">
            <div className="mb-1 flex items-center justify-between gap-2 text-xs">
              <span className="truncate text-foreground/65">{item.label}</span>
              <span className="shrink-0 font-semibold text-foreground/80">{formatValue(item.numeric, "number")}</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-foreground/[0.08]">
              <div
                style={{ width: `${Math.max(4, (item.numeric / max) * 100)}%` }}
                className="h-full rounded-full bg-blue-600 transition-all duration-300"
              />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function ExportBar({
  report,
  exporting,
  onExport,
}: {
  report: GenericReportResponse;
  exporting: ReportExportFormat | null;
  onExport: (format: ReportExportFormat) => void;
}) {
  return (
    <motion.section
      layout
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-2.5"
    >
      <div className="min-w-0">
        <p className="truncate text-xs font-semibold text-foreground/80">{report.title}</p>
        <p className="text-[10px] text-foreground/45">{report.rows.length} row{report.rows.length === 1 ? "" : "s"} ready</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {EXPORT_OPTIONS.map(({ format, label, Icon }) => (
          <button
            key={format}
            type="button"
            onClick={() => onExport(format)}
            disabled={exporting !== null}
            suppressHydrationWarning
            className="inline-flex items-center gap-1.5 rounded-lg border border-foreground/15 bg-background px-3 py-1.5 text-xs font-semibold text-foreground/70 transition hover:bg-foreground/[0.05] hover:text-foreground disabled:opacity-50"
          >
            {exporting === format ? <Loader2 size={12} className="animate-spin" /> : <Icon size={12} />}
            Export {label}
          </button>
        ))}
      </div>
    </motion.section>
  );
}

function ReportTable({
  report,
  onOpenTask,
}: {
  report: GenericReportResponse;
  onOpenTask: (taskId: unknown) => void;
}) {
  if (report.rows.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 text-center">
        <FileText size={44} className="mb-3 text-foreground/20" />
        <p className="text-sm font-semibold text-foreground/65">No report data found</p>
        <p className="mt-1 max-w-md text-xs text-foreground/40">
          Try a wider date range or relax the selected filters.
        </p>
      </div>
    );
  }

  return (
    <section className="overflow-hidden rounded-lg border border-foreground/10 bg-background">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 border-b border-foreground/10 bg-background">
            <tr>
              {report.columns.map((column) => (
                <th
                  key={column.key}
                  className={`min-w-[150px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 ${
                    column.align === "right" ? "text-right" : "text-left"
                  }`}
                >
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {report.rows.map((row, index) => {
              const taskId = row.task_id;
              const clickable = taskId !== null && taskId !== undefined && taskId !== "";
              return (
                <tr
                  key={`${report.report_id}-${index}`}
                  onClick={() => clickable && onOpenTask(taskId)}
                  onKeyDown={(event) => {
                    if (!clickable) return;
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onOpenTask(taskId);
                    }
                  }}
                  tabIndex={clickable ? 0 : undefined}
                  role={clickable ? "button" : undefined}
                  className={`transition hover:bg-background ${clickable ? "cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-500/30" : ""}`}
                >
                  {report.columns.map((column) => (
                    <td
                      key={`${index}-${column.key}`}
                      className={`px-4 py-3 text-xs text-foreground/70 ${column.align === "right" ? "text-right tabular-nums" : "text-left"}`}
                    >
                      <span className="line-clamp-2">{formatValue(row[column.key], column.kind)}</span>
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ReportsPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedModuleId = searchParams.get("module");
  const [catalog, setCatalog] = useState<ReportModuleDefinition[]>(REPORT_CATALOG_FALLBACK);
  const [activeModuleId, setActiveModuleId] = useState(REPORT_CATALOG_FALLBACK[0].id);
  const [activeReportId, setActiveReportId] = useState(REPORT_CATALOG_FALLBACK[0].reports[0].id);
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [startDate, setStartDate] = useState(firstDayOfCurrentMonth());
  const [endDate, setEndDate] = useState(toISODate(new Date()));
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>([]);
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [selectedClientIds, setSelectedClientIds] = useState<string[]>([]);
  const [selectedTeamIds, setSelectedTeamIds] = useState<string[]>([]);
  const [selectedDepartmentIds, setSelectedDepartmentIds] = useState<string[]>([]);
  const [selectedSprintIds, setSelectedSprintIds] = useState<string[]>([]);
  const [selectedMilestoneIds, setSelectedMilestoneIds] = useState<string[]>([]);
  const [selectedEpicIds, setSelectedEpicIds] = useState<string[]>([]);
  const [selectedStatuses, setSelectedStatuses] = useState<string[]>([]);
  const [selectedInvoiceStatuses, setSelectedInvoiceStatuses] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<ReportExportFormat | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<GenericReportResponse | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<GenericReportRequest | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);

    Promise.allSettled([
      getReportCatalog(),
      getUsers({ limit: 500, sort_by: "name", sort_order: "asc" }),
      getProjects({ limit: 500 }),
      getClients(),
      getDepartments(),
      getTeams({ limit: 500, include_members: false }),
      apiGetAll<Sprint>("/api/sprints", { sort_by: "name", sort_order: "asc" }),
      getMilestones(),
      apiGetAll<Epic>("/api/epics", { sort_by: "name", sort_order: "asc" }),
    ])
      .then((results) => {
        if (cancelled) return;
        const [catalogResult, usersResult, projectsResult, clientsResult, departmentsResult, teamsResult, sprintsResult, milestonesResult, epicsResult] = results;

        const nextCatalog = catalogResult.status === "fulfilled" ? lookupCatalog(catalogResult.value) : REPORT_CATALOG_FALLBACK;
        setCatalog(nextCatalog.length > 0 ? nextCatalog : REPORT_CATALOG_FALLBACK);

        setLookups({
          users: usersResult.status === "fulfilled" ? buildUserOptions(lookupItems<User>(usersResult.value)) : [],
          projects: projectsResult.status === "fulfilled" ? buildProjectOptions(lookupItems<Project>(projectsResult.value)) : [],
          clients: clientsResult.status === "fulfilled" ? buildClientOptions(lookupItems<Client>(clientsResult.value)) : [],
          departments: departmentsResult.status === "fulfilled" ? buildDepartmentOptions(lookupItems<Department>(departmentsResult.value)) : [],
          teams: teamsResult.status === "fulfilled" ? buildTeamOptions(lookupItems<Team>(teamsResult.value)) : [],
          sprints: sprintsResult.status === "fulfilled" ? buildSprintOptions(lookupItems<Sprint>(sprintsResult.value)) : [],
          milestones: milestonesResult.status === "fulfilled" ? buildMilestoneOptions(lookupItems<Milestone>(milestonesResult.value)) : [],
          epics: epicsResult.status === "fulfilled" ? buildEpicOptions(lookupItems<Epic>(epicsResult.value)) : [],
        });
      })
      .catch((err) => {
        console.error("Report filters load error:", err);
        if (!cancelled) setError("Failed to load report filters: " + (err instanceof Error ? err.message : String(err)));
      })
      .finally(() => {
        if (!cancelled) setLookupsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const nextModuleId = requestedModuleId ?? REPORT_CATALOG_FALLBACK[0].id;
    if (nextModuleId === activeModuleId) return;

    const nextModule = catalog.find((module) => module.id === nextModuleId);
    if (!nextModule) return;

    setActiveModuleId(nextModule.id);
    setActiveReportId(nextModule.reports[0]?.id ?? "");
    setReport(null);
    setAppliedFilters(null);
    setError(null);
  }, [activeModuleId, catalog, requestedModuleId]);

  const activeModule = useMemo(
    () => catalog.find((module) => module.id === activeModuleId) ?? catalog[0] ?? REPORT_CATALOG_FALLBACK[0],
    [activeModuleId, catalog],
  );

  const activeReport = useMemo(
    () => activeModule.reports.find((item) => item.id === activeReportId) ?? activeModule.reports[0] ?? REPORT_CATALOG_FALLBACK[0].reports[0],
    [activeModule, activeReportId],
  );

  const buildRequest = useCallback(
    (): GenericReportRequest => ({
      start_date: startDate,
      end_date: endDate,
      user_ids: numberIds(selectedUserIds),
      project_ids: numberIds(selectedProjectIds),
      client_ids: numberIds(selectedClientIds),
      team_ids: selectedTeamIds,
      department_ids: numberIds(selectedDepartmentIds),
      sprint_ids: numberIds(selectedSprintIds),
      milestone_ids: numberIds(selectedMilestoneIds),
      epic_ids: selectedEpicIds,
      statuses: selectedStatuses,
      invoice_statuses: selectedInvoiceStatuses,
      billable: null,
    }),
    [
      endDate,
      selectedClientIds,
      selectedDepartmentIds,
      selectedEpicIds,
      selectedInvoiceStatuses,
      selectedMilestoneIds,
      selectedProjectIds,
      selectedSprintIds,
      selectedStatuses,
      selectedTeamIds,
      selectedUserIds,
      startDate,
    ],
  );

  const changeReport = (reportId: string) => {
    setActiveReportId(reportId);
    setReport(null);
    setAppliedFilters(null);
    setError(null);
  };

  const runSearch = useCallback(async () => {
    if (!activeReport?.id) return;
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }

    const request = buildRequest();
    setLoading(true);
    setError(null);
    try {
      const nextReport = await searchCatalogReport(activeReport.id, request);
      setReport(nextReport);
      setAppliedFilters(request);
    } catch (err) {
      setReport(null);
      setAppliedFilters(null);
      setError(err instanceof Error ? err.message : "Failed to load report.");
    } finally {
      setLoading(false);
    }
  }, [activeReport?.id, buildRequest, endDate, startDate]);

  useEffect(() => subscribeToMetricChanges(() => {
    if (report) void runSearch();
  }), [report, runSearch]);

  const handleExport = async (format: ReportExportFormat) => {
    if (!activeReport?.id) return;
    const request = appliedFilters ?? buildRequest();
    setExporting(format);
    setError(null);
    try {
      await downloadCatalogReport(activeReport.id, request, format);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export report.");
    } finally {
      setExporting(null);
    }
  };

  const openTaskPage = useCallback((taskId: unknown) => {
    if (taskId === null || taskId === undefined || taskId === "") return;
    router.push(`/tasks?task=${taskId}`);
  }, [router]);

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 pb-8">
      <section className="flex flex-wrap items-start gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold text-foreground">Reports</h1>
          <p className="mt-1 max-w-2xl text-sm text-foreground/55">
            Explore timesheet, task, project, sprint, milestone, epic, resource, client, billing, and management reports.
          </p>
        </div>
      </section>

      <section className="overflow-hidden rounded-lg border border-foreground/10 bg-background">
        <div className="flex flex-wrap items-start justify-between gap-3 px-4 py-4">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-foreground/40">{activeModule.title}</p>
            <h2 className="mt-1 truncate text-lg font-bold text-foreground">{activeReport.title}</h2>
            <p className="mt-1 text-xs text-foreground/45">{activeReport.description}</p>
          </div>
          <div className="flex items-center gap-2 rounded-lg border border-foreground/10 bg-background px-3 py-2 text-xs text-foreground/50">
            <Building2 size={13} />
            {activeModule.reports.length} subreports
          </div>
        </div>
        <ReportTabs reports={activeModule.reports} activeReportId={activeReport.id} onChange={changeReport} />
      </section>

      <FilterBar
        activeReport={activeReport}
        lookups={lookups}
        lookupLoading={lookupsLoading}
        startDate={startDate}
        endDate={endDate}
        setStartDate={setStartDate}
        setEndDate={setEndDate}
        selectedUsers={selectedUserIds}
        setSelectedUsers={setSelectedUserIds}
        selectedProjects={selectedProjectIds}
        setSelectedProjects={setSelectedProjectIds}
        selectedClients={selectedClientIds}
        setSelectedClients={setSelectedClientIds}
        selectedTeams={selectedTeamIds}
        setSelectedTeams={setSelectedTeamIds}
        selectedDepartments={selectedDepartmentIds}
        setSelectedDepartments={setSelectedDepartmentIds}
        selectedSprints={selectedSprintIds}
        setSelectedSprints={setSelectedSprintIds}
        selectedMilestones={selectedMilestoneIds}
        setSelectedMilestones={setSelectedMilestoneIds}
        selectedEpics={selectedEpicIds}
        setSelectedEpics={setSelectedEpicIds}
        selectedStatuses={selectedStatuses}
        setSelectedStatuses={setSelectedStatuses}
        selectedInvoiceStatuses={selectedInvoiceStatuses}
        setSelectedInvoiceStatuses={setSelectedInvoiceStatuses}
        loading={loading}
        onSearch={() => void runSearch()}
      />

      {error ? (
        <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      ) : null}

      <AnimatePresence mode="wait">
        {loading ? (
          <motion.div
            key="loading"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="flex items-center justify-center rounded-lg border border-foreground/10 bg-background py-20"
          >
            <Loader2 size={28} className="animate-spin text-blue-400" />
          </motion.div>
        ) : report ? (
          <motion.section
            key={report.report_id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.2 }}
            className="space-y-4"
          >
            {appliedFilters ? (
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1 rounded-lg border border-blue-500/20 bg-blue-500/[0.06] px-4 py-3 text-xs text-foreground/65">
                <span><strong className="text-foreground/85">Date range:</strong> {appliedFilters.start_date || "All dates"} to {appliedFilters.end_date || "Today"}</span>
                <span><strong className="text-foreground/85">Project scope:</strong> {appliedFilters.project_ids.length ? `${appliedFilters.project_ids.length} selected` : "All accessible projects"}</span>
                <span><strong className="text-foreground/85">User scope:</strong> {appliedFilters.user_ids.length ? `${appliedFilters.user_ids.length} selected` : "All accessible users"}</span>
              </div>
            ) : null}
            <SummaryStrip report={report} />
            <ChartBand report={report} />
            <ExportBar report={report} exporting={exporting} onExport={handleExport} />
            <ReportTable report={report} onOpenTask={openTaskPage} />
            {report.source_notes.length > 0 ? (
              <div className="rounded-lg border border-foreground/10 bg-background px-4 py-3 text-xs text-foreground/45">
                {report.source_notes.join(" ")}
              </div>
            ) : null}
          </motion.section>
        ) : (
          <motion.div
            key="empty"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 text-center"
          >
            <CalendarDays size={44} className="mb-3 text-foreground/20" />
            <p className="text-sm font-semibold text-foreground/65">Choose a module and search</p>
            <p className="mt-1 max-w-md text-xs text-foreground/40">
              Reports will appear here with KPI cards, compact summaries, exports, and responsive tables.
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={null}>
      <ReportsPageContent />
    </Suspense>
  );
}
