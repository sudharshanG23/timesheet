"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
    Loader2, RefreshCw, AlertTriangle, Users, Activity,
    FolderKanban, CheckSquare, ChevronRight, BarChart2,
    Clock, Shield, Zap
} from "lucide-react";
import { DashboardCharts } from "@/components/DashboardCharts";
import { apiGet } from "@/services/api";
import { useProject } from "@/contexts/ProjectContext";
import { useRouter } from "next/navigation";
import { getCurrentUser } from "@/services/users";
import { canonicalRole } from "@/lib/rolePolicy";
import { subscribeToMetricChanges } from "@/services/metricRevision";

// ─── Types ─────────────────────────────────────────────────────────────────────

interface WorkloadUser {
    user_id: string;
    user_name: string;
    avatar_url?: string | null;
    task_count: number;
    allocated_hours: number;
    capacity_hours: number;
    utilization: number;
}

interface ManagerDashboard {
    team_tasks_total: number;
    team_tasks_pending: number;
    team_tasks_in_progress: number;
    team_tasks_blocked: number;
    team_tasks_completed_this_week: number;
    team_velocity: number;
    velocity_trend: "up" | "down" | "stable";
    total_projects?: number;
    sprint_progress?: number;
    team_utilization_avg?: number;
    pending_approvals?: number;
    bottlenecks: Array<{ type: string; severity: string; message: string; related_name?: string }>;
    workload_distribution: WorkloadUser[];
    workload_by_status?: Record<string, number>;
    tasks_by_assignee?: Array<{ assignee_name: string; total_tasks: number; open_tasks: number }>;
    tasks_completed_this_week?: any[];
    tasks_due_this_week_or_overdue?: any[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const ACCENT: Record<string, { bg: string; text: string; ring: string }> = {
    blue:   { bg: "bg-blue-500/10",   text: "text-blue-400",   ring: "ring-blue-500/20" },
    purple: { bg: "bg-purple-500/10", text: "text-purple-400", ring: "ring-purple-500/20" },
    amber:  { bg: "bg-amber-500/10",  text: "text-amber-400",  ring: "ring-amber-500/20" },
    green:  { bg: "bg-green-500/10",  text: "text-green-400",  ring: "ring-green-500/20" },
    red:    { bg: "bg-red-500/10",    text: "text-red-400",    ring: "ring-red-500/20" },
};

function UtilBar({ pct, warn }: { pct: number; warn: boolean }) {
    const clamped = Math.min(pct, 100);
    const color = warn ? "bg-red-500" : pct > 70 ? "bg-amber-500" : "bg-emerald-500";
    return (
        <div className="h-1.5 w-full rounded-full bg-foreground/10 overflow-hidden">
            <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${clamped}%` }} />
        </div>
    );
}

function StatusBar({ data }: { data: Record<string, number> }) {
    const total = Object.values(data).reduce((s, v) => s + v, 0);
    if (!total) return <p className="text-xs text-foreground/40 py-4 text-center">No task data</p>;

    const COLORS: Record<string, string> = {
        backlog: "#64748B", "to do": "#6B7280", "in progress": "#3B82F6",
        "in review": "#F59E0B", "ready for qa": "#8B5CF6", blocked: "#EF4444",
        "on hold": "#94A3B8", completed: "#22C55E", cancelled: "#71717A", done: "#16A34A",
    };
    return (
        <div className="space-y-3">
            <div className="flex h-4 w-full rounded-full overflow-hidden gap-0.5">
                {Object.entries(data).map(([name, count]) => {
                    const pct = (count / total) * 100;
                    const color = COLORS[name.toLowerCase()] || "#64748B";
                    return pct > 0 ? (
                        <div key={name} title={`${name}: ${count}`} style={{ width: `${pct}%`, background: color }} />
                    ) : null;
                })}
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                {Object.entries(data).map(([name, count]) => {
                    const color = COLORS[name.toLowerCase()] || "#64748B";
                    return (
                        <span key={name} className="flex items-center gap-1.5 text-xs text-foreground/60">
                            <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: color }} />
                            {name}: <strong className="text-foreground">{count}</strong>
                        </span>
                    );
                })}
            </div>
        </div>
    );
}

// ═══════════════════════════════════════════════════════════════════════════════
// Manager Dashboard Page
// ═══════════════════════════════════════════════════════════════════════════════

export default function ManagerDashboard() {
    const [data, setData] = useState<ManagerDashboard | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const { activeProjectId, projectRole, isLoadingRole } = useProject();
    const router = useRouter();

    useEffect(() => {
        if (isLoadingRole) return;

        getCurrentUser().then((u) => {
            if (u) {
                const globalRole = canonicalRole(u.role_name, u.role_slug, u.is_admin);

                if (activeProjectId && projectRole) {
                    // ── Project selected: use PROJECT role to guard access ──────
                    const scopedRole = canonicalRole(
                        projectRole.role_name,
                        projectRole.role_slug,
                        projectRole.is_admin,
                    );
                    if (scopedRole !== "system-admin" && scopedRole !== "project-manager") {
                        // project-user / employee on this project → normal dashboard
                        router.replace(`/home?project_id=${activeProjectId}`);
                        return;
                    }
                    // scopedRole === "project-manager" → allowed, stay here
                } else {
                    // ── No project selected: use GLOBAL role ───────────────────
                    if (globalRole !== "system-admin" && globalRole !== "project-manager") {
                        router.replace("/home");
                        return;
                    }
                    // globalRole === "project-manager" → allowed, stay here
                }
            }
        }).catch(console.error);
    }, [router, activeProjectId, projectRole, isLoadingRole]);

    const fetchData = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const r = await apiGet<ManagerDashboard>(
                "/api/dashboard/manager",
                activeProjectId ? { project_id: activeProjectId } : undefined,
            );
            setData(r);
        } catch (e: unknown) {
            setError(e instanceof Error ? e.message : "Failed to load dashboard");
        } finally {
            setLoading(false);
        }
    }, [activeProjectId]);

    useEffect(() => { fetchData(); }, [fetchData]);
    useEffect(() => subscribeToMetricChanges(() => { void fetchData(); }), [fetchData]);

    const d = data;

    const KPI = d ? [
        {
            label: "My Projects",
            sub: "Active projects assigned to you",
            value: d.total_projects ?? 0,
            icon: FolderKanban,
            accent: "blue",
            href: "/projects",
        },
        {
            label: "Task Completion",
            sub: "Overall completed tasks",
            value: `${d.sprint_progress ?? 0}%`,
            icon: CheckSquare,
            accent: "purple",
            href: "/tasks?filter=completed",
        },
        {
            label: "Pending Tasks",
            sub: "Tasks awaiting action",
            value: d.team_tasks_pending ?? 0,
            icon: AlertTriangle,
            accent: "amber",
            href: "/tasks?filter=pending",
        },
        {
            label: "Team Utilization",
            sub: "Average workload across team",
            value: `${d.team_utilization_avg ?? 0}%`,
            icon: Users,
            accent: "green",
            href: "/capacity",
        },
        {
            label: "Timesheet Approvals",
            sub: "Pending approvals from team",
            value: d.pending_approvals ?? 0,
            icon: CheckSquare,
            accent: (d.pending_approvals ?? 0) > 5 ? "red" : "blue",
            href: "/admin/approvals",
        },
    ] : [];

    return (
        <div className="space-y-6 bg-background text-foreground">

            {/* ── Header ── */}
            <div className="flex items-center justify-between flex-wrap gap-3">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-bold uppercase tracking-widest text-purple-400 bg-purple-500/10 px-2 py-0.5 rounded-full">
                            Project Admin
                        </span>
                    </div>
                    <div className="flex items-center gap-3">
                        <h1 className="text-2xl font-bold tracking-tight">Project Admin Dashboard</h1>
                        <span className="inline-flex items-center rounded-full border border-blue-500/25 bg-blue-500/10 px-2.5 py-0.5 text-[10px] font-bold tracking-wider text-blue-500 uppercase">
                            PROJECT MANAGER
                        </span>
                    </div>
                    <p className="text-xs text-foreground/40 mt-0.5 flex items-center gap-1">
                        <Activity size={10} className="text-emerald-400" />
                        Project-scoped view · <span suppressHydrationWarning>{new Date().toLocaleTimeString()}</span>
                    </p>
                </div>
                <button
                    onClick={fetchData}
                    className="flex items-center gap-2 px-4 py-2 rounded-xl bg-background border border-foreground/10 text-foreground/60 hover:text-foreground/90 text-sm transition-colors"
                >
                    <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
                </button>
            </div>

            {/* ── Error ── */}
            {error && (
                <div className="p-4 rounded-xl border border-red-500/20 bg-red-500/5 text-sm text-red-400">
                    {error} — <button onClick={fetchData} className="underline">Retry</button>
                </div>
            )}

            {loading ? (
                <div className="flex items-center justify-center h-64">
                    <Loader2 size={32} className="animate-spin text-purple-400" />
                </div>
            ) : d ? (
                <div className="space-y-6">

                    {/* ── KPI Cards ── */}
                    <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                        {KPI.map(({ label, sub, value, icon: Icon, accent, href }) => {
                            const a = ACCENT[accent] || ACCENT.blue;
                            return (
                                <Link
                                    key={label}
                                    href={href}
                                    className="group block p-5 rounded-2xl border border-foreground/10 bg-background hover:border-purple-500/30 hover:bg-purple-500/[0.02] transition-all hover:scale-[1.02] hover:shadow-lg hover:shadow-purple-500/5 active:scale-[0.99]"
                                >
                                    <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-3 ${a.bg} ${a.text} ring-1 ${a.ring}`}>
                                        <Icon size={18} />
                                    </div>
                                    <p className="text-2xl font-bold text-foreground/90 mb-0.5">{value}</p>
                                    <p className="text-sm font-semibold text-foreground/70">{label}</p>
                                    <p className="text-xs text-foreground/35 mt-0.5 leading-tight">{sub}</p>
                                    <ChevronRight size={12} className="mt-2 text-foreground/20 group-hover:text-foreground/50 transition-colors" />
                                </Link>
                            );
                        })}
                    </div>

                    {/* ── Charts Row ── */}
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

                        {/* Task Completion Progress */}
                        <div className="rounded-2xl border border-foreground/10 bg-background p-5 lg:col-span-2">
                            <div className="flex items-center gap-2 mb-4">
                                <Zap size={16} className="text-amber-400" />
                                <h2 className="text-sm font-bold text-foreground">Task Completion Progress</h2>
                            </div>
                            <div className="space-y-3">
                                <div className="flex items-center justify-between text-xs text-foreground/50">
                                    <span>Completion</span>
                                    <span className="font-bold text-foreground">{d.sprint_progress ?? 0}%</span>
                                </div>
                                <div className="h-4 w-full rounded-full bg-foreground/10 overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-purple-500 to-blue-500 transition-all"
                                        style={{ width: `${Math.min(d.sprint_progress ?? 0, 100)}%` }}
                                    />
                                </div>
                                <div className="grid grid-cols-3 gap-3 pt-2">
                                    {[
                                        { label: "Total", value: d.team_tasks_total, color: "text-foreground/60" },
                                        { label: "In Progress", value: d.team_tasks_in_progress, color: "text-blue-400" },
                                        { label: "Completed", value: d.team_tasks_completed_this_week, color: "text-emerald-400" },
                                    ].map(({ label, value, color }) => (
                                        <div key={label} className="text-center p-3 rounded-xl bg-background">
                                            <p className={`text-xl font-bold ${color}`}>{value}</p>
                                            <p className="text-[10px] text-foreground/40 mt-0.5">{label}</p>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* ── Team Utilization ── */}
                    <div className="rounded-2xl border border-foreground/10 bg-background p-5">
                        <div className="flex items-center justify-between mb-4">
                            <div className="flex items-center gap-2">
                                <Users size={16} className="text-green-400" />
                                <h2 className="text-sm font-bold text-foreground">Team Utilization</h2>
                            </div>
                            <span className="text-xs text-foreground/40">
                                Avg: <strong className="text-foreground">{d.team_utilization_avg ?? 0}%</strong>
                            </span>
                        </div>
                        {d.workload_distribution.length === 0 ? (
                            <p className="text-xs text-foreground/40 py-4 text-center">No team members found</p>
                        ) : (
                            <div className="space-y-3">
                                {d.workload_distribution.slice(0, 8).map((u) => {
                                    const warn = u.utilization > 90;
                                    return (
                                        <div key={u.user_id} className="flex items-center gap-3">
                                            <div className="w-7 h-7 rounded-full bg-foreground/10 flex items-center justify-center text-[10px] font-bold text-foreground/60 shrink-0">
                                                {u.user_name.charAt(0).toUpperCase()}
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <div className="flex items-center justify-between mb-1">
                                                    <span className="text-xs font-medium text-foreground/80 truncate">{u.user_name}</span>
                                                    <span className={`text-[10px] font-bold ml-2 ${warn ? "text-red-400" : "text-foreground/50"}`}>
                                                        {u.utilization}%
                                                    </span>
                                                </div>
                                                <UtilBar pct={u.utilization} warn={warn} />
                                            </div>
                                            <span className="text-[10px] text-foreground/35 w-16 text-right shrink-0">
                                                {u.task_count} tasks
                                            </span>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                    </div>

                    {/* ── Tasks by Assignee + Bottlenecks ── */}
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

                        {/* Tasks by Assignee (removed in favor of DashboardCharts) */}

                        {/* Bottlenecks / Blocked */}
                        <div className="rounded-2xl border border-foreground/10 bg-background p-5">
                            <div className="flex items-center gap-2 mb-4">
                                <Shield size={16} className="text-red-400" />
                                <h2 className="text-sm font-bold text-foreground">Blocked / Bottlenecks</h2>
                                <span className="text-[10px] font-bold bg-red-500/10 text-red-400 px-2 py-0.5 rounded-full">
                                    {d.team_tasks_blocked} blocked
                                </span>
                            </div>
                            {!d.bottlenecks.length ? (
                                <div className="flex flex-col items-center justify-center py-6 text-center">
                                    <div className="w-10 h-10 rounded-full bg-emerald-500/10 flex items-center justify-center mb-2">
                                        <Activity size={18} className="text-emerald-400" />
                                    </div>
                                    <p className="text-xs text-foreground/40">No bottlenecks detected 🎉</p>
                                </div>
                            ) : (
                                <div className="space-y-2">
                                    {d.bottlenecks.slice(0, 5).map((b, i) => {
                                        const sev = b.severity === "high" ? "border-red-500/30 bg-red-500/5 text-red-400"
                                            : "border-amber-500/30 bg-amber-500/5 text-amber-400";
                                        return (
                                            <div key={i} className={`p-3 rounded-xl border text-xs ${sev}`}>
                                                <p className="font-semibold">{b.related_name || b.type}</p>
                                                <p className="mt-0.5 opacity-80">{b.message}</p>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>
                    </div>
                    
                    {/* ── Advanced Charts ── */}
                    <DashboardCharts 
                        workloadByStatus={d.workload_by_status || {}}
                        tasksByAssignee={d.tasks_by_assignee || []}
                        tasksCompletedThisWeek={d.tasks_completed_this_week || []}
                        tasksDueThisWeekOrOverdue={d.tasks_due_this_week_or_overdue || []}
                    />

                </div>
            ) : null}
        </div>
    );
}
