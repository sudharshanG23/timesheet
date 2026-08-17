"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
    CalendarDays,
    Edit2,
    Eye,
    FolderKanban,
    Loader2,
    MoreVertical,
    Save,
    Search,
    Trash2,
    UserRound,
    X,
} from "lucide-react";
import DateFilterDropdown, { type DateRange } from "@/components/DateFilterDropdown";
import { HowItWorks } from "@/components/ui/HowItWorks";
import { DashboardCharts } from "@/components/DashboardCharts";
import {
    buildTaskPayload,
    createEmptyTaskForm,
    loadTaskAuxiliary,
    TaskCreateModal,
    TASK_FIELDS,
    type TaskForm,
} from "@/features/tasks/components/TaskCrudShared";
import { TaskDetailView } from "@/features/tasks/components/TaskDetailView";
import { isAuthenticated } from "@/lib/auth";
import { showError, showSuccess } from "@/lib/toast";
import { apiDelete, apiGet, apiPut } from "@/services/api";
import {
    getPersonalDashboard,
    type DashboardTaskItem,
    type DateFilter,
    type PersonalDashboard,
} from "@/services/dashboard";
import { useProject } from "@/contexts/ProjectContext";
import { getCurrentUser } from "@/services/users";
import { canonicalRole, ROLE_LABELS } from "@/lib/rolePolicy";
import type { Task, User } from "@/types/api";

function parseProjectId(value: string | null): number | undefined {
    if (!value) return undefined;
    const parsed = Number(value);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
}

function formatDate(iso?: string | null): string {
    if (!iso) return "No due date";
    try {
        return new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
    } catch {
        return iso;
    }
}

function statusFallbackColor(status?: string | null): string {
    const key = (status || "").toLowerCase().replace(/\s+/g, "_");
    const m: Record<string, string> = {
        in_progress: "#3b82f6",
        completed: "#22c55e",
        review: "#8b5cf6",
        todo: "#64748b",
        blocked: "#ef4444",
        on_hold: "#f97316",
        pending: "#f59e0b",
        open: "#0ea5e9",
        done: "#22c55e",
    };
    return m[key] || "#64748b";
}

function assignmentLabel(status?: number | null): string {
    if (status === 1) return "Accepted";
    if (status === 2) return "Rejected";
    if (status === 3) return "Delegated";
    return "Pending";
}

function priorityLabel(priority?: number | null): string {
    if (priority === 1) return "Low";
    if (priority === 2) return "Medium";
    if (priority === 3) return "High";
    return "Priority";
}

function getThisMonthDefault(): DateFilter {
    const now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), 1);
    const end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
    const toLocalISO = (d: Date) => {
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, "0");
        const day = String(d.getDate()).padStart(2, "0");
        return `${y}-${m}-${day}`;
    };
    return { startDate: toLocalISO(start), endDate: toLocalISO(end) };
}

interface StatCardProps {
    label: string;
    value: number | string;
    color: string;
    href: string;
}

function StatCard({ label, value, color, href }: StatCardProps) {
    return (
        <Link
            href={href}
            className="relative flex min-h-[110px] cursor-pointer flex-col justify-between overflow-hidden rounded-xl p-5 transition hover:scale-[1.02] hover:shadow-lg"
            style={{ background: `linear-gradient(135deg, ${color}22 0%, ${color}08 100%)`, border: `1px solid ${color}30` }}
        >
            <span className="text-xs font-medium uppercase tracking-wider" style={{ color }}>{label}</span>
            <div className="mt-3 flex items-end justify-between">
                <span className="text-3xl font-bold text-foreground">{value}</span>
                <div className="flex h-9 w-9 items-center justify-center rounded-full" style={{ background: `${color}20` }}>
                    <svg className="h-4 w-4" style={{ color }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                    </svg>
                </div>
            </div>
        </Link>
    );
}

function Skeleton({ className }: { className?: string }) {
    return <div className={`animate-pulse rounded bg-foreground/10 ${className || ""}`} />;
}

function HomeSkeleton() {
    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <div>
                    <Skeleton className="h-8 w-48" />
                    <Skeleton className="mt-2 h-4 w-72" />
                </div>
                <div className="flex gap-3">
                    <Skeleton className="h-10 w-32 rounded-lg" />
                    <Skeleton className="h-10 w-28 rounded-lg" />
                </div>
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-[110px] rounded-xl" />)}
            </div>
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
                <Skeleton className="h-[520px] rounded-xl" />
                <Skeleton className="h-[520px] rounded-xl" />
            </div>
        </div>
    );
}

function TaskStatusBadge({ task }: { task: DashboardTaskItem }) {
    const color = task.status_color || statusFallbackColor(task.status_name);
    return (
        <span
            className="inline-flex max-w-full items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold"
            style={{ backgroundColor: `${color}18`, color, border: `1px solid ${color}35` }}
        >
            <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: color }} />
            <span className="truncate">{task.status_name || "Open"}</span>
        </span>
    );
}

function ActionMenu({
    onView,
    onEdit,
    onDelete,
    canManage,
}: {
    onView: () => void;
    onEdit: () => void;
    onDelete: () => void;
    canManage?: boolean;
}) {
    const [open, setOpen] = useState(false);
    const [position, setPosition] = useState({ top: 0, left: 0 });
    const wrapperRef = useRef<HTMLDivElement>(null);
    const buttonRef = useRef<HTMLButtonElement>(null);

    useEffect(() => {
        if (!open) return undefined;
        const close = (event: MouseEvent) => {
            if (wrapperRef.current && !wrapperRef.current.contains(event.target as Node)) setOpen(false);
        };
        const closeOnViewportChange = () => setOpen(false);
        document.addEventListener("mousedown", close);
        window.addEventListener("resize", closeOnViewportChange);
        window.addEventListener("scroll", closeOnViewportChange, true);
        return () => {
            document.removeEventListener("mousedown", close);
            window.removeEventListener("resize", closeOnViewportChange);
            window.removeEventListener("scroll", closeOnViewportChange, true);
        };
    }, [open]);

    const toggleMenu = (event: React.MouseEvent<HTMLButtonElement>) => {
        event.stopPropagation();
        if (!open && buttonRef.current) {
            const rect = buttonRef.current.getBoundingClientRect();
            const width = 176;
            setPosition({
                top: rect.bottom + 6,
                left: Math.max(12, Math.min(window.innerWidth - width - 12, rect.right - width)),
            });
        }
        setOpen((current) => !current);
    };

    const runAction = (event: React.MouseEvent<HTMLButtonElement>, action: () => void) => {
        event.stopPropagation();
        setOpen(false);
        action();
    };

    return (
        <div ref={wrapperRef} className="relative">
            <button
                ref={buttonRef}
                type="button"
                onClick={toggleMenu}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-foreground/45 transition hover:bg-foreground/[0.06] hover:text-foreground"
                aria-label="Task actions"
            >
                <MoreVertical size={16} />
            </button>
            {open ? (
                <div
                    className="fixed z-[90] w-44 rounded-lg border border-foreground/10 bg-background p-1 shadow-2xl"
                    style={{ top: position.top, left: position.left }}
                >
                    <button type="button" onClick={(e) => runAction(e, onView)} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]">
                        <Eye size={13} />
                        View
                    </button>
                    {canManage && (
                        <>
                            <button type="button" onClick={(e) => runAction(e, onEdit)} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]">
                                <Edit2 size={13} />
                                Edit
                            </button>
                            <button type="button" onClick={(e) => runAction(e, onDelete)} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-red-500 transition hover:bg-red-500/10">
                                <Trash2 size={13} />
                                Delete
                            </button>
                        </>
                    )}
                </div>
            ) : null}
        </div>
    );
}

function TaskCard({
    task,
    variant,
    onOpen,
    onEdit,
    onDelete,
    canManage,
}: {
    task: DashboardTaskItem;
    variant: "current" | "pending";
    onOpen: () => void;
    onEdit: () => void;
    onDelete: () => void;
    canManage?: boolean;
}) {
    const accent = variant === "pending" ? "border-amber-500/25 bg-amber-500/[0.04]" : "border-blue-500/15 bg-blue-500/[0.025]";
    return (
        <article
            onClick={onOpen}
            className={`group flex min-h-[154px] cursor-pointer flex-col rounded-xl border p-4 transition hover:-translate-y-0.5 hover:shadow-lg ${accent}`}
        >
            <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                        <TaskStatusBadge task={task} />
                        {variant === "pending" ? (
                            <span className="inline-flex items-center rounded-full border border-amber-500/25 bg-amber-500/10 px-2.5 py-1 text-xs font-semibold text-amber-500">
                                {task.assignee_name ? assignmentLabel(task.assignment_status) : "Unassigned"}
                            </span>
                        ) : null}
                    </div>
                    <h3 className="truncate text-sm font-bold text-foreground">{task.name}</h3>
                </div>
                <ActionMenu onView={onOpen} onEdit={onEdit} onDelete={onDelete} canManage={canManage} />
            </div>

            <p className="mt-2 min-h-[40px] text-sm leading-5 text-foreground/55 line-clamp-2">
                {task.description?.trim() || "No description added yet."}
            </p>

            <div className="mt-auto grid grid-cols-1 gap-2 pt-4 text-xs text-foreground/55 sm:grid-cols-2">
                <span className="flex min-w-0 items-center gap-1.5">
                    <FolderKanban size={13} className="shrink-0 text-foreground/35" />
                    <span className="truncate">{task.project_name || "No project"}</span>
                </span>
                <span className="flex min-w-0 items-center gap-1.5">
                    <UserRound size={13} className="shrink-0 text-foreground/35" />
                    <span className="truncate">{task.assignee_name || "Unassigned"}</span>
                </span>
                <span className="flex min-w-0 items-center gap-1.5">
                    <CalendarDays size={13} className="shrink-0 text-foreground/35" />
                    <span className="truncate">{formatDate(task.due_date)}</span>
                </span>
                <span className="truncate text-foreground/40">{priorityLabel(task.priority)}</span>
            </div>
        </article>
    );
}

function TaskPanel({
    title,
    subtitle,
    count,
    tasks,
    variant,
    loading,
    onOpenTask,
    onEditTask,
    onDeleteTask,
    canManage,
}: {
    title: string;
    subtitle: string;
    count: number;
    tasks: DashboardTaskItem[];
    variant: "current" | "pending";
    loading: boolean;
    onOpenTask: (task: DashboardTaskItem) => void;
    onEditTask: (task: DashboardTaskItem) => void;
    onDeleteTask: (task: DashboardTaskItem) => void;
    canManage?: boolean;
}) {
    const emptyCopy = variant === "pending"
        ? "No pending or unassigned tasks match this view."
        : "No ongoing tasks match this view.";

    return (
        <section className="flex h-[560px] min-h-[420px] flex-col rounded-xl border border-foreground/10 bg-foreground/[0.025]">
            <div className="flex items-start justify-between gap-3 border-b border-foreground/8 px-5 py-4">
                <div className="min-w-0">
                    <h2 className="text-base font-bold text-foreground">{title}</h2>
                    <p className="mt-1 text-xs text-foreground/45">{subtitle}</p>
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-bold ${variant === "pending" ? "bg-amber-500/10 text-amber-500" : "bg-blue-500/10 text-blue-500"}`}>
                    {loading ? "..." : count}
                </span>
            </div>

            <div className="flex-1 overflow-y-auto p-4">
                {loading ? (
                    <div className="flex h-full items-center justify-center text-sm text-foreground/45">
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Loading tasks
                    </div>
                ) : tasks.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed border-foreground/10 px-6 text-center">
                        <p className="text-sm font-semibold text-foreground/75">{emptyCopy}</p>
                        <p className="mt-1 max-w-sm text-xs text-foreground/45">Try changing the project, date range, or search text.</p>
                    </div>
                ) : (
                    <div className="grid grid-cols-1 gap-3 2xl:grid-cols-2">
                        {tasks.map((task) => (
                            <TaskCard
                                key={`${variant}-${task.id}`}
                                task={task}
                                variant={variant}
                                onOpen={() => onOpenTask(task)}
                                onEdit={() => onEditTask(task)}
                                onDelete={() => onDeleteTask(task)}
                                canManage={canManage}
                            />
                        ))}
                    </div>
                )}
            </div>
        </section>
    );
}

function TaskEditModal({
    task,
    onClose,
    onSaved,
}: {
    task: DashboardTaskItem;
    onClose: () => void;
    onSaved: () => void;
}) {
    const [form, setForm] = useState<TaskForm>(() => createEmptyTaskForm());
    const [auxiliary, setAuxiliary] = useState<Record<string, unknown>>({});
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError(null);
        Promise.all([
            apiGet<Task>(`/api/tasks/${task.id}`),
            loadTaskAuxiliary(),
        ])
            .then(([loadedTask, loadedAuxiliary]) => {
                if (cancelled) return;
                setAuxiliary(loadedAuxiliary);
                setForm(createEmptyTaskForm({
                    project_id: String(loadedTask.project_id ?? ""),
                    milestone_id: String(loadedTask.milestone_id ?? ""),
                    sprint_id: String(loadedTask.sprint_id ?? ""),
                    epic_id: String(loadedTask.epic_id ?? ""),
                    status_id: String(loadedTask.status_id ?? ""),
                    name: loadedTask.name ?? "",
                    description: loadedTask.description ?? "",
                    assigned_to: String(loadedTask.assigned_to ?? ""),
                    estimated_hours: String(loadedTask.estimated_hours ?? ""),
                    priority: String(loadedTask.priority ?? ""),
                    start_date: loadedTask.start_date ?? "",
                    due_date: loadedTask.due_date ?? "",
                }));
            })
            .catch((err) => {
                if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load task");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, [task.id]);

    const submit = async (event: React.FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        if (!form.name.trim() || !form.project_id) {
            setError("Task name and project are required.");
            return;
        }
        if (form.start_date && form.due_date && form.start_date > form.due_date) {
            setError("Due date cannot be before start date.");
            return;
        }
        setSaving(true);
        setError(null);
        try {
            await apiPut(`/api/tasks/${task.id}`, buildTaskPayload(form));
            showSuccess("Task updated");
            onSaved();
            onClose();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to update task");
        } finally {
            setSaving(false);
        }
    };

    return (
        <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm" onClick={() => !saving && onClose()}>
            <div className="max-h-[90vh] w-full max-w-[680px] overflow-y-auto rounded-2xl border border-foreground/10 bg-background shadow-2xl" onClick={(event) => event.stopPropagation()}>
                <div className="flex items-start justify-between border-b border-foreground/10 px-6 pb-4 pt-5">
                    <div className="min-w-0">
                        <h2 className="text-base font-bold text-foreground">Edit Task</h2>
                        <p className="mt-0.5 truncate text-xs text-foreground/50">{task.name}</p>
                    </div>
                    <button type="button" onClick={onClose} disabled={saving} className="rounded-lg p-1 text-foreground/40 transition hover:bg-foreground/5 hover:text-foreground/75 disabled:opacity-50">
                        <X size={16} />
                    </button>
                </div>

                <form className="space-y-4 px-6 py-5" onSubmit={submit}>
                    {error ? <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</div> : null}
                    {loading ? (
                        <div className="flex items-center rounded-xl border border-foreground/10 bg-background px-4 py-3 text-sm text-foreground/50">
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            Loading task form
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            {TASK_FIELDS.map((field) => {
                                const options = field.getOptions ? field.getOptions(form, auxiliary) : field.options ?? [];
                                const value = form[field.name];
                                const isFullWidth = field.type === "textarea";
                                const inputClasses = "w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40";

                                return (
                                    <label key={field.name} className={isFullWidth ? "sm:col-span-2" : undefined}>
                                        <span className="mb-1.5 block text-xs font-medium text-foreground/70">{field.label}</span>
                                        {field.type === "textarea" ? (
                                            <textarea
                                                value={String(value ?? "")}
                                                onChange={(event) => setForm((current) => ({ ...current, [field.name]: event.target.value }))}
                                                rows={field.rows ?? 4}
                                                placeholder={field.placeholder || undefined}
                                                className={`${inputClasses} min-h-[110px] resize-y`}
                                            />
                                        ) : field.type === "select" ? (
                                            <select
                                                value={String(value ?? "")}
                                                onChange={(event) => {
                                                    const nextValue = event.target.value;
                                                    setForm((current) => {
                                                        const next = { ...current, [field.name]: nextValue };
                                                        for (const dependent of field.resetFieldsOnChange ?? []) next[dependent] = "";
                                                        return next;
                                                    });
                                                }}
                                                className={inputClasses}
                                            >
                                                <option value="">Select {field.label}</option>
                                                {options.map((option) => (
                                                    <option key={`${field.name}-${option.value}`} value={String(option.value)}>
                                                        {option.label}
                                                    </option>
                                                ))}
                                            </select>
                                        ) : (
                                            <input
                                                type={field.type}
                                                value={String(value ?? "")}
                                                onChange={(event) => setForm((current) => ({ ...current, [field.name]: event.target.value }))}
                                                placeholder={field.placeholder || undefined}
                                                step={field.step}
                                                className={inputClasses}
                                            />
                                        )}
                                    </label>
                                );
                            })}
                        </div>
                    )}

                    <div className="flex items-center justify-end gap-2 pt-1">
                        <button type="button" onClick={onClose} disabled={saving} className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05] disabled:opacity-50">
                            Cancel
                        </button>
                        <button type="submit" disabled={saving || loading} className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60">
                            <Save size={12} />
                            {saving ? "Saving..." : "Save Changes"}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}

function HomePageContent() {
    const router = useRouter();
    const searchParams = useSearchParams();
    const { activeProjectId, setActiveProjectId, projectRole, isLoadingRole } = useProject();
    const queryProjectId = parseProjectId(searchParams.get("project_id"));
    const [data, setData] = useState<PersonalDashboard | null>(null);
    const [initialLoading, setInitialLoading] = useState(true);
    const [refetching, setRefetching] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [showAddTask, setShowAddTask] = useState(false);
    const [dateFilter, setDateFilter] = useState<DateFilter>(() => {
        const base = getThisMonthDefault();
        return queryProjectId ? { ...base, project_id: queryProjectId } : base;
    });
    const [searchQuery, setSearchQuery] = useState("");
    const [debouncedSearch, setDebouncedSearch] = useState("");
    const [user, setUser] = useState<User | null>(null);
    const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
    const [editingTask, setEditingTask] = useState<DashboardTaskItem | null>(null);

    // Tracks the latest request id so stale responses are ignored.
    const requestIdRef = useRef(0);
    // Prevents the debouncedSearch effect from firing a duplicate fetch on mount.
    const didMountRef = useRef(false);
    // Refs so the project-sync effect can read the latest values without
    // including them as dependencies (which would cause re-runs on every
    // search keystroke / filter change).
    const dateFilterRef = useRef(dateFilter);
    const debouncedSearchRef = useRef(debouncedSearch);
    useEffect(() => { dateFilterRef.current = dateFilter; });
    useEffect(() => { debouncedSearchRef.current = debouncedSearch; });

    useEffect(() => {
        // Wait for project role to finish loading before making routing decision
        if (isLoadingRole) return;

        getCurrentUser().then((u) => {
            if (u) {
                const globalRole = canonicalRole(u.role_name, u.role_slug, u.is_admin);

                if (activeProjectId && projectRole) {
                    // ── Project selected: route based on PROJECT role ──────────
                    const scopedRole = canonicalRole(
                        projectRole.role_name,
                        projectRole.role_slug,
                        projectRole.is_admin,
                    );
                    if (scopedRole === "system-admin") {
                        router.replace("/dashboards/executive");
                        return;
                    } else if (scopedRole === "project-manager") {
                        router.replace(`/dashboards/manager?project_id=${activeProjectId}`);
                        return;
                    }
                    // scopedRole === "employee" / "project-user" → stay on home
                } else {
                    // ── No project selected: route based on GLOBAL role ────────
                    if (globalRole === "system-admin") {
                        router.replace("/dashboards/executive");
                        return;
                    } else if (globalRole === "project-manager") {
                        router.replace("/dashboards/manager");
                        return;
                    }
                    // globalRole === "employee" → stay on home
                }
            }
            // Employee / project-user: stay on /home and load normal dashboard
            setUser(u);
        }).catch(() => setUser(null));
    }, [router, activeProjectId, projectRole, isLoadingRole]);

    const canAddTask = user?.is_admin === 1 || 
        user?.role_name?.toLowerCase().includes("admin") || 
        user?.role_name?.toLowerCase().includes("manager");

    useEffect(() => {
        const timer = setTimeout(() => setDebouncedSearch(searchQuery), 350);
        return () => clearTimeout(timer);
    }, [searchQuery]);

    const fetchDashboard = useCallback((filter?: DateFilter, searchStr?: string, isInitial = false) => {
        if (!isAuthenticated()) {
            router.push("/login?redirect=/home");
            return;
        }

        const currentId = ++requestIdRef.current;
        const effectiveFilter = { ...filter };
        if (searchStr) effectiveFilter.search = searchStr;

        if (isInitial) setInitialLoading(true);
        else setRefetching(true);

        getPersonalDashboard(effectiveFilter)
            .then((d) => {
                if (currentId !== requestIdRef.current) return; // discard stale response
                setData(d);
                setInitialLoading(false);
                setRefetching(false);
            })
            .catch((err) => {
                if (currentId !== requestIdRef.current) return; // discard stale error
                console.error("Dashboard fetch error:", err);
                if (err?.status === 401 || err?.message?.includes("Not authenticated")) {
                    router.push("/login?redirect=/home");
                    return;
                }
                setError("Failed to load dashboard data");
                setInitialLoading(false);
                setRefetching(false);
            });
    }, [router]);

    useEffect(() => {
        // Don't load dashboard data while project role is being determined
        if (isLoadingRole) return;
        const nextProjectId = queryProjectId ?? activeProjectId ?? undefined;
        if (queryProjectId !== undefined && activeProjectId !== queryProjectId) {
            setActiveProjectId(queryProjectId);
        }
        if ((dateFilterRef.current.project_id ?? undefined) === nextProjectId) {
            // Project didn't change but role finished loading — still fetch for employees
            fetchDashboard({ ...dateFilterRef.current, project_id: nextProjectId }, debouncedSearchRef.current);
            return;
        }
        const filter = { ...dateFilterRef.current, project_id: nextProjectId };
        setDateFilter(filter);
        fetchDashboard(filter, debouncedSearchRef.current);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [activeProjectId, queryProjectId, isLoadingRole]);

    const refreshDashboard = useCallback(() => {
        fetchDashboard(dateFilter, debouncedSearch);
    }, [dateFilter, debouncedSearch, fetchDashboard]);

    const handleFilterChange = useCallback((range: DateRange) => {
        const filter: DateFilter = { ...dateFilter, startDate: range.startDate, endDate: range.endDate };
        setDateFilter(filter);
        fetchDashboard(filter, debouncedSearch);
    }, [dateFilter, debouncedSearch, fetchDashboard]);

    const handleDeleteTask = async (task: DashboardTaskItem) => {
        if (!confirm(`Delete "${task.name}"? This cannot be undone.`)) return;
        try {
            await apiDelete(`/api/tasks/${task.id}`);
            showSuccess("Task deleted");
            refreshDashboard();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete task");
        }
    };

    // Refetch when debounced search changes, but skip the very first render
    // (the mount effect below handles the initial load).
    useEffect(() => {
        if (!didMountRef.current) return;
        fetchDashboard(dateFilter, debouncedSearch);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [debouncedSearch]);

    // Initial load on mount.
    useEffect(() => {
        didMountRef.current = true;
        fetchDashboard(dateFilter, debouncedSearch, true);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    if (initialLoading) return <HomeSkeleton />;

    if (error) {
        return (
            <div className="flex min-h-[60vh] items-center justify-center">
                <div className="text-center">
                    <p className="text-sm text-foreground/60">{error}</p>
                    <button onClick={() => window.location.reload()} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm text-white transition hover:bg-blue-500">
                        Retry
                    </button>
                </div>
            </div>
        );
    }

    const dashboard = data!;

    const buildHref = (base: string, extra?: string) => {
        const params = new URLSearchParams();
        if (dateFilter.startDate) params.set("start_date", dateFilter.startDate);
        if (dateFilter.endDate) params.set("end_date", dateFilter.endDate);
        if (dateFilter.project_id) params.set("project_id", String(dateFilter.project_id));
        if (extra) {
            const [key, val] = extra.split("=");
            params.set(key, val);
        }
        const qs = params.toString();
        return qs ? `${base}?${qs}` : base;
    };

    return (
        <div className="mx-auto max-w-[1400px] space-y-6 pb-10">
            <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                    <div className="flex items-center gap-3">
                        <h1 className="text-2xl font-bold text-foreground">Welcome!</h1>
                        {user && (
                            <span className="inline-flex items-center rounded-full border border-blue-500/25 bg-blue-500/10 px-2.5 py-0.5 text-[10px] font-bold tracking-wider text-blue-500 uppercase">
                                {ROLE_LABELS[canonicalRole(user.role_name, user.role_slug, user.is_admin)]}
                            </span>
                        )}
                    </div>
                    <p className="mt-1 text-sm text-foreground/50">Here&apos;s what&apos;s happening with your work today.</p>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                    <DateFilterDropdown initialPreset="this_month" onFilterChange={handleFilterChange} />
                    {canAddTask && (
                        <button
                            onClick={() => setShowAddTask(true)}
                            className="inline-flex h-11 items-center gap-2 rounded-xl bg-blue-600 px-5 text-sm font-semibold text-white transition hover:bg-blue-500"
                        >
                            + Add Task
                        </button>
                    )}
                </div>
            </div>

            <HowItWorks
                pageKey="personal-dashboard"
                color="blue"
                description="Your dashboard highlights active work and assignments that still need a response."
                bullets={[
                    "Use the task search to find work by name, description, status, project, or assignee.",
                    "Current Tasks shows accepted active work; Pending Tasks shows work awaiting acceptance plus unassigned work when your role can see it.",
                    "Open a task for full details, or use the action menu to edit or delete it.",
                    "Use the project and date filters to narrow the full dashboard view."
                ]}
            />

            <div
                className={`grid grid-cols-1 gap-4 transition-opacity duration-300 sm:grid-cols-2 lg:grid-cols-4 ${refetching ? "pointer-events-none opacity-60" : "opacity-100"}`}
                aria-busy={refetching}
            >
                <StatCard label="My Tasks" value={dashboard.my_tasks_count ?? "0"} color="#3b82f6" href={buildHref("/tasks", "filter=my")} />
                <StatCard label="Due Tasks" value={dashboard.due_tasks_count ?? "0"} color="#6366f1" href={buildHref("/tasks", "filter=due")} />
                <StatCard label="Completed Tasks" value={dashboard.completed_tasks_count ?? "0"} color="#06b6d4" href={buildHref("/tasks", "filter=completed")} />
                <StatCard label="Overdue" value={dashboard.overdue_tasks_count ?? "0"} color="#ef4444" href={buildHref("/tasks", "filter=overdue")} />
            </div>

            <section className="rounded-xl border border-foreground/10 bg-background p-4">
                <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Task Focus</h2>
                        <p className="mt-1 text-xs text-foreground/45">Current and pending tasks in your allowed workspace.</p>
                    </div>
                    <div className="relative w-full lg:w-[420px]">
                        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-foreground/40" />
                        <input
                            type="text"
                            placeholder="Search tasks, descriptions, status, project, assignee..."
                            value={searchQuery}
                            onChange={(event) => setSearchQuery(event.target.value)}
                            className="w-full rounded-lg border border-foreground/15 bg-background/70 py-2 pl-9 pr-4 text-sm text-foreground placeholder-foreground/40 transition-colors focus:outline-none focus:ring-1 focus:ring-blue-500/50"
                        />
                    </div>
                </div>

                <div className={`grid grid-cols-1 gap-5 transition-opacity duration-300 xl:grid-cols-2 ${refetching ? "opacity-60" : "opacity-100"}`}>
                    <TaskPanel
                        title="Current Tasks"
                        subtitle="Accepted active work already in motion"
                        count={dashboard.ongoing_tasks_count ?? 0}
                        tasks={dashboard.ongoing_tasks ?? []}
                        variant="current"
                        loading={refetching}
                        onOpenTask={(task) => setSelectedTaskId(Number(task.id))}
                        onEditTask={setEditingTask}
                        onDeleteTask={handleDeleteTask}
                        canManage={canAddTask}
                    />
                    <TaskPanel
                        title="Pending Tasks"
                        subtitle="Needs acceptance or assignment"
                        count={dashboard.pending_tasks_count ?? 0}
                        tasks={dashboard.pending_tasks ?? []}
                        variant="pending"
                        loading={refetching}
                        onOpenTask={(task) => setSelectedTaskId(Number(task.id))}
                        onEditTask={setEditingTask}
                        onDeleteTask={handleDeleteTask}
                        canManage={canAddTask}
                    />
                </div>
            </section>

            {dashboard && (
                <DashboardCharts
                    workloadByStatus={dashboard.tasks_by_status || {}}
                    tasksByAssignee={dashboard.tasks_by_assignee || []}
                    tasksCompletedThisWeek={dashboard.completed_this_week_tasks?.map(t => ({ id: t.id, name: t.name, project_name: t.project_name || "", assignee_name: t.assignee_name || "" })) || []}
                    tasksDueThisWeekOrOverdue={dashboard.upcoming_deadlines?.map(t => ({ 
                        id: t.task_id, 
                        name: t.task_name, 
                        project_name: t.project_name || "", 
                        assignee_name: "Me", 
                        due_date: t.due_date, 
                        is_overdue: new Date(t.due_date) < new Date() 
                    })) || []}
                />
            )}

            <TaskCreateModal
                isOpen={showAddTask}
                onClose={() => setShowAddTask(false)}
                onCreated={() => refreshDashboard()}
                initialValues={dateFilter.project_id ? { project_id: String(dateFilter.project_id) } : null}
            />

            {selectedTaskId !== null ? (
                <TaskDetailView
                    taskId={selectedTaskId}
                    onClose={() => setSelectedTaskId(null)}
                    onTaskUpdated={refreshDashboard}
                />
            ) : null}

            {editingTask ? (
                <TaskEditModal
                    task={editingTask}
                    onClose={() => setEditingTask(null)}
                    onSaved={refreshDashboard}
                />
            ) : null}
        </div>
    );
}

export default function HomePage() {
    return (
        <Suspense fallback={<HomeSkeleton />}>
            <HomePageContent />
        </Suspense>
    );
}
