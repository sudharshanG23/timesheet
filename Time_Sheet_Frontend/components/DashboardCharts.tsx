"use client";

import { CheckCircle2 } from "lucide-react";
import {
    PieChart, Pie, Cell, Tooltip as RechartsTooltip, ResponsiveContainer,
    BarChart, Bar, XAxis, YAxis, CartesianGrid
} from "recharts";

interface DashboardChartsProps {
    workloadByStatus: Record<string, number>;
    tasksByAssignee: Array<{ assignee_name: string; total_tasks: number; open_tasks: number }>;
    tasksCompletedThisWeek: Array<{ id: string; name: string; project_name: string; assignee_name: string }>;
    tasksDueThisWeekOrOverdue?: Array<{ id: string; name: string; project_name: string; assignee_name: string; due_date: string; is_overdue: boolean }>;
    statusColors?: Record<string, string>;
}

const COLORS = ['#8b5cf6', '#ec4899', '#06b6d4', '#f59e0b', '#10b981', '#3b82f6'];

export function DashboardCharts({
    workloadByStatus,
    tasksByAssignee,
    tasksCompletedThisWeek,
    tasksDueThisWeekOrOverdue = [],
    statusColors = {}
}: DashboardChartsProps) {
    // 1. Workload by Status
    const statusEntries = Object.entries(workloadByStatus).filter(([_, v]) => v > 0);
    const totalStatusCount = statusEntries.reduce((sum, [_, v]) => sum + v, 0);

    const STATUS_COLORS: Record<string, string> = {
        todo: "#8b5cf6",
        in_progress: "#ec4899",
        review: "#06b6d4",
        done: "#10b981",
        completed: "#10b981",
        blocked: "#ef4444",
        cancelled: "#6b7280"
    };

    // 2. Format tasksByAssignee for PieChart
    const pieData = tasksByAssignee.map(t => ({
        name: t.assignee_name || "Unassigned",
        value: t.total_tasks
    }));

    // 3. Format tasksByAssignee for BarChart
    const barData = tasksByAssignee.map(t => {
        const name = t.assignee_name || "Unassigned";
        return {
            name: name.length > 10 ? name.substring(0, 10) + '...' : name,
            fullName: name,
            openTasks: t.open_tasks
        };
    });

    return (
        <div className="space-y-6 mt-6">
            {/* Workload by Status (Stacked Horizontal Bar) */}
            <div className="p-5 rounded-2xl border border-foreground/10 bg-background">
                <div className="flex justify-between items-center mb-6">
                    <h3 className="text-base font-bold text-foreground">Workload by Status</h3>
                    <span className="text-xs text-foreground/40" suppressHydrationWarning>
                        Refreshed {new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </span>
                </div>
                
                <div className="relative h-6 w-full rounded-full overflow-hidden flex bg-foreground/5">
                    {totalStatusCount > 0 ? statusEntries.map(([status, count]) => {
                        const width = `${(count / totalStatusCount) * 100}%`;
                        const color = statusColors[status.toLowerCase()] || STATUS_COLORS[status.toLowerCase()] || STATUS_COLORS.todo;
                        return (
                            <div
                                key={status}
                                style={{ width, backgroundColor: color }}
                                className="h-full group relative"
                                title={`${status.replace(/_/g, ' ').toUpperCase()}: ${count}`}
                            />
                        );
                    }) : (
                        <div className="w-full h-full flex items-center justify-center text-[10px] text-foreground/40">No data</div>
                    )}
                </div>
                
                <div className="flex flex-wrap items-center gap-6 mt-4">
                    {statusEntries.map(([status, count]) => (
                        <div key={status} className="flex items-center gap-2">
                            <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: statusColors[status.toLowerCase()] || STATUS_COLORS[status.toLowerCase()] || STATUS_COLORS.todo }} />
                            <span className="text-xs text-foreground/60 capitalize">{status.replace(/_/g, ' ')}: <span className="font-semibold text-foreground/80">{count}</span></span>
                        </div>
                    ))}
                </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {/* Total Tasks by Assignee (Donut) */}
                <div className="p-5 rounded-2xl border border-foreground/10 bg-background">
                    <h3 className="text-base font-bold text-foreground mb-4">Total Tasks by Assignee</h3>
                    <div className="h-[200px]">
                        {pieData.length > 0 ? (
                            <ResponsiveContainer width="100%" height="100%">
                                <PieChart>
                                    <Pie
                                        data={pieData}
                                        cx="50%"
                                        cy="50%"
                                        innerRadius={50}
                                        outerRadius={80}
                                        paddingAngle={2}
                                        dataKey="value"
                                        stroke="none"
                                    >
                                        {pieData.map((entry, index) => (
                                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                        ))}
                                    </Pie>
                                    <RechartsTooltip 
                                        contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                                    />
                                </PieChart>
                            </ResponsiveContainer>
                        ) : (
                            <div className="w-full h-full flex items-center justify-center text-sm text-foreground/40">No data</div>
                        )}
                    </div>
                    <div className="flex flex-wrap justify-center gap-4 mt-2">
                        {pieData.map((entry, index) => {
                            const total = pieData.reduce((sum, item) => sum + item.value, 0);
                            const percent = total > 0 ? Math.round((entry.value / total) * 100) : 0;
                            return (
                                <div key={entry.name} className="flex items-center gap-1.5 text-[11px] text-foreground/60">
                                    <div className="w-2 h-2 rounded-full" style={{ backgroundColor: COLORS[index % COLORS.length] }} />
                                    <span className="truncate max-w-[80px]">{entry.name}</span>
                                    <span className="font-semibold">{percent}%</span>
                                </div>
                            );
                        })}
                    </div>
                </div>

                {/* Open Tasks by Assignee (Bar Chart) */}
                <div className="p-5 rounded-2xl border border-foreground/10 bg-background">
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="text-base font-bold text-foreground">Open Tasks by Assignee</h3>
                    </div>
                    <div className="h-[240px]">
                        {barData.length > 0 ? (
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={barData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(156, 163, 175, 0.1)" />
                                    <XAxis 
                                        dataKey="name" 
                                        axisLine={false} 
                                        tickLine={false} 
                                        tick={{ fontSize: 10, fill: 'currentColor', opacity: 0.5 }} 
                                        dy={10}
                                    />
                                    <YAxis 
                                        axisLine={false} 
                                        tickLine={false} 
                                        tick={{ fontSize: 10, fill: 'currentColor', opacity: 0.5 }} 
                                        tickCount={4}
                                        allowDecimals={false}
                                    />
                                    <RechartsTooltip 
                                        cursor={{ fill: 'rgba(156, 163, 175, 0.05)' }}
                                        contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                                    />
                                    <Bar dataKey="openTasks" radius={[4, 4, 0, 0]} maxBarSize={40}>
                                        {barData.map((entry, index) => (
                                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                        ))}
                                    </Bar>
                                </BarChart>
                            </ResponsiveContainer>
                        ) : (
                            <div className="w-full h-full flex items-center justify-center text-sm text-foreground/40">No data</div>
                        )}
                    </div>
                </div>

                {/* Tasks Completed This Week (List) */}
                <div className="p-5 rounded-2xl border border-foreground/10 bg-background flex flex-col">
                    <h3 className="text-base font-bold text-foreground mb-4">Tasks Completed This Week</h3>
                    <div className="flex-1 overflow-y-auto pr-2 space-y-3">
                        {tasksCompletedThisWeek && tasksCompletedThisWeek.length > 0 ? (
                            tasksCompletedThisWeek.map(task => (
                                <div key={task.id} className="flex gap-3">
                                    <div className="mt-0.5">
                                        <CheckCircle2 size={14} className="text-green-500" />
                                    </div>
                                    <div className="min-w-0 flex-1">
                                        <p className="text-sm font-semibold text-foreground/80 truncate">{task.name}</p>
                                        <p className="text-xs text-foreground/40 truncate mt-0.5">
                                            {task.project_name ? `${task.project_name} - ` : ""}{task.assignee_name}
                                        </p>
                                    </div>
                                </div>
                            ))
                        ) : (
                            <div className="flex items-center justify-center h-full text-sm text-foreground/40">
                                No tasks completed this week
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Tasks Due This Week or Overdue */}
            <div className="p-5 rounded-2xl border border-foreground/10 bg-background">
                <div className="flex justify-between items-center mb-6">
                    <h3 className="text-base font-bold text-foreground">Tasks Due This Week or Overdue</h3>
                    <span className="text-xs text-foreground/40" suppressHydrationWarning>
                        Refreshed {new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </span>
                </div>
                <div className="flex flex-col items-center justify-center min-h-[120px]">
                    {tasksDueThisWeekOrOverdue && tasksDueThisWeekOrOverdue.length > 0 ? (
                        <div className="w-full space-y-3">
                            {tasksDueThisWeekOrOverdue.map(task => (
                                <div key={task.id} className="flex gap-3 border-b border-foreground/5 pb-3 last:border-0 last:pb-0">
                                    <div className="min-w-0 flex-1">
                                        <p className="text-sm font-semibold text-foreground/80 truncate">{task.name}</p>
                                        <p className="text-xs text-foreground/50 truncate mt-0.5">
                                            {task.project_name ? `${task.project_name} - ` : ""}{task.assignee_name}
                                        </p>
                                    </div>
                                    <div className="text-right whitespace-nowrap">
                                        <span className={`text-xs font-semibold px-2 py-1 rounded-full ${task.is_overdue ? 'bg-red-500/10 text-red-500' : 'bg-amber-500/10 text-amber-500'}`}>
                                            {task.is_overdue ? 'Overdue' : 'Due Soon'}
                                        </span>
                                        {task.due_date && <p className="text-[10px] text-foreground/40 mt-1">{new Date(task.due_date).toLocaleDateString()}</p>}
                                    </div>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="text-center text-foreground/40">
                            <CheckCircle2 size={24} className="mx-auto mb-2 opacity-50" />
                            <p className="text-sm">All tasks are on track — no overdue items</p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
