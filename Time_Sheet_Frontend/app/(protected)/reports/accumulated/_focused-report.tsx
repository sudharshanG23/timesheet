"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  Clock3,
  FolderKanban,
  Gauge,
  Loader2,
  RefreshCcw,
  Search,
  TrendingDown,
  TrendingUp,
  Users2,
  X,
  type LucideIcon,
} from "lucide-react";
import {
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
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
  type AccumulatedUserSummaryRow,
  type ReportExportFormat,
} from "@/services/reports";
import { getUsers } from "@/services/users";
import type { Project, User } from "@/types/api";
import {
  AccumulatedReportNav,
  buildProjectOptions,
  buildUserOptions,
  CHART_COLORS,
  EMPTY_LOOKUPS,
  EmptyPanel,
  ExportMenu,
  FilterMultiSelect,
  firstDayOfCurrentMonth,
  formatHours,
  formatPercent,
  getInitials,
  lookupItems,
  numberIds,
  Sparkline,
  toISODate,
  type LookupState,
} from "./_components";
import { readAccumulatedReportCache, writeAccumulatedReportCache } from "./_report-session-cache";
import { subscribeToMetricChanges } from "@/services/metricRevision";

type FocusedReportMode = "projects" | "users";

function parseList(value: string | null) {
  return (value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatDelta(value: number, mode: "percent" | "points" | "count") {
  const sign = value > 0 ? "+" : "";
  const suffix = mode === "points" ? " pts" : mode === "percent" ? "%" : "";
  return `${sign}${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}${suffix}`;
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
          <div className={`mt-1 flex flex-wrap items-center gap-1 text-xs ${positive ? "text-emerald-500" : "text-red-500"}`}>
            {positive ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
            <span>{formatDelta(delta, deltaMode)}</span>
            <span className="text-foreground/45">vs previous period</span>
          </div>
        </div>
      </div>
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

function MiniLineChart({ values }: { values: number[] }) {
  const data = values.length ? values.map((value, index) => ({ index, value })) : [{ index: 0, value: 0 }];
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 4, right: 2, bottom: 4, left: 2 }}>
        <Line type="monotone" dataKey="value" stroke="#22C55E" strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function ProjectDonut({
  data,
  buildDetailHref,
}: {
  data: AccumulatedProjectBreakdown[];
  buildDetailHref: (projectId: number) => string;
}) {
  if (data.length === 0) {
    return <div className="flex h-72 items-center justify-center text-sm text-foreground/45">No project hours found.</div>;
  }

  return (
    <div className="grid min-h-72 gap-4 md:grid-cols-[240px_1fr]">
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="total_hours" nameKey="project_name" innerRadius={68} outerRadius={104} paddingAngle={1}>
              {data.map((item, index) => (
                <Cell key={item.project_id} fill={CHART_COLORS[index % CHART_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip formatter={(value) => formatHours(Number(value))} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="grid content-center gap-3">
        {data.slice(0, 9).map((item, index) => (
          <Link
            key={item.project_id}
            href={buildDetailHref(item.project_id)}
            className="flex items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-sm transition hover:bg-foreground/[0.04]"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: CHART_COLORS[index % CHART_COLORS.length] }} />
              <span className="truncate text-foreground/70">{item.project_name}</span>
            </div>
            <div className="shrink-0 text-right">
              <span className="font-semibold text-foreground/80">{formatHours(item.total_hours)}</span>
              <span className="ml-2 text-xs text-foreground/45">{formatPercent(item.percent)}</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}

function ProjectSummaryTable({
  rows,
  expanded,
  onToggleExpanded,
  buildDetailHref,
}: {
  rows: AccumulatedProjectSummaryRow[];
  expanded: boolean;
  onToggleExpanded: () => void;
  buildDetailHref: (projectId: number) => string;
}) {
  const visibleRows = expanded ? rows : rows.slice(0, 5);

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">Project Summary</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["#", "Project Name", "Total Hours", "Billable Hours", "Utilization", "Users", "Trend", "Action"].map((header) => (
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
                <td className="px-4 py-3">
                  <Link
                    href={buildDetailHref(row.project_id)}
                    className="inline-flex h-8 items-center rounded-lg border border-blue-500/30 px-3 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
                  >
                    View
                  </Link>
                </td>
              </tr>
            ))}
            {visibleRows.length === 0 ? (
              <tr><td colSpan={8} className="px-4 py-12 text-center text-sm text-foreground/45">No project report rows found.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
      {rows.length > 5 ? (
        <button
          type="button"
          onClick={onToggleExpanded}
          className="flex h-10 w-full items-center justify-center border-t border-foreground/10 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
        >
          {expanded ? "View Less" : "View More"}
        </button>
      ) : null}
    </div>
  );
}

function TopUsers({ users, buildDetailHref }: { users: AccumulatedTopUser[]; buildDetailHref: (userId: number) => string }) {
  const visibleUsers = users.slice(0, 5);
  const max = Math.max(...visibleUsers.map((user) => user.total_hours), 1);

  return (
    <div className="space-y-4">
      {visibleUsers.length === 0 ? (
        <div className="flex h-72 items-center justify-center text-sm text-foreground/45">No user hours found.</div>
      ) : (
        visibleUsers.map((user, index) => (
          <Link
            key={user.user_id}
            href={buildDetailHref(user.user_id)}
            className="grid grid-cols-[34px_minmax(90px,160px)_1fr_auto] items-center gap-3 rounded-lg px-2 py-1.5 transition hover:bg-foreground/[0.04]"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-foreground/10 text-[10px] font-bold text-foreground/70">
              {getInitials(user.user_name)}
            </div>
            <p className="truncate text-xs font-semibold text-foreground/80">{user.user_name}</p>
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
          </Link>
        ))
      )}
    </div>
  );
}

function UserSummaryTable({
  rows,
  expanded,
  onToggleExpanded,
  buildDetailHref,
}: {
  rows: AccumulatedUserSummaryRow[];
  expanded: boolean;
  onToggleExpanded: () => void;
  buildDetailHref: (userId: number) => string;
}) {
  const visibleRows = expanded ? rows : rows.slice(0, 5);

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">User Summary</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["#", "User Name", "Total Hours", "Billable Hours", "Utilization", "Projects", "Trend", "Action"].map((header) => (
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
                <td className="px-4 py-3">
                  <Link
                    href={buildDetailHref(row.user_id)}
                    className="inline-flex h-8 items-center rounded-lg border border-blue-500/30 px-3 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
                  >
                    View
                  </Link>
                </td>
              </tr>
            ))}
            {visibleRows.length === 0 ? (
              <tr><td colSpan={8} className="px-4 py-12 text-center text-sm text-foreground/45">No user report rows found.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
      {rows.length > 5 ? (
        <button
          type="button"
          onClick={onToggleExpanded}
          className="flex h-10 w-full items-center justify-center border-t border-foreground/10 text-xs font-semibold text-blue-500 transition hover:bg-blue-500/5"
        >
          {expanded ? "View Less" : "View More"}
        </button>
      ) : null}
    </div>
  );
}

function ProjectReportView({
  report,
  expanded,
  onToggleExpanded,
  buildProjectDetailHref,
}: {
  report: AccumulatedReportResponse;
  expanded: boolean;
  onToggleExpanded: () => void;
  buildProjectDetailHref: (projectId: number) => string;
}) {
  return (
    <section className="space-y-4">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-blue-500/10 text-blue-500">
          <FolderKanban size={20} />
        </div>
        <div>
          <h2 className="text-xl font-bold text-foreground">Project Based Report</h2>
          <p className="mt-1 text-sm text-foreground/55">View time spent, utilization, milestone-backed project work, and billable performance.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        <KpiCard title="Total Hours" value={formatHours(report.company.kpis.total_hours)} delta={report.company.deltas.total_hours} deltaMode="percent" Icon={Clock3} color="blue" />
        <KpiCard title="Billable Hours" value={formatHours(report.company.kpis.billable_hours)} delta={report.company.deltas.billable_hours} deltaMode="percent" Icon={CheckCircle2} color="green" />
        <KpiCard title="Utilization" value={formatPercent(report.company.kpis.utilization_percent)} delta={report.company.deltas.utilization_percent} deltaMode="points" Icon={Gauge} color="orange" />
        <KpiCard title="Total Projects" value={report.company.kpis.total_projects.toLocaleString()} delta={report.company.deltas.total_projects} deltaMode="count" Icon={FolderKanban} color="purple" />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.92fr_1.08fr]">
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Hours by Project</h3>
          <div className="mt-4">
            <ProjectDonut data={report.company.project_breakdown} buildDetailHref={buildProjectDetailHref} />
          </div>
        </div>
        <ProjectSummaryTable
          rows={report.company.summary_rows}
          expanded={expanded}
          onToggleExpanded={onToggleExpanded}
          buildDetailHref={buildProjectDetailHref}
        />
      </div>
    </section>
  );
}

function UserReportView({
  report,
  expanded,
  onToggleExpanded,
  buildUserDetailHref,
}: {
  report: AccumulatedReportResponse;
  expanded: boolean;
  onToggleExpanded: () => void;
  buildUserDetailHref: (userId: number) => string;
}) {
  return (
    <section className="space-y-4">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-blue-500/10 text-blue-500">
          <Users2 size={20} />
        </div>
        <div>
          <h2 className="text-xl font-bold text-foreground">User Based Report</h2>
          <p className="mt-1 text-sm text-foreground/55">View employee time logs, project participation, productivity, and billable work.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        <KpiCard title="Total Users" value={report.employee.kpis.total_users.toLocaleString()} delta={report.employee.deltas.total_users} deltaMode="count" Icon={Users2} color="blue" />
        <KpiCard title="Total Hours" value={formatHours(report.employee.kpis.total_hours)} delta={report.employee.deltas.total_hours} deltaMode="percent" Icon={Clock3} color="green" />
        <KpiCard title="Average Hours / User" value={formatHours(report.employee.kpis.avg_hours_per_user)} delta={report.employee.deltas.avg_hours_per_user} deltaMode="percent" Icon={Gauge} color="orange" />
        <KpiCard title="Billable %" value={formatPercent(report.employee.kpis.billable_percent)} delta={report.employee.deltas.billable_percent} deltaMode="points" Icon={CheckCircle2} color="purple" />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.72fr_1.28fr]">
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Top Users by Hours</h3>
          <div className="mt-4">
            <TopUsers users={report.employee.top_users} buildDetailHref={buildUserDetailHref} />
          </div>
        </div>
        <UserSummaryTable
          rows={report.employee.summary_rows}
          expanded={expanded}
          onToggleExpanded={onToggleExpanded}
          buildDetailHref={buildUserDetailHref}
        />
      </div>
    </section>
  );
}

export function FocusedAccumulatedReport({ mode }: { mode: FocusedReportMode }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryString = searchParams.toString();
  const [startDate, setStartDate] = useState(searchParams.get("start_date") || firstDayOfCurrentMonth());
  const [endDate, setEndDate] = useState(searchParams.get("end_date") || toISODate(new Date()));
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>(parseList(searchParams.get("project_ids") || searchParams.get("project_id")));
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>(parseList(searchParams.get("user_ids") || searchParams.get("user_id")));
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [report, setReport] = useState<AccumulatedReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<ReportExportFormat | null>(null);
  const [expanded, setExpanded] = useState(false);
  const hasAutoSearched = useRef(false);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);
    Promise.all([getProjects({ limit: 1000 }), getUsers({ limit: 1000 })])
      .then(([projectsResponse, usersResponse]) => {
        if (cancelled) return;
        setLookups({
          projects: buildProjectOptions(lookupItems<Project>(projectsResponse)),
          users: buildUserOptions(lookupItems<User>(usersResponse)),
        });
      })
      .catch(() => {
        if (!cancelled) setLookups(EMPTY_LOOKUPS);
      })
      .finally(() => {
        if (!cancelled) setLookupsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const buildRequest = useCallback((): AccumulatedReportRequest => ({
    start_date: startDate,
    end_date: endDate,
    project_ids: numberIds(selectedProjectIds),
    user_ids: numberIds(selectedUserIds),
    group_company_by: "project",
    group_employee_by: "user",
  }), [endDate, selectedProjectIds, selectedUserIds, startDate]);

  const syncUrl = useCallback(() => {
    const params = new URLSearchParams();
    params.set("start_date", startDate);
    params.set("end_date", endDate);
    if (selectedProjectIds.length > 0) params.set("project_ids", selectedProjectIds.join(","));
    if (selectedUserIds.length > 0) params.set("user_ids", selectedUserIds.join(","));
    router.replace(`/reports/accumulated/${mode}?${params.toString()}`, { scroll: false });
  }, [endDate, mode, router, selectedProjectIds, selectedUserIds, startDate]);

  const runSearch = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }
    setLoading(true);
    setError(null);
    setExpanded(false);
    syncUrl();
    try {
      const request = buildRequest();
      const payload = await searchAccumulatedReport(request);
      setReport(payload);
      writeAccumulatedReportCache(request, payload);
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
    if (hasAutoSearched.current) return;
    hasAutoSearched.current = true;
    const cachedReport = readAccumulatedReportCache(buildRequest());
    if (cachedReport) {
      setReport(cachedReport);
      return;
    }
    if (queryString) void runSearch();
  }, [buildRequest, queryString, runSearch]);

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

  const clearFilters = () => {
    setStartDate(firstDayOfCurrentMonth());
    setEndDate(toISODate(new Date()));
    setSelectedProjectIds([]);
    setSelectedUserIds([]);
    setError(null);
    router.replace(`/reports/accumulated/${mode}`, { scroll: false });
  };

  const queryForDetail = useCallback(() => {
    const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
    if (selectedProjectIds.length > 0) params.set("project_ids", selectedProjectIds.join(","));
    if (selectedUserIds.length > 0) params.set("user_ids", selectedUserIds.join(","));
    return params.toString();
  }, [endDate, selectedProjectIds, selectedUserIds, startDate]);

  const buildProjectDetailHref = useCallback((projectId: number) => `/reports/accumulated/project/${projectId}?${queryForDetail()}`, [queryForDetail]);
  const buildUserDetailHref = useCallback((userId: number) => `/reports/accumulated/user/${userId}?${queryForDetail()}`, [queryForDetail]);

  const title = mode === "projects" ? "Project Based Report" : "User Based Report";
  const description = mode === "projects"
    ? "Project-level hours, utilization, billable work, and drilldowns into milestones, sprints, epics, and tasks."
    : "Employee-level hours, productivity, billable work, and drilldowns into project contribution and entries.";
  const hasRows = Boolean(report && (mode === "projects" ? report.company.summary_rows.length : report.employee.summary_rows.length));

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 pb-8">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold text-foreground">{title}</h1>
          <p className="mt-1 max-w-3xl text-sm text-foreground/55">{description}</p>
          <div className="mt-4">
            <AccumulatedReportNav active={mode} />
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

      {report && hasRows ? (
        mode === "projects" ? (
          <ProjectReportView
            report={report}
            expanded={expanded}
            onToggleExpanded={() => setExpanded((current) => !current)}
            buildProjectDetailHref={buildProjectDetailHref}
          />
        ) : (
          <UserReportView
            report={report}
            expanded={expanded}
            onToggleExpanded={() => setExpanded((current) => !current)}
            buildUserDetailHref={buildUserDetailHref}
          />
        )
      ) : loading ? (
        <div className="flex items-center justify-center rounded-lg border border-foreground/10 bg-background py-20 shadow-sm">
          <Loader2 size={28} className="animate-spin text-blue-500" />
        </div>
      ) : report ? (
        <EmptyPanel
          title={mode === "projects" ? "No project report data" : "No user report data"}
          description="Try a wider date range or remove one of the filters."
        />
      ) : null}

      {!loading && !report ? (
        <div className="rounded-lg border border-foreground/10 bg-background p-8 shadow-sm">
          <div className="mx-auto h-24 max-w-lg">
            <MiniLineChart values={[0, 2, 1, 4, 3, 5, 4]} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
