"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { apiGetAll, apiPut } from "@/services/api";
import type { MyTimeTask } from "@/services/my-time";
import { validateSafeText } from "@/utils/validation";
import { markMetricsChanged } from "@/services/metricRevision";

// ============ Types ============

interface ProjectOption { id: string; name: string; }
interface UserOption { id: string; name: string; }
interface TaskStatusOption { id: string; name: string; color?: string | null; }

interface TaskFormData {
    name: string;
    project_id: string;
    description: string;
    priority: string;
    due_date: string;
    estimated_hours: string;
    status: string;
    assigned_to: string;
}

type Errors = Partial<Record<keyof TaskFormData, string>>;

interface EditTaskModalProps {
    isOpen: boolean;
    task: MyTimeTask | null;
    onClose: () => void;
    onTaskUpdated?: () => void;
}

// ============ Config ============

const PRIORITIES = [
    { value: "1", label: "Low", color: "#6b7280" },
    { value: "2", label: "Medium", color: "#3b82f6" },
    { value: "3", label: "High", color: "#f97316" },
];

const STATUSES = [
    { value: "1", label: "Active", color: "#22c55e" },
    { value: "0", label: "Inactive", color: "#6b7280" },
];

// ============ Custom Dropdown ============

interface DropdownOption { value: string; label: string; color?: string; }

function CustomDropdown({
    label, placeholder, value, onChange, options, variant = "default", error,
}: {
    label: string; placeholder: string; value: string; onChange: (v: string) => void;
    options: DropdownOption[]; variant?: "default" | "priority" | "status";
    error?: string;
}) {
    const [open, setOpen] = useState(false);
    const ref = useRef<HTMLDivElement>(null);

    useEffect(() => {
        const handler = (e: MouseEvent) => {
            if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
        };
        document.addEventListener("mousedown", handler);
        return () => document.removeEventListener("mousedown", handler);
    }, []);

    const selected = options.find((o) => o.value === value);

    const renderSelected = () => {
        if (!selected) return <span className="text-foreground/30">{placeholder}</span>;
        if (variant === "priority") return (
            <span className="flex items-center gap-2">
                <FlagIcon color={selected.color!} />
                <span className="text-foreground">{selected.label}</span>
            </span>
        );
        if (variant === "status") return (
            <span className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full shrink-0" style={{ background: selected.color }} />
                <span className="text-foreground">{selected.label}</span>
            </span>
        );
        return <span className="text-foreground">{selected.label}</span>;
    };

    const renderOption = (opt: DropdownOption) => {
        if (variant === "priority") return (
            <span className="flex items-center gap-2.5">
                <FlagIcon color={opt.color!} />
                <span className="text-foreground/80">{opt.label}</span>
            </span>
        );
        if (variant === "status") return (
            <span
                className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full text-xs font-medium"
                style={{ background: `${opt.color}20`, color: opt.color }}
            >
                <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: opt.color }} />
                {opt.label}
            </span>
        );
        return <span className="text-foreground/80">{opt.label}</span>;
    };

    return (
        <div ref={ref} className="relative">
            <label className="block text-xs font-medium text-foreground/60 mb-1.5">{label}</label>
            <button
                type="button"
                onClick={() => setOpen(!open)}
                className={`w-full flex items-center justify-between px-3 py-2.5 text-sm bg-foreground/[0.04] border rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-500/50 focus:border-blue-500/50 transition hover:border-foreground/20 ${error ? "border-red-500 hover:border-red-500" : "border-foreground/10"}`}
            >
                {renderSelected()}
                <svg className={`w-4 h-4 text-foreground/30 transition-transform shrink-0 ${open ? "rotate-180" : ""}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
            </button>
            {open && (
                <div className="absolute z-50 mt-1 w-full min-w-[180px] bg-background border border-foreground/10 rounded-lg shadow-2xl overflow-hidden">
                    <div className="max-h-[240px] overflow-y-auto">
                        {options.map((opt) => (
                            <button
                                key={opt.value}
                                type="button"
                                onClick={() => { onChange(opt.value); setOpen(false); }}
                                className={`w-full text-left px-3 py-2.5 text-sm hover:bg-foreground/[0.06] transition flex items-center ${value === opt.value ? "bg-foreground/[0.04]" : ""}`}
                            >
                                {renderOption(opt)}
                            </button>
                        ))}
                    </div>
                </div>
            )}
            {error && <p className="text-[10px] font-medium text-red-500 mt-1">{error}</p>}
        </div>
    );
}

function FlagIcon({ color }: { color: string }) {
    return (
        <svg className="w-3.5 h-3.5 shrink-0" style={{ color }} viewBox="0 0 16 16" fill="currentColor">
            <path d="M2 1a1 1 0 0 1 1 1v1h6.5a1 1 0 0 1 .8.4l1.25 1.67a1 1 0 0 1 0 1.2L10.3 7.93a1 1 0 0 1-.8.4H3v6a1 1 0 1 1-2 0V2a1 1 0 0 1 1-1z" />
        </svg>
    );
}

// ============ Main Modal ============

export default function EditTaskModal({ isOpen, task, onClose, onTaskUpdated }: EditTaskModalProps) {
    const overlayRef = useRef<HTMLDivElement>(null);
    const [form, setForm] = useState<TaskFormData>({
        name: "", project_id: "", description: "",
        priority: "", due_date: "", estimated_hours: "", status: "1", assigned_to: "",
    });
    const [projects, setProjects] = useState<ProjectOption[]>([]);
    const [users, setUsers] = useState<UserOption[]>([]);
    const [taskStatuses, setTaskStatuses] = useState<TaskStatusOption[]>([]);
    const [errors, setErrors] = useState<Errors>({});
    const [submitting, setSubmitting] = useState(false);
    const [globalError, setGlobalError] = useState<string | null>(null);

    // Pre-populate form from task
    useEffect(() => {
        if (!isOpen || !task) return;
        setForm({
            name: task.name || "",
            project_id: task.project_id ? String(task.project_id) : "",
            description: task.description || "",
            priority: task.priority ? String(task.priority) : "",
            due_date: task.due_date ? task.due_date.split("T")[0] : "",
            estimated_hours: task.estimated_hours ? String(task.estimated_hours) : "",
            status: (task as any).status_id !== undefined && (task as any).status_id !== null
                ? String((task as any).status_id)
                : task.status !== undefined && task.status !== null ? String(task.status) : "",
            assigned_to: (task as any).assigned_to ? String((task as any).assigned_to) : "",
        });
        setErrors({});
        setGlobalError(null);
        apiGetAll<ProjectOption>("/api/projects")
            .then((data) => setProjects(data.map((p) => ({ id: String(p.id), name: p.name }))))
            .catch(() => { });
        apiGetAll<{ id: string; name: string }>("/api/users")
            .then((data) => setUsers(data.map((u) => ({ id: String(u.id), name: u.name || "" }))))
            .catch(() => { });
        apiGetAll<TaskStatusOption>("/api/task-statuses")
            .then((data) => setTaskStatuses(data.map((s) => ({ id: String(s.id), name: s.name, color: s.color }))))
            .catch(() => { });
    }, [isOpen, task]);

    useEffect(() => {
        if (!isOpen) return;
        const handleKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
        window.addEventListener("keydown", handleKey);
        return () => window.removeEventListener("keydown", handleKey);
    }, [isOpen, onClose]);

    const handleOverlayClick = (e: React.MouseEvent) => {
        if (e.target === overlayRef.current) onClose();
    };

    const updateField = useCallback((field: keyof TaskFormData, value: string) => {
        setForm((prev) => ({ ...prev, [field]: value }));
        if (errors[field]) {
            setErrors(prev => {
                const next = { ...prev };
                delete next[field];
                return next;
            });
        }
    }, [errors]);

    const validateForm = (): Errors => {
        const e: Errors = {};
        const valErr = validateSafeText(form.name, "Task Name", 150);
        if (valErr) e.name = valErr;
        else if (!form.name.trim()) e.name = "Please enter a task name";

        if (!form.project_id) e.project_id = "Please select a project";
        
        return e;
    };

    const handleSubmit = async () => {
        if (!task) return;
        const e = validateForm();
        if (Object.keys(e).length > 0) {
            setErrors(e);
            return;
        }

        setSubmitting(true);
        setGlobalError(null);
        setErrors({});
        try {
            const payload: Record<string, unknown> = {
                name: form.name.trim(),
                project_id: form.project_id ? Number(form.project_id) : undefined,
                description: form.description || undefined,
                priority: form.priority ? Number(form.priority) : undefined,
                status_id: form.status ? Number(form.status) : undefined,
                assigned_to: form.assigned_to ? Number(form.assigned_to) : undefined,
                estimated_hours: form.estimated_hours ? parseFloat(form.estimated_hours) : undefined,
                due_date: form.due_date || undefined,
            };

            await apiPut(`/api/tasks/${task.id}`, payload);
            markMetricsChanged("task-updated");
            onTaskUpdated?.();
            onClose();
        } catch (err: any) {
            setGlobalError(err.message || "Failed to update task");
            if (err.details && typeof err.details === "object") {
                setErrors(err.details);
            }
        } finally {
            setSubmitting(false);
        }
    };

    if (!isOpen || !task) return null;

    return (
        <div
            ref={overlayRef}
            onClick={handleOverlayClick}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 dark:bg-black/60 backdrop-blur-sm p-4"
        >
            <div className="relative w-full max-w-[720px] max-h-[90vh] overflow-y-auto rounded-2xl border border-foreground/10 bg-background shadow-2xl">
                {/* Header */}
                <div className="sticky top-0 z-10 bg-background flex items-start justify-between p-6 pb-2 border-b border-foreground/5">
                    <div>
                        <h2 className="text-lg font-bold text-foreground">Edit Task</h2>
                        <p className="text-xs text-foreground/40 mt-0.5">Update task details below.</p>
                    </div>
                    <button onClick={onClose} className="p-1 rounded-lg hover:bg-foreground/10 transition text-foreground/50 hover:text-foreground">
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                {/* Body */}
                <div className="p-6 space-y-5">
                    {globalError && (
                        <div className="p-3 rounded-lg bg-red-500/15 border border-red-500/30 text-red-600 dark:text-red-400 text-sm">{globalError}</div>
                    )}

                    <Section title="Task Details">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                            <InputField 
                                label="Task Name" 
                                placeholder="e.g. Create Dashboard UI" 
                                value={form.name} 
                                onChange={(v) => updateField("name", v)} 
                                hint="Only letters, numbers, spaces and basic punctuation (- ' . ) are allowed." 
                                error={errors.name}
                            />
                            <CustomDropdown 
                                label="Project" 
                                placeholder="Select Project" 
                                value={form.project_id} 
                                onChange={(v) => updateField("project_id", v)} 
                                options={projects.map((p) => ({ value: p.id, label: p.name }))} 
                                error={errors.project_id}
                            />
                        </div>
                        <div>
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">Description <span className="text-foreground/30">(Optional)</span></label>
                            <textarea
                                value={form.description}
                                onChange={(e) => updateField("description", e.target.value)}
                                placeholder="Add task details, requirements, or notes..."
                                rows={3}
                                className="w-full px-3 py-2.5 text-sm bg-foreground/[0.04] border border-foreground/10 rounded-lg text-foreground placeholder-foreground/25 focus:outline-none focus:ring-1 focus:ring-blue-500/50 focus:border-blue-500/50 transition resize-none"
                            />
                        </div>
                    </Section>

                    <Section title="Priority & Scheduling">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                            <CustomDropdown label="Priority" placeholder="Select Priority" value={form.priority} onChange={(v) => updateField("priority", v)} options={PRIORITIES} variant="priority" />
                            <div>
                                <label className="block text-xs font-medium text-foreground/60 mb-1.5">Due Date</label>
                                <input
                                    type="date"
                                    value={form.due_date}
                                    onChange={(e) => updateField("due_date", e.target.value)}
                                    className="w-full px-3 py-2.5 text-sm bg-foreground/[0.04] border border-foreground/10 rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-blue-500/50 focus:border-blue-500/50 transition"
                                />
                            </div>
                        </div>
                        <InputField label="Estimated Effort" placeholder="e.g. 8h" value={form.estimated_hours} onChange={(v) => updateField("estimated_hours", v)} />
                    </Section>

                    <Section title="Assignment & Status">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                            <CustomDropdown
                                label="Status"
                                placeholder="Select Status"
                                value={form.status}
                                onChange={(v) => updateField("status", v)}
                                options={(taskStatuses.length ? taskStatuses.map((s) => ({ value: s.id, label: s.name, color: s.color || "#3b82f6" })) : STATUSES)}
                                variant="status"
                            />
                            <div>
                                <label className="block text-xs font-medium text-foreground/60 mb-1.5">Assigned To</label>
                                <select
                                    value={form.assigned_to}
                                    onChange={(e) => updateField("assigned_to", e.target.value)}
                                    className="w-full px-3 py-2.5 text-sm bg-foreground/[0.04] border border-foreground/10 rounded-lg text-foreground outline-none focus:ring-1 focus:ring-blue-500/50"
                                >
                                    <option value="">Select Assignee</option>
                                    {users.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                                </select>
                            </div>
                        </div>
                    </Section>
                </div>

                {/* Footer */}
                <div className="sticky bottom-0 bg-background flex items-center justify-end gap-3 p-6 pt-4 border-t border-foreground/5">
                    <button onClick={onClose} className="px-5 py-2.5 text-sm font-medium rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">
                        Cancel
                    </button>
                    <button
                        onClick={handleSubmit}
                        disabled={submitting}
                        className="px-5 py-2.5 text-sm font-medium rounded-lg bg-foreground text-background hover:opacity-90 transition disabled:opacity-40"
                    >
                        {submitting ? "Updating..." : "Update Task"}
                    </button>
                </div>
            </div>
        </div>
    );
}

// ============ Sub-components ============

function Section({ title, children }: { title: string; children: React.ReactNode }) {
    return (
        <div className="rounded-xl border border-foreground/8 p-4 space-y-4">
            <h3 className="text-sm font-semibold text-foreground">{title}</h3>
            {children}
        </div>
    );
}

function InputField({ label, placeholder, value, onChange, hint, error }: { label: string; placeholder: string; value: string; onChange: (v: string) => void; hint?: string; error?: string; }) {
    return (
        <div>
            <label className="block text-xs font-medium text-foreground/60 mb-1.5">{label}</label>
            <input
                type="text"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                placeholder={placeholder}
                className={`w-full px-3 py-2.5 text-sm bg-foreground/[0.04] border rounded-lg text-foreground placeholder-foreground/25 focus:outline-none focus:ring-1 focus:ring-blue-500/50 focus:border-blue-500/50 transition ${error ? "border-red-500" : "border-foreground/10"}`}
            />
            {error && <p className="text-[10px] font-medium text-red-500 mt-1">{error}</p>}
            {hint && !error && <p className="text-[10px] text-foreground/40 mt-1">{hint}</p>}
        </div>
    );
}
