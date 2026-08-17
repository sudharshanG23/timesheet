"use client";

import { useState } from "react";
import { Building2, X, AlertCircle } from "lucide-react";
import { apiPost } from "@/services/api";

interface CreateOrgModalProps {
    isOpen: boolean;
    onClose: () => void;
    onCreated: () => void;
}

const base = "w-full px-3 py-2 text-sm bg-background border rounded-xl outline-none transition-all";
const inputCls = (err?: string) => `${base} ${err ? "border-red-500 focus:border-red-500" : "border-foreground/10 focus:border-blue-500 focus:ring-1 focus:ring-blue-500"}`;
const selectCls = (err?: string) => inputCls(err) + " cursor-pointer";

const TIMEZONE_OPTIONS = [
    { value: "utc", label: "UTC" },
];

const CURRENCY_OPTIONS = [
    { value: "usd", label: "USD" },
];

const SUBSCRIPTION_PLAN_OPTIONS = [
    { value: "default", label: "Default" },
];

const SUBSCRIPTION_STATUS_OPTIONS = [
    { value: "default", label: "Default" },
];

function FieldError({ msg }: { msg?: string }) {
    if (!msg) return null;
    return <p className="text-xs text-red-500 mt-1">{msg}</p>;
}

function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
    return (
        <div className="space-y-1">
            <label className="block text-sm font-medium text-foreground/80">
                {label}{required && <span className="text-red-400 ml-0.5">*</span>}
            </label>
            {children}
        </div>
    );
}

export function CreateOrgModal({ isOpen, onClose, onCreated }: CreateOrgModalProps) {
    const [form, setForm] = useState({
        name: "",
        domain: "",
        timezone: "utc",
        currency: "usd",
        subscription_plan: "default",
        subscription_status: "default",
        billing_cycle_start: "",
        status: "1",
    });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [nameError, setNameError] = useState("");

    const set = (field: string, value: string) => {
        setForm(prev => ({ ...prev, [field]: value }));
        if (field === "name") setNameError("");
    };

    if (!isOpen) return null;

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError("");
        if (!form.name.trim()) { setNameError("Organization name is required."); return; }

        setLoading(true);
        try {
            await apiPost("/api/organizations", {
                name: form.name.trim(),
                domain: form.domain.trim() || undefined,
                timezone: form.timezone || "utc",
                currency: form.currency || "usd",
                subscription_plan: form.subscription_plan || undefined,
                subscription_status: form.subscription_status === "default" ? undefined : form.subscription_status,
                billing_cycle_start: form.billing_cycle_start || undefined,
                status: Number(form.status),
            });
            onCreated();
            onClose();
            setForm({ name: "", domain: "", timezone: "utc", currency: "usd", subscription_plan: "default", subscription_status: "default", billing_cycle_start: "", status: "1" });
        } catch (err: any) {
            setError(err.message || "Failed to create organisation");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6">
            <div className="absolute inset-0 bg-background/80 backdrop-blur-sm" onClick={onClose} />
            <div className="relative w-full max-w-lg bg-background border border-foreground/10 rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                {/* Header */}
                <div className="flex items-center justify-between p-5 border-b border-foreground/5 bg-background">
                    <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg bg-blue-500/10 flex items-center justify-center text-blue-500">
                            <Building2 size={16} />
                        </div>
                        <h2 className="text-lg font-semibold text-foreground">Add Organization</h2>
                    </div>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground/80 hover:bg-foreground/5 p-1.5 rounded-lg transition-colors">
                        <X size={18} />
                    </button>
                </div>

                {/* Body */}
                <form onSubmit={handleSubmit} noValidate className="p-5 space-y-4 overflow-y-auto max-h-[70vh]">
                    {error && (
                        <div className="flex items-center gap-2 p-3 rounded-xl bg-red-500/10 text-red-500 text-sm border border-red-500/20">
                            <AlertCircle size={16} className="shrink-0" />
                            <p>{error}</p>
                        </div>
                    )}

                    <Field label="Organization Name" required>
                        <input type="text" value={form.name} onChange={e => set("name", e.target.value)} placeholder="e.g. Acme Corp" className={inputCls(nameError)} autoFocus />
                        <FieldError msg={nameError} />
                    </Field>

                    <Field label="Domain">
                        <input type="text" value={form.domain} onChange={e => set("domain", e.target.value)} placeholder="e.g. acme.com" className={inputCls()} />
                    </Field>

                    <div className="grid grid-cols-2 gap-4">
                        <Field label="Timezone">
                            <select value={form.timezone} onChange={e => set("timezone", e.target.value)} className={selectCls()}>
                                {TIMEZONE_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                            </select>
                        </Field>
                        <Field label="Currency">
                            <select value={form.currency} onChange={e => set("currency", e.target.value)} className={selectCls()}>
                                {CURRENCY_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                            </select>
                        </Field>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <Field label="Subscription Plan">
                            <select value={form.subscription_plan} onChange={e => set("subscription_plan", e.target.value)} className={selectCls()}>
                                {SUBSCRIPTION_PLAN_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                            </select>
                        </Field>
                        <Field label="Subscription Status">
                            <select value={form.subscription_status} onChange={e => set("subscription_status", e.target.value)} className={selectCls()}>
                                {SUBSCRIPTION_STATUS_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                            </select>
                        </Field>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <Field label="Billing Cycle Start">
                            <input type="date" value={form.billing_cycle_start} onChange={e => set("billing_cycle_start", e.target.value)} className={inputCls()} />
                        </Field>
                        <Field label="Status">
                            <select value={form.status} onChange={e => set("status", e.target.value)} className={selectCls()}>
                                <option value="1">Active</option>
                                <option value="0">Inactive</option>
                            </select>
                        </Field>
                    </div>

                    {/* Footer */}
                    <div className="pt-4 flex items-center justify-end gap-3 border-t border-foreground/5 mt-2">
                        <button type="button" onClick={onClose} className="px-4 py-2 text-sm font-medium text-foreground/60 hover:text-foreground hover:bg-foreground/5 rounded-xl transition-colors">
                            Cancel
                        </button>
                        <button type="submit" disabled={loading} className="px-6 py-2 text-sm font-medium text-white bg-blue-600 hover:bg-blue-500 active:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl transition-all shadow-sm shadow-blue-500/20">
                            {loading ? "Creating..." : "Create Organization"}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}
