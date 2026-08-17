"use client";

import { useState, useEffect } from "react";
import { createProject, updateProject } from "@/services/projects";
import { getClients } from "@/services/clients";
import { apiGetAll, apiGet } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import type { Project, ProjectCreate, ProjectUpdate, Client, ProjectType, User, Country } from "@/types/api";
import { StatusToggle } from "@/components/timesheet/StatusToggle";

//     Inline field error                                                        
function FieldError({ msg }: { msg?: string }) {
    if (!msg) return null;
    return <p className="text-xs text-red-500 mt-1">{msg}</p>;
}

//     Field wrapper                                                             
function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
    return (
        <div className="space-y-1">
            <label className="text-xs font-medium text-foreground/70">
                {label} {required && <span className="text-red-400">*</span>}
            </label>
            {children}
        </div>
    );
}

const base = "w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition";
const inputCls = (err?: string) => `${base} ${err ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/50"}`;
const selectCls = (err?: string) => inputCls(err) + " cursor-pointer";

//     Project Form                                                              
interface ProjectFormData {
    name: string;
    short_name: string;
    code: string;
    status: string;
    client_id: string;
    project_type_id: string;
    billing_type: string;
    budget_hours: string;
    budget_cost: string;
    start_date: string;
    end_date: string;
    project_manager_id: string;
    description: string;
    country_code: string;
    milestone: boolean;
    epic: boolean;
    sprint: boolean;
    timesheet: boolean;
    task: boolean;
}

type Errors = Partial<Record<keyof ProjectFormData, string>>;

const EMPTY_FORM: ProjectFormData = {
    name: "",
    short_name: "",
    code: "",
    status: "1",
    client_id: "",
    project_type_id: "",
    billing_type: "",
    budget_hours: "",
    budget_cost: "",
    start_date: "",
    end_date: "",
    project_manager_id: "",
    description: "",
    country_code: "",
    milestone: true,   // default ON
    epic: false,
    sprint: false,
    timesheet: false,  // irrelevant — always forced to 1 in buildPayload
    task: false,
};

const BILLING_TYPES = ["Fixed", "Hourly"];

function validate(f: ProjectFormData): Errors {
    const e: Errors = {};
    if (!f.name.trim()) e.name = "Project name is required.";
    else if (f.name.trim().length < 2) e.name = "Must be at least 2 characters.";
    
    if (!f.client_id) e.client_id = "Client is required.";
    if (!f.project_type_id) e.project_type_id = "Project type is required.";
    if (!f.project_manager_id) e.project_manager_id = "Project manager is required.";
    if (!f.country_code) e.country_code = "Country is required.";
    
    return e;
}

function buildPayload(form: ProjectFormData) {
    return {
        name: form.name.trim(),
        short_name: form.short_name.trim() || undefined,
        status: Number(form.status),
        code: form.code.trim(),
        client_id: Number(form.client_id),
        project_type_id: Number(form.project_type_id),
        billing_type: form.billing_type || undefined,
        budget_hours: form.budget_hours ? Number(form.budget_hours) : undefined,
        budget_cost: form.budget_cost ? Number(form.budget_cost) : undefined,
        start_date: form.start_date || undefined,
        end_date: form.end_date || undefined,
        project_manager_id: Number(form.project_manager_id),
        description: form.description.trim() || undefined,
        country_code: form.country_code || undefined,
        settings: {
            milestone: form.milestone ? 1 : 0,
            epic: form.epic ? 1 : 0,
            sprint: form.sprint ? 1 : 0,
            timesheet: 1,  // Always mandatory — never change
            task: form.task ? 1 : 0,
        }
    };
}

function ProjectFormBody({ form, setForm, errors, clearErr, clients, projectTypes, users, countries }: {
    form: ProjectFormData; setForm: (f: ProjectFormData) => void;
    errors: Errors; clearErr: (k: keyof ProjectFormData) => void;
    clients: Client[]; projectTypes: ProjectType[]; users: User[]; countries: Country[];
}) {
    const upd = (key: keyof ProjectFormData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
        setForm({ ...form, [key]: e.target.value });
        clearErr(key);
    };

    return (
        <div className="space-y-5 px-6 py-4 overflow-y-auto max-h-[65vh]">
            <div>
                <p className="text-xs font-bold text-foreground/50 uppercase tracking-widest mb-3">Project Basics</p>
                <div className="grid grid-cols-2 gap-3">
                    <Field label="Project Name" required>
                        <input className={inputCls(errors.name)} value={form.name} onChange={upd("name")} placeholder="Enter Project Name" />
                        <FieldError msg={errors.name} />
                    </Field>
                    <Field label="Short Name">
                        <input className={inputCls(errors.short_name)} value={form.short_name} onChange={upd("short_name")} placeholder="Enter Short Name" />
                        <FieldError msg={errors.short_name} />
                    </Field>

                    <Field label="Status">
                        <div className="pt-2">
                            <StatusToggle
                                value={Number(form.status)}
                                onChange={(next) => setForm({ ...form, status: String(next) })}
                            />
                        </div>
                    </Field>
                    <Field label="Client" required>
                        <SearchableDropdown 
                            value={form.client_id}
                            onChange={(v) => { setForm({...form, client_id: v}); clearErr("client_id"); }}
                            options={clients.map(c => ({ id: c.id, name: c.name }))}
                            placeholder="Select Client"
                            error={errors.client_id}
                            className="!space-y-0"
                        />
                    </Field>
                    <Field label="Project Type" required>
                        <SearchableDropdown 
                            value={form.project_type_id}
                            onChange={(v) => { setForm({...form, project_type_id: v}); clearErr("project_type_id"); }}
                            options={projectTypes.map(t => ({ id: t.id, name: t.name }))}
                            placeholder="Select Project Type"
                            error={errors.project_type_id}
                            className="!space-y-0"
                        />
                    </Field>
                    <Field label="Project Manager" required>
                        <SearchableDropdown 
                            value={form.project_manager_id}
                            onChange={(v) => { setForm({...form, project_manager_id: v}); clearErr("project_manager_id"); }}
                            options={users.map(u => ({ id: u.id, name: u.name }))}
                            placeholder="Select Manager"
                            error={errors.project_manager_id}
                            className="!space-y-0"
                        />
                    </Field>
                    <Field label="Country" required>
                        <SearchableDropdown 
                            value={form.country_code}
                            onChange={(v) => { setForm({...form, country_code: v}); clearErr("country_code"); }}
                            options={countries.map(c => ({ id: c.id_code, name: `${c.name} (${c.id_code})` }))}
                            placeholder="Select Country"
                            error={errors.country_code}
                            className="!space-y-0"
                        />
                    </Field>
                </div>
            </div>
            <div>
                <p className="text-xs font-bold text-foreground/50 uppercase tracking-widest mb-3">Financial & Schedule</p>
                <div className="grid grid-cols-2 gap-3">
                    <Field label="Billing Type">
                        <select className={selectCls()} value={form.billing_type} onChange={upd("billing_type")}>
                            <option value="">Select Billing Type</option>
                            {BILLING_TYPES.map((b) => <option key={b} value={b}>{b}</option>)}
                        </select>
                    </Field>
                    <Field label="Budget Hours">
                        <input type="number" step="0.01" className={inputCls()} value={form.budget_hours} onChange={upd("budget_hours")} placeholder="0.00" />
                    </Field>
                    <Field label="Budget Cost">
                        <input type="number" step="0.01" className={inputCls()} value={form.budget_cost} onChange={upd("budget_cost")} placeholder="0.00" />
                    </Field>
                    <Field label="Start Date">
                        <input type="date" className={inputCls()} value={form.start_date} onChange={upd("start_date")} />
                    </Field>
                    <Field label="Expected End Date">
                        <input type="date" className={inputCls()} value={form.end_date} onChange={upd("end_date")} min={form.start_date || undefined} />
                    </Field>
                    <div className="col-span-2 mt-2">
                        <p className="text-xs font-bold text-foreground/50 uppercase tracking-widest mb-3">Project Settings</p>
                        <div className="flex flex-wrap gap-4 mb-4">
                            <label className="flex items-center gap-2 text-xs text-foreground/80 cursor-pointer">
                                <input type="checkbox" checked={form.milestone} onChange={(e) => setForm({ ...form, milestone: e.target.checked })} className="rounded border-foreground/20 text-blue-600 focus:ring-blue-500/20" />
                                Milestone
                            </label>
                            <label className="flex items-center gap-2 text-xs text-foreground/80 cursor-pointer">
                                <input type="checkbox" checked={form.epic} onChange={(e) => setForm({ ...form, epic: e.target.checked })} className="rounded border-foreground/20 text-blue-600 focus:ring-blue-500/20" />
                                Epic
                            </label>
                            <label className="flex items-center gap-2 text-xs text-foreground/80 cursor-pointer">
                                <input type="checkbox" checked={form.sprint} onChange={(e) => setForm({ ...form, sprint: e.target.checked })} className="rounded border-foreground/20 text-blue-600 focus:ring-blue-500/20" />
                                Sprint
                            </label>
                            <label className="flex items-center gap-2 text-xs text-foreground/60 cursor-not-allowed" title="Timesheet is always required and cannot be disabled">
                                <input type="checkbox" checked disabled className="rounded border-foreground/20 text-blue-600 focus:ring-blue-500/20 opacity-60" />
                                Timesheet <span className="text-[10px] text-blue-400 font-semibold">(Always ON)</span>
                            </label>
                            <label className="flex items-center gap-2 text-xs text-foreground/80 cursor-pointer">
                                <input type="checkbox" checked={form.task} onChange={(e) => setForm({ ...form, task: e.target.checked })} className="rounded border-foreground/20 text-blue-600 focus:ring-blue-500/20" />
                                Task
                            </label>
                        </div>
                        <Field label="Description (Optional)">
                            <textarea className={inputCls() + " resize-none"} rows={3} value={form.description} onChange={upd("description")} placeholder="Some information to be noted related to Project" />
                        </Field>
                    </div>
                </div>
            </div>
        </div>
    );
}

const CloseBtn = ({ onClose }: { onClose: () => void }) => (
    <button onClick={onClose} className="text-foreground/40 hover:text-foreground transition p-1 mt-0.5">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
    </button>
);
const SaveBtn = ({ saving, onClick }: { saving: boolean; onClick: () => void }) => (
    <button onClick={onClick} disabled={saving} className="px-4 py-2 text-xs rounded-lg bg-blue-600 text-white font-semibold hover:bg-blue-500 disabled:opacity-50 transition flex items-center gap-1.5">
        {saving ? <><svg className="animate-spin" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>Saving...</> : "Save Changes"}
    </button>
);

//     Add Project Modal                                                         
export function AddProjectModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
    const [form, setForm] = useState<ProjectFormData>(EMPTY_FORM);
    const [errors, setErrors] = useState<Errors>({});
    const [apiError, setApiError] = useState<string | null>(null);
    const [clients, setClients] = useState<Client[]>([]);
    const [projectTypes, setProjectTypes] = useState<ProjectType[]>([]);
    const [users, setUsers] = useState<User[]>([]);
    const [countries, setCountries] = useState<Country[]>([]);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        getClients().then(setClients).catch(() => { });
        apiGetAll<ProjectType>("/api/project-types").then(setProjectTypes).catch(() => { });
        apiGetAll<User>("/api/users").then(setUsers).catch(() => { });
        apiGet<Country[]>("/api/countries").then(setCountries).catch(() => { });
    }, []);

    const clearErr = (k: keyof ProjectFormData) => setErrors(prev => { const n = { ...prev }; delete n[k]; return n; });

    const handleSubmit = async () => {
        const e = validate(form);
        if (Object.keys(e).length) { setErrors(e); return; }
        setSaving(true); setApiError(null);
        try {
            await createProject(buildPayload(form) as ProjectCreate);
            onCreated(); onClose();
        } catch (ex: unknown) {
            if (ex instanceof ApiError && ex.status === 409) {
                setErrors({ name: ex.message });
            } else {
                setApiError(ex instanceof Error ? ex.message : "Failed to create project");
            }
            setSaving(false);
        }
    };

    return (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4" onClick={onClose}>
            <div className="w-full max-w-[560px] rounded-2xl border border-foreground/10 bg-background shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-start justify-between px-6 pt-5 pb-4 border-b border-foreground/10">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Add Project</h2>
                        <p className="text-xs text-foreground/50 mt-0.5">Create and manage project information, tasks, and team details.</p>
                    </div>
                    <CloseBtn onClose={onClose} />
                </div>
                {apiError && <div className="mx-6 mt-4 text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{apiError}</div>}
                <ProjectFormBody form={form} setForm={setForm} errors={errors} clearErr={clearErr} clients={clients} projectTypes={projectTypes} users={users} countries={countries} />
                <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-foreground/10">
                    <button onClick={onClose} className="px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Discard</button>
                    <SaveBtn saving={saving} onClick={handleSubmit} />
                </div>
            </div>
        </div>
    );
}

//     Edit Project Modal                                                        
export function EditProjectModal({ project, onClose, onSaved }: { project: Project; onClose: () => void; onSaved: () => void }) {
    const [form, setForm] = useState<ProjectFormData>({
        name: project.name ?? "",
        short_name: project.short_name ?? "",
        code: (project as any).code ?? "",
        status: String((project as any).status ?? 1),
        client_id: String(project.client_id ?? ""),
        project_type_id: String((project as any).project_type_id ?? ""),
        billing_type: (project as any).billing_type ?? "",
        budget_hours: String((project as any).budget_hours ?? ""),
        budget_cost: String((project as any).budget_cost ?? ""),
        start_date: project.start_date ?? "",
        end_date: project.end_date ?? "",
        project_manager_id: String((project as any).project_manager_id ?? ""),
        description: (project as any).description ?? "",
        country_code: project.country_code ?? "",
        epic: (project as any).settings?.epic === 1,
        sprint: (project as any).settings?.sprint === 1,
        timesheet: (project as any).settings?.timesheet === 1,
        task: (project as any).settings?.task === 1,
        milestone: (project as any).settings?.milestone === 1,
    });
    const [errors, setErrors] = useState<Errors>({});
    const [apiError, setApiError] = useState<string | null>(null);
    const [clients, setClients] = useState<Client[]>([]);
    const [projectTypes, setProjectTypes] = useState<ProjectType[]>([]);
    const [users, setUsers] = useState<User[]>([]);
    const [countries, setCountries] = useState<Country[]>([]);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        getClients().then(setClients).catch(() => { });
        apiGetAll<ProjectType>("/api/project-types").then(setProjectTypes).catch(() => { });
        apiGetAll<User>("/api/users").then(setUsers).catch(() => { });
        apiGet<Country[]>("/api/countries").then(setCountries).catch(() => { });
    }, []);

    const clearErr = (k: keyof ProjectFormData) => setErrors(prev => { const n = { ...prev }; delete n[k]; return n; });

    const handleSave = async () => {
        const e = validate(form);
        if (Object.keys(e).length) { setErrors(e); return; }
        setSaving(true); setApiError(null);
        try {
            await updateProject(project.id, buildPayload(form) as ProjectUpdate);
            onSaved(); onClose();
        } catch (ex: unknown) {
            if (ex instanceof ApiError && ex.status === 409) {
                setErrors({ name: ex.message });
            } else {
                setApiError(ex instanceof Error ? ex.message : "Failed to update project");
            }
            setSaving(false);
        }
    };

    return (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4" onClick={onClose}>
            <div className="w-full max-w-[560px] rounded-2xl border border-foreground/10 bg-background shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-start justify-between px-6 pt-5 pb-4 border-b border-foreground/10">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Edit Project</h2>
                        <p className="text-xs text-foreground/50 mt-0.5">Edit project information, tasks, and team details.</p>
                    </div>
                    <CloseBtn onClose={onClose} />
                </div>
                {apiError && <div className="mx-6 mt-4 text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{apiError}</div>}
                <ProjectFormBody form={form} setForm={setForm} errors={errors} clearErr={clearErr} clients={clients} projectTypes={projectTypes} users={users} countries={countries} />
                <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-foreground/10">
                    <button onClick={onClose} className="px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Discard</button>
                    <SaveBtn saving={saving} onClick={handleSave} />
                </div>
            </div>
        </div>
    );
}
