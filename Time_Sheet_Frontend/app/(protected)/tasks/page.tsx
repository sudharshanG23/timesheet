"use client";

import { useState, useCallback, useEffect, useRef, Suspense } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { PRIORITY_OPTIONS } from "@/components/timesheet/lookups";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import type { Epic, Milestone, Project, Sprint, Task, TaskStatusBoard, User } from "@/types/api";
import { TaskDetailView } from "@/features/tasks/components/TaskDetailView";
import AddTaskModal from "@/components/AddTaskModal";
import { ChevronDown, Download, Edit, FileText, Layers, MoreVertical, Paperclip, Plus, RefreshCw, Search, Trash2, X } from "lucide-react";
import { showSuccess, showError } from "@/lib/toast";
import { apiUpload } from "@/services/api";
import { useProject } from "@/contexts/ProjectContext";
import { FeatureDisabledBanner } from "@/components/FeatureDisabledBanner";
import { getCurrentUser } from "@/services/users";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { markMetricsChanged } from "@/services/metricRevision";

const API = "/api/tasks";
const TASK_REQUEST_TIMEOUT = 90000;

type TaskForm = {
    project_id: string;
    milestone_id: string;
    sprint_id: string;
    epic_id: string;
    status_id: string;
    name: string;
    description: string;
    assigned_to: string;
    reporting_to: string;
    estimated_hours: string;
    priority: string;
    start_date: string;
    due_date: string;
};

type TaskGrouping = "all" | "milestone" | "epic" | "sprint";
type ConcreteTaskGrouping = Exclude<TaskGrouping, "all">;

type TaskGroup = {
    key: string;
    label: string;
    group_type: ConcreteTaskGrouping;
    count: number;
    items: Task[];
};

type TaskGroupedResponse = {
    group_by: ConcreteTaskGrouping;
    total: number;
    groups: TaskGroup[];
};

type RenamableEntityType = "task" | ConcreteTaskGrouping;

type RenameTarget = {
    type: RenamableEntityType;
    id: number | string;
    name: string;
};

type CreateGroupTarget = {
    type: ConcreteTaskGrouping;
    projectId: string;
};

const GROUPING_OPTIONS: Array<{ value: TaskGrouping; label: string }> = [
    { value: "all", label: "All tasks" },
    { value: "milestone", label: "Milestones" },
    { value: "epic", label: "Epics" },
    { value: "sprint", label: "Sprints" },
];

const ENTITY_LABELS: Record<RenamableEntityType, string> = {
    task: "task",
    milestone: "milestone",
    epic: "epic",
    sprint: "sprint",
};

const ENTITY_ENDPOINTS: Record<RenamableEntityType, string> = {
    task: "/api/tasks",
    milestone: "/api/milestones",
    epic: "/api/epics",
    sprint: "/api/sprints",
};

const GROUPED_TASK_GRID_CLASS = "grid min-w-[980px] grid-cols-[40px_minmax(300px,2.2fr)_minmax(150px,1fr)_minmax(150px,1fr)_minmax(130px,0.95fr)_110px_120px_44px]";

function userCanManageTasks(user: User | null): boolean {
    const roleName = String(user?.role_name || user?.role || "").toLowerCase();
    return user?.is_admin === 1 || roleName.includes("admin") || roleName.includes("manager");
}

function asItems<T>(auxiliary: Record<string, unknown>, key: string): T[] {
    return Array.isArray(auxiliary[key]) ? (auxiliary[key] as T[]) : [];
}

function normalizeGrouping(value: string | null): TaskGrouping {
    return value === "milestone" || value === "epic" || value === "sprint" ? value : "all";
}

function parsePositiveInt(value: string | null): number | null {
    if (!value) return null;
    const parsed = Number.parseInt(value, 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

async function loadTaskAuxiliary(): Promise<Record<string, unknown>> {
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

const PRIORITY_BADGE = (priority: number | null | undefined) => {
    const map: Record<number, { label: string; cls: string }> = {
        1: { label: "Low", cls: "bg-blue-500/10 text-blue-400 border border-blue-500/20" },
        2: { label: "Medium", cls: "bg-amber-500/10 text-amber-400 border border-amber-500/20" },
        3: { label: "High", cls: "bg-red-500/10 text-red-400 border border-red-500/20" },
    };
    if (!priority) return <span className="text-foreground/30">—</span>;
    const p = map[priority];
    if (!p) return <span className="text-foreground/30">—</span>;
    return (
        <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${p.cls}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-current" />
            {p.label}
        </span>
    );
};

const TASK_SORT_OPTIONS = [
    { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" as const },
    { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" as const },
    { label: "Priority (High First)", sort_by: "priority", sort_order: "desc" as const },
    { label: "Due Date (Soonest)", sort_by: "due_date", sort_order: "asc" as const },
    { label: "Newest First", sort_by: "created_at", sort_order: "desc" as const },
];

// ============ Attachment Cell Component ============

function AttachmentCell({ task, onRefresh }: { task: Task; onRefresh: () => void }) {
    const [isOpen, setIsOpen] = useState(false);
    const [attachments, setAttachments] = useState<any[]>([]);
    const [loading, setLoading] = useState(false);
    const [isUploading, setIsUploading] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const taskId = task.id;

    const fetchAttachments = useCallback(async () => {
        setLoading(true);
        try {
            const data = await apiGet<any[]>(`/api/tasks/${taskId}/attachments`);
            setAttachments(data);
        } catch (err) {
            console.error("Failed to fetch attachments", err);
        } finally {
            setLoading(false);
        }
    }, [taskId]);

    useEffect(() => {
        if (isOpen) {
            fetchAttachments();
        }
    }, [isOpen, fetchAttachments]);

    const handleDownload = async (att: any) => {
        try {
            const { getToken: _unused } = await import("@/lib/auth");
            const response = await fetch(`/api/tasks/${taskId}/attachments/${att.id}/download`);
            if (!response.ok) throw new Error("Download failed");
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = att.file_name || "download";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        } catch (err) {
            showError("Failed to download file");
        }
    };

    const handleDelete = async (attId: number) => {
        if (!confirm("Are you sure you want to delete this attachment?")) return;
        try {
            await apiDelete(`/api/tasks/${taskId}/attachments/${attId}`);
            showSuccess("Attachment deleted");
            fetchAttachments();
            onRefresh();
        } catch (err) {
            showError("Failed to delete attachment");
        }
    };

    const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;

        setIsUploading(true);
        const formData = new FormData();
        formData.append("file", file);

        try {
            await apiUpload(`/api/tasks/${taskId}/attachments`, formData);
            showSuccess("File uploaded");
            fetchAttachments();
            onRefresh();
        } catch (err) {
            showError("Failed to upload file");
        } finally {
            setIsUploading(false);
            if (fileInputRef.current) fileInputRef.current.value = "";
        }
    };

    const count = (task as any).attachment_count || 0;

    return (
        <div className="relative">
            {count > 0 ? (
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        setIsOpen(!isOpen);
                    }}
                    className="p-1 hover:bg-blue-50 dark:hover:bg-blue-900/20 rounded-md transition-colors flex items-center gap-1 group"
                >
                    <Paperclip className="w-3.5 h-3.5 text-blue-500 group-hover:scale-110 transition-transform" />
                    <span className="text-[10px] font-bold text-blue-500/60">{count}</span>
                </button>
            ) : (
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        setIsOpen(!isOpen);
                    }}
                    className="p-1 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-md transition-colors text-foreground/20 hover:text-foreground/40"
                >
                    —
                </button>
            )}

            {isOpen && (
                <>
                    <div className="fixed inset-0 z-[60]" onClick={() => setIsOpen(false)} />
                    <div 
                        className="absolute right-0 bottom-full mb-2 w-72 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-2xl z-[70] overflow-hidden animate-in fade-in zoom-in-95 duration-200 origin-bottom-right"
                        onClick={e => e.stopPropagation()}
                    >
                        <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/50 flex items-center justify-between">
                            <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider flex items-center gap-2">
                                <Paperclip className="w-3 h-3" />
                                Attachments ({count})
                            </h4>
                            <button 
                                onClick={() => fileInputRef.current?.click()}
                                disabled={isUploading}
                                className="p-1.5 hover:bg-blue-500/10 text-blue-500 rounded-lg transition-colors title='Upload New'"
                            >
                                {isUploading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
                            </button>
                            <input type="file" ref={fileInputRef} onChange={handleUpload} className="hidden" />
                        </div>

                        <div className="max-h-60 overflow-y-auto p-2 space-y-1 custom-scrollbar">
                            {loading && attachments.length === 0 ? (
                                <div className="py-8 text-center">
                                    <RefreshCw className="w-5 h-5 animate-spin mx-auto text-slate-300" />
                                </div>
                            ) : attachments.length === 0 ? (
                                <div className="py-8 text-center flex flex-col items-center gap-2">
                                    <FileText className="w-8 h-8 text-slate-200" />
                                    <p className="text-[11px] text-slate-400 font-medium">No files attached</p>
                                </div>
                            ) : (
                                attachments.map((att) => (
                                    <div key={att.id} className="flex items-center gap-2 p-2 hover:bg-slate-50 dark:hover:bg-slate-800/50 rounded-lg group border border-transparent hover:border-slate-100 dark:hover:border-slate-800 transition-all">
                                        <div className="w-8 h-8 bg-blue-500/5 dark:bg-blue-500/10 rounded-lg flex items-center justify-center shrink-0">
                                            <FileText className="w-4 h-4 text-blue-500" />
                                        </div>
                                        <div className="flex-1 min-w-0">
                                            <p className="text-xs font-semibold text-slate-700 dark:text-slate-300 truncate" title={att.file_name}>
                                                {att.file_name}
                                            </p>
                                            <p className="text-[9px] text-slate-400 font-medium">
                                                {(att.file_size / 1024).toFixed(1)} KB
                                            </p>
                                        </div>
                                        <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                                            <button 
                                                onClick={() => handleDownload(att)}
                                                className="p-1.5 hover:bg-blue-500/10 text-blue-500 rounded-md transition-colors"
                                                title="Download"
                                            >
                                                <Download className="w-3.5 h-3.5" />
                                            </button>
                                            <button 
                                                onClick={() => handleDelete(att.id)}
                                                className="p-1.5 hover:bg-red-500/10 text-red-500 rounded-md transition-colors"
                                                title="Delete"
                                            >
                                                <Trash2 className="w-3.5 h-3.5" />
                                            </button>
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>
                    </div>
                </>
            )}
        </div>
    );
}

function TaskGroupingSelect({ value, onChange }: { value: TaskGrouping; onChange: (value: TaskGrouping) => void }) {
    return (
        <div className="flex items-center gap-2 rounded-full border border-foreground/20 px-3 py-1.5 text-xs text-foreground/70">
            <Layers size={11} />
            <span className="font-medium">Group By</span>
            <select
                value={value}
                onChange={(event) => onChange(event.target.value as TaskGrouping)}
                suppressHydrationWarning
                className="bg-transparent text-xs font-medium text-foreground outline-none"
            >
                {GROUPING_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value} className="bg-background text-foreground">
                        {option.label}
                    </option>
                ))}
            </select>
        </div>
    );
}

function TaskAdvancedFilters({
    auxiliary,
    filterStartDate,
    setFilterStartDate,
    filterEndDate,
    setFilterEndDate,
    filterUserId,
    setFilterUserId,
    filterProjectId,
    setFilterProjectId,
    filterStatusId,
    setFilterStatusId,
    onSearch,
}: {
    auxiliary: Record<string, unknown>;
    filterStartDate: string;
    setFilterStartDate: (value: string) => void;
    filterEndDate: string;
    setFilterEndDate: (value: string) => void;
    filterUserId: string;
    setFilterUserId: (value: string) => void;
    filterProjectId: string;
    setFilterProjectId: (value: string) => void;
    filterStatusId: string;
    setFilterStatusId: (value: string) => void;
    onSearch: () => void;
}) {
    return (
        <section className="mb-6 rounded-lg border border-foreground/10 bg-background p-4">
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[150px_150px_1fr_1fr_1fr_auto]">
                <div>
                    <label className="mb-1.5 block text-xs font-medium text-foreground/60">Start Date</label>
                    <input type="date" value={filterStartDate} onChange={e => setFilterStartDate(e.target.value)} className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40" />
                </div>
                <div>
                    <label className="mb-1.5 block text-xs font-medium text-foreground/60">End Date</label>
                    <input type="date" value={filterEndDate} onChange={e => setFilterEndDate(e.target.value)} className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40" />
                </div>
                <div>
                    <label className="mb-1.5 block text-xs font-medium text-foreground/60">Users</label>
                    <SearchableDropdown
                        value={filterUserId}
                        onChange={setFilterUserId}
                        options={[
                            { id: "", name: "All Users" },
                            ...asItems<User>(auxiliary, "users").map((u) => ({ id: String(u.id), name: u.name || u.email || "" }))
                        ]}
                        placeholder="All Users"
                    />
                </div>
                <div>
                    <label className="mb-1.5 block text-xs font-medium text-foreground/60">Projects</label>
                    <SearchableDropdown
                        value={filterProjectId}
                        onChange={setFilterProjectId}
                        options={[
                            { id: "", name: "All Projects" },
                            ...asItems<Project>(auxiliary, "projects").map((p) => ({ id: String(p.id), name: p.name }))
                        ]}
                        placeholder="All Projects"
                    />
                </div>
                <div>
                    <label className="mb-1.5 block text-xs font-medium text-foreground/60">Status</label>
                    <SearchableDropdown
                        value={filterStatusId}
                        onChange={setFilterStatusId}
                        options={[
                            { id: "", name: "All Statuses" },
                            ...asItems<TaskStatusBoard>(auxiliary, "taskStatuses").map((ts) => ({ id: String(ts.id), name: ts.name }))
                        ]}
                        placeholder="All Statuses"
                    />
                </div>
                <div className="flex items-end">
                    <button onClick={onSearch} suppressHydrationWarning className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 lg:w-auto mt-4 lg:mt-0">
                        <Search size={14} /> Search
                    </button>
                </div>
            </div>
        </section>
    );
}

function groupMetadata(grouping: ConcreteTaskGrouping, key: string, auxiliary: Record<string, unknown>) {
    if (key === "general") return null;
    if (grouping === "milestone") return asItems<Milestone>(auxiliary, "milestones").find((item) => String(item.id) === key) ?? null;
    if (grouping === "sprint") return asItems<Sprint>(auxiliary, "sprints").find((item) => String(item.id) === key) ?? null;
    return asItems<Epic>(auxiliary, "epics").find((item) => String(item.id) === key) ?? null;
}

function metadataString(value: unknown): string | null {
    return typeof value === "string" && value.trim() ? value : null;
}

function metadataId(value: unknown): string | null {
    if (typeof value === "number" || typeof value === "string") {
        const normalized = String(value);
        return normalized.trim() ? normalized : null;
    }
    return null;
}

function RenameEntityModal({
    target,
    saving,
    error,
    onClose,
    onSave,
}: {
    target: RenameTarget | null;
    saving: boolean;
    error: string | null;
    onClose: () => void;
    onSave: (name: string) => void;
}) {
    const [name, setName] = useState("");

    useEffect(() => {
        setName(target?.name ?? "");
    }, [target]);

    if (!target) return null;

    const label = ENTITY_LABELS[target.type];

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 px-4" onMouseDown={onClose}>
            <form
                className="w-full max-w-sm rounded-lg border border-foreground/10 bg-background p-5 shadow-2xl"
                onMouseDown={(event) => event.stopPropagation()}
                onSubmit={(event) => {
                    event.preventDefault();
                    onSave(name);
                }}
            >
                <h2 className="text-base font-bold text-foreground">Rename {label}</h2>
                <label className="mt-4 block text-xs font-medium text-foreground/60" htmlFor="rename-entity-name">
                    Name
                </label>
                <input
                    id="rename-entity-name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    className="mt-1.5 w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                    autoFocus
                />
                {error ? <p className="mt-3 text-xs font-medium text-red-400">{error}</p> : null}
                <div className="mt-5 flex justify-end gap-2">
                    <button
                        type="button"
                        onClick={onClose}
                        className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-semibold text-foreground/65 transition hover:bg-foreground/[0.05]"
                    >
                        Cancel
                    </button>
                    <button
                        type="submit"
                        disabled={saving || !name.trim()}
                        className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {saving ? "Saving..." : "Save"}
                    </button>
                </div>
            </form>
        </div>
    );
}

function CreateGroupedEntityModal({
    target,
    projects,
    saving,
    error,
    onClose,
    onCreate,
}: {
    target: CreateGroupTarget | null;
    projects: Project[];
    saving: boolean;
    error: string | null;
    onClose: () => void;
    onCreate: (values: { project_id: number; name: string }) => void;
}) {
    const [name, setName] = useState("");
    const [projectId, setProjectId] = useState("");

    useEffect(() => {
        setName("");
        setProjectId(target?.projectId ?? "");
    }, [target]);

    if (!target) return null;

    const label = ENTITY_LABELS[target.type];

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 px-4" onMouseDown={onClose}>
            <form
                className="w-full max-w-md rounded-lg border border-foreground/10 bg-background p-5 shadow-2xl"
                onMouseDown={(event) => event.stopPropagation()}
                onSubmit={(event) => {
                    event.preventDefault();
                    const parsedProjectId = Number(projectId);
                    if (!Number.isFinite(parsedProjectId)) return;
                    onCreate({ project_id: parsedProjectId, name: name.trim() });
                }}
            >
                <h2 className="text-base font-bold text-foreground">Create {label}</h2>
                <div className="mt-4 space-y-4">
                    <div>
                        <label className="block text-xs font-medium text-foreground/60" htmlFor="create-grouped-project">
                            Project
                        </label>
                        <select
                            id="create-grouped-project"
                            value={projectId}
                            onChange={(event) => setProjectId(event.target.value)}
                            className="mt-1.5 w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                        >
                            <option value="">Select project</option>
                            {projects.map((project) => (
                                <option key={project.id} value={project.id}>
                                    {project.name}
                                </option>
                            ))}
                        </select>
                    </div>
                    <div>
                        <label className="block text-xs font-medium text-foreground/60" htmlFor="create-grouped-name">
                            Name
                        </label>
                        <input
                            id="create-grouped-name"
                            value={name}
                            onChange={(event) => setName(event.target.value)}
                            className="mt-1.5 w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                            autoFocus
                        />
                    </div>
                </div>
                {error ? <p className="mt-3 text-xs font-medium text-red-400">{error}</p> : null}
                <div className="mt-5 flex justify-end gap-2">
                    <button
                        type="button"
                        onClick={onClose}
                        className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-semibold text-foreground/65 transition hover:bg-foreground/[0.05]"
                    >
                        Cancel
                    </button>
                    <button
                        type="submit"
                        disabled={saving || !name.trim() || !projectId}
                        className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {saving ? "Creating..." : `Create ${label}`}
                    </button>
                </div>
            </form>
        </div>
    );
}

function GroupedTaskRow({
    task,
    selected,
    onToggleSelected,
    onOpen,
    onRename,
    onDelete,
    canManage,
}: {
    task: Task;
    selected: boolean;
    onToggleSelected: () => void;
    onOpen: () => void;
    onRename: () => void;
    onDelete: () => void;
    canManage: boolean;
}) {
    return (
        <div className={`${GROUPED_TASK_GRID_CLASS} items-center border-t border-foreground/8 bg-background px-3 py-2.5 text-sm transition hover:bg-foreground/[0.025]`}>
            <div>
                {canManage ? (
                    <input
                        type="checkbox"
                        checked={selected}
                        onChange={onToggleSelected}
                        className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                        aria-label="Select task"
                    />
                ) : null}
            </div>
            <button onClick={onOpen} className="truncate text-left font-medium text-blue-500 transition hover:text-blue-400 hover:underline">
                {task.name}
            </button>
            <span className="truncate text-foreground/60">{task.assignee_name ?? "-"}</span>
            <span className="truncate text-foreground/60">{task.reporting_to_name ?? "-"}</span>
            <span>
                {task.status_name ? (
                    <span
                        className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium"
                        style={{
                            backgroundColor: task.status_color ? `${task.status_color}15` : undefined,
                            color: task.status_color || undefined,
                            border: task.status_color ? `1px solid ${task.status_color}30` : undefined,
                        }}
                    >
                        <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: task.status_color || "#888" }} />
                        {task.status_name}
                    </span>
                ) : <span className="text-foreground/30">-</span>}
            </span>
            <span>{PRIORITY_BADGE(task.priority)}</span>
            <span className="truncate text-foreground/60">{task.due_date ?? "-"}</span>
            <TaskRowActions onOpen={onOpen} onRename={onRename} onDelete={onDelete} canManage={canManage} />
        </div>
    );
}

function TaskRowActions({ onOpen, onRename, onDelete, canManage }: { onOpen: () => void; onRename: () => void; onDelete: () => void; canManage: boolean }) {
    const [open, setOpen] = useState(false);
    const [menuPosition, setMenuPosition] = useState({ top: 0, left: 0 });
    const ref = useRef<HTMLDivElement>(null);
    const buttonRef = useRef<HTMLButtonElement>(null);

    useEffect(() => {
        if (!open) return undefined;
        const close = (event: MouseEvent) => {
            if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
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

    const toggleMenu = () => {
        if (!open && buttonRef.current) {
            const rect = buttonRef.current.getBoundingClientRect();
            const width = 176;
            setMenuPosition({
                top: Math.max(8, Math.min(rect.bottom + 6, window.innerHeight - 132)),
                left: Math.max(8, Math.min(rect.right - width, window.innerWidth - width - 8)),
            });
        }
        setOpen((current) => !current);
    };

    return (
        <div className="relative flex justify-end" ref={ref}>
            <button
                ref={buttonRef}
                type="button"
                onClick={toggleMenu}
                className="rounded-md p-1.5 text-foreground/45 transition hover:bg-foreground/[0.06] hover:text-foreground/80"
                aria-label="Task actions"
            >
                <MoreVertical size={14} />
            </button>
            {open ? (
                <div
                    className="fixed z-[80] w-44 rounded-lg border border-foreground/10 bg-background p-1 shadow-xl"
                    style={{ top: menuPosition.top, left: menuPosition.left }}
                >
                    <button
                        type="button"
                        onClick={() => {
                            setOpen(false);
                            onOpen();
                        }}
                        className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
                    >
                        <FileText size={12} />
                        View details
                    </button>
                    {canManage ? (
                        <>
                            <button
                                type="button"
                                onClick={() => {
                                    setOpen(false);
                                    onRename();
                                }}
                                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
                            >
                                <Edit size={12} />
                                Rename
                            </button>
                            <button
                                type="button"
                                onClick={() => {
                                    setOpen(false);
                                    onDelete();
                                }}
                                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-red-400 transition hover:bg-red-500/10"
                            >
                                <Trash2 size={12} />
                                Delete
                            </button>
                        </>
                    ) : null}
                </div>
            ) : null}
        </div>
    );
}

function GroupedTasksView({
    grouping,
    onGroupingChange,
    refreshKey,
    filters,
    onSearchFilters,
    onOpenTask,
    onTaskUpdated,
    canManageTasks,
}: {
    grouping: ConcreteTaskGrouping;
    onGroupingChange: (value: TaskGrouping) => void;
    refreshKey: number;
    filters: {
        startDate: string;
        setStartDate: (value: string) => void;
        endDate: string;
        setEndDate: (value: string) => void;
        userId: string;
        setUserId: (value: string) => void;
        projectId: string;
        setProjectId: (value: string) => void;
        statusId: string;
        setStatusId: (value: string) => void;
    };
    onSearchFilters: () => void;
    onOpenTask: (taskId: number) => void;
    onTaskUpdated: () => void;
    canManageTasks: boolean;
}) {
    const [auxiliary, setAuxiliary] = useState<Record<string, unknown>>({});
    const [search, setSearch] = useState("");
    const [searchOpen, setSearchOpen] = useState(false);
    const [sortLabel, setSortLabel] = useState("Name (A-Z)");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [data, setData] = useState<TaskGroupedResponse | null>(null);
    const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
    const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
    const [renameTarget, setRenameTarget] = useState<RenameTarget | null>(null);
    const [renameError, setRenameError] = useState<string | null>(null);
    const [renaming, setRenaming] = useState(false);
    const [createTarget, setCreateTarget] = useState<CreateGroupTarget | null>(null);
    const [createError, setCreateError] = useState<string | null>(null);
    const [creating, setCreating] = useState(false);

    const activeSortOption = TASK_SORT_OPTIONS.find((option) => option.label === sortLabel) ?? TASK_SORT_OPTIONS[0];

    useEffect(() => {
        loadTaskAuxiliary().then(setAuxiliary).catch((err) => setError(err instanceof Error ? err.message : "Failed to load lookup data"));
    }, [refreshKey]);

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError(null);
        apiGet<TaskGroupedResponse>("/api/tasks/grouped", {
            group_by: grouping,
            sort_by: activeSortOption.sort_by,
            sort_order: activeSortOption.sort_order,
            ...(search.trim() ? { search: search.trim() } : {}),
            ...(filters.startDate ? { start_date: filters.startDate } : {}),
            ...(filters.endDate ? { end_date: filters.endDate } : {}),
            ...(filters.userId ? { assigned_to: filters.userId } : {}),
            ...(filters.projectId ? { project_id: filters.projectId } : {}),
            ...(filters.statusId ? { status_id: filters.statusId } : {}),
        }, { timeout: TASK_REQUEST_TIMEOUT })
            .then((result) => {
                if (!cancelled) {
                    setData(result);
                    setSelectedIds(new Set());
                }
            })
            .catch((err) => {
                if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load grouped tasks");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });
        return () => {
            cancelled = true;
        };
    }, [activeSortOption.sort_by, activeSortOption.sort_order, filters.endDate, filters.projectId, filters.startDate, filters.statusId, filters.userId, grouping, refreshKey, search]);

    const deleteTask = async (task: Task) => {
        if (!confirm(`Delete "${task.name}"? This cannot be undone.`)) return;
        try {
            await apiDelete(`${API}/${task.id}`);
            markMetricsChanged("task-deleted");
            showSuccess("Task deleted");
            onTaskUpdated();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete task");
        }
    };

    const deleteSelected = async () => {
        const ids = Array.from(selectedIds);
        if (ids.length === 0) return;
        if (!confirm(`Delete ${ids.length} selected task${ids.length === 1 ? "" : "s"}? This cannot be undone.`)) return;
        try {
            await Promise.all(ids.map((id) => apiDelete(`${API}/${id}`)));
            markMetricsChanged("tasks-deleted");
            showSuccess("Selected tasks deleted");
            setSelectedIds(new Set());
            onTaskUpdated();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete selected tasks");
        }
    };

    const renameEntity = async (name: string) => {
        if (!renameTarget) return;
        const normalized = name.trim();
        if (!normalized) {
            setRenameError("Name is required");
            return;
        }
        setRenaming(true);
        setRenameError(null);
        try {
            await apiPut(`${ENTITY_ENDPOINTS[renameTarget.type]}/${renameTarget.id}`, { name: normalized });
            showSuccess(`${ENTITY_LABELS[renameTarget.type][0].toUpperCase()}${ENTITY_LABELS[renameTarget.type].slice(1)} renamed`);
            setRenameTarget(null);
            onTaskUpdated();
        } catch (err) {
            const message = err instanceof Error ? err.message : `Failed to rename ${ENTITY_LABELS[renameTarget.type]}`;
            setRenameError(message);
            showError(message);
        } finally {
            setRenaming(false);
        }
    };

    const createGroupedEntity = async (values: { project_id: number; name: string }) => {
        if (!createTarget) return;
        setCreating(true);
        setCreateError(null);
        try {
            await apiPost(ENTITY_ENDPOINTS[createTarget.type], values);
            showSuccess(`${ENTITY_LABELS[createTarget.type][0].toUpperCase()}${ENTITY_LABELS[createTarget.type].slice(1)} created`);
            setCreateTarget(null);
            onTaskUpdated();
        } catch (err) {
            const message = err instanceof Error ? err.message : `Failed to create ${ENTITY_LABELS[createTarget.type]}`;
            setCreateError(message);
            showError(message);
        } finally {
            setCreating(false);
        }
    };

    return (
        <div className="space-y-5 max-w-[1400px] mx-auto">
            <section className="flex flex-wrap items-start justify-between gap-3">
                <div>
                    <h1 className="text-2xl font-bold text-foreground">Tasks</h1>
                    <p className="mt-1 text-sm text-foreground/55">Create and manage tasks across projects.</p>
                </div>
                <p className="rounded-full border border-foreground/10 px-3 py-1.5 text-xs font-medium text-foreground/50">
                    {data?.total ?? 0} task{(data?.total ?? 0) === 1 ? "" : "s"}
                </p>
            </section>

            <section className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-3">
                    <TaskGroupingSelect value={grouping} onChange={onGroupingChange} />
                    <div className="flex items-center gap-2 rounded-full border border-foreground/20 px-3 py-1.5 text-xs text-foreground/70">
                        <ChevronDown size={11} />
                        <span className="font-medium">Sort By</span>
                        <select value={sortLabel} onChange={(event) => setSortLabel(event.target.value)} className="bg-transparent text-xs font-medium text-foreground outline-none">
                            {TASK_SORT_OPTIONS.map((option) => (
                                <option key={option.label} value={option.label} className="bg-background text-foreground">{option.label}</option>
                            ))}
                        </select>
                    </div>
                </div>

                <div className="flex items-center gap-2">
                    {searchOpen ? (
                        <input
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                            placeholder="Search tasks..."
                            className="w-56 rounded-lg border border-foreground/15 bg-background px-3 py-1.5 text-sm text-foreground outline-none transition placeholder:text-foreground/40 focus:border-blue-500/40"
                            autoFocus
                        />
                    ) : null}
                    <button
                        type="button"
                        onClick={() => {
                            setSearchOpen((current) => {
                                if (current) setSearch("");
                                return !current;
                            });
                        }}
                        className="text-foreground/50 hover:text-foreground transition flex items-center gap-1 text-xs"
                    >
                        <Search size={14} />
                        Search
                    </button>
                </div>
            </section>

            <TaskAdvancedFilters
                auxiliary={auxiliary}
                filterStartDate={filters.startDate}
                setFilterStartDate={filters.setStartDate}
                filterEndDate={filters.endDate}
                setFilterEndDate={filters.setEndDate}
                filterUserId={filters.userId}
                setFilterUserId={filters.setUserId}
                filterProjectId={filters.projectId}
                setFilterProjectId={filters.setProjectId}
                filterStatusId={filters.statusId}
                setFilterStatusId={filters.setStatusId}
                onSearch={onSearchFilters}
            />

            {canManageTasks && selectedIds.size > 0 ? (
                <section className="flex items-center justify-between rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-2.5">
                    <span className="text-xs font-medium text-foreground/80">{selectedIds.size} task{selectedIds.size === 1 ? "" : "s"} selected</span>
                    <div className="flex items-center gap-2">
                        <button type="button" onClick={() => setSelectedIds(new Set())} className="text-xs text-foreground/50 transition hover:text-foreground/75">Clear</button>
                        <button type="button" onClick={deleteSelected} className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-red-500">
                            <Trash2 size={12} />
                            Delete
                        </button>
                    </div>
                </section>
            ) : null}

            {error ? <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</div> : null}

            <section className="overflow-x-auto">
                <div className="min-w-[980px] rounded-lg border border-foreground/10 bg-foreground/[0.015]">
                    <div className={`${GROUPED_TASK_GRID_CLASS} px-3 py-3 text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40`}>
                        <span />
                        <span>Name</span>
                        <span>Assigned To</span>
                        <span>Manager</span>
                        <span>Status</span>
                        <span>Priority</span>
                        <span>Due</span>
                        <span />
                    </div>
                </div>
            </section>

            {loading ? (
                <div className="rounded-lg border border-foreground/10 px-4 py-10 text-center text-sm text-foreground/50">Loading grouped tasks...</div>
            ) : data && data.groups.length > 0 ? (
                <div className="space-y-4">
                    {data.groups.map((group) => {
                        const isCollapsed = collapsed[group.key] ?? false;
                        const metadata = groupMetadata(grouping, group.key, auxiliary);
                        const metadataRecord = metadata as Record<string, unknown> | null;
                        const groupProjectId = metadataId(metadataRecord?.project_id);
                        const metaProjectName = metadataString(metadataRecord?.project_name);
                        const metaStartDate = metadataString(metadataRecord?.start_date);
                        const metaEndDate = metadataString(metadataRecord?.end_date ?? metadataRecord?.due_date ?? metadataRecord?.target_date);

                        return (
                            <section key={group.key} className="overflow-hidden rounded-lg border border-foreground/10 bg-background">
                                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-foreground/10 bg-foreground/[0.035] px-4 py-3">
                                    <button
                                        type="button"
                                        onClick={() => setCollapsed((current) => ({ ...current, [group.key]: !isCollapsed }))}
                                        className="flex min-w-0 items-center gap-2 text-left"
                                    >
                                        <ChevronDown size={16} className={`shrink-0 text-foreground/45 transition-transform ${isCollapsed ? "-rotate-90" : ""}`} />
                                        <span className="truncate text-sm font-bold text-foreground/85">{group.label}</span>
                                        <span className="shrink-0 rounded-full bg-foreground/8 px-2 py-0.5 text-[11px] font-semibold text-foreground/55">{group.count}</span>
                                    </button>
                                    <div className="flex flex-wrap items-center gap-3 text-xs text-foreground/45">
                                        {metaProjectName ? <span className="truncate">{metaProjectName}</span> : null}
                                        {metaStartDate || metaEndDate ? <span>{metaStartDate ?? "-"} - {metaEndDate ?? "-"}</span> : null}
                                        {canManageTasks && metadataRecord && group.key !== "general" ? (
                                            <button
                                                type="button"
                                                onClick={() => {
                                                    setRenameError(null);
                                                    setRenameTarget({ type: grouping, id: group.key, name: group.label });
                                                }}
                                                className="inline-flex items-center gap-1.5 rounded-md border border-foreground/15 bg-background px-2.5 py-1.5 text-xs font-semibold text-foreground/70 transition hover:bg-foreground/[0.05]"
                                            >
                                                <Edit size={12} />
                                                Rename
                                            </button>
                                        ) : null}
                                        {canManageTasks && groupProjectId ? (
                                            <button
                                                type="button"
                                                onClick={() => {
                                                    setCreateError(null);
                                                    setCreateTarget({ type: grouping, projectId: groupProjectId });
                                                }}
                                                className="inline-flex items-center gap-1.5 rounded-md border border-foreground/15 bg-background px-2.5 py-1.5 text-xs font-semibold text-foreground/70 transition hover:bg-foreground/[0.05]"
                                            >
                                                <Plus size={12} />
                                                Create {ENTITY_LABELS[grouping]}
                                            </button>
                                        ) : null}
                                    </div>
                                </div>
                                {!isCollapsed ? (
                                    <div className="overflow-x-auto">
                                        {group.items.map((task) => (
                                            <GroupedTaskRow
                                                key={task.id}
                                                task={task}
                                                selected={selectedIds.has(task.id)}
                                                onToggleSelected={() => setSelectedIds((current) => {
                                                    const next = new Set(current);
                                                    if (next.has(task.id)) next.delete(task.id);
                                                    else next.add(task.id);
                                                    return next;
                                                })}
                                                onOpen={() => onOpenTask(task.id)}
                                                onRename={() => {
                                                    setRenameError(null);
                                                    setRenameTarget({ type: "task", id: task.id, name: task.name });
                                                }}
                                                onDelete={() => deleteTask(task)}
                                                canManage={canManageTasks}
                                            />
                                        ))}
                                    </div>
                                ) : null}
                            </section>
                        );
                    })}
                </div>
            ) : (
                <div className="rounded-lg border border-foreground/10 px-4 py-14 text-center">
                    <p className="text-sm font-medium text-foreground/65">No tasks found.</p>
                </div>
            )}
            <RenameEntityModal
                target={renameTarget}
                saving={renaming}
                error={renameError}
                onClose={() => {
                    setRenameTarget(null);
                    setRenameError(null);
                }}
                onSave={(name) => void renameEntity(name)}
            />
            <CreateGroupedEntityModal
                target={createTarget}
                projects={asItems<Project>(auxiliary, "projects")}
                saving={creating}
                error={createError}
                onClose={() => {
                    setCreateTarget(null);
                    setCreateError(null);
                }}
                onCreate={(values) => void createGroupedEntity(values)}
            />
        </div>
    );
}

function TasksPage() {
    const searchParams = useSearchParams();
    const router = useRouter();
    const pathname = usePathname();
    const { activeProjectId } = useProject();
    const activeGrouping = normalizeGrouping(searchParams.get("group_by"));
    const selectedTaskId = parsePositiveInt(searchParams.get("task")) ?? parsePositiveInt(searchParams.get("id"));
    const selectedCommentId = parsePositiveInt(searchParams.get("comment"));
    const [currentUser, setCurrentUser] = useState<User | null>(null);
    const canManageTasks = userCanManageTasks(currentUser);
    const [isAddModalOpen, setIsAddModalOpen] = useState(false);
    const [addTaskInitialValues, setAddTaskInitialValues] = useState<Partial<TaskForm> | null>(null);
    const [refreshKey, setRefreshKey] = useState(0);

    // Advanced Filters — pre-filled from context or URL param
    const [filterStartDate, setFilterStartDate] = useState("");
    const [filterEndDate, setFilterEndDate] = useState("");
    const [filterUserId, setFilterUserId] = useState("");
    const [filterProjectId, setFilterProjectId] = useState(
        () => searchParams.get("project_id") ?? ""
    );
    const [filterStatusId, setFilterStatusId] = useState(
        () => searchParams.get("status_id") ?? ""
    );
    // Preset filter from home page stat cards (filter=my|due|completed|overdue)
    const presetFilter = searchParams.get("filter") ?? "";

    useEffect(() => {
        getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
    }, []);

    // When the active project in the sidebar changes, sync the filter
    useEffect(() => {
        if (activeProjectId) {
            setFilterProjectId(String(activeProjectId));
            setRefreshKey((k) => k + 1); // trigger reload
        } else {
            // Only clear if it was set by context (not by user manually)
            setFilterProjectId("");
            setRefreshKey((k) => k + 1);
        }
    }, [activeProjectId]);

    const handleTaskUpdated = useCallback(() => {
        setRefreshKey((k) => k + 1);
    }, []);

    const handleGroupingChange = useCallback((grouping: TaskGrouping) => {
        const params = new URLSearchParams(searchParams.toString());
        if (grouping === "all") params.delete("group_by");
        else params.set("group_by", grouping);
        const query = params.toString();
        router.replace(query ? `${pathname}?${query}` : pathname);
    }, [pathname, router, searchParams]);

    const openTaskDetail = useCallback((taskId: number, commentId?: number | null) => {
        const params = new URLSearchParams(searchParams.toString());
        params.set("task", String(taskId));
        params.delete("id");
        if (commentId) params.set("comment", String(commentId));
        else params.delete("comment");
        const query = params.toString();
        router.replace(query ? `${pathname}?${query}` : pathname);
    }, [pathname, router, searchParams]);

    const closeTaskDetail = useCallback(() => {
        const params = new URLSearchParams(searchParams.toString());
        params.delete("task");
        params.delete("comment");
        params.delete("id");
        const query = params.toString();
        router.replace(query ? `${pathname}?${query}` : pathname);
    }, [pathname, router, searchParams]);

    const openAddTask = useCallback((initialValues: Partial<TaskForm> | null = null) => {
        setAddTaskInitialValues(initialValues);
        setIsAddModalOpen(true);
    }, []);

    const handleDownloadLatestAttachment = async (taskId: number) => {
        try {
            const atts = await apiGet<any[]>(`/api/tasks/${taskId}/attachments`);
            if (atts && atts.length > 0) {
                // Get the most recent one or any one
                const latest = atts[0];
                const { getToken: _unused } = await import("@/lib/auth");
                const response = await fetch(`/api/tasks/${taskId}/attachments/${latest.id}/download`);
                if (!response.ok) throw new Error("Download failed");
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = latest.file_name || "download";
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
            }
        } catch (err) {
            console.error("Failed to download attachment:", err);
        }
    };

    return (
        <>
            {canManageTasks ? (
                <div className="flex justify-end mb-4 px-6 pt-6">
                    <button
                        onClick={() => openAddTask(activeProjectId ? { project_id: String(activeProjectId) } : null)}
                        suppressHydrationWarning
                        className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl font-bold transition-all shadow-lg shadow-blue-500/20 active:scale-95"
                    >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
                        </svg>
                        Add Task
                    </button>
                </div>
            ) : null}

            {activeGrouping === "all" ? (
            <CrudModulePage<Task, TaskForm>
                key={refreshKey}
                title="Tasks"
                hideCreateButton={true} // We use our custom button instead
                description="Create and manage tasks across projects."
                accent="blue"
                toolbarStartActions={<TaskGroupingSelect value={activeGrouping} onChange={handleGroupingChange} />}
                customFilterNode={(aux) => (
                    <TaskAdvancedFilters
                        auxiliary={aux}
                        filterStartDate={filterStartDate}
                        setFilterStartDate={setFilterStartDate}
                        filterEndDate={filterEndDate}
                        setFilterEndDate={setFilterEndDate}
                        filterUserId={filterUserId}
                        setFilterUserId={setFilterUserId}
                        filterProjectId={filterProjectId}
                        setFilterProjectId={setFilterProjectId}
                        filterStatusId={filterStatusId}
                        setFilterStatusId={setFilterStatusId}
                        onSearch={() => setRefreshKey(k => k + 1)}
                    />
                )}
                defaultSortLabel="Name (A-Z)"
                sortOptions={TASK_SORT_OPTIONS}
                searchKeys={["name", "project_name", "assignee_name"]}
                columns={[
                    {
                        label: "Name",
                        render: (r) => (
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    openTaskDetail(r.id);
                                }}
                                className="text-blue-400 hover:text-blue-300 hover:underline transition-colors text-left font-medium"
                            >
                                {r.name}
                            </button>
                        ),
                    },
                    { label: "Assigned To", render: (r) => r.assignee_name ?? "—" },
                    { label: "Manager", render: (r) => r.reporting_to_name ?? "—" },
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
                        ) : <span className="text-foreground/30">—</span>,
                    },
                    { label: "Priority", render: (r) => PRIORITY_BADGE(r.priority) },
                    { label: "Due", render: (r) => r.due_date ?? "—" },
                ]}
                fields={[
                    {
                        name: "project_id",
                        label: "Project",
                        type: "searchable",
                        required: true,
                        valueType: "number",
                        getOptions: (_, aux) => asItems<Project>(aux, "projects").map((p) => ({ value: p.id, label: p.name })),
                        resetFieldsOnChange: ["milestone_id", "epic_id"],
                    },
                    {
                        name: "milestone_id",
                        label: "Milestone",
                        type: "searchable",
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
                        type: "searchable",
                        valueType: "number",
                        getOptions: (_, aux) => asItems<Sprint>(aux, "sprints").map((s) => ({ value: s.id, label: s.name })),
                    },
                    {
                        name: "epic_id",
                        label: "Epic",
                        type: "searchable",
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
                        type: "searchable",
                        placeholder: "",
                        valueType: "number",
                        getOptions: (_, aux) => asItems<TaskStatusBoard>(aux, "taskStatuses").map((ts) => ({ value: ts.id, label: ts.name })),
                    },
                    { name: "name", label: "Name", type: "text", required: true, placeholder: "Task name" },
                    { name: "description", label: "Description", type: "textarea", placeholder: "Task description…", rows: 3 },
                    {
                        name: "assigned_to",
                        label: "Assigned To",
                        type: "searchable",
                        valueType: "number",
                        getOptions: (_, aux) => asItems<User>(aux, "users").map((u) => ({ value: u.id, label: u.name })),
                    },
                    {
                        name: "reporting_to",
                        label: "Reporting To (Manager)",
                        type: "searchable",
                        valueType: "number",
                        getOptions: (_, aux) => asItems<User>(aux, "users").map((u) => ({ value: u.id, label: u.name })),
                    },
                    {
                        name: "priority",
                        label: "Priority",
                        type: "searchable",
                        options: PRIORITY_OPTIONS,
                        valueType: "number",
                    },
                    { name: "estimated_hours", label: "Estimated Hours", type: "number", placeholder: "0.0", step: "0.5" },
                    { name: "start_date", label: "Start Date", type: "date" },
                    { name: "due_date", label: "Due Date", type: "date" },
                ]}
                createEmptyForm={() => ({
                    project_id: "",
                    milestone_id: "",
                    sprint_id: "",
                    epic_id: "",
                    status_id: "",
                    name: "",
                    description: "",
                    assigned_to: "",
                    reporting_to: "",
                    estimated_hours: "",
                    priority: "",
                    start_date: "",
                    due_date: "",
                })}
                listItems={(p: ListParams) =>
                    apiGet<PaginatedResult<Task>>(API, {
                        page: p.page,
                        page_size: p.page_size,
                        sort_by: p.sort_by,
                        sort_order: p.sort_order,
                        ...(p.search ? { search: p.search } : {}),
                        ...(filterStartDate ? { start_date: filterStartDate } : {}),
                        ...(filterEndDate ? { end_date: filterEndDate } : {}),
                        ...(filterUserId ? { assigned_to: filterUserId } : {}),
                        ...(filterProjectId ? { project_id: filterProjectId } : {}),
                        ...(filterStatusId ? { status_id: filterStatusId } : {}),
                        // Preset filters from home page stat cards
                        ...(presetFilter === "my" ? { assigned_to_me: true } : {}),
                        ...(presetFilter === "due" ? { due_today: true } : {}),
                        ...(presetFilter === "completed" ? { is_completed: true } : {}),
                        ...(presetFilter === "overdue" ? { overdue: true } : {}),
                    }, { timeout: TASK_REQUEST_TIMEOUT })
                }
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
                    const deleted = await apiDelete(`${API}/${id}`);
                    markMetricsChanged("task-deleted");
                    return deleted;
                }}
                onEdit={(task) => openTaskDetail(task.id)}
                loadAuxiliary={loadTaskAuxiliary}
            />
            ) : (
                <GroupedTasksView
                    grouping={activeGrouping}
                    onGroupingChange={handleGroupingChange}
                    refreshKey={refreshKey}
                    filters={{
                        startDate: filterStartDate,
                        setStartDate: setFilterStartDate,
                        endDate: filterEndDate,
                        setEndDate: setFilterEndDate,
                        userId: filterUserId,
                        setUserId: setFilterUserId,
                        projectId: filterProjectId,
                        setProjectId: setFilterProjectId,
                        statusId: filterStatusId,
                        setStatusId: setFilterStatusId,
                    }}
                    onSearchFilters={() => setRefreshKey(k => k + 1)}
                    onOpenTask={openTaskDetail}
                    onTaskUpdated={handleTaskUpdated}
                    canManageTasks={canManageTasks}
                />
            )}

            {isAddModalOpen && (
                <AddTaskModal
                    isOpen={isAddModalOpen}
                    onClose={() => {
                        setIsAddModalOpen(false);
                        setAddTaskInitialValues(null);
                    }}
                    onTaskCreated={handleTaskUpdated}
                    initialValues={addTaskInitialValues}
                />
            )}

            {selectedTaskId !== null && (
                <TaskDetailView
                    taskId={selectedTaskId}
                    focusCommentId={selectedCommentId}
                    onClose={closeTaskDetail}
                    onTaskUpdated={handleTaskUpdated}
                />
            )}
        </>
    );
}

// Wrap in Suspense so useSearchParams works in Next.js App Router
export default function TasksPageWrapper() {
    const { activeProjectId, projectRole, projectSettings } = useProject();

    // Show feature-disabled screen if the task feature is off for this project
    if (projectRole?.is_admin !== 1 && activeProjectId && projectSettings && projectSettings.task === 0) {
        return <FeatureDisabledBanner feature="Tasks" />;
    }

    return (
        <Suspense fallback={null}>
            <TasksPage />
        </Suspense>
    );
}
