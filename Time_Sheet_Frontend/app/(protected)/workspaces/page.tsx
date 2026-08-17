"use client";

import { useState, useEffect, useCallback } from "react";
import { Building2, Plus, Settings, Trash2, Users, Loader2, Check, X, Edit2, Globe, Lock } from "lucide-react";
import { HowItWorks } from "@/components/ui/HowItWorks";
import { validateSafeText } from "@/utils/validation";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Workspace {
    id: string;
    name: string;
    slug: string;
    description?: string;
    is_public: boolean;
    member_count?: number;
    owner_name?: string;
    created_at: string;
}

// ─── Create/Edit Modal ────────────────────────────────────────────────────────

function WorkspaceModal({ workspace, onSave, onClose }: {
    workspace?: Workspace;
    onSave: (ws: Workspace) => void;
    onClose: () => void;
}) {
    const [form, setForm] = useState({
        name: workspace?.name ?? "",
        slug: workspace?.slug ?? "",
        description: workspace?.description ?? "",
        is_public: workspace?.is_public ?? false,
    });
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    const handleSave = async () => {
        const valErr = validateSafeText(form.name, "Workspace Name", 100);
        if (valErr) { setError(valErr); return; }
        
        setSaving(true); setError("");
        try {
            const data = workspace
                ? await apiPut<Workspace>(`/api/workspaces/${workspace.id}`, form)
                : await apiPost<Workspace>("/api/workspaces", form);
            onSave(data);
        } catch (e: any) { setError(e?.message || "Failed to save workspace"); }
        finally { setSaving(false); }
    };

    const fieldCls = "w-full px-3 py-2.5 rounded-xl bg-foreground/[0.04] border border-foreground/10 text-foreground placeholder-foreground/30 focus:outline-none focus:border-blue-500/50 text-sm";

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
            <div className="bg-background border border-foreground/10 rounded-2xl w-full max-w-md shadow-2xl">
                <div className="flex items-center justify-between p-5 border-b border-foreground/10">
                    <h2 className="font-semibold text-foreground">{workspace ? "Edit Workspace" : "New Workspace"}</h2>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground"><X size={18} /></button>
                </div>
                <div className="p-5 space-y-4">
                    {error && <div className="text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{error}</div>}
                    <div>
                        <label className="block text-xs text-foreground/50 mb-1">Workspace Name *</label>
                        <input value={form.name} onChange={(e) => { setForm({ ...form, name: e.target.value, slug: e.target.value.toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "") }); }} className={fieldCls} placeholder="My Workspace" />
                        <p className="text-[10px] text-foreground/40 mt-1">Only letters, numbers, spaces and basic punctuation (- &apos; . ) are allowed.</p>
                    </div>
                    <div>
                        <label className="block text-xs text-foreground/50 mb-1">Slug</label>
                        <input value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} className={`${fieldCls} font-mono`} placeholder="my-workspace" />
                    </div>
                    <div>
                        <label className="block text-xs text-foreground/50 mb-1">Description</label>
                        <textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className={`${fieldCls} resize-none`} rows={3} placeholder="What is this workspace used for?" />
                    </div>
                    <div className="flex items-center justify-between py-2 border-t border-foreground/10">
                        <span className="text-sm text-foreground/80 font-medium flex items-center gap-2">
                            {form.is_public ? <Globe size={14} className="text-green-500" /> : <Lock size={14} className="text-foreground/40" />}
                            {form.is_public ? "Public workspace" : "Private workspace"}
                        </span>
                        <button onClick={() => setForm({ ...form, is_public: !form.is_public })}
                            className={`relative w-11 h-6 rounded-full transition-colors ${form.is_public ? "bg-blue-500" : "bg-foreground/20"}`}>
                            <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${form.is_public ? "translate-x-5" : ""}`} />
                        </button>
                    </div>
                </div>
                <div className="flex justify-end gap-3 p-5 border-t border-foreground/10">
                    <button onClick={onClose} className="px-4 py-2 text-sm text-foreground/50 hover:text-foreground">Cancel</button>
                    <button onClick={handleSave} disabled={saving}
                        className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50">
                        {saving ? <Loader2 size={13} className="animate-spin" /> : <Check size={13} />} {workspace ? "Save Changes" : "Create Workspace"}
                    </button>
                </div>
            </div>
        </div>
    );
}

// ─── Members Modal ───────────────────────────────────────────────────────────

function WorkspaceMembersModal({ ws, onClose }: { ws: Workspace; onClose: () => void }) {
    const [members, setMembers] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [addEmail, setAddEmail] = useState("");
    const [addRole, setAddRole] = useState("member");
    const [adding, setAdding] = useState(false);
    const [error, setError] = useState("");

    const load = async () => {
        setLoading(true);
        try { const d = await apiGet<any[]>(`/api/workspaces/${ws.id}/members`); setMembers(Array.isArray(d) ? d : []); }
        catch { setMembers([]); }
        setLoading(false);
    };
    useEffect(() => { load(); }, [ws.id]);

    const handleAdd = async () => {
        if (!addEmail.trim()) return;
        setAdding(true); setError("");
        try {
            await apiPost(`/api/workspaces/${ws.id}/members`, { user_id: addEmail.trim(), role: addRole });
            setAddEmail(""); load();
        } catch (e: any) { setError(e?.message || "Failed to add member"); }
        finally { setAdding(false); }
    };

    const handleRemove = async (memberId: string, memberRole: string) => {
        // #44 — Prevent removing admin or owner from workspace
        if (memberRole === "admin" || memberRole === "owner") {
            alert("Admin and owner members cannot be removed from the workspace.");
            return;
        }
        try { await apiDelete(`/api/workspaces/${ws.id}/members/${memberId}`); load(); }
        catch { }
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
            <div className="bg-background border border-foreground/10 rounded-2xl w-full max-w-md shadow-2xl">
                <div className="flex items-center justify-between p-5 border-b border-foreground/10">
                    <div>
                        <h2 className="font-semibold text-foreground">Members — {ws.name}</h2>
                        <p className="text-xs text-foreground/40 mt-0.5">Manage workspace access</p>
                    </div>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground"><X size={18} /></button>
                </div>
                <div className="p-5 space-y-4">
                    {/* Add member */}
                    <div className="flex gap-2">
                        <input
                            value={addEmail} onChange={e => setAddEmail(e.target.value)}
                            onKeyDown={e => e.key === "Enter" && handleAdd()}
                            placeholder="User ID or email…"
                            className="flex-1 px-3 py-2 text-sm bg-foreground/[0.04] border border-foreground/10 rounded-xl text-foreground placeholder-foreground/30 focus:outline-none focus:border-blue-500/50"
                        />
                        <select value={addRole} onChange={e => setAddRole(e.target.value)}
                            className="px-2 py-2 text-xs bg-foreground/[0.04] border border-foreground/10 rounded-xl text-foreground outline-none">
                            <option value="member">Member</option>
                            <option value="admin">Admin</option>
                            <option value="viewer">Viewer</option>
                        </select>
                        <button onClick={handleAdd} disabled={adding}
                            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50">
                            {adding ? <Loader2 size={12} className="animate-spin" /> : <Plus size={12} />}
                        </button>
                    </div>
                    {error && <p className="text-xs text-red-400">{error}</p>}

                    {/* Members list */}
                    {loading ? (
                        <div className="py-6 flex justify-center"><Loader2 size={20} className="animate-spin text-blue-400" /></div>
                    ) : members.length === 0 ? (
                        <p className="text-sm text-foreground/40 text-center py-6">No members yet. Add someone above.</p>
                    ) : (
                        <div className="space-y-2 max-h-64 overflow-y-auto">
                            {members.map((m: any) => (
                                <div key={m.id} className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-background border border-foreground/8">
                                    <div className="flex items-center gap-2">
                                        <div className="w-7 h-7 rounded-full bg-blue-500/20 flex items-center justify-center text-xs font-bold text-blue-400">
                                            {(m.full_name || m.user_id || "?").charAt(0).toUpperCase()}
                                        </div>
                                        <div>
                                            <p className="text-sm text-foreground/90 font-medium">{m.full_name || m.user_id}</p>
                                            <p className="text-[10px] text-foreground/40 capitalize">{m.role}</p>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => handleRemove(m.id, m.role)}
                                        disabled={m.role === "admin" || m.role === "owner"}
                                        title={m.role === "admin" || m.role === "owner" ? "Cannot remove admin/owner" : "Remove member"}
                                        className="text-foreground/30 hover:text-red-400 transition p-1 rounded-lg hover:bg-red-500/10 disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:bg-transparent disabled:hover:text-foreground/30">
                                        <X size={13} />
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

// ─── Workspace Card ───────────────────────────────────────────────────────────

function WorkspaceCard({ ws, onEdit, onDelete, onMembers }: { ws: Workspace; onEdit: (ws: Workspace) => void; onDelete: (id: string) => void; onMembers: (ws: Workspace) => void }) {
    const hue = ws.name.split("").reduce((a, c) => a + c.charCodeAt(0), 0) % 360;
    return (
        <div className="p-5 rounded-2xl border border-foreground/10 bg-background dark:bg-foreground/[0.01] hover:bg-foreground/[0.04] dark:hover:bg-background transition-all group">
            <div className="flex items-start justify-between gap-3 mb-3">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl flex items-center justify-center text-white text-sm font-bold shrink-0"
                        style={{ background: `hsl(${hue}, 60%, 45%)` }}>
                        {ws.name.charAt(0).toUpperCase()}
                    </div>
                    <div>
                        <p className="font-semibold text-foreground text-sm">{ws.name}</p>
                        <p className="text-xs text-foreground/40 font-mono">/{ws.slug}</p>
                    </div>
                </div>
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button onClick={() => onEdit(ws)} className="p-1.5 rounded-lg text-foreground/40 hover:text-blue-500 hover:bg-blue-500/10 transition-colors"><Edit2 size={13} /></button>
                    <button onClick={() => onDelete(ws.id)} className="p-1.5 rounded-lg text-foreground/40 hover:text-red-500 hover:bg-red-500/10 transition-colors"><Trash2 size={13} /></button>
                </div>
            </div>
            {ws.description && <p className="text-xs text-foreground/50 mb-3 line-clamp-2">{ws.description}</p>}
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-xs text-foreground/50">
                    <Users size={11} />
                    <span>{ws.member_count ?? 0} members</span>
                </div>
                <div className="flex items-center gap-1.5">
                    <button onClick={() => onMembers(ws)} className="text-[10px] px-2 py-1 rounded-lg bg-foreground/5 border border-foreground/10 text-foreground/60 hover:bg-blue-500/10 hover:text-blue-400 hover:border-blue-500/20 transition flex items-center gap-1">
                        <Users size={9} /> Members
                    </button>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${ws.is_public ? "bg-green-500/15 text-green-500" : "bg-foreground/10 text-foreground/50"}`}>
                        {ws.is_public ? "Public" : "Private"}
                    </span>
                </div>
            </div>
        </div>
    );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function WorkspacesPage() {
    const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
    const [loading, setLoading] = useState(true);
    const [showCreate, setShowCreate] = useState(false);
    const [editWs, setEditWs] = useState<Workspace | null>(null);
    const [managingMembersWs, setManagingMembersWs] = useState<Workspace | null>(null);
    const [toast, setToast] = useState("");
    const showToast = (msg: string) => { setToast(msg); setTimeout(() => setToast(""), 3000); };

    const load = useCallback(async () => {
        setLoading(true);
        try {
            const data = await apiGet<Workspace[] | { items: Workspace[] }>("/api/workspaces");
            setWorkspaces(Array.isArray(data) ? data : (data?.items ?? []));
        } catch { setWorkspaces([]); }
        finally { setLoading(false); }
    }, []);

    useEffect(() => { load(); }, [load]);

    const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);

    const handleDelete = async (id: string) => {
        try { await apiDelete(`/api/workspaces/${id}`); setWorkspaces((prev) => prev.filter((w) => w.id !== id)); setDeleteConfirmId(null); showToast("Workspace deleted"); }
        catch (e: any) { showToast(e?.message || "Failed to delete"); setDeleteConfirmId(null); }
    };

    return (
        <div className="space-y-6 bg-background text-foreground">
            {/* Toast */}
            {toast && (
                <div className="fixed bottom-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 rounded-xl bg-blue-600 text-white text-sm shadow-2xl animate-in fade-in slide-in-from-bottom-2 duration-300">
                    <Check size={14} strokeWidth={3} /> {toast}
                </div>
            )}

            {/* Header */}
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h1 className="text-2xl font-bold text-foreground flex items-center gap-2">
                        <Building2 size={22} className="text-blue-500 dark:text-blue-400" /> Workspaces
                    </h1>
                    <p className="text-sm text-foreground/50 mt-1">Organize your teams and projects into separate workspaces</p>
                </div>
                <button onClick={() => setShowCreate(true)}
                    className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium transition-colors">
                    <Plus size={15} /> New Workspace
                </button>
            </div>

            {/* How It Works */}
            <HowItWorks
                pageKey="workspaces"
                color="purple"
                description="Workspaces are isolated environments to organise your teams and projects — useful for separating different clients, products, or divisions."
                bullets={[
                    "Click New Workspace to create a workspace with a name, slug, description, and visibility (public/private).",
                    "Click Members on any card to manage who has access to that workspace.",
                    "Hover over a workspace card to reveal the edit and delete actions.",
                    "Private workspaces are only accessible to members you explicitly add.",
                ]}
            />

            {/* Content */}
            {loading ? (
                <div className="flex items-center justify-center py-20"><Loader2 size={28} className="animate-spin text-blue-400" /></div>
            ) : workspaces.length === 0 ? (
                <div className="text-center py-20">
                    <Building2 size={48} className="text-foreground/15 mx-auto mb-4" />
                    <p className="text-foreground/40 text-sm">No workspaces yet</p>
                    <button onClick={() => setShowCreate(true)}
                        className="mt-4 text-blue-500 dark:text-blue-400 hover:underline text-sm flex items-center gap-1 mx-auto">
                        <Plus size={13} /> Create your first workspace
                    </button>
                </div>
            ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {workspaces.map((ws) => (
                        <WorkspaceCard key={ws.id} ws={ws} onEdit={setEditWs} onDelete={(id) => setDeleteConfirmId(id)} onMembers={setManagingMembersWs} />
                    ))}
                </div>
            )}

            {/* Modals */}
            {showCreate && (
                <WorkspaceModal onSave={(ws) => { setWorkspaces((prev) => [ws, ...prev]); setShowCreate(false); showToast("Workspace created"); }} onClose={() => setShowCreate(false)} />
            )}
            {editWs && (
                <WorkspaceModal workspace={editWs} onSave={(ws) => { setWorkspaces((prev) => prev.map((w) => w.id === ws.id ? ws : w)); setEditWs(null); showToast("Workspace updated"); }} onClose={() => setEditWs(null)} />
            )}
            {managingMembersWs && (
                <WorkspaceMembersModal ws={managingMembersWs} onClose={() => setManagingMembersWs(null)} />
            )}
            {/* #45 — Delete confirmation modal */}
            {deleteConfirmId && (
                <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
                    <div className="bg-background border border-foreground/10 rounded-2xl w-full max-w-sm shadow-2xl p-6 text-center">
                        <div className="w-14 h-14 rounded-full bg-red-500/10 border border-red-500/20 flex items-center justify-center mx-auto mb-4">
                            <Trash2 size={22} className="text-red-500" />
                        </div>
                        <h2 className="text-base font-bold text-foreground mb-1">Delete Workspace</h2>
                        <p className="text-xs text-foreground/50 mb-5">This will permanently remove the workspace and all its data. This action cannot be undone.</p>
                        <div className="flex gap-2">
                            <button onClick={() => setDeleteConfirmId(null)} className="flex-1 px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Cancel</button>
                            <button onClick={() => handleDelete(deleteConfirmId)} className="flex-1 px-4 py-2 text-xs rounded-lg bg-red-600 text-white font-semibold hover:bg-red-500 transition">Delete</button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
