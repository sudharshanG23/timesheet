"use client";

import { useEffect, useState, useRef } from "react";
import {
    Building2, Save, CheckCircle, AlertCircle, RefreshCw, Pencil, Calendar
} from "lucide-react";

import { apiFetch } from "@/services/api";
import {
    TIMEZONE_OPTIONS,
    CURRENCY_OPTIONS,
    SUBSCRIPTION_PLAN_OPTIONS,
    SUBSCRIPTION_STATUS_OPTIONS,
    STATUS_OPTIONS,
    type SelectOption,
} from "@/components/timesheet/lookups";

interface OrgData {
    id: number;
    name: string;
    domain: string | null;
    timezone: string | null;
    currency: string | null;
    subscription_plan: string | null;
    subscription_status: number | null;
    billing_cycle_start: string | null;
    status: number;
    created_at: string | null;
    updated_at: string | null;
}

/* ── Inline-editable text field ─────────────────────────────────────────── */
function TextField({ label, value, onSave, hint }: {
    label: string;
    value: string;
    onSave: (v: string) => void;
    hint?: string;
}) {
    const [editing, setEditing] = useState(false);
    const [draft, setDraft] = useState(value);
    const inputRef = useRef<HTMLInputElement>(null);

    useEffect(() => { setDraft(value); }, [value]);
    useEffect(() => { if (editing) inputRef.current?.focus(); }, [editing]);

    const commit = () => {
        setEditing(false);
        if (draft !== value) onSave(draft);
    };

    return (
        <div className="group flex items-center justify-between py-3 border-b border-foreground/5 last:border-0">
            <div className="flex-1">
                <p className="text-xs font-medium text-foreground/40 uppercase tracking-wider mb-0.5">{label}</p>
                {editing ? (
                    <input
                        ref={inputRef}
                        type="text"
                        value={draft}
                        onChange={e => setDraft(e.target.value)}
                        onBlur={commit}
                        onKeyDown={e => { if (e.key === "Enter") commit(); if (e.key === "Escape") { setDraft(value); setEditing(false); } }}
                        className="text-sm text-foreground bg-transparent border-b border-blue-500 outline-none w-full pb-0.5"
                    />
                ) : (
                    <p className="text-sm text-foreground/80">{value || <span className="text-foreground/30 italic">Not set</span>}</p>
                )}
                {hint && <p className="text-xs text-foreground/30 mt-0.5">{hint}</p>}
            </div>
            <button
                onClick={() => setEditing(true)}
                className="ml-3 p-1.5 rounded-lg text-foreground/20 hover:text-blue-400 hover:bg-blue-500/10 transition-all opacity-0 group-hover:opacity-100"
            >
                <Pencil size={13} />
            </button>
        </div>
    );
}

/* ── Inline-editable dropdown field ─────────────────────────────────────── */
function SelectField({ label, value, options, onSave, hint }: {
    label: string;
    value: string | number;
    options: SelectOption[];
    onSave: (v: string) => void;
    hint?: string;
}) {
    const [editing, setEditing] = useState(false);
    const displayLabel = options.find(o => String(o.value) === String(value))?.label || String(value || "");

    return (
        <div className="group flex items-center justify-between py-3 border-b border-foreground/5 last:border-0">
            <div className="flex-1">
                <p className="text-xs font-medium text-foreground/40 uppercase tracking-wider mb-0.5">{label}</p>
                {editing ? (
                    <select
                        autoFocus
                        value={String(value ?? "")}
                        onChange={e => { onSave(e.target.value); setEditing(false); }}
                        onBlur={() => setEditing(false)}
                        className="text-sm text-foreground bg-background border-b border-blue-500 outline-none w-full pb-0.5"
                    >
                        <option value="">— Select —</option>
                        {options.map(o => (
                            <option key={String(o.value)} value={String(o.value)}>{o.label}</option>
                        ))}
                    </select>
                ) : (
                    <p className="text-sm text-foreground/80">{displayLabel || <span className="text-foreground/30 italic">Not set</span>}</p>
                )}
                {hint && <p className="text-xs text-foreground/30 mt-0.5">{hint}</p>}
            </div>
            <button
                onClick={() => setEditing(true)}
                className="ml-3 p-1.5 rounded-lg text-foreground/20 hover:text-blue-400 hover:bg-blue-500/10 transition-all opacity-0 group-hover:opacity-100"
            >
                <Pencil size={13} />
            </button>
        </div>
    );
}

/* ── Inline-editable date field ─────────────────────────────────────────── */
function DateField({ label, value, onSave, hint }: {
    label: string;
    value: string;
    onSave: (v: string) => void;
    hint?: string;
}) {
    const [editing, setEditing] = useState(false);
    const [draft, setDraft] = useState(value);
    const inputRef = useRef<HTMLInputElement>(null);

    useEffect(() => { setDraft(value); }, [value]);
    useEffect(() => { if (editing) inputRef.current?.focus(); }, [editing]);

    const commit = () => {
        setEditing(false);
        if (draft !== value) onSave(draft);
    };

    return (
        <div className="group flex items-center justify-between py-3 border-b border-foreground/5 last:border-0">
            <div className="flex-1">
                <p className="text-xs font-medium text-foreground/40 uppercase tracking-wider mb-0.5">{label}</p>
                {editing ? (
                    <input
                        ref={inputRef}
                        type="date"
                        value={draft}
                        onChange={e => setDraft(e.target.value)}
                        onBlur={commit}
                        onKeyDown={e => { if (e.key === "Enter") commit(); if (e.key === "Escape") { setDraft(value); setEditing(false); } }}
                        className="text-sm text-foreground bg-transparent border-b border-blue-500 outline-none w-full pb-0.5"
                    />
                ) : (
                    <p className="text-sm text-foreground/80">
                        {value ? new Date(value + "T00:00:00").toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" }) : <span className="text-foreground/30 italic">Not set</span>}
                    </p>
                )}
                {hint && <p className="text-xs text-foreground/30 mt-0.5">{hint}</p>}
            </div>
            <button
                onClick={() => setEditing(true)}
                className="ml-3 p-1.5 rounded-lg text-foreground/20 hover:text-blue-400 hover:bg-blue-500/10 transition-all opacity-0 group-hover:opacity-100"
            >
                <Calendar size={13} />
            </button>
        </div>
    );
}

/* ── Main page ──────────────────────────────────────────────────────────── */
export default function OrganizationSettingsPage() {
    const [org, setOrg] = useState<OrgData | null>(null);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [toast, setToast] = useState<{ msg: string; ok: boolean } | null>(null);

    const showToast = (msg: string, ok = true) => {
        setToast({ msg, ok });
        setTimeout(() => setToast(null), 3500);
    };

    const fetchOrg = async () => {
        setLoading(true);
        setError("");
        try {
            const data = await apiFetch<OrgData>("/api/organizations/my");
            setOrg(data);
        } catch (e: any) {
            setError(e.message || "Failed to load organization");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { fetchOrg(); }, []);

    const saveField = async (field: string, value: string) => {
        if (!org) return;
        setSaving(true);
        try {
            const body: Record<string, unknown> = { [field]: value || null };
            // Convert numeric fields
            if (field === "subscription_status" || field === "status") {
                body[field] = value ? Number(value) : null;
            }
            const updated = await apiFetch<OrgData>(`/api/organizations/${org.id}`, {
                method: "PUT",
                body: JSON.stringify(body),
            });
            setOrg(updated);
            showToast("Saved successfully");
        } catch (e: any) {
            showToast(e.message || "Failed to save", false);
        } finally {
            setSaving(false);
        }
    };

    if (loading) {
        return (
            <div className="flex items-center justify-center min-h-screen">
                <RefreshCw size={20} className="animate-spin text-foreground/30" />
            </div>
        );
    }

    if (error || !org) {
        return (
            <div className="flex flex-col items-center justify-center min-h-screen gap-3">
                <AlertCircle size={36} className="text-red-400" />
                <p className="text-foreground/50">{error || "No organization found"}</p>
                <button onClick={fetchOrg} className="text-xs text-blue-400 hover:underline">Retry</button>
            </div>
        );
    }

    return (
        <div className="bg-background text-foreground max-w-4xl mx-auto">
            {/* Toast */}
            {toast && (
                <div className={`fixed top-6 right-6 z-50 px-5 py-3 rounded-xl shadow-2xl text-sm font-medium flex items-center gap-2 ${toast.ok ? "bg-emerald-600 text-white" : "bg-red-600 text-white"}`}>
                    {toast.ok ? <CheckCircle size={16} /> : <AlertCircle size={16} />}
                    {toast.msg}
                </div>
            )}

            {/* Header */}
            <div className="flex items-start justify-between mb-8">
                <div>
                    <div className="flex items-center gap-3 mb-2">
                        <div className="p-2 rounded-xl bg-blue-500/10 border border-blue-500/20">
                            <Building2 size={20} className="text-blue-400" />
                        </div>
                        <h1 className="text-2xl font-bold">{org.name}</h1>
                        <span className={`inline-flex items-center text-xs font-medium px-2.5 py-1 rounded-full border ${org.status === 1 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" : "bg-red-500/10 text-red-400 border-red-500/20"}`}>
                            {org.status === 1 ? "Active" : "Inactive"}
                        </span>
                    </div>
                    <p className="text-sm text-foreground/40 ml-[52px]">
                        {org.domain && <>{org.domain} &nbsp;·&nbsp;</>}
                        {org.timezone || "UTC"} &nbsp;·&nbsp; {org.currency || "USD"}
                    </p>
                </div>
                {saving && <RefreshCw size={16} className="animate-spin text-foreground/30 mt-2" />}
            </div>

            <div className="grid md:grid-cols-2 gap-6">
                {/* Basic Info */}
                <div className="rounded-2xl border border-foreground/10 bg-background p-5">
                    <h2 className="text-sm font-semibold text-foreground/60 uppercase tracking-wider mb-4 flex items-center gap-2">
                        <Building2 size={14} /> Basic Information
                    </h2>
                    <TextField label="Organization Name" value={org.name} onSave={v => saveField("name", v)} />
                    <TextField label="Domain" value={org.domain || ""} onSave={v => saveField("domain", v)} hint="e.g. acme.com" />
                    <SelectField label="Status" value={org.status} options={STATUS_OPTIONS} onSave={v => saveField("status", v)} />
                </div>

                {/* Regional */}
                <div className="rounded-2xl border border-foreground/10 bg-background p-5">
                    <h2 className="text-sm font-semibold text-foreground/60 uppercase tracking-wider mb-4 flex items-center gap-2">
                        🌐 Regional Settings
                    </h2>
                    <SelectField label="Timezone" value={org.timezone || ""} options={TIMEZONE_OPTIONS} onSave={v => saveField("timezone", v)} />
                    <SelectField label="Currency" value={org.currency || ""} options={CURRENCY_OPTIONS} onSave={v => saveField("currency", v)} />
                </div>

                {/* Subscription */}
                <div className="rounded-2xl border border-foreground/10 bg-background p-5 md:col-span-2">
                    <h2 className="text-sm font-semibold text-foreground/60 uppercase tracking-wider mb-4 flex items-center gap-2">
                        💳 Subscription & Billing
                    </h2>
                    <div className="grid md:grid-cols-2 gap-0 md:gap-x-6">
                        <SelectField label="Subscription Plan" value={org.subscription_plan || ""} options={SUBSCRIPTION_PLAN_OPTIONS} onSave={v => saveField("subscription_plan", v)} />
                        <SelectField label="Subscription Status" value={org.subscription_status ?? ""} options={SUBSCRIPTION_STATUS_OPTIONS} onSave={v => saveField("subscription_status", v)} />
                        <DateField label="Billing Cycle Start" value={org.billing_cycle_start || ""} onSave={v => saveField("billing_cycle_start", v)} hint="Start date of the billing cycle" />
                    </div>
                </div>
            </div>
        </div>
    );
}
