"use client";

import { ReactNode, useCallback, useEffect, useState } from "react";
import { Save, X } from "lucide-react";
import {
    CrudModulePage,
    type CrudColumnConfig,
    type CrudFieldConfig,
    type CrudSortOption,
    type ListParams,
    type PaginatedResult,
} from "@/components/timesheet/CrudModulePage";
import { PRIORITY_OPTIONS } from "@/components/timesheet/lookups";
import { FieldError } from "@/components/ui/FieldError";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { Epic, Milestone, Project, Sprint, Task, TaskStatusBoard, User } from "@/types/api";
import { TaskDetailView } from "./TaskDetailView";
import { markMetricsChanged } from "@/services/metricRevision";

const API = "/api/tasks";
const TASK_REQUEST_TIMEOUT = 90000;

export type TaskCrudScope = "all" | "my";

export type TaskDateFilter = {
    startDate: string;
    endDate: string;
};

export type TaskForm = {
    project_id: string;
    milestone_id: string;
    sprint_id: string;
    epic_id: string;
    status_id: string;
    name: string;
    description: string;
    assigned_to: string;
    estimated_hours: string;
    priority: string;
    start_date: string;
    due_date: string;
};

export interface TaskCreateModalProps {
    isOpen: boolean;
    onClose: () => void;
    onCreated?: (task: Task) => void;
    initialValues?: Partial<TaskForm> | null;
}

function asItems<T>(auxiliary: Record<string, unknown>, key: string): T[] {
    return Array.isArray(auxiliary[key]) ? (auxiliary[key] as T[]) : [];
}

function isMissingRequiredFieldValue(value: unknown): boolean {
    if (value === undefined || value === null) return true;
    if (typeof value === "string") return value.trim() === "";
    return false;
}

export function createEmptyTaskForm(initialValues?: Partial<TaskForm> | null): TaskForm {
    return {
        project_id: "",
        milestone_id: "",
        sprint_id: "",
        epic_id: "",
        status_id: "",
        name: "",
        description: "",
        assigned_to: "",
        estimated_hours: "",
        priority: "",
        start_date: "",
        due_date: "",
        ...(initialValues ?? {}),
    };
}

export const TASK_SORT_OPTIONS: CrudSortOption[] = [
    { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
    { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
    { label: "Priority (High First)", sort_by: "priority", sort_order: "desc" },
    { label: "Due Date (Soonest)", sort_by: "due_date", sort_order: "asc" },
    { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
];

export const TASK_FIELDS: CrudFieldConfig<TaskForm>[] = [
    {
        name: "project_id",
        label: "Project",
        type: "select",
        required: true,
        valueType: "number",
        getOptions: (_, aux) => asItems<Project>(aux, "projects").map((p) => ({ value: p.id, label: p.name })),
        resetFieldsOnChange: ["milestone_id", "epic_id"],
    },
    {
        name: "milestone_id",
        label: "Milestone",
        type: "select",
        valueType: "number",
        getOptions: (form, aux) => {
            const pid = Number(form.project_id);
            return asItems<Milestone>(aux, "milestones")
                .filter((m) => m.project_id === pid)
                .map((m) => ({ value: m.id, label: m.name }));
        },
    },
    {
        name: "sprint_id",
        label: "Sprint",
        type: "select",
        valueType: "number",
        getOptions: (_, aux) => asItems<Sprint>(aux, "sprints").map((s) => ({ value: s.id, label: s.name })),
    },
    {
        name: "epic_id",
        label: "Epic",
        type: "select",
        getOptions: (form, aux) => {
            const pid = Number(form.project_id);
            return asItems<Epic>(aux, "epics")
                .filter((e) => e.project_id === pid)
                .map((e) => ({ value: e.id, label: e.name }));
        },
    },
    {
        name: "status_id",
        label: "Task Status",
        type: "select",
        placeholder: "",
        valueType: "number",
        getOptions: (_, aux) => asItems<TaskStatusBoard>(aux, "taskStatuses").map((ts) => ({ value: ts.id, label: ts.name })),
    },
    { name: "name", label: "Name", type: "text", required: true, placeholder: "Task name" },
    { name: "description", label: "Description", type: "textarea", placeholder: "Task description...", rows: 3 },
    {
        name: "assigned_to",
        label: "Assigned To",
        type: "select",
        valueType: "number",
        getOptions: (_, aux) => asItems<User>(aux, "users").map((u) => ({ value: u.id, label: u.name })),
    },
    {
        name: "priority",
        label: "Priority",
        type: "select",
        options: PRIORITY_OPTIONS,
        valueType: "number",
    },
    { name: "estimated_hours", label: "Estimated Hours", type: "number", placeholder: "0.0", step: "0.5" },
    { name: "start_date", label: "Start Date", type: "date" },
    { name: "due_date", label: "Due Date", type: "date" },
];

export async function loadTaskAuxiliary(): Promise<Record<string, unknown>> {
    const [projects, milestones, sprints, epics, taskStatuses, users] = await Promise.all([
        apiGet<PaginatedResult<Project>>("/api/projects", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
        apiGet<PaginatedResult<Milestone>>("/api/milestones", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
        apiGet<PaginatedResult<Sprint>>("/api/sprints", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
        apiGet<PaginatedResult<Epic>>("/api/epics", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
        apiGet<PaginatedResult<TaskStatusBoard>>("/api/task-statuses", { page: 1, page_size: 500, sort_by: "sequence", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
        apiGet<PaginatedResult<User>>("/api/users", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }, { timeout: TASK_REQUEST_TIMEOUT }),
    ]);
    return {
        projects: projects.items,
        milestones: milestones.items,
        sprints: sprints.items,
        epics: epics.items,
        taskStatuses: taskStatuses.items,
        users: users.items,
    };
}

export function buildTaskPayload(form: TaskForm): TaskForm {
    const payload: Record<string, unknown> = {};

    for (const field of TASK_FIELDS) {
        const rawValue = form[field.name];

        if (rawValue === "" || rawValue === undefined) {
            payload[field.name] = field.required ? "" : null;
            continue;
        }

        if (field.valueType === "number" || field.type === "number") {
            payload[field.name] = Number(rawValue);
            continue;
        }

        payload[field.name] = rawValue;
    }

    return payload as TaskForm;
}

export function PriorityBadge(priority: number | null | undefined) {
    const map: Record<number, { label: string; cls: string }> = {
        1: { label: "Low", cls: "bg-blue-500/10 text-blue-400 border border-blue-500/20" },
        2: { label: "Medium", cls: "bg-amber-500/10 text-amber-400 border border-amber-500/20" },
        3: { label: "High", cls: "bg-red-500/10 text-red-400 border border-red-500/20" },
    };
    if (!priority) return <span className="text-foreground/30">--</span>;
    const p = map[priority];
    if (!p) return <span className="text-foreground/30">--</span>;
    return (
        <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${p.cls}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-current" />
            {p.label}
        </span>
    );
}

export function AssignmentBadge(status: number | null | undefined) {
    const map: Record<number, { label: string; cls: string }> = {
        0: { label: "Pending", cls: "bg-amber-500/10 text-amber-400 border border-amber-500/20" },
        1: { label: "Accepted", cls: "bg-green-500/10 text-green-400 border border-green-500/20" },
        2: { label: "Rejected", cls: "bg-red-500/10 text-red-400 border border-red-500/20" },
        3: { label: "Delegated", cls: "bg-blue-500/10 text-blue-400 border border-blue-500/20" },
    };
    const next = map[status ?? 0] ?? map[0];
    return (
        <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${next.cls}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-current" />
            {next.label}
        </span>
    );
}

export function getTaskColumns(onOpenTask: (taskId: number) => void): CrudColumnConfig<Task>[] {
    return [
        {
            label: "Name",
            render: (r) => (
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        onOpenTask(r.id);
                    }}
                    className="text-blue-400 hover:text-blue-300 hover:underline transition-colors text-left font-medium"
                >
                    {r.name}
                </button>
            ),
        },
        { label: "Project", render: (r) => r.project_name ?? "--" },
        { label: "Milestone", render: (r) => r.milestone_name ?? "--" },
        { label: "Assigned To", render: (r) => r.assignee_name ?? "--" },
        { label: "Sprint", render: (r) => r.sprint_name ?? "--" },
        { label: "Epic", render: (r) => r.epic_name ?? "--" },
        { label: "Assignment", render: (r) => AssignmentBadge(r.assignment_status) },
        {
            label: "Status",
            render: (r) => r.status_name ? (
                <span
                    className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium"
                    style={{
                        backgroundColor: r.status_color ? `${r.status_color}15` : undefined,
                        color: r.status_color || undefined,
                        border: r.status_color ? `1px solid ${r.status_color}30` : undefined,
                    }}
                >
                    <span
                        className="w-1.5 h-1.5 rounded-full"
                        style={{ backgroundColor: r.status_color || "#888" }}
                    />
                    {r.status_name}
                </span>
            ) : <span className="text-foreground/30">--</span>,
        },
        { label: "Priority", render: (r) => PriorityBadge(r.priority) },
        { label: "Due", render: (r) => r.due_date ?? "--" },
    ];
}

async function listTasks(scope: TaskCrudScope, params: ListParams, dateFilter?: TaskDateFilter): Promise<PaginatedResult<Task>> {
    return apiGet<PaginatedResult<Task>>(scope === "my" ? `${API}/my` : API, {
        page: params.page,
        page_size: params.page_size,
        sort_by: params.sort_by,
        sort_order: params.sort_order,
        ...(params.search ? { search: params.search } : {}),
        ...(scope === "my" && dateFilter?.startDate ? { start_date: dateFilter.startDate } : {}),
        ...(scope === "my" && dateFilter?.endDate ? { end_date: dateFilter.endDate } : {}),
    }, { timeout: TASK_REQUEST_TIMEOUT });
}

function handleFieldChange(
    field: CrudFieldConfig<TaskForm>,
    value: unknown,
    setForm: React.Dispatch<React.SetStateAction<TaskForm>>,
    setFieldErrors: React.Dispatch<React.SetStateAction<Record<string, string>>>,
    setError: React.Dispatch<React.SetStateAction<string | null>>,
) {
    setError(null);
    setForm((current) => {
        const next = { ...current, [field.name]: value } as TaskForm & Record<string, unknown>;
        for (const dependentField of field.resetFieldsOnChange ?? []) {
            next[dependentField] = "";
        }
        return next;
    });
    setFieldErrors((current) => {
        if (!current[field.name] && (field.resetFieldsOnChange ?? []).every((name) => !current[name])) return current;
        const next = { ...current };
        delete next[field.name];
        for (const dependentField of field.resetFieldsOnChange ?? []) {
            delete next[dependentField];
        }
        return next;
    });
}

function getSelectPlaceholder(field: CrudFieldConfig<TaskForm>) {
    if (typeof field.placeholder === 'string') return field.placeholder;
    if (field.placeholder === false || field.placeholder === null) return null;
    if (field.label.toLowerCase().includes("status")) return "";
    return `Select ${field.label}`;
}

export function TaskCreateModal({ isOpen, onClose, onCreated, initialValues }: TaskCreateModalProps) {
    const [form, setForm] = useState<TaskForm>(() => createEmptyTaskForm(initialValues));
    const [auxiliary, setAuxiliary] = useState<Record<string, unknown>>({});
    const [loadingAuxiliary, setLoadingAuxiliary] = useState(false);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

    useEffect(() => {
        if (!isOpen) return;
        setForm(createEmptyTaskForm(initialValues));
        setError(null);
        setFieldErrors({});
        setLoadingAuxiliary(true);
        loadTaskAuxiliary()
            .then(setAuxiliary)
            .catch((err) => setError(err instanceof Error ? err.message : "Failed to load task form data"))
            .finally(() => setLoadingAuxiliary(false));
    }, [initialValues, isOpen]);

    const closeModal = useCallback(() => {
        if (saving) return;
        onClose();
    }, [onClose, saving]);

    useEffect(() => {
        if (!isOpen) return undefined;
        const onEscape = (event: KeyboardEvent) => {
            if (event.key === "Escape") closeModal();
        };
        document.addEventListener("keydown", onEscape);
        return () => document.removeEventListener("keydown", onEscape);
    }, [closeModal, isOpen]);

    async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setError(null);
        const nextFieldErrors: Record<string, string> = {};

        for (const field of TASK_FIELDS) {
            if (field.required && isMissingRequiredFieldValue(form[field.name])) {
                nextFieldErrors[field.name] = `${field.label} is required.`;
            }
        }

        if (Object.keys(nextFieldErrors).length > 0) {
            setFieldErrors(nextFieldErrors);
            return;
        }

        setSaving(true);
        setFieldErrors({});
        try {
            const created = await apiPost<Task>(API, buildTaskPayload(form));
            markMetricsChanged("task-created");
            onCreated?.(created);
            onClose();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to create task");
        } finally {
            setSaving(false);
        }
    }

    if (!isOpen) return null;

    return (
        <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
            onClick={closeModal}
        >
            <div
                className="w-full max-w-[680px] max-h-[90vh] overflow-y-auto rounded-2xl border border-foreground/10 bg-background shadow-2xl"
                onClick={(event) => event.stopPropagation()}
            >
                <div className="flex items-start justify-between border-b border-foreground/10 px-6 pb-4 pt-5">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Add Task</h2>
                        <p className="mt-0.5 text-xs text-foreground/50">Create a new task for your organization.</p>
                    </div>
                    <button
                        type="button"
                        onClick={closeModal}
                        className="p-1 text-foreground/40 transition hover:text-foreground/75"
                    >
                        <X size={16} />
                    </button>
                </div>

                <form className="space-y-4 px-6 py-5" onSubmit={handleSubmit} noValidate>
                    {error ? (
                        <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                            {error}
                        </div>
                    ) : null}

                    {loadingAuxiliary ? (
                        <p className="rounded-xl border border-foreground/10 bg-background px-4 py-3 text-sm text-foreground/50">
                            Loading task form...
                        </p>
                    ) : null}

                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        {TASK_FIELDS.map((field) => {
                            const options = field.getOptions ? field.getOptions(form, auxiliary) : field.options ?? [];
                            const value = form[field.name];
                            const fieldError = fieldErrors[field.name];
                            const inputClasses =
                                `w-full rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none transition ${
                                    fieldError ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/40"
                                }`;
                            const isFullWidth = field.type === "textarea";

                            return (
                                <div key={field.name} className={isFullWidth ? "sm:col-span-2" : undefined}>
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        {field.label}
                                        {field.required ? <span className="ml-1 text-red-400">*</span> : null}
                                    </label>

                                    {field.type === "textarea" ? (
                                        <textarea
                                            value={String(value ?? "")}
                                            onChange={(event) => handleFieldChange(field, event.target.value, setForm, setFieldErrors, setError)}
                                            rows={field.rows ?? 4}
                                            placeholder={typeof field.placeholder === 'string' ? field.placeholder : undefined}
                                            className={`${inputClasses} min-h-[110px] resize-y`}
                                        />
                                    ) : field.type === "select" ? (
                                        <select
                                            value={String(value ?? "")}
                                            onChange={(event) => handleFieldChange(field, event.target.value, setForm, setFieldErrors, setError)}
                                            className={`${inputClasses} appearance-none`}
                                        >
                                            {getSelectPlaceholder(field) !== null ? (
                                                <option value="">{getSelectPlaceholder(field)}</option>
                                            ) : null}
                                            {options.map((option) => (
                                                <option key={`${field.name}-${option.value}`} value={String(option.value)}>
                                                    {option.label}
                                                </option>
                                            ))}
                                        </select>
                                    ) : field.type === "searchable" ? (
                                        <SearchableDropdown 
                                            value={String(value ?? "")}
                                            onChange={(v) => handleFieldChange(field, v, setForm, setFieldErrors, setError)}
                                            options={(options ?? []).map(o => ({ id: o.value, name: o.label }))}
                                            placeholder={typeof getSelectPlaceholder(field) === 'string' ? getSelectPlaceholder(field) as string : ''}
                                            error={fieldError}
                                            className="!space-y-0"
                                        />
                                    ) : (
                                        <input
                                            type={field.type}
                                            value={String(value ?? "")}
                                            onChange={(event) => handleFieldChange(field, event.target.value, setForm, setFieldErrors, setError)}
                                            placeholder={typeof field.placeholder === 'string' ? field.placeholder : undefined}
                                            step={field.step}
                                            className={inputClasses}
                                        />
                                    )}

                                    <FieldError message={fieldError} />
                                </div>
                            );
                        })}
                    </div>

                    <div className="flex items-center justify-end gap-2 pt-1">
                        <button
                            type="button"
                            onClick={closeModal}
                            className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                        >
                            Cancel
                        </button>
                        <button
                            type="submit"
                            disabled={saving || loadingAuxiliary}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                        >
                            <Save size={12} />
                            {saving ? "Saving..." : "Create Task"}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}

export function TaskCrudList({
    title,
    description,
    scope = "all",
    dateFilter,
    headerActions,
    canAddTask = true,
    canManageTasks = true,
}: {
    title: string;
    description?: string;
    scope?: TaskCrudScope;
    dateFilter?: TaskDateFilter;
    headerActions?: ReactNode;
    canAddTask?: boolean;
    canManageTasks?: boolean;
}) {
    const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
    const [refreshKey, setRefreshKey] = useState(0);

    const handleTaskUpdated = useCallback(() => {
        setRefreshKey((k) => k + 1);
    }, []);

    const listKey = `${scope}-${dateFilter?.startDate ?? ""}-${dateFilter?.endDate ?? ""}-${refreshKey}`;

    return (
        <>
            <CrudModulePage<Task, TaskForm>
                key={listKey}
                title={title}
                description={description}
                accent="blue"
                hideCreateButton={!canAddTask}
                defaultSortLabel="Name (A-Z)"
                sortOptions={TASK_SORT_OPTIONS}
                searchKeys={["name", "project_name", "assignee_name"]}
                columns={getTaskColumns(setSelectedTaskId)}
                fields={TASK_FIELDS}
                createEmptyForm={() => createEmptyTaskForm()}
                listItems={(p: ListParams) => listTasks(scope, p, dateFilter)}
                createItem={async (d) => {
                    const created = await apiPost(API, d);
                    markMetricsChanged("task-created");
                    return created;
                }}
                updateItem={async (id, d) => {
                    const updated = await apiPut(`${API}/${id}`, d);
                    markMetricsChanged("task-updated");
                    return updated;
                }}
                deleteItem={async (id) => {
                    await apiDelete(`${API}/${id}`);
                    markMetricsChanged("task-deleted");
                }}
                loadAuxiliary={loadTaskAuxiliary}
                headerActions={headerActions}
                onEdit={(task) => setSelectedTaskId(task.id)}
            />

            {selectedTaskId !== null && (
                <TaskDetailView
                    taskId={selectedTaskId}
                    onClose={() => setSelectedTaskId(null)}
                    onTaskUpdated={handleTaskUpdated}
                />
            )}
        </>
    );
}
