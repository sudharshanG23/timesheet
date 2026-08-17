"use client";

import { Plus, CheckCircle, Clock, AlertTriangle } from "lucide-react";
import { useMemo, useState, useEffect, useCallback } from "react";
import { Pagination } from "@/components/ui/Pagination";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { GenericFilters } from "@/components/shared/GenericFilters";
import { GenericTable } from "@/components/shared/GenericTable";
import { ErrorBoundary } from "@/components/shared/ErrorBoundary";
import { TableSkeleton } from "@/components/shared/Skeleton";
import { Column } from "@/components/shared/types";
import { showSuccess, showError } from "@/lib/toast";
import * as tasksApi from "@/services/tasks";
import * as usersApi from "@/services/users";
import { apiGetAll } from "@/services/api";
import type { Task, TaskCreate } from "@/types/api";
import type { User, Project, Milestone } from "@/types/api";

interface TaskDisplay {
    id: string;
    name: string;
    status: string;
    priority: string;
    assignee: string;
    due_date: string;
    project_name?: string | null;
}

const priorityColors: Record<number, string> = {
    1: "text-blue-500", // Low
    2: "text-yellow-500", // Medium
    3: "text-red-500", // High
};

const priorityLabels: Record<number, string> = {
    1: "Low",
    2: "Medium",
    3: "High",
};

const statusIcons: Record<number, React.ReactNode> = {
    1: <CheckCircle className="w-4 h-4 text-green-500" />,
    0: <AlertTriangle className="w-4 h-4 text-yellow-500" />,
};

export function ManageTasks() {
    const [sortField, setSortField] = useState<keyof TaskDisplay | null>(null);
    const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
    const [search, setSearch] = useState("");
    const [currentPage, setCurrentPage] = useState(1);
    const [tasks, setTasks] = useState<Task[]>([]);
    const [users, setUsers] = useState<User[]>([]);
    const [projects, setProjects] = useState<Project[]>([]);
    const [milestones, setMilestones] = useState<Milestone[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Modal state
    const [showAddModal, setShowAddModal] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [formData, setFormData] = useState<Partial<TaskCreate>>({
        name: "",
        description: "",
        priority: 2,
        due_date: "",
        assigned_to: undefined,
        project_id: undefined,
        milestone_id: undefined,
        estimated_hours: undefined,
        start_date: "",
        status: 1,
    });

    const fetchTasks = useCallback(async () => {
        setIsLoading(true);
        setError(null);
        try {
            const data = await tasksApi.getTasks({ search: search || undefined });
            setTasks(data.items);
        } catch (err) {
            const message = err instanceof Error ? err.message : "Failed to load tasks";
            setError(message);
            showError(message);
        } finally {
            setIsLoading(false);
        }
    }, [search]);

    // Fetch users, projects, milestones
    const fetchReferences = useCallback(async () => {
        try {
            const [u, p, m] = await Promise.all([
                usersApi.getUsers(),
                apiGetAll<Project>("/api/projects"),
                apiGetAll<Milestone>("/api/milestones")
            ]);
            setUsers(u);
            setProjects(p);
            setMilestones(m);
        } catch (err) {
            console.error("Failed to fetch references:", err);
        }
    }, []);

    useEffect(() => {
        fetchTasks();
        fetchReferences();
    }, [fetchTasks, fetchReferences]);

    const handleSortChange = (field: string) => {
        const key = field as keyof TaskDisplay;
        if (sortField === key) {
            setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
        } else {
            setSortField(key);
            setSortOrder("asc");
        }
    };

    const handleEdit = async (task: TaskDisplay) => {
        showSuccess(`Edit functionality coming soon for: ${task.name}`);
    };

    const handleDelete = async (task: TaskDisplay) => {
        if (!confirm(`Delete "${task.name}"? This cannot be undone.`)) return;

        setIsLoading(true);
        try {
            await tasksApi.deleteTask(task.id);
            setTasks((prev) => prev.filter((t) => String(t.id) !== task.id));
            showSuccess("Task deleted successfully");
        } catch (err) {
            showError(
                err instanceof Error ? err.message : "Failed to delete task",
            );
        } finally {
            setIsLoading(false);
        }
    };

    // Handle form submission
    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();

        if (!formData.name?.trim()) {
            showError("Task name is required");
            return;
        }
        if (!formData.project_id) {
            showError("Project is required");
            return;
        }

        setIsSaving(true);
        try {
            const taskData: TaskCreate = {
                name: formData.name,
                description: formData.description || undefined,
                priority: formData.priority,
                due_date: formData.due_date || undefined,
                assigned_to: formData.assigned_to || undefined,
                project_id: Number(formData.project_id),
                milestone_id: formData.milestone_id ? Number(formData.milestone_id) : undefined,
                estimated_hours: formData.estimated_hours ? Number(formData.estimated_hours) : undefined,
                start_date: formData.start_date || undefined,
                status: Number(formData.status),
            };
            const newTask = await tasksApi.createTask(taskData);
            setTasks((prev) => [...prev, newTask]);
            showSuccess("Task created successfully!");
            setShowAddModal(false);
            setFormData({ name: "", description: "", priority: 2, due_date: "", assigned_to: undefined, project_id: undefined, milestone_id: undefined, estimated_hours: undefined, start_date: "", status: 1 });
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to create task");
        } finally {
            setIsSaving(false);
        }
    };

    const openAddModal = () => {
        setFormData({ name: "", description: "", priority: 2, due_date: "", assigned_to: undefined, project_id: undefined, milestone_id: undefined, estimated_hours: undefined, start_date: "", status: 1 });
        setShowAddModal(true);
    };

    const columns: Column<TaskDisplay>[] = [
        {
            key: "name",
            label: "Name",
            render: (_, task) => (
                <span className="flex items-center gap-2">
                    {statusIcons[Number(task.status)] || statusIcons[0]}
                    <div>
                        <div className="font-medium">{task.name}</div>
                        <div className="text-[10px] text-foreground/50">{task.project_name || "No Project"}</div>
                    </div>
                </span>
            ),
        },
        {
            key: "priority",
            label: "Priority",
            render: (value) => (
                <span className={`font-medium capitalize ${priorityColors[Number(value)] || ""}`}>
                    {priorityLabels[Number(value)] || "None"}
                </span>
            ),
        },
        { key: "assignee", label: "Assignee" },
        { key: "due_date", label: "Due Date" },
    ];

    const processedData = useMemo(() => {
        const mapped = tasks.map((task) => ({
            id: String(task.id),
            name: task.name,
            status: String(task.status),
            priority: String(task.priority),
            assignee: task.assignee_name || "Unassigned",
            due_date: task.due_date ? new Date(task.due_date).toLocaleDateString() : "No Due Date",
            project_name: task.project_name
        }));

        if (sortField) {
            mapped.sort((a, b) => {
                const aVal = String(a[sortField] || "").toLowerCase();
                const bVal = String(b[sortField] || "").toLowerCase();
                if (aVal < bVal) return sortOrder === "asc" ? -1 : 1;
                if (aVal > bVal) return sortOrder === "asc" ? 1 : -1;
                return 0;
            });
        }

        return mapped;
    }, [sortField, sortOrder, tasks]);

    useEffect(() => { setCurrentPage(1); }, [search, sortField, sortOrder]);

    const PAGE_SIZE = 10;
    const totalPages = Math.ceil(processedData.length / PAGE_SIZE);
    const paginatedData = processedData.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

    if (error && tasks.length === 0) {
        return (
            <div className="flex flex-col items-center justify-center h-64 text-center">
                <p className="text-red-500 mb-4">{error}</p>
                <Button onClick={fetchTasks}>Retry</Button>
            </div>
        );
    }

    return (
        <ErrorBoundary>
            <section className="flex overflow-hidden flex-col gap-2 h-full w-full">
                <div className="flex items-center justify-between">
                    <h1 className="text-2xl font-semibold">Manage Tasks</h1>
                    <Button icon={<Plus size={16} />} onClick={openAddModal}>Add Task</Button>
                </div>

                <GenericFilters
                    sortOptions={[
                        { key: "priority", label: "Sort by Priority" },
                        { key: "due_date", label: "Sort by Due Date" },
                        { key: "status", label: "Sort by Status" },
                    ]}
                    sortField={sortField as string | null}
                    sortOrder={sortOrder}
                    onSortChange={handleSortChange}
                    search={search}
                    setSearch={setSearch}
                />

                {isLoading ? (
                    <TableSkeleton rowCount={3} columnCount={4} />
                ) : (
                    <GenericTable
                        items={paginatedData}
                        columns={columns}
                        emptyStateTitle="No tasks yet!"
                        emptyStateDescription="Manage and organize all your tasks in one place. Add a task to get started."
                        emptyStateButtonLabel="Add Task"
                        onEmptyStateClick={openAddModal}
                        gridColsClass="grid grid-cols-4"
                        onEdit={handleEdit}
                        onDelete={handleDelete}
                    />
                )}

                {processedData.length > PAGE_SIZE && (
                    <section className="flex flex-col items-center gap-2">
                        <Pagination current={currentPage} total={totalPages} onChange={setCurrentPage} />
                        <p className="text-xs text-foreground/40">
                            Showing {(currentPage - 1) * PAGE_SIZE + 1}–{Math.min(currentPage * PAGE_SIZE, processedData.length)} of {processedData.length}
                        </p>
                    </section>
                )}
            </section>

            {/* Add Task Modal */}
            <Modal isOpen={showAddModal} onClose={() => setShowAddModal(false)} title="Add New Task">
                <form onSubmit={handleSubmit} noValidate className="space-y-4">
                    <div>
                        <label className="block text-sm font-medium text-foreground/70 mb-1.5">
                            Task Name <span className="text-red-500">*</span>
                        </label>
                        <input
                            type="text"
                            value={formData.name || ""}
                            onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                            className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            placeholder="Enter task name"
                            required
                        />
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Project <span className="text-red-500">*</span></label>
                            <select
                                value={formData.project_id || ""}
                                onChange={(e) => {
                                    setFormData({ ...formData, project_id: Number(e.target.value), milestone_id: undefined })
                                }}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                                required
                            >
                                <option value="">Select Project</option>
                                {projects.map((p) => (
                                    <option key={p.id} value={p.id}>
                                        {p.name}
                                    </option>
                                ))}
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Milestone</label>
                            <select
                                value={formData.milestone_id || ""}
                                onChange={(e) => setFormData({ ...formData, milestone_id: Number(e.target.value) })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                                disabled={!formData.project_id}
                            >
                                <option value="">Select Milestone</option>
                                {milestones
                                    .filter(m => m.project_id === formData.project_id)
                                    .map((m) => (
                                        <option key={m.id} value={m.id}>
                                            {m.name}
                                        </option>
                                    ))}
                            </select>
                        </div>
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-foreground/70 mb-1.5">Description</label>
                        <textarea
                            value={formData.description || ""}
                            onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                            className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
                            placeholder="Task description"
                            rows={3}
                        />
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Priority</label>
                            <select
                                value={formData.priority || 2}
                                onChange={(e) => setFormData({ ...formData, priority: Number(e.target.value) })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            >
                                <option value={1}>Low</option>
                                <option value={2}>Medium</option>
                                <option value={3}>High</option>
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Estimated Hours</label>
                            <input
                                type="number"
                                step="0.5"
                                value={formData.estimated_hours || ""}
                                onChange={(e) => setFormData({ ...formData, estimated_hours: Number(e.target.value) })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                                placeholder="0.0"
                            />
                        </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Start Date</label>
                            <input
                                type="date"
                                value={formData.start_date || ""}
                                onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            />
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Due Date</label>
                            <input
                                type="date"
                                value={formData.due_date || ""}
                                onChange={(e) => setFormData({ ...formData, due_date: e.target.value })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            />
                        </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Assignee</label>
                            <select
                                value={formData.assigned_to || ""}
                                onChange={(e) => setFormData({ ...formData, assigned_to: e.target.value ? Number(e.target.value) : undefined })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            >
                                <option value="">Unassigned</option>
                                {users.map((user) => (
                                    <option key={user.id} value={user.id}>
                                        {user.full_name || user.name}
                                    </option>
                                ))}
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-foreground/70 mb-1.5">Status</label>
                            <select
                                value={formData.status ?? 1}
                                onChange={(e) => setFormData({ ...formData, status: Number(e.target.value) })}
                                className="w-full px-4 py-2.5 bg-foreground/5 border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-2 focus:ring-blue-500"
                            >
                                <option value={1}>Active</option>
                                <option value={0}>Inactive</option>
                            </select>
                        </div>
                    </div>

                    <div className="flex justify-end gap-3 pt-4 border-t border-foreground/10">
                        <Button type="button" variant="ghost" onClick={() => setShowAddModal(false)}>
                            Cancel
                        </Button>
                        <Button type="submit" disabled={isSaving}>
                            {isSaving ? "Creating..." : "Create Task"}
                        </Button>
                    </div>
                </form>
            </Modal>
        </ErrorBoundary>
    );
}
