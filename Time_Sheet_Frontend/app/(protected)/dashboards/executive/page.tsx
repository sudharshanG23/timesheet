"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
    Loader2, RefreshCw, FolderOpen, TrendingUp,
    AlertTriangle, CheckCircle2, BarChart2, Activity,
    Users, Clock, DollarSign, FileText
} from "lucide-react";
import { ProjectDetailModal } from "@/components/DashboardPanels";
import { DashboardCharts } from "@/components/DashboardCharts";
import { HowItWorks } from "@/components/ui/HowItWorks";
import { apiGet } from "@/services/api";
import { subscribeToMetricChanges } from "@/services/metricRevision";

// ─── Types ─────────────────────────────────────────────────────────────────────

interface ProjectHealth {
    project_id: string; project_name: string; status: string;
    health_score: string; progress: number; total_tasks: number;
    completed_tasks: number; overdue_tasks: number;
    budget_utilization?: number | null;
}

interface DeliveryTrend {
    month: string; on_time: number; delayed: number; cancelled: number;
}

interface ResourceUtil {
    team_name: string; utilization_percentage: number;
    capacity_hours: number; allocated_hours: number;
}

interface ExecutiveDashboard {
    project_health: ProjectHealth[];
    delivery_trends: DeliveryTrend[];
    resource_utilization: ResourceUtil[];
    summary: {
        total_projects: number; healthy_projects: number;
        at_risk_projects: number; critical_projects: number; avg_completion: number;
        active_projects: number;
        total_users?: number;
        hours_this_month?: number;
        billable_hours?: number;
        pending_timesheets?: number;
    };
    workload_by_status?: Record<string, number>;
    status_colors?: Record<string, string>;
    tasks_by_assignee?: any[];
    tasks_completed_this_week?: any[];
    tasks_due_this_week_or_overdue?: any[];
}

// ─── Health badge ─────────────────────────────────────────────────────────────

const HEALTH: Record<string, { bg: string; border: string; text: string; dot: string }> = {
    healthy: { bg: "bg-green-500/5", border: "border-green-500/20", text: "text-green-400", dot: "bg-green-500" },
    at_risk: { bg: "bg-amber-500/5", border: "border-amber-500/20", text: "text-amber-400", dot: "bg-amber-500" },
    critical: { bg: "bg-red-500/5", border: "border-red-500/20", text: "text-red-400", dot: "bg-red-500" },
};

// ═══════════════════════════════════════════════════════════════════════════════
// Executive Dashboard Page
// ═══════════════════════════════════════════════════════════════════════════════

export default function ExecutiveDashboard() {
    const [data, setData] = useState<ExecutiveDashboard | null>(null);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState<"all" | "healthy" | "at_risk" | "critical">("all");
    const [projectModal, setProjectModal] = useState<string | null>(null);

    const fetchData = useCallback(async () => {
        setLoading(true);
        try {
            const r = await apiGet<ExecutiveDashboard>("/api/dashboard/executive");
            setData(r);
        } catch (e) { console.error(e); }
        finally { setLoading(false); }
    }, []);

    useEffect(() => { fetchData(); }, [fetchData]);
    useEffect(() => subscribeToMetricChanges(() => { void fetchData(); }), [fetchData]);

    const d = data;
    const s = d?.summary;
    const filtered = d?.project_health.filter(p => filter === "all" || p.health_score === filter) ?? [];

    const KPI_CARDS = s ? [
        { label: "Total Projects", value: s.total_projects, icon: FolderOpen, accent: "blue", href: "/projects" },
        { label: "Active Projects", value: s.active_projects, icon: Activity, accent: "green", href: "/projects?status=Active" },
        { label: "Total Users", value: s.total_users ?? 0, icon: Users, accent: "purple", href: "/employees" },
        { label: "Hours This Month", value: s.hours_this_month ?? 0, icon: Clock, accent: "amber", href: "/timesheet-entries" },
        { label: "Billable Hours", value: s.billable_hours ?? 0, icon: DollarSign, accent: "green", href: "/reports" },
        { label: "Pending Timesheets", value: s.pending_timesheets ?? 0, icon: FileText, accent: "amber", href: "/timesheet-entries" },
        { label: "Overdue Tasks", value: d?.project_health.reduce((acc, p) => acc + p.overdue_tasks, 0) || 0, icon: AlertTriangle, accent: "red", href: "/tasks?filter=overdue" },
    ] : [];

    return (
        <div className="space-y-6 bg-background text-foreground">
            {/* Header */}
            <div className="flex items-center justify-between flex-wrap gap-3">
                <div>
                    <div className="flex items-center gap-3">
                        <h1 className="text-2xl font-bold tracking-tight">Executive Dashboard</h1>
                        <span className="inline-flex items-center rounded-full border border-blue-500/25 bg-blue-500/10 px-2.5 py-0.5 text-[10px] font-bold tracking-wider text-blue-500 uppercase">
                            ORG ADMIN
                        </span>
                    </div>
                    <p className="text-xs text-foreground/40 mt-1" suppressHydrationWarning>Organization-wide view · {new Date().toLocaleTimeString()}</p>
                </div>
                <button onClick={fetchData} className="flex items-center gap-2 px-4 py-2 rounded-xl bg-background border border-foreground/10 text-foreground/60 hover:text-foreground/90 text-sm transition-colors">
                    <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
                </button>
            </div>


            {loading ? (
                <div className="flex items-center justify-center h-64">
                    <Loader2 size={32} className="animate-spin text-blue-400" />
                </div>
            ) : (
                <>
                    {/* KPI Cards */}
                    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                        {KPI_CARDS.map(({ label, value, icon: Icon, accent, href }) => {
                            const accents: Record<string, string> = {
                                blue: "bg-blue-500/10 text-blue-400 border-blue-500/20",
                                green: "bg-green-500/10 text-green-400 border-green-500/20",
                                amber: "bg-amber-500/10 text-amber-400 border-amber-500/20",
                                red: "bg-red-500/10 text-red-400 border-red-500/20",
                                purple: "bg-purple-500/10 text-purple-400 border-purple-500/20",
                            };
                            return (
                                <Link
                                    key={label}
                                    href={href}
                                    className="block p-5 rounded-2xl border border-foreground/10 bg-background hover:bg-foreground/[0.04] transition-all hover:scale-[1.02] active:scale-[0.98] hover:shadow-lg"
                                >
                                    <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-3 ${accents[accent]}`}>
                                        <Icon size={20} />
                                    </div>
                                    <p className="text-3xl font-bold text-foreground/90 mb-0.5">{value}</p>
                                    <p className="text-sm text-foreground/55 font-medium">{label}</p>
                                </Link>
                            );
                        })}
                    </div>

                    {d && (
                        <DashboardCharts
                            workloadByStatus={d.workload_by_status || {}}
                            tasksByAssignee={d.tasks_by_assignee || []}
                            tasksCompletedThisWeek={d.tasks_completed_this_week || []}
                            tasksDueThisWeekOrOverdue={d.tasks_due_this_week_or_overdue || []}
                        />
                    )}
                </>
            )}

            {/* Centered Project Modal */}
            {projectModal && (
                <ProjectDetailModal
                    projectId={projectModal}
                    onClose={() => setProjectModal(null)}
                />
            )}
        </div>
    );
}
