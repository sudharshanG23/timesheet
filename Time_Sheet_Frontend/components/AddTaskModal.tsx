"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import { apiGet, apiGetAll, apiPost, apiUpload } from "@/services/api";
import RichTextEditor from "@/components/RichTextEditor";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { validateSafeText } from "@/utils/validation";
import type { TaskStatusBoard } from "@/types/api";
import { useProject } from "@/contexts/ProjectContext";
import { markMetricsChanged } from "@/services/metricRevision";

// ============ Types ============

interface ProjectOption { id: string; name: string; project_manager_id?: string; }
interface MilestoneOption { id: string; name: string; project_id: string; }
interface SprintOption { id: string; name: string; project_id: string; }
interface EpicOption { id: string; name: string; project_id: string; }
interface UserOption { id: string; name: string; avatar_url?: string; email?: string; }

interface TaskFormData {
    name: string;
    project_id: string;
    milestone_id: string;
    sprint_id: string;
    epic_id: string;
    description: string;
    priority: string;
    start_date: string;
    due_date: string;
    estimated_hours: string;
    status: string;
    assigned_to: string;
    reporting_to: string;
    project_manager_id: string;
    parent_task_id?: string;
    allow_delegate: number;
}

type Errors = Partial<Record<keyof TaskFormData, string>>;

interface AddTaskModalProps {
    isOpen: boolean;
    onClose: () => void;
    onTaskCreated?: () => void;
    prefillTemplate?: TaskTemplate | null;
    initialValues?: Partial<TaskFormData> | null;
}

interface TaskTemplate {
    id: string;
    name: string;
    priority?: string;
    status?: string;
    description?: string;
    estimated_hours?: number;
}

// ============ Main Modal ============

function createDefaultTaskForm(): TaskFormData {
    return {
        name: "", project_id: "", milestone_id: "", sprint_id: "", epic_id: "",
        description: "", priority: "2", start_date: "", due_date: "",
        estimated_hours: "", status: "", assigned_to: "", reporting_to: "",
        project_manager_id: "", allow_delegate: 0,
    };
}

export default function AddTaskModal({ isOpen, onClose, onTaskCreated, prefillTemplate, initialValues }: AddTaskModalProps) {
    const { activeProjectId } = useProject();
    const overlayRef = useRef<HTMLDivElement>(null);
    const [form, setForm] = useState<TaskFormData>(() => createDefaultTaskForm());

    const [projects, setProjects] = useState<ProjectOption[]>([]);
    const [milestones, setMilestones] = useState<MilestoneOption[]>([]);
    const [sprints, setSprints] = useState<SprintOption[]>([]);
    const [epics, setEpics] = useState<EpicOption[]>([]);
    const [users, setUsers] = useState<UserOption[]>([]);
    const [taskStatuses, setTaskStatuses] = useState<TaskStatusBoard[]>([]);
    const [errors, setErrors] = useState<Errors>({});
    const [submitting, setSubmitting] = useState(false);
    const [globalError, setGlobalError] = useState<string | null>(null);
    const [attachments, setAttachments] = useState<File[]>([]);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const now = new Date();
    const formattedDate = `${now.getMonth() + 1}/${now.getDate()}/${now.getFullYear()}`;

    // Load options
    useEffect(() => {
        if (!isOpen) return;
        setAttachments([]);
        setErrors({});
        setGlobalError(null);
        setForm({
            ...createDefaultTaskForm(),
            project_id: activeProjectId ? String(activeProjectId) : "",
            ...(initialValues ?? {}),
            ...(prefillTemplate
                ? {
                    name: prefillTemplate.name || "",
                    description: prefillTemplate.description || "",
                    priority: prefillTemplate.priority || "2",
                    estimated_hours: prefillTemplate.estimated_hours?.toString() || "",
                }
                : {}),
        });
        apiGetAll<ProjectOption>("/api/projects").then(setProjects).catch(() => { });
        apiGetAll<UserOption>("/api/users").then(setUsers).catch(() => { });
        apiGetAll<MilestoneOption>("/api/milestones").then(setMilestones).catch(() => { });
        apiGetAll<SprintOption>("/api/sprints").then(setSprints).catch(() => { });
        apiGetAll<EpicOption>("/api/epics").then(setEpics).catch(() => { });
        apiGetAll<TaskStatusBoard>("/api/task-statuses", { sort_by: "sequence", sort_order: "asc" })
            .then((statuses) => {
                setTaskStatuses(statuses);
                setForm((prev: TaskFormData) => {
                    const matchingCurrent = statuses.some((status) => String(status.id) === String(prev.status));
                    if (matchingCurrent) return prev;

                    const templateStatus = (prefillTemplate?.status || "").trim().toLowerCase();
                    const preferred =
                        statuses.find((status) => status.name.trim().toLowerCase() === templateStatus) ||
                        statuses.find((status) => ["to do", "todo", "backlog", "in progress", "active"].includes(status.name.trim().toLowerCase())) ||
                        statuses[0];

                    return preferred ? { ...prev, status: String(preferred.id) } : prev;
                });
            })
            .catch(() => { });

    }, [activeProjectId, isOpen, prefillTemplate, initialValues]);

    const updateField = (field: keyof TaskFormData, value: string) => {
        setForm((prev: TaskFormData) => {
            const next = { ...prev, [field]: value };

            // Auto-populate reporter when project changes
            if (field === "project_id" && value) {
                const proj = projects.find((p: ProjectOption) => String(p.id) === String(value));
                if (proj?.project_manager_id) {
                    if (!next.reporting_to) next.reporting_to = String(proj.project_manager_id);
                }
            }

            return next;
        });
        if (errors[field]) {
            setErrors((prev: Errors) => {
                const next = { ...prev };
                delete next[field];
                return next;
            });
        }
    };

    const validateForm = (): Errors => {
        const e: Errors = {};
        const valErr = validateSafeText(form.name, "Task Name", 150);
        if (valErr) e.name = valErr;
        else if (!form.name.trim()) e.name = "Please enter a task name";

        if (!form.project_id) e.project_id = "Please select a project";

        if (form.start_date && form.due_date && form.start_date > form.due_date) {
            e.due_date = "Due date cannot be before start date";
        }

        return e;
    };

    const handleSubmit = async (asDraft: boolean) => {
        const e = validateForm();
        if (Object.keys(e).length > 0) {
            setErrors(e);
            return;
        }

        setSubmitting(true);
        setGlobalError(null);
        setErrors({});
        try {
            const reqData: any = {
                name: form.name.trim(),
                description: form.description,
                priority: Number(form.priority),
                project_id: Number(form.project_id),
            };

            const statusId = Number(form.status);
            if (Number.isFinite(statusId) && statusId > 0) reqData.status_id = statusId;

            if (form.milestone_id) reqData.milestone_id = Number(form.milestone_id);
            if (form.sprint_id) reqData.sprint_id = Number(form.sprint_id);
            if (form.epic_id) reqData.epic_id = form.epic_id;
            if (form.start_date) reqData.start_date = form.start_date;
            if (form.due_date) reqData.due_date = form.due_date;
            if (form.estimated_hours) reqData.estimated_hours = parseFloat(form.estimated_hours);
            if (form.assigned_to) reqData.assigned_to = Number(form.assigned_to);
            if (form.reporting_to) reqData.reporting_to = Number(form.reporting_to);
            if (form.parent_task_id) reqData.parent_task_id = Number(form.parent_task_id);
            reqData.allow_delegate = form.allow_delegate;

            const createdTask: any = await apiPost("/api/tasks", reqData);
            markMetricsChanged("task-created");
            
            // Upload attachments if any
            if (attachments.length > 0) {
                for (const file of attachments) {
                    const formData = new FormData();
                    formData.append("file", file);
                    try {
                        await apiUpload(`/api/tasks/${createdTask.id}/attachments`, formData);
                    } catch (uploadErr) {
                        console.error("Failed to upload attachment:", file.name, uploadErr);
                        // We continue uploading other files even if one fails
                    }
                }
            }

            onTaskCreated?.();
            onClose();
        } catch (ex: any) {
            setGlobalError(ex.message || "Failed to create task. Please check your inputs.");
            if (ex.details && typeof ex.details === "object") {
                setErrors(ex.details);
            }
        } finally {
            setSubmitting(false);
        }
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files) {
            const newFiles = Array.from(e.target.files);
            setAttachments((prev: File[]) => [...prev, ...newFiles]);
        }
    };

    const removeAttachment = (index: number) => {
        setAttachments((prev: File[]) => prev.filter((_, i: number) => i !== index));
    };

    if (!isOpen) return null;

    return (
        <div 
            ref={overlayRef}
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4"
            onClick={(e: React.MouseEvent<HTMLDivElement>) => e.target === overlayRef.current && onClose()}
        >
            <div className="bg-white rounded-3xl shadow-2xl w-full max-w-6xl max-h-[90vh] flex flex-col md:flex-row overflow-hidden border border-slate-200">
                
                {/* Main Content Area */}
                <div className="flex-1 flex flex-col min-w-0 bg-white">
                    {/* Header */}
                    <div className="px-8 py-4 border-b border-slate-100 flex items-center justify-between">
                        <div className="flex items-center gap-3">
                            <div className="px-2.5 py-1 bg-slate-100 rounded-md flex items-center gap-2">
                                <svg className="w-4 h-4 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                                </svg>
                                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">New Task</span>
                            </div>
                            <span className="text-xs text-slate-400 font-medium">Drafting New Task</span>
                        </div>
                        <button onClick={onClose} className="p-2 hover:bg-slate-50 rounded-full transition-colors text-slate-400 hover:text-slate-600">
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                            </svg>
                        </button>
                    </div>

                    {/* Scrollable Form */}
                    <div className="flex-1 overflow-y-auto px-8 py-6 space-y-8">
                        {globalError && (
                            <div className="p-4 bg-red-50 border border-red-100 rounded-xl text-red-600 text-sm flex items-center gap-3">
                                <svg className="w-5 h-5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                                {globalError}
                            </div>
                        )}

                        {/* Task Title */}
                        <div className="space-y-4">
                            <div className="flex items-center gap-4">
                                <div className="flex-1 space-y-1">
                                    <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest pl-1">
                                        Task Title {errors.name && <span className="text-red-500">*</span>}
                                    </label>
                                    <input 
                                        type="text"
                                        placeholder="Enter task name..."
                                        value={form.name}
                                        onChange={(e) => updateField("name", e.target.value)}
                                        className={`w-full text-3xl font-semibold text-slate-800 placeholder-slate-200 border-none focus:ring-0 p-0 ${errors.name ? "text-red-500 placeholder-red-200" : ""}`}
                                        autoFocus
                                    />
                                    {errors.name && <p className="text-[10px] font-medium text-red-500 pl-1">{errors.name}</p>}
                                </div>
                                <div className="shrink-0 w-48">
                                    <FieldWrapper label="Status">
                                        <SearchableDropdown
                                            value={form.status}
                                            onChange={(v) => updateField("status", v)}
                                            options={taskStatuses.map((status) => ({ id: String(status.id), name: status.name }))}
                                            placeholder="Select Status"
                                            className="!space-y-0"
                                        />
                                    </FieldWrapper>
                                </div>
                            </div>
                        </div>

                        {/* Description */}
                        <div className="space-y-2">
                            <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest pl-1">Description</label>
                            <div className="rounded-2xl border border-slate-100 bg-slate-50/30 overflow-hidden min-h-[350px]">
                                <RichTextEditor 
                                    value={form.description}
                                    onChange={(html) => updateField("description", html)}
                                    placeholder="Add task details, requirements, or notes..."
                                    minHeight="350px"
                                />
                            </div>
                        </div>
                        <div className="space-y-4">
                            <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest pl-1">ATTACHMENTS</label>
                            <div 
                                onClick={() => fileInputRef.current?.click()}
                                    className="border-2 border-dashed border-slate-200 rounded-2xl p-8 flex flex-col items-center justify-center gap-3 hover:border-blue-400 hover:bg-blue-50/30 transition-all cursor-pointer group"
                                >
                                    <div className="w-12 h-12 rounded-full bg-slate-50 flex items-center justify-center group-hover:bg-blue-100 transition-colors">
                                        <svg className="w-6 h-6 text-slate-400 group-hover:text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                                        </svg>
                                    </div>
                                    <div className="text-center">
                                        <p className="text-sm font-bold text-slate-700">Click or drag files to upload</p>
                                        <p className="text-[10px] font-medium text-slate-400 mt-0.5 uppercase tracking-wider">Support PDF, Images, ZIP up to 25MB</p>
                                    </div>
                                    <input 
                                        type="file" 
                                        multiple 
                                        className="hidden" 
                                        ref={fileInputRef} 
                                        onChange={handleFileChange}
                                    />
                                </div>

                                {attachments.length > 0 && (
                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                        {attachments.map((file: File, idx: number) => (
                                            <div key={idx} className="flex items-center gap-3 p-3 bg-slate-50 rounded-xl border border-slate-100 group">
                                                <div className="w-10 h-10 rounded-lg bg-white flex items-center justify-center shadow-sm">
                                                    <FileIcon type={file.type} />
                                                </div>
                                                <div className="flex-1 min-w-0">
                                                    <p className="text-xs font-bold text-slate-800 truncate">{file.name}</p>
                                                    <p className="text-[10px] font-medium text-slate-400">{(file.size / 1024).toFixed(1)} KB</p>
                                                </div>
                                                <button 
                                                    onClick={(e: React.MouseEvent<HTMLButtonElement>) => { e.stopPropagation(); removeAttachment(idx); }}
                                                    className="p-1.5 text-slate-300 hover:text-red-500 transition-colors opacity-0 group-hover:opacity-100"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                                    </svg>
                                                </button>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>

                {/* Sidebar - Metadata & Actions */}
                <div className="w-full md:w-[380px] bg-slate-50/50 border-t md:border-t-0 md:border-l border-slate-100 flex flex-col">
                    <div className="flex-1 overflow-y-auto p-6 space-y-6">
                        <div className="space-y-4">
                            <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest border-b border-slate-100 pb-2">Assignment</h3>
                            
                            <FieldWrapper label="Project">
                                <SearchableDropdown 
                                    value={form.project_id}
                                    onChange={(v) => updateField("project_id", v)}
                                    options={projects.map((p: ProjectOption) => ({ id: p.id, name: p.name }))}
                                    placeholder="Select Project"
                                    className="!space-y-0"
                                    error={errors.project_id}
                                />
                            </FieldWrapper>

                            <FieldWrapper label="Assignee">
                                <SearchableDropdown 
                                    value={form.assigned_to}
                                    onChange={(v) => updateField("assigned_to", v)}
                                    options={users.map((u: UserOption) => ({ id: u.id, name: u.name }))}
                                    placeholder="Unassigned"
                                    className="!space-y-0"
                                    error={errors.assigned_to}
                                />
                            </FieldWrapper>

                            <FieldWrapper label="Reporting To">
                                <SearchableDropdown 
                                    value={form.reporting_to}
                                    onChange={(v) => updateField("reporting_to", v)}
                                    options={users.map((u: UserOption) => ({ id: u.id, name: u.name }))}
                                    placeholder="No reporter"
                                    className="!space-y-0"
                                    error={errors.reporting_to}
                                />
                            </FieldWrapper>

                            <FieldWrapper label="Milestone">
                                <SearchableDropdown 
                                    value={form.milestone_id}
                                    onChange={(v) => updateField("milestone_id", v)}
                                    options={milestones.filter((m: MilestoneOption) => !form.project_id || String(m.project_id) === String(form.project_id)).map((m: MilestoneOption) => ({ id: m.id, name: m.name }))}
                                    placeholder="No Milestone"
                                    className="!space-y-0"
                                    error={errors.milestone_id}
                                />
                            </FieldWrapper>

                            <FieldWrapper label="Sprint">
                                <SearchableDropdown 
                                    value={form.sprint_id}
                                    onChange={(v) => updateField("sprint_id", v)}
                                    options={sprints.filter((s: SprintOption) => !form.project_id || String(s.project_id) === String(form.project_id)).map((s: SprintOption) => ({ id: s.id, name: s.name }))}
                                    placeholder="No Sprint"
                                    className="!space-y-0"
                                    error={errors.sprint_id}
                                />
                            </FieldWrapper>

                            <FieldWrapper label="Epic">
                                <SearchableDropdown 
                                    value={form.epic_id}
                                    onChange={(v) => updateField("epic_id", v)}
                                    options={epics.filter((e: EpicOption) => !form.project_id || String(e.project_id) === String(form.project_id)).map((e: EpicOption) => ({ id: e.id, name: e.name }))}
                                    placeholder="No Epic"
                                    className="!space-y-0"
                                    error={errors.epic_id}
                                />
                            </FieldWrapper>

                            <div className="flex items-center gap-2 px-1 pt-2">
                                <input
                                    type="checkbox"
                                    id="allow_delegate"
                                    checked={form.allow_delegate === 1}
                                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm((prev: TaskFormData) => ({ ...prev, allow_delegate: e.target.checked ? 1 : 0 }))}
                                    className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                                />
                                <label htmlFor="allow_delegate" className="cursor-pointer select-none text-xs font-bold uppercase tracking-wider text-slate-600">
                                    Allow Delegate
                                </label>
                            </div>
                        </div>

                        <div className="space-y-4">
                            <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest border-b border-slate-100 pb-2">Scheduling</h3>
                            
                            <div className="grid grid-cols-2 gap-3">
                                <FieldWrapper label="Start Date">
                                    <input 
                                        type="date"
                                        value={form.start_date}
                                        onChange={(e) => updateField("start_date", e.target.value)}
                                        className="w-full px-2 py-2 bg-white border border-slate-200 rounded-xl text-xs font-medium text-slate-600 focus:ring-2 focus:ring-blue-500/10 outline-none"
                                    />
                                </FieldWrapper>
                                <FieldWrapper label="Due Date">
                                    <input 
                                        type="date"
                                        value={form.due_date}
                                        onChange={(e) => updateField("due_date", e.target.value)}
                                        className="w-full px-2 py-2 bg-white border border-slate-200 rounded-xl text-xs font-medium text-slate-600 focus:ring-2 focus:ring-blue-500/10 outline-none"
                                    />
                                </FieldWrapper>
                            </div>

                            <div className="grid grid-cols-2 gap-3">
                                <FieldWrapper label="Priority">
                                    <select 
                                        value={form.priority}
                                        onChange={(e) => updateField("priority", e.target.value)}
                                        className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-sm font-medium text-slate-700 focus:ring-2 focus:ring-blue-500/10 outline-none"
                                    >
                                        <option value="1">Low</option>
                                        <option value="2">Medium</option>
                                        <option value="3">High</option>
                                        <option value="4">Urgent</option>
                                    </select>
                                </FieldWrapper>
                                <FieldWrapper label="Est. Hours">
                                    <input 
                                        type="number"
                                        placeholder="0.0"
                                        value={form.estimated_hours}
                                        onChange={(e) => updateField("estimated_hours", e.target.value)}
                                        className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-sm font-medium text-slate-700 focus:ring-2 focus:ring-blue-500/10 outline-none"
                                    />
                                </FieldWrapper>
                            </div>
                        </div>

                    </div>

                    {/* Actions */}
                    <div className="p-6 bg-white border-t border-slate-100 space-y-3">
                        <button 
                            onClick={() => handleSubmit(false)}
                            disabled={submitting}
                            className="w-full py-4 bg-blue-600 hover:bg-blue-700 text-white rounded-2xl font-bold flex items-center justify-center gap-2 transition-all shadow-lg shadow-blue-500/20 active:scale-95 disabled:opacity-50"
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
                            </svg>
                            {submitting ? "Creating..." : "Create Task"}
                        </button>
                        <button 
                            onClick={onClose}
                            className="w-full py-2 text-slate-400 font-bold hover:text-slate-600 text-xs tracking-wide uppercase transition-colors"
                        >
                            Cancel
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}

// ============ Sub-components ============

function FileIcon({ type }: { type: string }) {
    if (type.startsWith("image/")) return (
        <svg className="w-5 h-5 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
    );
    if (type.includes("pdf")) return (
        <svg className="w-5 h-5 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
        </svg>
    );
    return (
        <svg className="w-5 h-5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
        </svg>
    );
}

function FieldWrapper({ label, children, error }: { label: string; children: React.ReactNode; error?: string }) {
    return (
        <div className="space-y-1.5 min-w-0">
            <label className={`text-[10px] font-extrabold uppercase tracking-widest pl-0.5 ${error ? "text-red-500" : "text-slate-400"}`}>{label}</label>
            {children}
            {error && <p className="text-[10px] font-medium text-red-500 pl-0.5">{error}</p>}
        </div>
    );
}

function ActivityItem({ author, time, content, initials, color }: { author: string; time: string; content: string; initials: string; color: string }) {
    return (
        <div className="p-4 bg-white rounded-2xl border border-slate-100 shadow-sm space-y-2">
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <div className={`w-6 h-6 rounded-full ${color} flex items-center justify-center text-[10px] font-bold text-white shadow-sm`}>
                        {initials}
                    </div>
                    <span className="text-xs font-bold text-slate-800">{author}</span>
                </div>
                <span className="text-[10px] font-medium text-slate-300">{time}</span>
            </div>
            <p className="text-xs text-slate-500 leading-relaxed pl-8 italic">{content}</p>
        </div>
    );
}
