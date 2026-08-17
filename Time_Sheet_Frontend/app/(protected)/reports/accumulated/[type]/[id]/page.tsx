"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Clock3,
  ExternalLink,
  FolderKanban,
  Loader2,
  UserRound,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  getAccumulatedEntryDetail,
  getAccumulatedProjectDetail,
  getAccumulatedUserDetail,
  type AccumulatedDetailResponse,
  type AccumulatedEntryResultRow,
} from "@/services/reports";
import {
  AccumulatedReportNav,
  DetailKpiCard,
  EmptyPanel,
  firstDayOfCurrentMonth,
  formatDate,
  formatHours,
  LoadingPanel,
  StatusBadge,
  toISODate,
} from "../../_components";

type TrendPoint = {
  key: string;
  label: string;
  total_hours: number;
};

type ContributionRow = {
  project_id?: number;
  project_name?: string;
  user_id?: number;
  user_name?: string;
  task_id?: number | null;
  task_name?: string;
  task_status?: string;
  total_hours: number;
  billable_hours?: number;
  entries?: number;
  percent?: number;
};

type ActivityRow = {
  label: string;
  description: string;
  at?: string;
  status?: string;
};

type ProjectStructureRow = {
  id?: string | number | null;
  name: string;
  status?: string;
  start_date?: string | null;
  end_date?: string | null;
  total_tasks?: number;
  completed_tasks?: number;
  overdue_tasks?: number;
  progress_percent?: number;
  total_hours?: number;
  billable_hours?: number;
  milestone_name?: string;
  sprint_name?: string;
  priority?: string;
};

function paramValue(value: string | string[] | undefined) {
  const raw = Array.isArray(value) ? value[0] : value || "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

function asArray<T>(value: unknown): T[] {
  return Array.isArray(value) ? value as T[] : [];
}

function asEntry(value: unknown): AccumulatedEntryResultRow | null {
  return value && typeof value === "object" ? value as AccumulatedEntryResultRow : null;
}

function DetailHeader({ detail, startDate, endDate }: { detail: AccumulatedDetailResponse; startDate: string; endDate: string }) {
  const detailLabel = detail.type === "project" ? "Project Detail View" : detail.type === "user" ? "User Detail View" : "Single Item Report";
  const title = detail.type === "entry" ? "Timesheet Entry Details" : detail.header.title;

  return (
    <section className="space-y-4">
      <Link
        href={`/reports/accumulated/search?view=${detail.type === "entry" ? "entries" : `${detail.type}s`}&start_date=${startDate}&end_date=${endDate}`}
        className="inline-flex h-9 items-center gap-2 rounded-lg border border-foreground/10 px-3 text-sm font-semibold text-foreground/60 transition hover:bg-foreground/[0.05]"
      >
        <ArrowLeft size={15} />
        Back to search
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="mb-3">
            <AccumulatedReportNav active="detail" detailLabel={detailLabel} />
          </div>
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-blue-500/10 text-blue-500">
              {detail.type === "project" ? <FolderKanban size={20} /> : detail.type === "user" ? <UserRound size={20} /> : <Clock3 size={20} />}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="truncate text-2xl font-bold text-foreground">{title}</h1>
                <StatusBadge value={detail.header.status} />
              </div>
              <p className="mt-1 max-w-2xl text-sm text-foreground/55">{detail.header.subtitle}</p>
              <p className="mt-2 inline-flex items-center gap-2 text-xs text-foreground/45">
                <CalendarDays size={13} />
                {formatDate(startDate)} - {formatDate(endDate)}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function TrendCard({ data }: { data: TrendPoint[] }) {
  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <h3 className="text-sm font-bold text-foreground">Hours Trend</h3>
      <div className="mt-4 h-64">
        {data.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 0 }}>
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: "currentColor" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "currentColor" }} axisLine={false} tickLine={false} width={36} />
              <Tooltip formatter={(value) => formatHours(Number(value))} />
              <Area type="monotone" dataKey="total_hours" stroke="#2563EB" fill="#2563EB" fillOpacity={0.12} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-foreground/45">No trend data found.</div>
        )}
      </div>
    </div>
  );
}

function ContributionCard({
  title,
  rows,
  labelKey,
}: {
  title: string;
  rows: ContributionRow[];
  labelKey: "project_name" | "user_name" | "task_name";
}) {
  return (
    <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
      <h3 className="text-sm font-bold text-foreground">{title}</h3>
      <div className="mt-4 h-64">
        {rows.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows.slice(0, 8)} layout="vertical" margin={{ top: 0, right: 14, bottom: 0, left: 0 }}>
              <XAxis type="number" hide />
              <YAxis dataKey={labelKey} type="category" width={130} tick={{ fontSize: 11, fill: "currentColor" }} axisLine={false} tickLine={false} />
              <Tooltip formatter={(value) => formatHours(Number(value))} />
              <Bar dataKey="total_hours" fill="#3B82F6" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-foreground/45">No breakdown data found.</div>
        )}
      </div>
    </div>
  );
}

function EntriesTable({ rows }: { rows: AccumulatedEntryResultRow[] }) {
  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">Recent Entries</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>{["Date", "User", "Project", "Task", "Source", "Hours", "Status"].map((header) => <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {rows.map((row) => (
              <tr key={`${row.source_key}-${row.entry_id}`}>
                <td className="px-4 py-3 text-xs tabular-nums">{formatDate(row.date)}</td>
                <td className="px-4 py-3 text-xs font-semibold text-foreground/75">{row.user_name}</td>
                <td className="px-4 py-3 text-xs text-foreground/70">{row.project_name}</td>
                <td className="min-w-52 px-4 py-3 text-xs text-foreground/70">{row.task_name}</td>
                <td className="px-4 py-3 text-xs text-foreground/60">{row.source}</td>
                <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatHours(row.hours)}</td>
                <td className="px-4 py-3"><StatusBadge value={row.approval_status} /></td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-10 text-center text-sm text-foreground/45">No entries found.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function BreakdownTable({ title, rows, labelKey }: { title: string; rows: ContributionRow[]; labelKey: "project_name" | "user_name" | "task_name" }) {
  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">{title}</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>{["Name", "Total Hours", "Billable Hours", "Entries", "Share"].map((header) => <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {rows.map((row, index) => (
              <tr key={`${row[labelKey] || "row"}-${index}`}>
                <td className="min-w-56 px-4 py-3 text-xs font-semibold text-foreground/75">{String(row[labelKey] || "Unassigned")}</td>
                <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.total_hours)}</td>
                <td className="px-4 py-3 text-xs tabular-nums">{formatHours(row.billable_hours || 0)}</td>
                <td className="px-4 py-3 text-xs tabular-nums">{row.entries || 0}</td>
                <td className="px-4 py-3 text-xs tabular-nums">{Number(row.percent || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}%</td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-10 text-center text-sm text-foreground/45">No breakdown data found.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ProjectStructureTable({
  title,
  rows,
  contextKey,
}: {
  title: string;
  rows: ProjectStructureRow[];
  contextKey?: "milestone_name" | "sprint_name";
}) {
  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-sm">
      <div className="border-b border-foreground/10 px-4 py-3">
        <h3 className="text-sm font-bold text-foreground">{title}</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-foreground/[0.02]">
            <tr>
              {["Name", "Date Window", "Progress", "Tasks", "Hours", "Status"].map((header) => (
                <th key={header} className="px-4 py-3 text-left text-xs font-semibold text-foreground/45">{header}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {rows.map((row, index) => {
              const progress = Number(row.progress_percent || 0);
              const completed = Number(row.completed_tasks || 0);
              const total = Number(row.total_tasks || 0);
              return (
                <tr key={`${title}-${row.id ?? row.name}-${index}`} className="transition hover:bg-foreground/[0.02]">
                  <td className="min-w-56 px-4 py-3">
                    <p className="text-xs font-semibold text-foreground/80">{row.name}</p>
                    {contextKey && row[contextKey] ? (
                      <p className="mt-1 text-[11px] text-foreground/40">{row[contextKey]}</p>
                    ) : row.priority ? (
                      <p className="mt-1 text-[11px] capitalize text-foreground/40">{row.priority} priority</p>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-xs text-foreground/60">
                    {formatDate(row.start_date)} - {formatDate(row.end_date)}
                  </td>
                  <td className="min-w-40 px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-foreground/[0.08]">
                        <div className="h-full rounded-full bg-blue-500" style={{ width: `${Math.min(100, Math.max(0, progress))}%` }} />
                      </div>
                      <span className="w-10 text-right text-xs font-semibold tabular-nums text-foreground/70">{progress.toLocaleString(undefined, { maximumFractionDigits: 1 })}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">
                    {completed}/{total}
                    {Number(row.overdue_tasks || 0) > 0 ? <span className="ml-2 text-red-500">{row.overdue_tasks} late</span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs tabular-nums text-foreground/70">
                    {formatHours(Number(row.total_hours || 0))}
                    <span className="ml-2 text-foreground/40">{formatHours(Number(row.billable_hours || 0))} billable</span>
                  </td>
                  <td className="px-4 py-3"><StatusBadge value={row.status || "Active"} /></td>
                </tr>
              );
            })}
            {rows.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-10 text-center text-sm text-foreground/45">No {title.toLowerCase()} found for this project.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ProjectStructureGrid({
  milestones,
  sprints,
  epics,
}: {
  milestones: ProjectStructureRow[];
  sprints: ProjectStructureRow[];
  epics: ProjectStructureRow[];
}) {
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-bold text-foreground">Project Structure</h2>
        <p className="mt-1 text-sm text-foreground/50">Milestones, sprints, and epics tied to the selected project period.</p>
      </div>
      <ProjectStructureTable title="Milestones" rows={milestones} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ProjectStructureTable title="Sprints" rows={sprints} contextKey="milestone_name" />
        <ProjectStructureTable title="Epics" rows={epics} contextKey="sprint_name" />
      </div>
    </div>
  );
}

function EntryDetail({ detail }: { detail: AccumulatedDetailResponse }) {
  const entry = asEntry(detail.tables.entry_information);
  const activity = asArray<ActivityRow>(detail.tables.activity_log);
  if (!entry) return <EmptyPanel title="Entry details unavailable" description="The entry payload could not be displayed." />;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_320px]">
      <div className="space-y-4">
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Entry Information</h3>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            {[
              ["Date", formatDate(entry.date)],
              ["User", entry.user_name],
              ["Project", entry.project_name],
              ["Task", entry.task_name],
              ["Work Type", entry.source],
              ["Hours", formatHours(entry.hours)],
              ["Billable", entry.billable ? "Yes" : "No"],
              ["Description", entry.notes || "-"],
            ].map(([label, value]) => (
              <div key={label}>
                <p className="text-xs font-semibold text-foreground/45">{label}</p>
                <p className="mt-1 text-sm text-foreground/80">{value}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Activity Log</h3>
          <div className="mt-4 space-y-4">
            {activity.map((item, index) => (
              <div key={`${item.label}-${index}`} className="flex gap-3">
                <div className="mt-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-500">
                  <CheckCircle2 size={13} />
                </div>
                <div>
                  <p className="text-sm font-semibold text-foreground/75">{item.label}</p>
                  <p className="text-xs text-foreground/45">{item.description}</p>
                  <p className="mt-1 text-xs text-foreground/35">{formatDate(String(item.at || ""))}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Approval Information</h3>
          <div className="mt-4 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <span className="text-xs text-foreground/45">Status</span>
              <StatusBadge value={entry.approval_status} />
            </div>
            <div className="flex items-center justify-between gap-3">
              <span className="text-xs text-foreground/45">Source</span>
              <span className="text-xs font-semibold text-foreground/70">{entry.source}</span>
            </div>
          </div>
        </div>
        <div className="rounded-lg border border-foreground/10 bg-background p-4 shadow-sm">
          <h3 className="text-sm font-bold text-foreground">Related Information</h3>
          <div className="mt-4 space-y-3 text-sm">
            <Link href={String(detail.related.project_url || "#")} className="flex items-center justify-between gap-3 text-blue-500">
              Project <ExternalLink size={13} />
            </Link>
            {detail.related.user_url ? (
              <Link href={String(detail.related.user_url)} className="flex items-center justify-between gap-3 text-blue-500">
                User <ExternalLink size={13} />
              </Link>
            ) : null}
            {detail.related.task_url ? (
              <Link href={String(detail.related.task_url)} className="flex items-center justify-between gap-3 text-blue-500">
                Task <ExternalLink size={13} />
              </Link>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}

function AccumulatedDetailPageContent() {
  const params = useParams();
  const searchParams = useSearchParams();
  const type = paramValue(params.type);
  const id = paramValue(params.id);
  const startDate = searchParams.get("start_date") || firstDayOfCurrentMonth();
  const endDate = searchParams.get("end_date") || toISODate(new Date());
  const [detail, setDetail] = useState<AccumulatedDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const load = async () => {
      if (type === "project") return getAccumulatedProjectDetail(id, { start_date: startDate, end_date: endDate });
      if (type === "user") return getAccumulatedUserDetail(id, { start_date: startDate, end_date: endDate });
      if (type === "entry") {
        const [source, entryId] = id.includes(":") ? id.split(":", 2) : [searchParams.get("source") || "", id];
        return getAccumulatedEntryDetail(source, entryId, { start_date: startDate, end_date: endDate });
      }
      throw new Error("Unsupported accumulated report detail type.");
    };
    load()
      .then((payload) => {
        if (!cancelled) setDetail(payload);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load detail.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [endDate, id, searchParams, startDate, type]);

  const trend = useMemo(() => asArray<TrendPoint>(detail?.charts.trend), [detail]);
  const contribution = useMemo(() => {
    if (detail?.type === "project") return asArray<ContributionRow>(detail.charts.team);
    if (detail?.type === "user") return asArray<ContributionRow>(detail.charts.projects);
    return [];
  }, [detail]);
  const taskRows = useMemo(() => asArray<ContributionRow>(detail?.tables.task_breakdown), [detail]);
  const projectRows = useMemo(() => asArray<ContributionRow>(detail?.tables.project_breakdown), [detail]);
  const teamRows = useMemo(() => asArray<ContributionRow>(detail?.tables.team_members), [detail]);
  const entries = useMemo(() => asArray<AccumulatedEntryResultRow>(detail?.tables.recent_entries), [detail]);
  const milestones = useMemo(() => asArray<ProjectStructureRow>(detail?.tables.milestones), [detail]);
  const sprints = useMemo(() => asArray<ProjectStructureRow>(detail?.tables.sprints), [detail]);
  const epics = useMemo(() => asArray<ProjectStructureRow>(detail?.tables.epics), [detail]);

  if (loading) {
    return <div className="mx-auto max-w-[1400px] pb-8"><LoadingPanel /></div>;
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-[1400px] pb-8">
        <EmptyPanel title="Single view unavailable" description={error || "The selected report item could not be found."} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 pb-8">
      <DetailHeader detail={detail} startDate={startDate} endDate={endDate} />
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {detail.kpis.map((kpi) => <DetailKpiCard key={kpi.label} kpi={kpi} />)}
      </div>

      {detail.type === "entry" ? (
        <EntryDetail detail={detail} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_0.72fr]">
            <TrendCard data={trend} />
            <ContributionCard
              title={detail.type === "project" ? "Top Team Members" : "Project Contribution"}
              rows={contribution}
              labelKey={detail.type === "project" ? "user_name" : "project_name"}
            />
          </div>
          <EntriesTable rows={entries} />
          {detail.type === "project" ? (
            <>
              <ProjectStructureGrid milestones={milestones} sprints={sprints} epics={epics} />
              <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                <BreakdownTable title="Task Breakdown" rows={taskRows} labelKey="task_name" />
                <BreakdownTable title="Team Members" rows={teamRows} labelKey="user_name" />
              </div>
            </>
          ) : (
            <BreakdownTable title="Project Breakdown" rows={projectRows} labelKey="project_name" />
          )}
        </>
      )}
    </div>
  );
}

export default function AccumulatedDetailPage() {
  return (
    <Suspense fallback={null}>
      <AccumulatedDetailPageContent />
    </Suspense>
  );
}
