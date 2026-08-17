"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  Eye,
  Loader2,
  MoreHorizontal,
  Search,
  X,
} from "lucide-react";
import { getProjects } from "@/services/projects";
import {
  downloadAccumulatedReport,
  searchAccumulatedResults,
  type AccumulatedEntryResultRow,
  type AccumulatedResultsRequest,
  type AccumulatedResultsResponse,
  type AccumulatedResultsView,
  type AccumulatedSourceKey,
  type ReportExportFormat,
} from "@/services/reports";
import { getUsers } from "@/services/users";
import type { Project, User } from "@/types/api";
import {
  AccumulatedReportNav,
  buildProjectOptions,
  buildUserOptions,
  EMPTY_LOOKUPS,
  EmptyPanel,
  ExportMenu,
  FilterMultiSelect,
  firstDayOfCurrentMonth,
  formatDate,
  formatHours,
  formatPercent,
  LoadingPanel,
  lookupItems,
  numberIds,
  Sparkline,
  StatusBadge,
  toISODate,
  type LookupState,
} from "../_components";
import { readAccumulatedResultsCache, writeAccumulatedResultsCache } from "../_report-session-cache";
import { subscribeToMetricChanges } from "@/services/metricRevision";

const SOURCE_OPTIONS: Array<{ id: AccumulatedSourceKey; name: string }> = [
  { id: "timesheet_entry", name: "Timesheet Entry" },
  { id: "time_log", name: "Time Log" },
  { id: "task_time_log", name: "Task Time Log" },
  { id: "weekly_timesheet", name: "Weekly Timesheet" },
];

const STATUS_OPTIONS = [
  { id: "approved", name: "Approved" },
  { id: "pending", name: "Pending" },
  { id: "rejected", name: "Rejected" },
  { id: "submitted", name: "Submitted" },
  { id: "draft", name: "Draft" },
];

function parseList(value: string | null) {
  return (value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function safeView(value: string | null): AccumulatedResultsView {
  return value === "projects" || value === "users" || value === "entries" ? value : "entries";
}

function entryHref(row: AccumulatedEntryResultRow, startDate: string, endDate: string) {
  const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
  return `/reports/accumulated/entry/${row.source_key}:${encodeURIComponent(row.entry_id)}?${params.toString()}`;
}

function RowActionMenu({
  detailHref,
  onExport,
  taskHref,
}: {
  detailHref: string;
  onExport?: () => void;
  taskHref?: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative flex items-center justify-end gap-2">
      <Link
        href={detailHref}
        className="inline-flex h-8 items-center gap-1 rounded-lg border border-blue-500/30 px-3 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
      >
        <Eye size={13} />
        View
      </Link>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-foreground/10 text-foreground/55 transition hover:bg-foreground/[0.05]"
      >
        <MoreHorizontal size={15} />
      </button>
      {open ? (
        <div className="absolute right-0 top-full z-30 mt-1 min-w-36 overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl">
          <Link href={detailHref} className="flex items-center gap-2 px-3 py-2 text-xs text-foreground/70 hover:bg-foreground/[0.05]">
            <Eye size={13} />
            View detail
          </Link>
          {onExport ? (
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                onExport();
              }}
              className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-foreground/70 hover:bg-foreground/[0.05]"
            >
              <Download size={13} />
              Export XLSX
            </button>
          ) : null}
          {taskHref ? (
            <Link href={taskHref} className="flex items-center gap-2 px-3 py-2 text-xs text-foreground/70 hover:bg-foreground/[0.05]">
              <ArrowRight size={13} />
              Open task
            </Link>
          ) : null}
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
  selectedSources,
  selectedStatuses,
  billable,
  query,
  loading,
  onStartDateChange,
  onEndDateChange,
  onProjectChange,
  onUserChange,
  onSourceChange,
  onStatusChange,
  onBillableChange,
  onQueryChange,
  onSearch,
  onClear,
}: {
  lookups: LookupState;
  lookupsLoading: boolean;
  startDate: string;
  endDate: string;
  selectedProjectIds: string[];
  selectedUserIds: string[];
  selectedSources: string[];
  selectedStatuses: string[];
  billable: "all" | "yes" | "no";
  query: string;
  loading: boolean;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
  onProjectChange: (value: string[]) => void;
  onUserChange: (value: string[]) => void;
  onSourceChange: (value: string[]) => void;
  onStatusChange: (value: string[]) => void;
  onBillableChange: (value: "all" | "yes" | "no") => void;
  onQueryChange: (value: string) => void;
  onSearch: () => void;
  onClear: () => void;
}) {
  return (
    <section className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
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
        <FilterMultiSelect label="Projects" allLabel="All Projects" options={lookups.projects} selectedIds={selectedProjectIds} onChange={onProjectChange} loading={lookupsLoading} searchPlaceholder="Search projects..." />
        <FilterMultiSelect label="Users" allLabel="All Users" options={lookups.users} selectedIds={selectedUserIds} onChange={onUserChange} loading={lookupsLoading} searchPlaceholder="Search users..." />
        <FilterMultiSelect label="Source Type" allLabel="All Sources" options={SOURCE_OPTIONS} selectedIds={selectedSources} onChange={onSourceChange} loading={false} searchPlaceholder="Search sources..." />
        <FilterMultiSelect label="Approval Status" allLabel="All Statuses" options={STATUS_OPTIONS} selectedIds={selectedStatuses} onChange={onStatusChange} loading={false} searchPlaceholder="Search statuses..." />
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">Billable</label>
          <select
            value={billable}
            onChange={(event) => onBillableChange(event.target.value as "all" | "yes" | "no")}
            className="h-10 w-full rounded-lg border border-foreground/15 bg-background px-3 text-sm text-foreground outline-none transition focus:border-blue-500/50"
          >
            <option value="all">All</option>
            <option value="yes">Billable only</option>
            <option value="no">Non-billable only</option>
          </select>
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-foreground/60">Task Search</label>
          <div className="relative">
            <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-foreground/35" />
            <input
              value={query}
              onChange={(event) => onQueryChange(event.target.value)}
              placeholder="Task, project, user, notes..."
              className="h-10 w-full rounded-lg border border-foreground/15 bg-background pl-9 pr-3 text-sm text-foreground outline-none transition placeholder:text-foreground/35 focus:border-blue-500/50"
            />
          </div>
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

function AccumulatedSearchPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryString = searchParams.toString();
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [view, setView] = useState<AccumulatedResultsView>(safeView(searchParams.get("view")));
  const [page, setPage] = useState(Number(searchParams.get("page") || "1") || 1);
  const [startDate, setStartDate] = useState(searchParams.get("start_date") || firstDayOfCurrentMonth());
  const [endDate, setEndDate] = useState(searchParams.get("end_date") || toISODate(new Date()));
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>(parseList(searchParams.get("project_ids") || searchParams.get("project_id")));
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>(parseList(searchParams.get("user_ids") || searchParams.get("user_id")));
  const [selectedSources, setSelectedSources] = useState<string[]>(parseList(searchParams.get("source_types")));
  const [selectedStatuses, setSelectedStatuses] = useState<string[]>(parseList(searchParams.get("approval_statuses")));
  const [billable, setBillable] = useState<"all" | "yes" | "no">((searchParams.get("billable") as "yes" | "no") || "all");
  const [query, setQuery] = useState(searchParams.get("query") || "");
  const [results, setResults] = useState<AccumulatedResultsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<ReportExportFormat | null>(null);
  const [error, setError] = useState<string | null>(null);
  const autoSearched = useRef(false);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);
    Promise.allSettled([
      getProjects({ limit: 500 }),
      getUsers({ limit: 500, sort_by: "name", sort_order: "asc" }),
    ]).then(([projectsResult, usersResult]) => {
      if (cancelled) return;
      setLookups({
        projects: projectsResult.status === "fulfilled" ? buildProjectOptions(lookupItems<Project>(projectsResult.value)) : [],
        users: usersResult.status === "fulfilled" ? buildUserOptions(lookupItems<User>(usersResult.value)) : [],
      });
    }).catch((err) => {
      if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load filters.");
    }).finally(() => {
      if (!cancelled) setLookupsLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const buildRequest = useCallback((nextPage = page): AccumulatedResultsRequest => ({
    start_date: startDate,
    end_date: endDate,
    project_ids: numberIds(selectedProjectIds),
    user_ids: numberIds(selectedUserIds),
    group_company_by: "project",
    group_employee_by: "user",
    source_types: selectedSources as AccumulatedSourceKey[],
    approval_statuses: selectedStatuses,
    billable: billable === "all" ? null : billable === "yes",
    query,
    view,
    page: nextPage,
    page_size: 25,
    sort_by: view === "entries" ? "date" : "total_hours",
    sort_order: "desc",
  }), [billable, endDate, page, query, selectedProjectIds, selectedSources, selectedStatuses, selectedUserIds, startDate, view]);

  const syncUrl = useCallback((nextPage = page) => {
    const params = new URLSearchParams();
    params.set("view", view);
    params.set("start_date", startDate);
    params.set("end_date", endDate);
    params.set("page", String(nextPage));
    if (selectedProjectIds.length) params.set("project_ids", selectedProjectIds.join(","));
    if (selectedUserIds.length) params.set("user_ids", selectedUserIds.join(","));
    if (selectedSources.length) params.set("source_types", selectedSources.join(","));
    if (selectedStatuses.length) params.set("approval_statuses", selectedStatuses.join(","));
    if (billable !== "all") params.set("billable", billable);
    if (query.trim()) params.set("query", query.trim());
    router.replace(`/reports/accumulated/search?${params.toString()}`);
  }, [billable, endDate, page, query, router, selectedProjectIds, selectedSources, selectedStatuses, selectedUserIds, startDate, view]);

  const runSearch = useCallback(async (nextPage = page, shouldSyncUrl = true) => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }
    setLoading(true);
    setError(null);
    if (shouldSyncUrl) syncUrl(nextPage);
    try {
      const request = buildRequest(nextPage);
      const nextResults = await searchAccumulatedResults(request);
      setResults(nextResults);
      writeAccumulatedResultsCache(request, nextResults);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load accumulated results.");
    } finally {
      setLoading(false);
    }
  }, [buildRequest, endDate, page, startDate, syncUrl]);

  useEffect(() => subscribeToMetricChanges(() => {
    if (results) void runSearch(page, false);
  }), [page, results, runSearch]);

  useEffect(() => {
    if (autoSearched.current) return;
    autoSearched.current = true;
    const cachedResults = readAccumulatedResultsCache(buildRequest(page));
    if (cachedResults) {
      setResults(cachedResults);
      return;
    }
    if (queryString) void runSearch(page, false);
  }, [buildRequest, page, queryString, runSearch]);

  const clearFilters = () => {
    setStartDate(firstDayOfCurrentMonth());
    setEndDate(toISODate(new Date()));
    setSelectedProjectIds([]);
    setSelectedUserIds([]);
    setSelectedSources([]);
    setSelectedStatuses([]);
    setBillable("all");
    setQuery("");
    setPage(1);
    setError(null);
    setResults(null);
  };

  const handleExport = async (format: ReportExportFormat, overrides?: { project_ids?: number[]; user_ids?: number[] }) => {
    setExporting(format);
    setError(null);
    try {
      const request = buildRequest();
      await downloadAccumulatedReport({
        start_date: request.start_date,
        end_date: request.end_date,
        project_ids: overrides?.project_ids ?? request.project_ids,
        user_ids: overrides?.user_ids ?? request.user_ids,
        group_company_by: "project",
        group_employee_by: "user",
      }, format);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export report.");
    } finally {
      setExporting(null);
    }
  };

  const activePage = results?.[view];
  const totalPages = activePage ? Math.max(1, Math.ceil(activePage.total / activePage.page_size)) : 1;
  const displayedPage = activePage?.page ?? page;
  const goToPage = (nextPage: number) => {
    const normalized = Math.max(1, Math.min(totalPages, nextPage));
    setPage(normalized);
    void runSearch(normalized);
  };

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 pb-8">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold text-foreground">Search Report</h1>
          <p className="mt-1 max-w-2xl text-sm text-foreground/55">Explore all accumulated project, user, and time-entry records with precise filters.</p>
          <div className="mt-4">
            <AccumulatedReportNav active="search" />
          </div>
        </div>
        <ExportMenu exporting={exporting} onExport={(format) => void handleExport(format)} />
      </section>

      <FilterBand
        lookups={lookups}
        lookupsLoading={lookupsLoading}
        startDate={startDate}
        endDate={endDate}
        selectedProjectIds={selectedProjectIds}
        selectedUserIds={selectedUserIds}
        selectedSources={selectedSources}
        selectedStatuses={selectedStatuses}
        billable={billable}
        query={query}
        loading={loading}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        onProjectChange={setSelectedProjectIds}
        onUserChange={setSelectedUserIds}
        onSourceChange={setSelectedSources}
        onStatusChange={setSelectedStatuses}
        onBillableChange={setBillable}
        onQueryChange={setQuery}
        onSearch={() => {
          setPage(1);
          void runSearch(1);
        }}
        onClear={clearFilters}
      />

      {error ? <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-500">{error}</div> : null}

      {results ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
            <p className="text-xs text-foreground/50">Total Hours</p>
            <p className="mt-1 text-xl font-bold text-foreground">{formatHours(results.summary.total_hours)}</p>
          </div>
          <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
            <p className="text-xs text-foreground/50">Billable Hours</p>
            <p className="mt-1 text-xl font-bold text-foreground">{formatHours(results.summary.billable_hours)}</p>
          </div>
          <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
            <p className="text-xs text-foreground/50">Entries</p>
            <p className="mt-1 text-xl font-bold text-foreground">{results.summary.total_entries.toLocaleString()}</p>
          </div>
        </div>
      ) : null}

      <section className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
        <div className="flex flex-wrap items-center gap-2 border-b border-foreground/10 p-3">
          {(["projects", "users", "entries"] as AccumulatedResultsView[]).map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => {
                setView(item);
                setPage(1);
              }}
              className={`h-9 rounded-lg px-3 text-sm font-semibold capitalize transition ${view === item ? "bg-blue-600 text-white" : "text-foreground/60 hover:bg-foreground/[0.05]"}`}
            >
              {item}
            </button>
          ))}
        </div>

        {loading && !results ? (
          <div className="p-4"><LoadingPanel /></div>
        ) : !results ? (
          <div className="p-4"><EmptyPanel title="No search has run yet" description="Choose filters and search to see accumulated report results." /></div>
        ) : view === "projects" ? (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-foreground/[0.02]">
                <tr>{["#", "Project", "Total Hours", "Billable", "Utilization", "Users", "Entries", "Trend", "Action"].map((header) => <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-foreground/5">
                {results.projects.items.map((row) => {
                  const href = `/reports/accumulated/project/${row.project_id}?start_date=${startDate}&end_date=${endDate}`;
                  return (
                    <tr key={row.project_id} className="hover:bg-foreground/[0.02]">
                      <td className="px-4 py-3 text-xs text-foreground/55">{row.rank}</td>
                      <td className="min-w-56 px-4 py-3 text-xs font-semibold"><Link href={href} className="text-foreground/80 hover:text-blue-500">{row.project_name}</Link></td>
                      <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.total_hours)}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.billable_hours)}</td>
                      <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatPercent(row.utilization_percent)}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{row.users}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{row.entries}</td>
                      <td className="px-4 py-2"><Sparkline values={row.trend} /></td>
                      <td className="px-4 py-2"><RowActionMenu detailHref={href} onExport={() => void handleExport("xlsx", { project_ids: [row.project_id] })} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : view === "users" ? (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-foreground/[0.02]">
                <tr>{["#", "User", "Total Hours", "Billable", "Utilization", "Projects", "Entries", "Trend", "Action"].map((header) => <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-foreground/5">
                {results.users.items.map((row) => {
                  const href = `/reports/accumulated/user/${row.user_id}?start_date=${startDate}&end_date=${endDate}`;
                  return (
                    <tr key={row.user_id} className="hover:bg-foreground/[0.02]">
                      <td className="px-4 py-3 text-xs text-foreground/55">{row.rank}</td>
                      <td className="min-w-48 px-4 py-3 text-xs font-semibold"><Link href={href} className="text-foreground/80 hover:text-blue-500">{row.user_name}</Link></td>
                      <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.total_hours)}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.billable_hours)}</td>
                      <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatPercent(row.utilization_percent)}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{row.projects}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{row.entries}</td>
                      <td className="px-4 py-2"><Sparkline values={row.trend} /></td>
                      <td className="px-4 py-2"><RowActionMenu detailHref={href} onExport={() => void handleExport("xlsx", { user_ids: [row.user_id] })} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-foreground/[0.02]">
                <tr>{["Date", "User", "Project", "Task", "Source", "Hours", "Billable", "Status", "Action"].map((header) => <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-foreground/5">
                {results.entries.items.map((row) => {
                  const href = entryHref(row, startDate, endDate);
                  const taskHref = row.task_id ? `/tasks?task=${row.task_id}` : undefined;
                  return (
                    <tr key={`${row.source_key}-${row.entry_id}`} className="hover:bg-foreground/[0.02]">
                      <td className="px-4 py-3 text-xs tabular-nums">{formatDate(row.date)}</td>
                      <td className="min-w-36 px-4 py-3 text-xs font-semibold text-foreground/75">{row.user_name}</td>
                      <td className="min-w-48 px-4 py-3 text-xs"><Link href={`/reports/accumulated/project/${row.project_id}?start_date=${startDate}&end_date=${endDate}`} className="text-foreground/75 hover:text-blue-500">{row.project_name}</Link></td>
                      <td className="min-w-52 px-4 py-3 text-xs text-foreground/70">{row.task_name}</td>
                      <td className="px-4 py-3 text-xs text-foreground/60">{row.source}</td>
                      <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatHours(row.hours)}</td>
                      <td className="px-4 py-3 text-xs">{row.billable ? "Yes" : "No"}</td>
                      <td className="px-4 py-3"><StatusBadge value={row.approval_status} /></td>
                      <td className="px-4 py-2"><RowActionMenu detailHref={href} taskHref={taskHref} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {results && activePage ? (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-foreground/10 px-4 py-3">
            <p className="text-xs text-foreground/45">Showing page {displayedPage} of {totalPages} ({activePage.total.toLocaleString()} results)</p>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => goToPage(page - 1)} disabled={page <= 1 || loading} className="inline-flex h-8 items-center gap-1 rounded-lg border border-foreground/10 px-2 text-xs font-semibold text-foreground/60 disabled:opacity-40">
                <ArrowLeft size={13} />
                Prev
              </button>
              <button type="button" onClick={() => goToPage(page + 1)} disabled={page >= totalPages || loading} className="inline-flex h-8 items-center gap-1 rounded-lg border border-foreground/10 px-2 text-xs font-semibold text-foreground/60 disabled:opacity-40">
                Next
                <ArrowRight size={13} />
              </button>
            </div>
          </div>
        ) : null}
      </section>
    </div>
  );
}

export default function AccumulatedSearchPage() {
  return (
    <Suspense fallback={null}>
      <AccumulatedSearchPageContent />
    </Suspense>
  );
}
