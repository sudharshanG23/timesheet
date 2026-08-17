"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { createPortal } from "react-dom";
import { Pagination } from "@/components/ui/Pagination";
import { apiGet } from "@/services/api";
import { getUserProjects, exportUsers, updateUser, deleteUser, createUser, type UserProject } from "@/services/users";
import { getDepartments } from "@/services/departments";
import { getRoles } from "@/services/roles";
import { ApiError } from "@/lib/fetcher";
import type { User, UserCreate, Department, Role, Country } from "@/types/api";
import { HowItWorks } from "@/components/ui/HowItWorks";
import { validateSafeText } from "@/utils/validation";
import { addProjectUser } from "@/services/project-users";
import { StatusToggle } from "@/components/timesheet/StatusToggle";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";

// â”€â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function normalizeText(value: unknown, fallback = "Unknown"): string {
    if (typeof value === "string" && value.trim().length > 0) return value.trim();
    if (typeof value === "number") return String(value);
    return fallback;
}
function getInitials(name?: string | null) {
    const safeName = normalizeText(name);
    return safeName.split(/\s+/).filter(Boolean).map((n) => n[0]).join("").toUpperCase().slice(0, 2) || "UN";
}
function avatarBg(name?: string | null) {
    const safeName = normalizeText(name);
    const hue = safeName.split("").reduce((a, c) => a + c.charCodeAt(0), 0) % 360;
    return `hsl(${hue}, 60%, 45%)`;
}
function shortId(id: string | number) { return String(id).slice(0, 8).toUpperCase(); }
function fmtDate(d?: string | null) {
    if (!d) return "—";
    try {
        return new Date(d).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
    } catch {
        return String(d);
    }
}

// ─── RowMenu ──────────────────────────────────────────────────────────────────
function RowMenu({ onViewDetails, onRelatedProjects, onEdit, onLog, onDelete }: any) {
    const [open, setOpen] = useState(false);
    const [menuPosition, setMenuPosition] = useState({ top: 0, left: 0, openAbove: false });
    const btnRef = useRef<HTMLButtonElement>(null);
    const menuRef = useRef<HTMLDivElement>(null);

    const updateMenuPosition = useCallback(() => {
        if (!btnRef.current) return;
        const rect = btnRef.current.getBoundingClientRect();
        const menuHeight = 180;
        const openAbove = window.innerHeight - rect.bottom < menuHeight + 10;
        let top = openAbove ? rect.top - menuHeight - 6 : rect.bottom + 6;
        top = Math.max(8, Math.min(top, window.innerHeight - menuHeight - 8));
        const left = Math.max(8, Math.min(rect.right - 176, window.innerWidth - 176 - 8));
        setMenuPosition({ top, left, openAbove });
    }, []);

    useEffect(() => {
        if (!open) return undefined;
        updateMenuPosition();
        const onOutside = (e: MouseEvent) => {
            const target = e.target as Node;
            if (menuRef.current?.contains(target) || btnRef.current?.contains(target)) return;
            setOpen(false);
        };
        const onViewportChange = () => updateMenuPosition();
        document.addEventListener("mousedown", onOutside);
        window.addEventListener("resize", onViewportChange);
        window.addEventListener("scroll", onViewportChange, true);
        return () => {
            document.removeEventListener("mousedown", onOutside);
            window.removeEventListener("resize", onViewportChange);
            window.removeEventListener("scroll", onViewportChange, true);
        };
    }, [open, updateMenuPosition]);

    const handleToggle = (e: React.MouseEvent) => {
        e.stopPropagation();
        setOpen((current) => !current);
    };

    const item = (label: string, icon: React.ReactNode, action: () => void, danger = false) => (
        <button onClick={(e) => { e.stopPropagation(); setOpen(false); action(); }}
            className={`flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs transition hover:bg-foreground/10 ${danger ? "text-red-400 hover:text-red-300" : "text-foreground/80 hover:text-foreground"}`}>
            {icon}{label}
        </button>
    );

    return (
        <div className="relative flex justify-end">
            <button ref={btnRef} onClick={handleToggle}
                className="w-7 h-7 flex items-center justify-center rounded-md text-foreground/40 hover:text-foreground hover:bg-foreground/10 transition">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="5" r="1.5" /><circle cx="12" cy="12" r="1.5" /><circle cx="12" cy="19" r="1.5" /></svg>
            </button>
            {open && typeof document !== "undefined" ? createPortal(
                <div ref={menuRef} 
                    className={`fixed z-[120] w-48 rounded-xl border border-foreground/10 bg-background shadow-2xl py-1 overflow-hidden ${
                        menuPosition.openAbove ? "origin-bottom-right" : "origin-top-right"
                    }`}
                    style={{ top: menuPosition.top, left: menuPosition.left }}
                >
                    {item("View Details", <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" /><circle cx="12" cy="12" r="3" /></svg>, onViewDetails)}
                    {item("Related Projects", <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" /></svg>, onRelatedProjects)}
                    <div className="border-t border-foreground/10 my-1" />
                    {item("Edit Employee", <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>, onEdit)}
                    {item("Log", <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>, onLog)}
                    <div className="border-t border-foreground/10 my-1" />
                    {item("Remove Employee", <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><polyline points="3 6 5 6 21 6" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" /><path d="M9 6V4h6v2" /></svg>, onDelete, true)}
                </div>,
                document.body
            ) : null}
        </div>
    );
}

// ─── Toast ────────────────────────────────────────────────────────────────────
function Toast({ message, type, onDone }: { message: string; type: "success" | "error"; onDone: () => void }) {
    useEffect(() => { const t = setTimeout(onDone, 3000); return () => clearTimeout(t); }, [onDone]);
    return (
        <div className={`fixed bottom-6 right-6 z-[200] flex items-center gap-3 px-4 py-3 rounded-xl shadow-2xl border text-sm font-medium
            ${type === "success" ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-500" : "bg-red-500/10 border-red-500/30 text-red-400"}`}>
            {type === "success"
                ? <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><path d="M20 6L9 17l-5-5" /></svg>
                : <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>}
            {message}
        </div>
    );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────
function Skeleton() {
    return (
        <div className="space-y-5">
            <div className="flex items-center justify-between">
                <div className="h-8 w-44 bg-foreground/10 rounded animate-pulse" />
                <div className="h-9 w-32 bg-foreground/10 rounded-lg animate-pulse" />
            </div>
            <div className="rounded-xl border border-foreground/10 overflow-hidden">
                <div className="h-10 bg-foreground/5 border-b border-foreground/10" />
                {[1, 2, 3, 4, 5].map((i) => (
                    <div key={i} className="h-14 border-b border-foreground/5 px-4 flex items-center gap-4">
                        <div className="w-8 h-8 rounded-full bg-foreground/10 animate-pulse" />
                        <div className="h-4 w-32 bg-foreground/10 rounded animate-pulse" />
                        <div className="h-4 w-20 bg-foreground/10 rounded animate-pulse ml-auto" />
                        <div className="h-4 w-24 bg-foreground/10 rounded animate-pulse ml-4" />
                    </div>
                ))}
            </div>
        </div>
    );
}

// ─── Employee Details Panel ───────────────────────────────────────────────────
function EmployeeDetailsPanel({ employee, departments, onClose }: { employee: User; departments: Department[]; onClose: () => void }) {
    const deptName = departments.find(d => d.id === employee.department_id)?.name || "—";

    const row = (label: string, value?: string) => (
        <div className="flex justify-between py-2 border-b border-foreground/5 last:border-0">
            <span className="text-xs text-foreground/50">{label}</span>
            <span className="text-xs text-foreground/90 font-medium text-right max-w-[55%]">{value || "—"}</span>
        </div>
    );

    return (
        <div className="fixed inset-0 z-50 flex" onClick={onClose}>
            <div className="flex-1" />
            <div className="w-full max-w-[400px] h-full bg-background border-l border-foreground/10 shadow-2xl overflow-y-auto flex flex-col" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between px-5 py-4 border-b border-foreground/10 sticky top-0 bg-background z-10">
                    <button onClick={onClose} className="flex items-center gap-1.5 text-xs text-foreground/60 hover:text-foreground transition">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M19 12H5M12 5l-7 7 7 7" /></svg>
                        Go Back
                    </button>
                    <div className="w-8 h-8 rounded-full bg-foreground/5 flex items-center justify-center text-xs text-foreground/50">
                        {/* Placeholder for actions */}
                    </div>
                </div>

                <div className="flex flex-col items-center py-8 border-b border-foreground/10">
                    <div className="w-24 h-24 rounded-full flex items-center justify-center text-3xl font-bold text-white mb-3 shadow-lg" style={{ background: avatarBg(employee.name) }}>
                        {getInitials(employee.name)}
                    </div>
                    <h2 className="text-xl font-bold text-foreground">{employee.name}</h2>
                    <span className="mt-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-500/15 text-blue-500 border border-blue-500/20">
                        {employee.role_name || "Employee"}
                    </span>
                    <p className="text-xs text-foreground/50 mt-2 flex items-center gap-2">
                        <span>Department: {deptName}</span>
                        <span className="text-foreground/20">|</span>
                        <span className="font-mono">ID: {shortId(employee.id)}</span>
                    </p>
                </div>

                <div className="px-5 py-4 space-y-6">
                    <div>
                        <p className="text-[10px] font-bold text-foreground/40 uppercase tracking-widest mb-2">Employee Details</p>
                        {row("Designation", employee.designation ?? undefined)}
                        {row("Employment Type", "Full-time")}
                        {/* Static data for visual completeness as per design */}
                        {row("Work Location", "Remote / Hybrid")}
                        {row("Last Activity", "Updated recently")}
                    </div>

                    <div>
                        <p className="text-[10px] font-bold text-foreground/40 uppercase tracking-widest mb-2">Work & Availability Information</p>
                        {row("Reporting Manager", "—")}
                        {row("Availability Status", "Available")}
                        {row("Working Hours", "9:00 AM – 5:00 PM")}
                        {row("Time Zone", "UTC")}
                    </div>

                    <div>
                        <p className="text-[10px] font-bold text-foreground/40 uppercase tracking-widest mb-2">Contact & Skills</p>
                        {row("Email", employee.email)}
                        {row("Phone", "—")}
                    </div>

                    <div className="rounded-xl bg-background border border-foreground/5 p-4">
                        <p className="text-[10px] font-bold text-foreground/40 uppercase tracking-widest mb-2">Related Projects</p>
                        <div className="text-xs text-foreground/50 text-center py-2">No active projects</div>
                        <div className="flex justify-end mt-2">
                            <button className="text-[10px] text-blue-500 hover:text-blue-400 flex items-center gap-1">
                                View Project Details <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M5 12h14m-7-7 7 7-7 7" /></svg>
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

// ─── Related Projects Modal ───────────────────────────────────────────────────
function RelatedProjectsModal({ user, onClose }: { user: User; onClose: () => void }) {
    const [projects, setProjects] = useState<UserProject[]>([]);
    const [loading, setLoading] = useState(true);

    const projectStatusBadge = (status?: string | null) => {
        const normalized = String(status ?? "").trim().toLowerCase();
        const styles: Record<string, string> = {
            active: "bg-blue-500/10 text-blue-400 border-blue-500/20",
            in_progress: "bg-sky-500/10 text-sky-400 border-sky-500/20",
            on_hold: "bg-amber-500/10 text-amber-400 border-amber-500/20",
            completed: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
            inactive: "bg-red-500/10 text-red-400 border-red-500/20",
            draft: "bg-background text-white/50 border-foreground/10",
        };
        const dotStyles: Record<string, string> = {
            active: "bg-blue-400",
            in_progress: "bg-sky-400",
            on_hold: "bg-amber-400",
            completed: "bg-emerald-400",
            inactive: "bg-red-400",
            draft: "bg-white/40",
        };
        const label = normalized ? normalized.replace(/_/g, " ") : "draft";

        return (
            <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium border ${styles[normalized] || styles.draft}`}>
                <span className={`w-1.5 h-1.5 rounded-full ${dotStyles[normalized] || dotStyles.draft}`}></span>
                <span className="capitalize">{label}</span>
            </span>
        );
    };

    useEffect(() => {
        setLoading(true);
        getUserProjects(user.id)
            .then(setProjects)
            .catch(console.error)
            .finally(() => setLoading(false));
    }, [user.id]);

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 backdrop-blur-sm" onClick={onClose}>
            <div className="w-full max-w-3xl bg-[#1e1e1e] border border-foreground/10 rounded-xl shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-between px-6 py-4 border-b border-foreground/10 bg-[#1e1e1e]">
                    <div>
                        <h3 className="text-lg font-bold text-white">Related Projects</h3>
                        <p className="text-xs text-white/50">All projects associated with this employee are listed below for quick access and management.</p>
                    </div>
                    <button onClick={onClose} className="rounded-full p-1 text-white/50 hover:text-white hover:bg-foreground/[0.05] transition">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>

                <div className="p-6 bg-[#1a1a1a]">
                    {loading ? (
                        <div className="space-y-3">
                            {[1, 2, 3].map(i => <div key={i} className="h-12 bg-background rounded animate-pulse" />)}
                        </div>
                    ) : projects.length === 0 ? (
                        <div className="text-center py-12 flex flex-col items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-background flex items-center justify-center text-white/20">
                                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" /><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" /></svg>
                            </div>
                            <div className="text-white/40 text-sm">No related projects found.</div>
                        </div>
                    ) : (
                        <div className="rounded-lg border border-foreground/10 overflow-hidden overflow-x-auto">
                            <table className="w-full text-left text-sm text-white/80">
                                <thead className="bg-background text-xs text-white/40 uppercase font-semibold">
                                    <tr>
                                        <th className="px-5 py-3 font-medium">Project Name</th>
                                        <th className="px-5 py-3 font-medium">Managed By</th>
                                        <th className="px-5 py-3 font-medium">Business Sector</th>
                                        <th className="px-5 py-3 font-medium">Status</th>
                                        <th className="px-5 py-3 font-medium"></th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-white/5 bg-[#1e1e1e]">
                                    {projects.map((p) => (
                                        <tr key={p.id} className="hover:bg-background transition group">
                                            <td className="px-5 py-3 font-medium text-white">{p.name}</td>
                                            <td className="px-5 py-3">{p.role === "Manager" ? user.name : "Other"}</td>
                                            <td className="px-5 py-3 text-white/60">{p.business_sector}</td>
                                            <td className="px-5 py-3">{projectStatusBadge(p.status)}</td>
                                            <td className="px-5 py-3 text-right">
                                                <button className="text-[10px] px-2 py-1 rounded border border-foreground/10 hover:bg-foreground/[0.05] hover:text-white text-white/40 transition opacity-0 group-hover:opacity-100">
                                                    View Details
                                                </button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

// ─── Export Modal ─────────────────────────────────────────────────────────────
function ExportModal({ count, onClose, onExport }: { count: number; onClose: () => void; onExport: (format: "csv" | "excel") => void }) {
    const [format, setFormat] = useState<"csv" | "excel">("csv");

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
            <div className="w-[400px] bg-[#1a1a1a] border border-foreground/10 rounded-2xl shadow-2xl p-6 flex flex-col items-center text-center animate-in fade-in zoom-in duration-200" onClick={(e) => e.stopPropagation()}>
                <div className="absolute top-4 right-4">
                    <button onClick={onClose} className="text-white/30 hover:text-white transition rounded-full p-1 hover:bg-foreground/[0.05]">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>

                <div className="w-12 h-12 rounded-full bg-blue-500/10 flex items-center justify-center text-blue-500 mb-4 ring-4 ring-blue-500/5">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>
                </div>

                <h3 className="text-lg font-bold text-white mb-2">Export Selected Employees</h3>
                <p className="text-xs text-white/50 mb-6 px-4 leading-relaxed">Export the selected employee records for reporting or offline use. Choose a file format to continue.</p>

                <div className="w-full space-y-4">
                    <div className="relative group">
                        <select
                            value={format}
                            onChange={(e) => setFormat(e.target.value as any)}
                            className="w-full appearance-none bg-[#252525] border border-foreground/10 rounded-lg py-3 px-4 text-sm text-white outline-none focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50 transition cursor-pointer"
                        >
                            <option value="csv">CSV (.csv)</option>
                            <option value="excel">Excel (.xlsx)</option>
                        </select>
                        <div className="absolute right-3 top-1/2 -translate-y-1/2 text-white/30 pointer-events-none transition group-hover:text-white/70">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M6 9l6 6 6-6" /></svg>
                        </div>
                    </div>
                    <p className="text-[10px] text-white/30 text-left -mt-2 ml-1">
                        {format === 'csv' ? 'CSV is recommended for large datasets.' : 'Excel is best for viewing and editing.'}
                    </p>

                    <button
                        onClick={() => onExport(format)}
                        className="w-full py-2.5 rounded-lg bg-white text-black font-semibold text-sm hover:bg-white/90 transition shadow-lg shadow-white/5 active:scale-[0.98]"
                    >
                        Export
                    </button>
                </div>
            </div>
        </div>
    );
}

// ─── Invite Modal ─────────────────────────────────────────────────────────────
function InviteModal({ onClose, onDone }: { onClose: () => void; onDone: (msg: string) => void }) {
    const [email, setEmail] = useState("");
    const [role, setRole] = useState("employee");
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    const handleInvite = async () => {
        if (!email.trim()) { setError("Email is required"); return; }
        setSaving(true); setError("");
        try {
            const res = await fetch("/api/advanced/invites", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: email.trim(), role }),
            });
            if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || "Failed to send invite"); }
            onDone(`Invite sent to ${email}`);
            onClose();
        } catch (e: any) { setError(e?.message); }
        finally { setSaving(false); }
    };

    const cls = "w-full px-3 py-2.5 text-sm bg-foreground/[0.04] border border-foreground/10 rounded-xl text-foreground placeholder-foreground/30 focus:outline-none focus:border-blue-500/50";

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 backdrop-blur-sm">
            <div className="w-full max-w-sm bg-background border border-foreground/10 rounded-2xl shadow-2xl">
                <div className="flex items-center justify-between p-5 border-b border-foreground/10">
                    <h2 className="font-semibold text-foreground">Invite User</h2>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>
                <div className="p-5 space-y-4">
                    {error && <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{error}</p>}
                    <div>
                        <label className="block text-xs text-foreground/50 mb-1">Email Address *</label>
                        <input value={email} onChange={e => setEmail(e.target.value)} onKeyDown={e => e.key === "Enter" && handleInvite()} placeholder="colleague@company.com" className={cls} />
                    </div>
                    <div>
                        <label className="block text-xs text-foreground/50 mb-1">Role</label>
                        <select value={role} onChange={e => setRole(e.target.value)} className={cls}>
                            <option value="employee">Employee</option>
                            <option value="project-manager">Project Manager</option>
                            <option value="system-admin">Org Admin</option>
                        </select>
                    </div>
                </div>
                <div className="flex justify-end gap-3 p-5 border-t border-foreground/10">
                    <button onClick={onClose} className="px-4 py-2 text-sm text-foreground/50 hover:text-foreground">Cancel</button>
                    <button onClick={handleInvite} disabled={saving}
                        className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50">
                        {saving ? <svg className="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" opacity={.25} /><path d="M21 12a9 9 0 00-9-9" /></svg> : null}
                        Send Invite
                    </button>
                </div>
            </div>
        </div>
    );
}

// ─── Bulk Upload Modal ────────────────────────────────────────────────────────
function BulkUploadModal({ onClose, onDone }: { onClose: () => void; onDone: (msg: string) => void }) {
    const [file, setFile] = useState<File | null>(null);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState("");

    const handleUpload = async () => {
        if (!file) { setError("Please select a CSV file"); return; }
        setUploading(true); setError("");
        try {
            const form = new FormData();
            form.append("file", file);
            const res = await fetch("/api/advanced/users/bulk-upload", {
                method: "POST",
                body: form,
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.detail || "Upload failed");
            onDone(`Uploaded ${data.created ?? "?"} users successfully`);
            onClose();
        } catch (e: any) { setError(e?.message); }
        finally { setUploading(false); }
    };

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 backdrop-blur-sm">
            <div className="w-full max-w-sm bg-background border border-foreground/10 rounded-2xl shadow-2xl">
                <div className="flex items-center justify-between p-5 border-b border-foreground/10">
                    <h2 className="font-semibold text-foreground">Bulk Upload Employees</h2>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>
                <div className="p-5 space-y-4">
                    {error && <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{error}</p>}
                    <div className="rounded-xl border-2 border-dashed border-foreground/10 p-6 text-center">
                        <svg className="w-8 h-8 text-foreground/30 mx-auto mb-2" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}><path d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0l-4 4m4-4v12" /></svg>
                        <p className="text-xs text-foreground/50 mb-3">Select a CSV file with columns: full_name, email, role, department</p>
                        <label className="cursor-pointer inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-foreground/5 border border-foreground/10 text-xs text-foreground/70 hover:bg-foreground/10 transition">
                            <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" /></svg>
                            {file ? file.name : "Choose CSV file"}
                            <input type="file" accept=".csv" className="hidden" onChange={e => setFile(e.target.files?.[0] ?? null)} />
                        </label>
                    </div>
                    <p className="text-[10px] text-foreground/30">Tip: Download a sample CSV template if needed. Max 500 rows per upload.</p>
                </div>
                <div className="flex justify-end gap-3 p-5 border-t border-foreground/10">
                    <button onClick={onClose} className="px-4 py-2 text-sm text-foreground/50 hover:text-foreground">Cancel</button>
                    <button onClick={handleUpload} disabled={uploading || !file}
                        className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50">
                        {uploading ? <svg className="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" opacity={.25} /><path d="M21 12a9 9 0 00-9-9" /></svg> : null}
                        Upload
                    </button>
                </div>
            </div>
        </div>
    );
}

// ─── Error Parsing Helper ─────────────────────────────────────────────────────
function parseApiError(err: any): { general?: string; [key: string]: string | undefined } {
    if (!err?.message) return { general: "An unexpected error occurred" };
    
    // If it's a stringified JSON array
    if (typeof err.message === "string" && err.message.trim().startsWith("[")) {
        try {
            const detail = JSON.parse(err.message);
            if (Array.isArray(detail)) {
                const fieldErrors: Record<string, string> = {};
                detail.forEach((error: any) => {
                    // Handle custom format: { field: "name", message: "..." }
                    if (error.field && error.message) {
                        fieldErrors[error.field] = error.message;
                    } 
                    // Handle standard FastAPI format: { loc: ["body", "name"], msg: "..." }
                    else {
                        const field = error.loc?.[error.loc.length - 1];
                        if (field) {
                            fieldErrors[field] = error.msg || "Invalid value";
                        }
                    }
                });
                // If we parsed some field errors, return them
                if (Object.keys(fieldErrors).length > 0) return fieldErrors;
            }
        } catch (e) {
            // Not valid JSON, fallback to message
        }
    }
    
    // If it's not a list or parsing failed, check if it's a known conflict or error
    const lowerMsg = err.message.toLowerCase();
    if (lowerMsg.includes("email already registered")) return { email: "Email already registered" };
    if (lowerMsg.includes("employee id already exists")) return { employee_id_display: "Employee ID already exists" };
    
    // Handle the generic "Validation failed" message from our custom error handler
    if (err.message === "Validation failed") return { general: "Form validation failed. Please check all fields." };
    
    return { general: err.message };
}

// ─── Add Employee Modal ───────────────────────────────────────────────────────
function AddEmployeeModal({
    departments,
    onClose,
    onCreated,
}: {
    departments: Department[];
    onClose: () => void;
    onCreated: () => void;
}) {
    const [showAdditional, setShowAdditional] = useState(false);
    const [additionalTab, setAdditionalTab] = useState<"personal" | "education" | "employment" | "documents">("personal");

    type AddEmployeeForm = {
        first_name: string;
        middle_name: string;
        last_name: string;
        employee_id_display: string;
        email: string;
        password: string;
        designation: string;
        department_id: string;
        role_id: string;
        role_ids: string[];
        report_to: string;
        employment_type: string;
        status: string;
        hourly_rate: string;
        cost: string;
        country_code: string;
        project_id: string;
        
        // Personal Details
        dob: string;
        nationality: string;
        personal_country: string;
        address: string;
        contact_number: string;
        alternate_number: string;
        emergency_name: string;
        emergency_contact_number: string;
        emergency_email: string;
        emergency_relationship: string;
        upload_image: string;
        
        // Education & Docs
        degree: string;
        qualification: string;
        education_experience: string;
        latest_resume: string;
        passport: string;
        
        // Employment
        previous_company: string;
        experience_years: string;
    };

    const [form, setForm] = useState<AddEmployeeForm>({
        first_name: "",
        middle_name: "",
        last_name: "",
        employee_id_display: "",
        email: "",
        password: "",
        designation: "",
        department_id: "",
        role_id: "",
        role_ids: [],
        report_to: "",
        employment_type: "Full-Time",
        status: "1",
        hourly_rate: "",
        cost: "",
        country_code: "",
        project_id: "",
        
        dob: "",
        nationality: "",
        personal_country: "",
        address: "",
        contact_number: "",
        alternate_number: "",
        emergency_name: "",
        emergency_contact_number: "",
        emergency_email: "",
        emergency_relationship: "",
        upload_image: "",
        degree: "",
        qualification: "",
        education_experience: "",
        latest_resume: "",
        passport: "",
        previous_company: "",
        experience_years: "",
    });
    const [roles, setRoles] = useState<Role[]>([]);
    const [usersList, setUsersList] = useState<User[]>([]);
    const [projectList, setProjectList] = useState<{ id: number; name: string }[]>([]);
    const [countries, setCountries] = useState<Country[]>([]);
    const [saving, setSaving] = useState(false);
    const [errors, setErrors] = useState<any>({});

    useEffect(() => {
        getRoles().then(setRoles).catch(() => {});
        apiGet<{ items: User[] }>("/api/users?page_size=500").then(res => setUsersList(res.items)).catch(() => {});
        apiGet<{ items: any[] }>("/api/projects?page_size=500").then(res => setProjectList(res.items.map(p => ({id: p.id, name: p.name})))).catch(() => {});
        apiGet<Country[]>("/api/countries").then(setCountries).catch(() => {});
    }, []);

    const handleSave = async (e: React.FormEvent) => {
        e.preventDefault();
        const newErrors: any = {};
        if (!form.first_name.trim()) newErrors.first_name = "Required";
        if (!form.last_name.trim()) newErrors.last_name = "Required";
        if (!form.email.trim()) newErrors.email = "Required";
        if (!form.department_id) newErrors.department_id = "Required";
        if (!form.role_id) newErrors.role_id = "Required";
        if (!form.designation.trim()) newErrors.designation = "Required";
        if (!form.country_code) newErrors.country_code = "Required";
        if (form.password.trim()) {
            const pwd = form.password;
            if (pwd.length < 8) newErrors.password = "Password must be at least 8 characters";
            else if (!/[A-Z]/.test(pwd)) newErrors.password = "Must include at least one uppercase letter";
            else if (!/[a-z]/.test(pwd)) newErrors.password = "Must include at least one lowercase letter";
            else if (!/[0-9]/.test(pwd)) newErrors.password = "Must include at least one number";
            else if (!/[^A-Za-z0-9]/.test(pwd)) newErrors.password = "Must include at least one symbol";
        }        
        if (Object.keys(newErrors).length) { 
            setErrors(newErrors); 
            return; 
        }
        
        setSaving(true); setErrors({});

        let createdUser: any = null;
        try {
            const payload: UserCreate = {
                name: `${form.first_name.trim()} ${form.middle_name.trim() ? form.middle_name.trim() + " " : ""}${form.last_name.trim()}`,
                first_name: form.first_name.trim(),
                middle_name: form.middle_name.trim() || undefined,
                last_name: form.last_name.trim(),
                employee_id_display: form.employee_id_display.trim(),
                email: form.email.trim(),
                password: form.password.trim() ? form.password : undefined,
                designation: form.designation.trim(),
                department_id: Number(form.department_id),
                role_id: form.role_id ? Number(form.role_id) : undefined,
                user_roles: form.role_id ? Number(form.role_id) : undefined,
                primary_role_id: form.role_id ? Number(form.role_id) : undefined,
                role_ids: form.role_ids.length > 0 ? Array.from(new Set([form.role_id, ...form.role_ids].filter(Boolean))).map(Number) : undefined,
                report_to: form.report_to ? Number(form.report_to) : undefined,
                hourly_rate: form.hourly_rate ? Number(form.hourly_rate) : undefined,
                cost: form.cost ? Number(form.cost) : undefined,
                country_code: form.country_code || undefined,
                employment_type: form.employment_type,
                status: Number(form.status),
                // Note: Extra fields (contact_number, relation, degree, passport, pan_card) 
                // can be added to the payload if the backend API supports them in the future.
            };

            createdUser = await createUser(payload);
        } catch (err: any) {
            const apiErrors = parseApiError(err);
            setErrors(apiErrors);
            setSaving(false);
            return;
        }

        if (form.project_id && createdUser?.id) {
            try {
                await addProjectUser({
                    user_id: createdUser.id,
                    project_id: Number(form.project_id),
                    role_id: Number(form.role_id)
                });
            } catch {
                onCreated();
                onClose();
                return;
            }
        }

        onCreated();
        onClose();
    };

    const inp = "w-full border border-foreground/15 rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 focus:border-blue-500/50 transition bg-background";
    
    return (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
            <div className="w-full max-w-[660px] rounded-2xl border border-foreground/10 bg-background shadow-2xl mx-4 overflow-hidden flex flex-col max-h-[90vh]" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-start justify-between px-6 pt-5 pb-4 border-b border-foreground/10 shrink-0">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Add New Employee</h2>
                        <p className="text-xs text-foreground/50 mt-0.5">Create a new employee account in the workspace.</p>
                    </div>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground transition p-1 mt-0.5">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>
                
                <form onSubmit={handleSave} noValidate className="flex flex-col min-h-0 bg-background relative">
                    <div className="min-h-0 overflow-y-auto p-6">
                        {errors.general && <p className="text-xs text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2 mb-4">{errors.general}</p>}
                        
                        <div className="grid grid-cols-2 gap-4">
                            <div className="col-span-2 grid grid-cols-3 gap-3">
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">First Name *</label>
                                    <input type="text" value={form.first_name} onChange={(e) => { setForm({ ...form, first_name: e.target.value }); if (errors.first_name) setErrors((prev: any) => { const n = { ...prev }; delete n.first_name; return n; }); }} className={`${inp} ${errors.first_name ? "border-red-500 focus:border-red-500" : ""}`} placeholder="First Name" />
                                    {errors.first_name && <p className="text-xs text-red-500">{errors.first_name}</p>}
                                </div>
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">Middle Name</label>
                                    <input type="text" value={form.middle_name} onChange={(e) => { setForm({ ...form, middle_name: e.target.value }); }} className={inp} placeholder="Middle Name" />
                                </div>
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">Last Name *</label>
                                    <input type="text" value={form.last_name} onChange={(e) => { setForm({ ...form, last_name: e.target.value }); if (errors.last_name) setErrors((prev: any) => { const n = { ...prev }; delete n.last_name; return n; }); }} className={`${inp} ${errors.last_name ? "border-red-500 focus:border-red-500" : ""}`} placeholder="Last Name" />
                                    {errors.last_name && <p className="text-xs text-red-500">{errors.last_name}</p>}
                                </div>
                            </div>

                            <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground/70">Email *</label>
                                <input type="email" value={form.email} onChange={(e) => { setForm({ ...form, email: e.target.value }); if (errors.email) setErrors((prev: any) => { const n = { ...prev }; delete n.email; return n; }); }} className={`${inp} ${errors.email ? "border-red-500 focus:border-red-500" : ""}`} placeholder="email@example.com" />
                                {errors.email && <p className="text-xs text-red-500">{errors.email}</p>}
                            </div>
                            
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground/70">Password</label>
                                <input type="password" value={form.password} onChange={(e) => { setForm({ ...form, password: e.target.value }); if (errors.password) setErrors((prev: any) => { const n = { ...prev }; delete n.password; return n; }); }} className={`${inp} ${errors.password ? "border-red-500 focus:border-red-500" : ""}`} placeholder="Enter password" />
                                {errors.password ? <p className="text-xs text-red-500">{errors.password}</p> : <p className="text-[10px] text-foreground/50">Leave blank to require a password reset on first login, or enter a strong password to set one now.</p>}
                            </div>

                            <SearchableDropdown label="Department" value={form.department_id} onChange={(v) => setForm({ ...form, department_id: v })} options={departments} placeholder="Select Department" required error={errors.department_id} />
                            <SearchableDropdown
                                label="Role"
                                value={form.role_id}
                                onChange={(v) => {
                                    setForm({ ...form, role_id: v });
                                    if (errors.role_id) setErrors((prev: any) => { const n = { ...prev }; delete n.role_id; return n; });
                                }}
                                options={roles.map((role) => ({ id: String(role.id), name: role.name }))}
                                placeholder="Select Role"
                                required
                                error={errors.role_id}
                            />
                            <SearchableDropdown label="Report To" value={form.report_to} onChange={(v) => { setForm({ ...form, report_to: v }); if (errors.report_to) setErrors((prev: any) => { const n = { ...prev }; delete n.report_to; return n; }); }} options={usersList} placeholder="Select Manager" error={errors.report_to} />

                            <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground/70">Designation *</label>
                                <input type="text" value={form.designation} onChange={(e) => { setForm({ ...form, designation: e.target.value }); if (errors.designation) setErrors((prev: any) => { const n = { ...prev }; delete n.designation; return n; }); }} className={`${inp} ${errors.designation ? "border-red-500 focus:border-red-500" : ""}`} placeholder="Designation" />
                                {errors.designation && <p className="text-xs text-red-500">{errors.designation}</p>}
                            </div>

                            <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground/70">Employment Type</label>
                                <select value={form.employment_type} onChange={(e) => { setForm({ ...form, employment_type: e.target.value }); if (errors.employment_type) setErrors((prev: any) => { const n = { ...prev }; delete n.employment_type; return n; }); }} className={`${inp} ${errors.employment_type ? "border-red-500" : ""}`}>
                                    <option value="Full-Time">Full-Time</option>
                                    <option value="Contract">Contract</option>
                                </select>
                                {errors.employment_type && <p className="text-xs text-red-500">{errors.employment_type}</p>}
                            </div>

                            <SearchableDropdown label="Country" required error={(errors as any).country_code} value={form.country_code} onChange={(v) => { setForm({ ...form, country_code: v }); setErrors((prev: any) => { const n = { ...prev }; delete n.country_code; return n; }); }} options={countries.map(c => ({ id: c.id_code, name: `${c.name} (${c.id_code})` }))} placeholder="Select Country" />

                            <div className="space-y-1.5">
                                <label className="text-xs font-medium text-foreground/70">Status</label>
                                <div className="pt-2">
                                    <StatusToggle value={Number(form.status)} onChange={(next) => setForm({ ...form, status: String(next) })} />
                                </div>
                            </div>
                        </div>
                        
                        <div className="mt-6 pt-5 border-t border-foreground/10 flex items-center justify-between">
                            <div className="flex flex-col">
                                <span className="text-sm font-medium text-foreground">Additional Details</span>
                                <span className="text-[11px] text-foreground/50">Personal info, experience, and documents (Optional)</span>
                            </div>
                            <button 
                                type="button" 
                                onClick={() => setShowAdditional(true)} 
                                className="px-4 py-2 text-xs font-medium rounded-lg border border-blue-500/20 text-blue-600 bg-blue-50/50 hover:bg-blue-100 transition flex items-center gap-2"
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
                                Add Details
                            </button>
                        </div>
                    </div>

                    <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-foreground/10 shrink-0 bg-foreground/[0.01]">
                        <button type="button" onClick={onClose} className="px-5 py-2.5 text-xs font-medium rounded-xl border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Cancel</button>
                        <button type="submit" disabled={saving} className="px-5 py-2.5 text-xs font-medium rounded-xl bg-blue-600 text-white shadow-lg shadow-blue-500/20 hover:bg-blue-500 transition">
                            {saving ? "Creating..." : "Add Employee"}
                        </button>
                    </div>
                </form>
            </div>

            {/* Sub-modal for Additional Details */}
            {showAdditional && (
                <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/40 backdrop-blur-sm" onClick={() => setShowAdditional(false)}>
                    <div className="w-full max-w-[500px] rounded-2xl border border-foreground/10 bg-background shadow-2xl mx-4 overflow-hidden flex flex-col" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-start justify-between px-5 pt-4 pb-3 border-b border-foreground/10 shrink-0">
                            <h2 className="text-sm font-bold text-foreground">Additional Details</h2>
                            <button onClick={() => setShowAdditional(false)} className="text-foreground/40 hover:text-foreground transition">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                            </button>
                        </div>
                        
                        {/* Tabs for Details */}
                        <div className="flex w-full overflow-x-auto shrink-0 border-b border-foreground/10 bg-foreground/[0.02]">
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("personal")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'personal' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Personal</span>
                                {additionalTab === 'personal' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("education")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'education' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Education</span>
                                {additionalTab === 'education' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("employment")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'employment' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><rect x="2" y="7" width="20" height="14" rx="2" ry="2"></rect><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Employment</span>
                                {additionalTab === 'employment' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("documents")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'documents' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Documents</span>
                                {additionalTab === 'documents' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                        </div>
                        
                        <div className="p-5 min-h-[260px]">
                            {additionalTab === 'personal' && (
                                <div className="space-y-4">
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Date of Birth</label>
                                            <input type="date" value={form.dob} onChange={(e) => setForm({ ...form, dob: e.target.value })} className={inp} />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Nationality</label>
                                            <input type="text" value={form.nationality} onChange={(e) => setForm({ ...form, nationality: e.target.value })} className={inp} placeholder="Nationality" />
                                        </div>
                                    </div>
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Country</label>
                                            <input type="text" value={form.personal_country} onChange={(e) => setForm({ ...form, personal_country: e.target.value })} className={inp} placeholder="Country" />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Upload Image</label>
                                            <div className="flex items-center gap-2">
                                                {form.upload_image && (
                                                    <img src={form.upload_image} alt="Preview" className="w-8 h-8 rounded-full object-cover border border-foreground/10 shrink-0" />
                                                )}
                                                <input 
                                                    type="file" 
                                                    accept="image/*"
                                                    onChange={(e) => {
                                                        const file = e.target.files?.[0];
                                                        if (file) {
                                                            const reader = new FileReader();
                                                            reader.onloadend = () => setForm({ ...form, upload_image: reader.result as string });
                                                            reader.readAsDataURL(file);
                                                        }
                                                    }} 
                                                    className="w-full text-xs cursor-pointer file:mr-2 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-[10px] file:font-medium file:bg-blue-50 file:text-blue-600 hover:file:bg-blue-100 file:transition-colors bg-foreground/[0.02] border border-foreground/15 rounded-lg py-1 px-1 outline-none" 
                                                />
                                            </div>
                                        </div>
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Address</label>
                                        <input type="text" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className={inp} placeholder="Full Address" />
                                    </div>
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Mobile Number</label>
                                            <input type="text" value={form.contact_number} onChange={(e) => setForm({ ...form, contact_number: e.target.value })} className={inp} placeholder="Contact Number" />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Alternate Number</label>
                                            <input type="text" value={form.alternate_number} onChange={(e) => setForm({ ...form, alternate_number: e.target.value })} className={inp} placeholder="Alternate Number" />
                                        </div>
                                    </div>

                                    <div className="pt-2 mt-2 border-t border-foreground/10">
                                        <p className="text-[11px] font-bold text-foreground/50 uppercase tracking-widest mb-2">Emergency Contact</p>
                                        <div className="grid grid-cols-2 gap-3 mb-3">
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Name</label>
                                                <input type="text" value={form.emergency_name} onChange={(e) => setForm({ ...form, emergency_name: e.target.value })} className={inp} placeholder="Contact Name" />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Relationship</label>
                                                <input type="text" value={form.emergency_relationship} onChange={(e) => setForm({ ...form, emergency_relationship: e.target.value })} className={inp} placeholder="e.g. Parent, Spouse" />
                                            </div>
                                        </div>
                                        <div className="grid grid-cols-2 gap-3">
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Contact Number</label>
                                                <input type="text" value={form.emergency_contact_number} onChange={(e) => setForm({ ...form, emergency_contact_number: e.target.value })} className={inp} placeholder="Phone Number" />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Email</label>
                                                <input type="email" value={form.emergency_email} onChange={(e) => setForm({ ...form, emergency_email: e.target.value })} className={inp} placeholder="Email Address" />
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'education' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Degree</label>
                                        <input type="text" value={form.degree} onChange={(e) => setForm({ ...form, degree: e.target.value })} className={inp} placeholder="e.g. B.Tech" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Qualification</label>
                                        <input type="text" value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} className={inp} placeholder="e.g. Computer Science" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Experience (Years / Details)</label>
                                        <input type="text" value={form.education_experience} onChange={(e) => setForm({ ...form, education_experience: e.target.value })} className={inp} placeholder="e.g. 1 year research" />
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'employment' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Previous Company</label>
                                        <input type="text" value={form.previous_company} onChange={(e) => setForm({ ...form, previous_company: e.target.value })} className={inp} placeholder="Company Name" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Years of Experience</label>
                                        <input type="number" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} className={inp} placeholder="e.g. 3" min="0" />
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'documents' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Upload Latest Resume</label>
                                        <div className="flex flex-col gap-2">
                                            <input 
                                                type="file" 
                                                accept=".pdf,.doc,.docx"
                                                onChange={(e) => {
                                                    const file = e.target.files?.[0];
                                                    if (file) {
                                                        const reader = new FileReader();
                                                        reader.onloadend = () => setForm({ ...form, latest_resume: reader.result as string });
                                                        reader.readAsDataURL(file);
                                                    }
                                                }} 
                                                className="w-full text-xs cursor-pointer file:mr-2 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-[10px] file:font-medium file:bg-blue-50 file:text-blue-600 hover:file:bg-blue-100 file:transition-colors bg-foreground/[0.02] border border-foreground/15 rounded-lg py-1 px-1 outline-none" 
                                            />
                                            {form.latest_resume && (
                                                <div className="flex items-center gap-1.5 px-2 py-1.5 bg-green-500/10 text-green-600 rounded-lg border border-green-500/20 text-[10px] font-medium w-fit">
                                                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><polyline points="20 6 9 17 4 12"></polyline></svg>
                                                    Resume Attached
                                                </div>
                                            )}
                                        </div>
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Passport Number</label>
                                        <input type="text" value={form.passport} onChange={(e) => setForm({ ...form, passport: e.target.value })} className={inp} placeholder="Enter Passport No." />
                                    </div>
                                </div>
                            )}
                        </div>

                        <div className="flex items-center justify-end px-5 py-3 border-t border-foreground/10 shrink-0 bg-foreground/[0.01]">
                            <button type="button" onClick={() => setShowAdditional(false)} className="px-5 py-2 text-xs font-medium rounded-xl bg-blue-600 text-white shadow-sm hover:bg-blue-500 transition">
                                Done
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

// ─── Edit Employee Modal ──────────────────────────────────────────────────────
function EditEmployeeModal({
    employee,
    departments,
    onClose,
    onSaved,
}: {
    employee: User & { first_name?: string | null, last_name?: string | null, employee_id_display?: string | null, report_to?: number | null };
    departments: Department[];
    onClose: () => void;
    onSaved: () => void;
}) {
    const defaultFirstName = employee.first_name || (employee.name ? employee.name.split(" ")[0] : "");
    const defaultLastName = employee.last_name || (employee.name && employee.name.includes(" ") ? employee.name.split(" ").slice(1).join(" ") : "");

    const [showAdditional, setShowAdditional] = useState(false);
    const [additionalTab, setAdditionalTab] = useState<"personal" | "education" | "employment" | "documents">("personal");

    const [form, setForm] = useState({
        first_name: defaultFirstName,
        middle_name: employee.middle_name || "",
        last_name: defaultLastName,
        employee_id_display: employee.employee_id_display || "",
        email: employee.email || "",
        designation: employee.designation ?? "",
        department_id: String(employee.department_id ?? ""),
        role_id: String(employee.role_id ?? ""),
        role_ids: (employee.role_ids ?? employee.roles?.map((role) => role.id) ?? []).map(String),
        report_to: String(employee.report_to ?? ""),
        hourly_rate: String((employee as any).hourly_rate ?? ""),
        cost: String((employee as any).cost ?? ""),
        country_code: employee.country_code || "",
        employment_type: (employee as any).employment_type ?? "Full-Time",
        status: String(employee.status ?? 1),
        
        dob: (employee as any).dob || "",
        nationality: (employee as any).nationality || "",
        personal_country: (employee as any).personal_country || "",
        address: (employee as any).address || "",
        contact_number: (employee as any).contact_number || "",
        alternate_number: (employee as any).alternate_number || "",
        emergency_name: (employee as any).emergency_name || "",
        emergency_contact_number: (employee as any).emergency_contact_number || "",
        emergency_email: (employee as any).emergency_email || "",
        emergency_relationship: (employee as any).emergency_relationship || "",
        upload_image: (employee as any).upload_image || "",
        degree: (employee as any).degree || "",
        qualification: (employee as any).qualification || "",
        education_experience: (employee as any).education_experience || "",
        latest_resume: (employee as any).latest_resume || "",
        passport: (employee as any).passport || "",
        previous_company: (employee as any).previous_company || "",
        experience_years: (employee as any).experience_years || "",
    });
    const [roles, setRoles] = useState<Role[]>([]);
    const [usersList, setUsersList] = useState<User[]>([]);
    const [countries, setCountries] = useState<Country[]>([]);
    const [saving, setSaving] = useState(false);
    const [errors, setErrors] = useState<{ 
        first_name?: string; 
        last_name?: string; 
        employee_id_display?: string;
        email?: string;
        department_id?: string;
        role_id?: string;
        report_to?: string;
        designation?: string;
        general?: string 
    }>({});

    useEffect(() => {
        getRoles().then(setRoles).catch(() => { });
        apiGet<{ items: User[] }>("/api/users?page_size=500").then(res => setUsersList(res.items)).catch(() => {});
        apiGet<Country[]>("/api/countries").then(setCountries).catch(() => {});
    }, []);

    const handleSave = async (e: React.FormEvent) => {
        e.preventDefault();
        const newErrors: any = {};
        if (!form.first_name.trim()) newErrors.first_name = "Required";
        if (!form.last_name.trim()) newErrors.last_name = "Required";
        // employee_id_display is auto-generated by backend
        if (!form.email.trim()) newErrors.email = "Required";
        else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) newErrors.email = "Invalid email address";
        if (!form.department_id) newErrors.department_id = "Required";
        if (!form.report_to) newErrors.report_to = "Required";
        if (!form.designation.trim()) newErrors.designation = "Required";
        if (!form.country_code) newErrors.country_code = "Required";
        if (Object.keys(newErrors).length) { setErrors(newErrors); return; }

        setSaving(true); setErrors({});
        try {
            await updateUser(employee.id, {
                name: `${form.first_name.trim()} ${form.middle_name.trim() ? form.middle_name.trim() + " " : ""}${form.last_name.trim()}`,
                first_name: form.first_name.trim(),
                middle_name: form.middle_name.trim() || undefined,
                last_name: form.last_name.trim(),
                employee_id_display: form.employee_id_display.trim() || undefined,
                email: form.email.trim(),
                designation: form.designation.trim() || undefined,
                department_id: form.department_id ? Number(form.department_id) : undefined,
                role_id: form.role_id ? Number(form.role_id) : undefined,
                user_roles: form.role_id ? Number(form.role_id) : undefined,
                primary_role_id: form.role_id ? Number(form.role_id) : undefined,
                role_ids: Array.from(new Set([form.role_id, ...form.role_ids].filter(Boolean))).map(Number),
                report_to: form.report_to ? Number(form.report_to) : undefined,
                hourly_rate: form.hourly_rate ? Number(form.hourly_rate) : undefined,
                cost: form.cost ? Number(form.cost) : undefined,
                country_code: form.country_code || undefined,
                employment_type: form.employment_type || undefined,
                status: Number(form.status),
            } as any);
            onSaved();
            onClose();
        } catch (err: unknown) {
            const apiErrors = parseApiError(err);
            setErrors(apiErrors);
            setSaving(false);
        }
    };

    const inp = "w-full border border-foreground/15 rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 focus:border-blue-500/50 transition bg-background";

    return (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
            <div className="w-full max-w-[660px] rounded-2xl border border-foreground/10 bg-background shadow-2xl mx-4 overflow-hidden flex flex-col max-h-[85vh]" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-start justify-between px-6 pt-5 pb-4 border-b border-foreground/10 shrink-0">
                    <div>
                        <h2 className="text-base font-bold text-foreground">Edit Employee</h2>
                        <p className="text-xs text-foreground/50 mt-0.5">Update employee details and department assignment.</p>
                    </div>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground transition p-1 mt-0.5">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>
                <form onSubmit={handleSave} noValidate className="flex flex-col min-h-0">
                    <div className="px-6 py-5 space-y-5 overflow-y-auto min-h-0 pb-20">
                        {errors.general && <p className="text-xs text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{errors.general}</p>}
                        <div className="grid grid-cols-2 gap-4">
                            <div className="col-span-2 grid grid-cols-3 gap-3">
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">First Name <span className="text-red-400">*</span></label>
                                    <input type="text" value={form.first_name} onChange={(e) => { setForm({ ...form, first_name: e.target.value }); setErrors(prev => { const n = { ...prev }; delete n.first_name; return n; }); }} autoFocus className={`w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition bg-background ${errors.first_name ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/50"}`} placeholder="John" />
                                    {errors.first_name && <p className="text-xs text-red-500 mt-1">{errors.first_name}</p>}
                                </div>
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">Middle Name</label>
                                    <input type="text" value={form.middle_name} onChange={(e) => { setForm({ ...form, middle_name: e.target.value }); }} className={`w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition bg-background border-foreground/15 focus:border-blue-500/50`} placeholder="Middle Name" />
                                </div>
                                <div className="space-y-1">
                                    <label className="text-xs font-medium text-foreground/70">Last Name <span className="text-red-400">*</span></label>
                                    <input type="text" value={form.last_name} onChange={(e) => { setForm({ ...form, last_name: e.target.value }); setErrors(prev => { const n = { ...prev }; delete n.last_name; return n; }); }} className={`w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition bg-background ${errors.last_name ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/50"}`} placeholder="Doe" />
                                    {errors.last_name && <p className="text-xs text-red-500 mt-1">{errors.last_name}</p>}
                                </div>
                            </div>


                            <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground/70">Email <span className="text-red-400">*</span></label>
                                <input type="email" value={form.email} onChange={(e) => { setForm({ ...form, email: e.target.value }); setErrors(prev => { const n = { ...prev }; delete (n as any).email; return n; }); }} className={`w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition bg-background ${(errors as any).email ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/50"}`} placeholder="email@example.com" />
                                {(errors as any).email && <p className="text-xs text-red-500 mt-1">{(errors as any).email}</p>}
                            </div>

                            <SearchableDropdown 
                                label="Department"
                                value={form.department_id}
                                onChange={(v) => { setForm({ ...form, department_id: v }); setErrors(prev => { const n = { ...prev }; delete (n as any).department_id; return n; }); }}
                                options={departments}
                                placeholder="Select Department"
                                required
                                error={(errors as any).department_id}
                            />
                            
                            <SearchableDropdown 
                                label="Report To (Manager)"
                                value={form.report_to}
                                onChange={(v) => { setForm({ ...form, report_to: v }); setErrors(prev => { const n = { ...prev }; delete (n as any).report_to; return n; }); }}
                                options={usersList}
                                placeholder="Select Manager"
                                required
                                error={(errors as any).report_to}
                            />



                            <div className="space-y-1.5">
                                <label className="text-xs font-medium text-foreground/70">Designation <span className="text-red-400">*</span></label>
                                <input type="text" value={form.designation} onChange={(e) => { setForm({ ...form, designation: e.target.value }); setErrors(prev => { const n = { ...prev }; delete (n as any).designation; return n; }); }} className={`w-full border rounded-lg px-3 py-2 bg-background text-sm text-foreground outline-none placeholder:text-foreground/30 transition bg-background ${(errors as any).designation ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/50"}`} placeholder="e.g. Software Engineer" />
                                {(errors as any).designation && <p className="text-xs text-red-500 mt-1">{(errors as any).designation}</p>}
                            </div>
                            <div className="space-y-1.5">
                                <label className="text-xs font-medium text-foreground/70">Employment Type <span className="text-red-400">*</span></label>
                                <select value={form.employment_type} onChange={(e) => setForm({ ...form, employment_type: e.target.value })} className={inp + " cursor-pointer"}>
                                    <option value="Full-Time">Full-Time</option>
                                    <option value="Contract">Contract</option>
                                </select>
                            </div>

                            
                            <SearchableDropdown 
                                label="Country" required error={(errors as any).country_code} value={form.country_code}
                                onChange={(v) => { setForm({ ...form, country_code: v }); setErrors((prev: any) => { const n = { ...prev }; delete n.country_code; return n; }); }}
                                options={countries.map(c => ({ id: c.id_code, name: `${c.name} (${c.id_code})` }))} placeholder="Select Country"
                            />

                            <div className="space-y-1.5">
                                <label className="text-xs font-medium text-foreground/70">Status <span className="text-red-400">*</span></label>
                                <div className="pt-2">
                                    <StatusToggle
                                        value={Number(form.status)}
                                        onChange={(next) => setForm({ ...form, status: String(next) })}
                                    />
                                </div>
                            </div>
                            
                        </div>

                        <div className="mt-6 pt-5 border-t border-foreground/10 flex items-center justify-between">
                            <div className="flex flex-col">
                                <span className="text-sm font-medium text-foreground">Additional Details</span>
                                <span className="text-[11px] text-foreground/50">Personal info, experience, and documents (Optional)</span>
                            </div>
                            <button 
                                type="button" 
                                onClick={() => setShowAdditional(true)} 
                                className="px-4 py-2 text-xs font-medium rounded-lg border border-blue-500/20 text-blue-600 bg-blue-50/50 hover:bg-blue-100 transition flex items-center gap-2"
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
                                Add Details
                            </button>
                        </div>
                    </div>
                    
                    <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-foreground/10 shrink-0 bg-foreground/[0.01]">
                        <button type="button" onClick={onClose} className="px-5 py-2.5 text-xs font-medium rounded-xl border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Cancel</button>
                        <button type="submit" disabled={saving} className="px-5 py-2.5 text-xs font-medium rounded-xl bg-blue-600 text-white shadow-lg shadow-blue-500/20 hover:bg-blue-500 hover:shadow-blue-500/30 disabled:opacity-50 transition flex items-center gap-2">
                            {saving ? "Saving..." : "Save Changes"}
                        </button>
                    </div>
                </form>
            </div>

            {/* Sub-modal for Additional Details */}
            {showAdditional && (
                <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/40 backdrop-blur-sm" onClick={() => setShowAdditional(false)}>
                    <div className="w-full max-w-[500px] rounded-2xl border border-foreground/10 bg-background shadow-2xl mx-4 overflow-hidden flex flex-col" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-start justify-between px-5 pt-4 pb-3 border-b border-foreground/10 shrink-0">
                            <h2 className="text-sm font-bold text-foreground">Additional Details</h2>
                            <button onClick={() => setShowAdditional(false)} className="text-foreground/40 hover:text-foreground transition">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                            </button>
                        </div>
                        
                        {/* Tabs for Details */}
                        <div className="flex w-full overflow-x-auto shrink-0 border-b border-foreground/10 bg-foreground/[0.02]">
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("personal")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'personal' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Personal</span>
                                {additionalTab === 'personal' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("education")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'education' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Education</span>
                                {additionalTab === 'education' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("employment")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'employment' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><rect x="2" y="7" width="20" height="14" rx="2" ry="2"></rect><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Employment</span>
                                {additionalTab === 'employment' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                            <button
                                type="button"
                                onClick={() => setAdditionalTab("documents")}
                                className={`flex-1 min-w-max flex items-center justify-center gap-2 px-3 py-2.5 transition relative
                                    ${additionalTab === 'documents' ? "text-blue-600 bg-blue-500/10" : "text-foreground/60 hover:bg-foreground/5"}`}
                            >
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                                <span className="text-[11px] font-bold tracking-wider uppercase">Documents</span>
                                {additionalTab === 'documents' && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-blue-600" />}
                            </button>
                        </div>
                        
                        <div className="p-5 min-h-[260px]">
                            {additionalTab === 'personal' && (
                                <div className="space-y-4">
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Date of Birth</label>
                                            <input type="date" value={form.dob} onChange={(e) => setForm({ ...form, dob: e.target.value })} className={inp} />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Nationality</label>
                                            <input type="text" value={form.nationality} onChange={(e) => setForm({ ...form, nationality: e.target.value })} className={inp} placeholder="Nationality" />
                                        </div>
                                    </div>
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Country</label>
                                            <input type="text" value={form.personal_country} onChange={(e) => setForm({ ...form, personal_country: e.target.value })} className={inp} placeholder="Country" />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Upload Image</label>
                                            <div className="flex items-center gap-2">
                                                {form.upload_image && (
                                                    <img src={form.upload_image} alt="Preview" className="w-8 h-8 rounded-full object-cover border border-foreground/10 shrink-0" />
                                                )}
                                                <input 
                                                    type="file" 
                                                    accept="image/*"
                                                    onChange={(e) => {
                                                        const file = e.target.files?.[0];
                                                        if (file) {
                                                            const reader = new FileReader();
                                                            reader.onloadend = () => setForm({ ...form, upload_image: reader.result as string });
                                                            reader.readAsDataURL(file);
                                                        }
                                                    }} 
                                                    className="w-full text-xs cursor-pointer file:mr-2 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-[10px] file:font-medium file:bg-blue-50 file:text-blue-600 hover:file:bg-blue-100 file:transition-colors bg-foreground/[0.02] border border-foreground/15 rounded-lg py-1 px-1 outline-none" 
                                                />
                                            </div>
                                        </div>
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Address</label>
                                        <input type="text" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className={inp} placeholder="Full Address" />
                                    </div>
                                    <div className="grid grid-cols-2 gap-3">
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Mobile Number</label>
                                            <input type="text" value={form.contact_number} onChange={(e) => setForm({ ...form, contact_number: e.target.value })} className={inp} placeholder="Contact Number" />
                                        </div>
                                        <div className="space-y-1">
                                            <label className="text-xs font-medium text-foreground/70">Alternate Number</label>
                                            <input type="text" value={form.alternate_number} onChange={(e) => setForm({ ...form, alternate_number: e.target.value })} className={inp} placeholder="Alternate Number" />
                                        </div>
                                    </div>

                                    <div className="pt-2 mt-2 border-t border-foreground/10">
                                        <p className="text-[11px] font-bold text-foreground/50 uppercase tracking-widest mb-2">Emergency Contact</p>
                                        <div className="grid grid-cols-2 gap-3 mb-3">
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Name</label>
                                                <input type="text" value={form.emergency_name} onChange={(e) => setForm({ ...form, emergency_name: e.target.value })} className={inp} placeholder="Contact Name" />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Relationship</label>
                                                <input type="text" value={form.emergency_relationship} onChange={(e) => setForm({ ...form, emergency_relationship: e.target.value })} className={inp} placeholder="e.g. Parent, Spouse" />
                                            </div>
                                        </div>
                                        <div className="grid grid-cols-2 gap-3">
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Contact Number</label>
                                                <input type="text" value={form.emergency_contact_number} onChange={(e) => setForm({ ...form, emergency_contact_number: e.target.value })} className={inp} placeholder="Phone Number" />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-xs font-medium text-foreground/70">Email</label>
                                                <input type="email" value={form.emergency_email} onChange={(e) => setForm({ ...form, emergency_email: e.target.value })} className={inp} placeholder="Email Address" />
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'education' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Degree</label>
                                        <input type="text" value={form.degree} onChange={(e) => setForm({ ...form, degree: e.target.value })} className={inp} placeholder="e.g. B.Tech" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Qualification</label>
                                        <input type="text" value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} className={inp} placeholder="e.g. Computer Science" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Experience (Years / Details)</label>
                                        <input type="text" value={form.education_experience} onChange={(e) => setForm({ ...form, education_experience: e.target.value })} className={inp} placeholder="e.g. 1 year research" />
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'employment' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Previous Company</label>
                                        <input type="text" value={form.previous_company} onChange={(e) => setForm({ ...form, previous_company: e.target.value })} className={inp} placeholder="Company Name" />
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Years of Experience</label>
                                        <input type="number" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} className={inp} placeholder="e.g. 3" min="0" />
                                    </div>
                                </div>
                            )}

                            {additionalTab === 'documents' && (
                                <div className="space-y-4">
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Upload Latest Resume</label>
                                        <div className="flex flex-col gap-2">
                                            <input 
                                                type="file" 
                                                accept=".pdf,.doc,.docx"
                                                onChange={(e) => {
                                                    const file = e.target.files?.[0];
                                                    if (file) {
                                                        const reader = new FileReader();
                                                        reader.onloadend = () => setForm({ ...form, latest_resume: reader.result as string });
                                                        reader.readAsDataURL(file);
                                                    }
                                                }} 
                                                className="w-full text-xs cursor-pointer file:mr-2 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-[10px] file:font-medium file:bg-blue-50 file:text-blue-600 hover:file:bg-blue-100 file:transition-colors bg-foreground/[0.02] border border-foreground/15 rounded-lg py-1 px-1 outline-none" 
                                            />
                                            {form.latest_resume && (
                                                <div className="flex items-center gap-1.5 px-2 py-1.5 bg-green-500/10 text-green-600 rounded-lg border border-green-500/20 text-[10px] font-medium w-fit">
                                                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><polyline points="20 6 9 17 4 12"></polyline></svg>
                                                    Resume Attached
                                                </div>
                                            )}
                                        </div>
                                    </div>
                                    <div className="space-y-1">
                                        <label className="text-xs font-medium text-foreground/70">Passport Number</label>
                                        <input type="text" value={form.passport} onChange={(e) => setForm({ ...form, passport: e.target.value })} className={inp} placeholder="Enter Passport No." />
                                    </div>
                                </div>
                            )}
                        </div>

                        <div className="flex items-center justify-end px-5 py-3 border-t border-foreground/10 shrink-0 bg-foreground/[0.01]">
                            <button type="button" onClick={() => setShowAdditional(false)} className="px-5 py-2 text-xs font-medium rounded-xl bg-blue-600 text-white shadow-sm hover:bg-blue-500 transition">
                                Done
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

// ─── Delete Employee Modal ────────────────────────────────────────────────────
function DeleteEmployeeModal({
    employee,
    onClose,
    onDeleted,
}: {
    employee: User;
    onClose: () => void;
    onDeleted: () => void;
}) {
    const [deleting, setDeleting] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleDelete = async () => {
        setDeleting(true); setError(null);
        try {
            await deleteUser(employee.id);
            onDeleted();
            onClose();
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : "Failed to delete employee");
            setDeleting(false);
        }
    };

    return (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
            <div className="w-full max-w-[380px] rounded-2xl border border-foreground/10 bg-background shadow-2xl mx-4 p-6 text-center" onClick={(e) => e.stopPropagation()}>
                <div className="w-14 h-14 rounded-full bg-red-500/10 border border-red-500/20 flex items-center justify-center mx-auto mb-4">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} className="text-red-500">
                        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" />
                    </svg>
                </div>
                <h2 className="text-base font-bold text-foreground mb-1">Remove Employee</h2>
                <p className="text-xs text-foreground/50 mb-4">This will permanently remove the employee from the workspace and all linked data.</p>
                <div className="rounded-xl border border-foreground/10 bg-background p-3 text-left mb-5 space-y-1.5">
                    <div className="flex justify-between text-xs">
                        <span className="text-foreground/50">Name</span>
                        <span className="text-foreground/90 font-medium">{employee.name}</span>
                    </div>
                    <div className="flex justify-between text-xs">
                        <span className="text-foreground/50">Email</span>
                        <span className="text-foreground/90 font-medium">{employee.email}</span>
                    </div>
                </div>
                {error && (
                    <div className="text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2 mb-3 text-left">
                        {error}
                    </div>
                )}
                <div className="flex gap-2">
                    <button onClick={onClose} className="flex-1 px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Cancel</button>
                    <button onClick={handleDelete} disabled={deleting} className="flex-1 px-4 py-2 text-xs rounded-lg bg-red-600 text-white font-semibold hover:bg-red-500 disabled:opacity-50 transition">
                        {deleting ? "Removing..." : "Remove"}
                    </button>
                </div>
            </div>
        </div>
    );
}

// ─── Main Page ────────────────────────────────────────────────────────────────
export default function EmployeesPage() {
    const latestRequestRef = useRef(0);
    const [users, setUsers] = useState<User[]>([]);
    const [totalItems, setTotalItems] = useState(0);
    const [departments, setDepartments] = useState<Department[]>([]);
    const [roles, setRoles] = useState<Role[]>([]);
    const [loading, setLoading] = useState(true);
    const [search, setSearch] = useState("");
    const [roleFilter, setRoleFilter] = useState("");
    const [deptFilter, setDeptFilter] = useState("");
    const [statusFilter, setStatusFilter] = useState("");
    const [currentPage, setCurrentPage] = useState(1);

    // UI States
    const [selectedUser, setSelectedUser] = useState<User | null>(null);
    const [relatedProjectsUser, setRelatedProjectsUser] = useState<User | null>(null);
    const [editUser_, setEditUser] = useState<User | null>(null);
    const [deleteUser_, setDeleteUser_] = useState<User | null>(null);
    const [exportOpen, setExportOpen] = useState(false);
    const [showInvite, setShowInvite] = useState(false);
    const [showAddEmployee, setShowAddEmployee] = useState(false);
    const [showBulkUpload, setShowBulkUpload] = useState(false);
    const [auditItem, setAuditItem] = useState<User | null>(null);

    // Selection state
    const [selectedIds, setSelectedIds] = useState<Set<User["id"]>>(new Set());

    const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
    const showToast = useCallback((message: string, type: "success" | "error" = "success") => setToast({ message, type }), []);

    useEffect(() => {
        getDepartments().then(setDepartments).catch(() => { });
        getRoles().then(setRoles).catch(() => { });
    }, []);

    const loadData = useCallback(async () => {
        const requestId = latestRequestRef.current + 1;
        latestRequestRef.current = requestId;
        setLoading(true);
        try {
            const result = await apiGet<{ items: User[]; total: number }>("/api/users", {
                page: currentPage,
                page_size: 10,
                sort_by: "created_at",
                sort_order: "desc",
                ...(search ? { search } : {}),
                ...(deptFilter ? { department_id: Number(deptFilter) } : {}),
                ...(roleFilter ? { role_id: Number(roleFilter) } : {}),
                ...(statusFilter !== "" ? { status: Number(statusFilter) } : {}),
            });
            if (requestId !== latestRequestRef.current) return;
            setUsers(result.items);
            setTotalItems(result.total);
        } catch (error) {
            if (requestId !== latestRequestRef.current) return;
            console.error(error);
            setToast({ message: "Failed to load employees", type: "error" });
        } finally {
            if (requestId !== latestRequestRef.current) return;
            setLoading(false);
        }
    }, [currentPage, search, deptFilter, roleFilter, statusFilter]);

    useEffect(() => {
        const timer = setTimeout(() => {
            loadData();
        }, 300);
        return () => clearTimeout(timer);
    }, [loadData, statusFilter]);

    const PAGE_SIZE = 10;
    const totalPages = Math.ceil(totalItems / PAGE_SIZE);

    const toggleAll = () => {
        if (users.every((u) => selectedIds.has(u.id))) {
            setSelectedIds(new Set<User["id"]>());
        } else {
            setSelectedIds(new Set(users.map(u => u.id)));
        }
    };

    const toggleOne = (id: User["id"]) => {
        const newSet = new Set(selectedIds);
        if (newSet.has(id)) newSet.delete(id);
        else newSet.add(id);
        setSelectedIds(newSet);
    };

    const handleExport = async (format: "csv" | "excel") => {
        setExportOpen(false);
        if (selectedIds.size === 0) return;

        try {
            const blob = await exportUsers(Array.from(selectedIds), format as any);
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `employees_export_${new Date().toISOString().split('T')[0]}.${format === 'excel' ? 'xlsx' : 'csv'}`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            setToast({ message: "Export downloaded successfully", type: "success" });
            setSelectedIds(new Set<User["id"]>()); // Clear selection
        } catch (error) {
            console.error(error);
            setToast({ message: "Failed to export employees", type: "error" });
        }
    };

    return (
        <div className="space-y-5 min-h-full bg-background text-foreground">
            {toast && <Toast message={toast.message} type={toast.type} onDone={() => setToast(null)} />}

            {/* Header */}
            <div className="flex items-center justify-between flex-wrap gap-2">
                <div>
                    <h1 className="text-2xl font-bold text-foreground">View Employees</h1>
                    <div className="flex items-center gap-2 text-xs text-foreground/50 mt-1">
                        <span>Home</span>
                        <span>/</span>
                        <span>View Employees</span>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {selectedIds.size > 0 && (
                        <button
                            onClick={() => setExportOpen(true)}
                            className="flex items-center gap-2 px-3 py-2 rounded-lg bg-blue-500 text-white text-xs font-medium hover:bg-blue-600 transition"
                        >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>
                            Export ({selectedIds.size})
                        </button>
                    )}
                    <button onClick={() => setShowBulkUpload(true)}
                        className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-foreground/5 border border-foreground/10 text-foreground/70 text-xs font-medium hover:bg-foreground/10 transition">
                        <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" /></svg>
                        Bulk Upload
                    </button>
                    <button onClick={() => setShowInvite(true)}
                        className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-foreground/5 border border-foreground/10 text-foreground/70 text-xs font-medium hover:bg-foreground/10 transition">
                        <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><line x1="19" y1="8" x2="19" y2="14" /><line x1="22" y1="11" x2="16" y2="11" /></svg>
                        Invite User
                    </button>
                    <button onClick={() => setShowAddEmployee(true)}
                        className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium transition">
                        <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path d="M12 5v14M5 12h14" /></svg>
                        Add Employee
                    </button>
                </div>
            </div>

            {/* How It Works */}
            <HowItWorks
                pageKey="employees"
                color="green"
                description="Employees shows all users in your workspace — view their profiles, department, position, and related projects."
                bullets={[
                    "Click the ⋯ menu on any row to view details or see related projects.",
                    "Select employees with checkboxes then click Export to download as CSV or Excel.",
                    "Click Invite User to send an email invitation to a new team member.",
                    "Use Bulk Upload to add multiple employees at once via a CSV file.",
                ]}
            />

            {/* Controls */}
            <div className="flex items-center justify-between gap-3 flex-wrap">
                <div className="flex items-center gap-2 flex-wrap">
                    <select
                        value={roleFilter}
                        onChange={(e) => { setRoleFilter(e.target.value); setCurrentPage(1); }}
                        className="px-3 py-1.5 rounded-full text-xs font-medium bg-blue-500/10 text-blue-500 border border-blue-500/20 hover:bg-blue-500/20 transition outline-none cursor-pointer"
                    >
                        <option value="">All Roles</option>
                        {roles.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
                    </select>
                    <select
                        value={statusFilter}
                        onChange={(e) => { setStatusFilter(e.target.value); setCurrentPage(1); }}
                        className="px-3 py-1.5 rounded-full text-xs font-medium bg-blue-500/10 text-blue-500 border border-blue-500/20 hover:bg-blue-500/20 transition outline-none cursor-pointer"
                    >
                        <option value="">All Status</option>
                        <option value="1">Active</option>
                        <option value="0">Inactive</option>
                    </select>
                    {(roleFilter || deptFilter || statusFilter) && (
                        <button onClick={() => { setRoleFilter(""); setDeptFilter(""); setStatusFilter(""); }} className="text-xs text-foreground/40 hover:text-foreground/70 underline transition">Clear filters</button>
                    )}
                </div>

                {/* Search */}
                <div className="relative">
                    <svg className="absolute left-2.5 top-1/2 -translate-y-1/2 text-foreground/40" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" /></svg>
                    <input
                        className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-foreground/15 bg-background text-foreground outline-none placeholder:text-foreground/30 focus:border-blue-500/50 transition w-80"
                        placeholder="Search by code, name, department, role, position, created by..."
                        value={search}
                        onChange={(e) => { setSearch(e.target.value); setCurrentPage(1); }}
                    />
                </div>
            </div>

            {/* Table */}
            {loading ? <Skeleton /> : (
                <div className="rounded-xl border border-foreground/10 overflow-x-auto bg-background min-h-[400px]">
                    <div className="min-w-[1400px]">
                        {/* Table Header */}
                        <div className="grid grid-cols-[40px_140px_2fr_1.5fr_1.5fr_2fr_100px_48px] px-4 py-3 border-b border-foreground/10 text-[10px] font-semibold text-foreground/40 uppercase tracking-wider items-center">
                            <div><input type="checkbox" checked={users.length > 0 && selectedIds.size === users.length} onChange={toggleAll} className="rounded border-foreground/20" /></div>
                            <div>Employee Code</div>
                            <div>Employee Name</div>
                            <div>Department</div>
                            <div>Position</div>
                            <div>Email ID</div>
                            <div>Status</div>
                            <div />
                        </div>

                        {/* Table Body */}
                        {users.length === 0 ? (
                            <div className="py-20 flex flex-col items-center gap-4">
                                <div className="w-16 h-16 rounded-full bg-foreground/5 flex items-center justify-center">
                                    <svg className="text-foreground/20" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5}><circle cx="12" cy="12" r="10" /><path d="M16 16s-1.5-2-4-2-4 2-4 2" /><line x1="9" y1="9" x2="9.01" y2="9" /><line x1="15" y1="9" x2="15.01" y2="9" /></svg>
                                </div>
                                <div className="text-center">
                                    <h3 className="text-sm font-bold text-foreground">Employees not added yet</h3>
                                    <p className="text-xs text-foreground/50 max-w-[280px] mt-1">This section will display employee profiles, roles, and department details once they are set up.</p>
                                </div>
                            </div>
                        ) : (
                            users.map((user) => {
                                const dept = departments.find(d => d.id === user.department_id);
                                return (
                                <div key={user.id} className="grid grid-cols-[40px_140px_2fr_1.5fr_1.5fr_2fr_100px_48px] px-4 py-3 border-b border-foreground/5 last:border-0 hover:bg-background transition items-center relative group text-foreground/80">
                                        <div><input type="checkbox" checked={selectedIds.has(user.id)} onChange={() => toggleOne(user.id)} className="rounded border-foreground/20" /></div>
                                        <div className="text-xs font-mono text-foreground/60">{(user as any).employee_id_display || shortId(user.id)}</div>
                                        <div className="text-xs font-medium text-foreground">{[user.first_name, user.middle_name, user.last_name].filter(Boolean).join(" ") || user.name}</div>
                                        <div className="text-xs text-foreground/70">{dept ? dept.name : "—"}</div>
                                        <div className="text-xs text-foreground/70">{user.designation || "—"}</div>
                                        <div className="text-xs text-foreground/70 truncate pr-4" title={user.email}>{user.email || "—"}</div>
                                        <div onClick={(e) => e.stopPropagation()}>
                                            <StatusToggle
                                                value={user.status === 0 ? 0 : 1}
                                                onChange={async (next) => {
                                                    await updateUser(user.id, { status: next });
                                                    loadData();
                                                }}
                                            />
                                        </div>

                                        <RowMenu 
                                            onViewDetails={() => setSelectedUser(user)}
                                            onRelatedProjects={() => setRelatedProjectsUser(user)}
                                            onEdit={() => setEditUser(user)}
                                            onLog={() => setAuditItem(user)}
                                            onDelete={() => setDeleteUser_(user)}
                                        />
                                    </div>
                                );
                            })
                        )}
                    </div>
                </div>
            )}

            {/* Pagination */}
            {totalItems > PAGE_SIZE && (
                <section className="flex flex-col items-center gap-2">
                    <Pagination current={currentPage} total={totalPages} onChange={setCurrentPage} />
                    <p className="text-xs text-foreground/40">
                        Showing {(currentPage - 1) * PAGE_SIZE + 1}â€“{Math.min(currentPage * PAGE_SIZE, totalItems)} of {totalItems}
                    </p>
                </section>
            )}

            {/* Details Panel */}
            {selectedUser && (
                <EmployeeDetailsPanel employee={selectedUser} departments={departments} onClose={() => setSelectedUser(null)} />
            )}

            {/* Related Projects Modal */}
            {relatedProjectsUser && (
                <RelatedProjectsModal user={relatedProjectsUser} onClose={() => setRelatedProjectsUser(null)} />
            )}

            {/* Export Modal */}
            {exportOpen && (
                <ExportModal count={selectedIds.size} onClose={() => setExportOpen(false)} onExport={handleExport} />
            )}
            {/* Add Employee Modal */}
            {showAddEmployee && (
                <AddEmployeeModal
                    departments={departments}
                    onClose={() => setShowAddEmployee(false)}
                    onCreated={() => { loadData(); showToast("Employee added successfully"); }}
                />
            )}
            {/* Invite Modal */}
            {showInvite && (
                <InviteModal onClose={() => setShowInvite(false)} onDone={(msg) => { showToast(msg); }} />
            )}
            {/* Bulk Upload Modal */}
            {showBulkUpload && (
                <BulkUploadModal onClose={() => setShowBulkUpload(false)} onDone={(msg) => { showToast(msg); }} />
            )}
            {/* Edit Employee Modal */}
            {editUser_ && (
                <EditEmployeeModal
                    employee={editUser_}
                    departments={departments}
                    onClose={() => setEditUser(null)}
                    onSaved={() => { loadData(); showToast("Employee updated successfully"); }}
                />
            )}
            {/* Delete Employee Modal */}
            {deleteUser_ && (
                <DeleteEmployeeModal
                    employee={deleteUser_}
                    onClose={() => setDeleteUser_(null)}
                    onDeleted={() => { loadData(); showToast("Employee removed successfully"); }}
                />
            )}
        </div>
    );
}


