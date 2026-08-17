"use client";

import { useEffect, useState } from "react";
import { createClient, updateClient } from "@/services/clients";
import { apiGet } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import type { Client, ClientCreate, ClientUpdate, Country } from "@/types/api";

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

// Removed static COUNTRIES array

import { StatusToggle } from "@/components/timesheet/StatusToggle";

//     Form Data                                                                 
interface FormData {
    client_id: string;
    name: string;
    short_name: string;
    description: string;
    contact_person: string;
    email: string;
    phone: string;
    billing_address: string;
    country_id: string;
    status: string;
}

type Errors = Partial<Record<keyof FormData, string>>;

const EMPTY_FORM: FormData = {
    client_id: "", name: "", short_name: "", description: "", contact_person: "", email: "", phone: "",
    billing_address: "", country_id: "", status: "1",
};

function clientToForm(c: Client): FormData {
    return {
        client_id: c.client_id ?? "",
        name: c.name ?? "",
        short_name: c.short_name ?? "",
        description: c.description ?? "",
        contact_person: c.contact_person ?? "",
        email: c.email ?? "",
        phone: c.phone ?? "",
        billing_address: c.billing_address ?? "",
        country_id: String(c.country_id ?? ""),
        status: String(c.status ?? 1),
    };
}

function formToPayload(f: FormData): ClientCreate {
    return {
        client_id: f.client_id.trim(),
        name: f.name.trim(),
        short_name: f.short_name.trim() || undefined,
        description: f.description.trim() || undefined,
        contact_person: f.contact_person.trim() || undefined,
        email: f.email.trim() || undefined,
        phone: f.phone.trim() || undefined,
        billing_address: f.billing_address.trim() || undefined,
        country_id: f.country_id ? Number(f.country_id) : undefined,
        status: Number(f.status),
    } as ClientCreate;
}

function validate(f: FormData): Errors {
    const e: Errors = {};
    if (!f.name.trim()) e.name = "Client name is required.";
    else if (f.name.trim().length < 2) e.name = "Must be at least 2 characters.";
    if (f.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim())) e.email = "Please enter a valid email address.";
    if (!f.country_id) e.country_id = "Country is required.";
    return e;
}

//     Client Form Body                                                          
function ClientFormBody({ form, setForm, errors, clearErr }: {
    form: FormData; setForm: (f: FormData) => void;
    errors: Errors; clearErr: (k: keyof FormData) => void;
}) {
    const [countries, setCountries] = useState<Country[]>([]);

    useEffect(() => {
        apiGet<Country[]>("/api/countries").then(setCountries).catch(() => {});
    }, []);

    const upd = (key: keyof FormData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
        setForm({ ...form, [key]: e.target.value });
        clearErr(key);
    };

    return (
        <div className="space-y-4 px-6 py-5 overflow-y-auto max-h-[70vh]">
            <div className="grid grid-cols-2 gap-4">
                <Field label="Client Name" required>
                    <input className={inputCls(errors.name)} value={form.name} onChange={upd("name")} placeholder="Enter Client Name" />
                    <FieldError msg={errors.name} />
                </Field>
                <Field label="Short Name">
                    <input className={inputCls()} value={form.short_name} onChange={upd("short_name")} placeholder="Enter Short Name" />
                </Field>
            </div>



            <Field label="Description">
                <textarea className={inputCls() + " resize-none min-h-[60px]"} rows={2} value={form.description} onChange={upd("description")} placeholder="Enter description" />
            </Field>

            <Field label="Contact Person">
                <input className={inputCls()} value={form.contact_person} onChange={upd("contact_person")} placeholder="Enter Contact Person Name" />
            </Field>

            <div className="grid grid-cols-2 gap-4">
                <Field label="Email">
                    <input type="email" className={inputCls(errors.email)} value={form.email} onChange={upd("email")} placeholder="Enter Email Address" />
                    <FieldError msg={errors.email} />
                </Field>
                <Field label="Phone">
                    <input className={inputCls()} value={form.phone} onChange={upd("phone")} placeholder="Enter Phone Number" />
                </Field>
            </div>

            <Field label="Billing Address">
                <textarea className={inputCls() + " resize-none min-h-[80px]"} rows={2} value={form.billing_address} onChange={upd("billing_address")} placeholder="Enter billing address" />
            </Field>

            <div className="grid grid-cols-2 gap-4 items-center">
                <SearchableDropdown 
                    label="Country" required error={errors.country_id}
                    value={form.country_id}
                    onChange={(v) => { setForm({ ...form, country_id: v }); clearErr("country_id"); }}
                    options={countries.map(c => ({ id: String(c.id), name: `${c.name} (${c.id_code})` }))}
                    placeholder="Select Country"
                />
                <Field label="Status">
                    <div className="pt-2">
                        <StatusToggle
                            value={Number(form.status)}
                            onChange={(next) => setForm({ ...form, status: String(next) })}
                        />
                    </div>
                </Field>
            </div>
        </div>
    );
}

//     Shared modal chrome                                                       
function ModalShell({ title, subtitle, onClose, children }: {
    title: string; subtitle: string; onClose: () => void; children: React.ReactNode;
}) {
    return (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4" onClick={onClose}>
            <div className="w-full max-w-[480px] rounded-2xl border border-foreground/10 bg-background shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-start justify-between px-6 pt-5 pb-4 border-b border-foreground/10">
                    <div>
                        <h2 className="text-base font-bold text-foreground">{title}</h2>
                        <p className="text-xs text-foreground/50 mt-0.5">{subtitle}</p>
                    </div>
                    <button onClick={onClose} className="text-foreground/40 hover:text-foreground transition p-1 mt-0.5">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}><path d="M18 6L6 18M6 6l12 12" /></svg>
                    </button>
                </div>
                {children}
            </div>
        </div>
    );
}

const SaveBtn = ({ saving, label, onClick }: { saving: boolean; label: string; onClick: () => void }) => (
    <button type="button" onClick={onClick} disabled={saving} className="px-4 py-2 text-xs rounded-lg bg-blue-600 text-white font-semibold hover:bg-blue-500 disabled:opacity-50 transition flex items-center gap-1.5">
        {saving ? <><svg className="animate-spin" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>Saving...</> : label}
    </button>
);

//     Add Client Modal                                                          
export function AddClientModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
    const [form, setForm] = useState<FormData>(EMPTY_FORM);
    const [errors, setErrors] = useState<Errors>({});
    const [apiError, setApiError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    const clearErr = (k: keyof FormData) => setErrors(prev => { const n = { ...prev }; delete n[k]; return n; });

    const handleSubmit = async () => {
        const e = validate(form);
        if (Object.keys(e).length) { setErrors(e); return; }
        setSaving(true); setApiError(null);
        try {
            await createClient(formToPayload(form));
            onCreated(); onClose();
        } catch (ex: unknown) {
            if (ex instanceof ApiError && ex.status === 409) {
                setErrors({ name: ex.message });
            } else {
                setApiError(ex instanceof Error ? ex.message : "Failed to create client");
            }
            setSaving(false);
        }
    };

    return (
        <ModalShell title="Add Client" subtitle="Create and manage client information." onClose={onClose}>
            {apiError && <div className="mx-6 mt-4 text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{apiError}</div>}
            <ClientFormBody form={form} setForm={setForm} errors={errors} clearErr={clearErr} />
            <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-foreground/10">
                <button type="button" onClick={onClose} className="px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Cancel</button>
                <SaveBtn saving={saving} label="Add Client" onClick={() => void handleSubmit()} />
            </div>
        </ModalShell>
    );
}

//     Edit Client Modal                                                         
export function EditClientModal({ client, onClose, onSaved }: { client: Client; onClose: () => void; onSaved: () => void }) {
    const [form, setForm] = useState<FormData>(clientToForm(client));
    const [errors, setErrors] = useState<Errors>({});
    const [apiError, setApiError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    const clearErr = (k: keyof FormData) => setErrors(prev => { const n = { ...prev }; delete n[k]; return n; });

    const handleSave = async () => {
        const e = validate(form);
        if (Object.keys(e).length) { setErrors(e); return; }
        setSaving(true); setApiError(null);
        try {
            await updateClient(client.id, formToPayload(form) as ClientUpdate);
            onSaved(); onClose();
        } catch (ex: unknown) {
            if (ex instanceof ApiError && ex.status === 409) {
                setErrors({ name: ex.message });
            } else {
                setApiError(ex instanceof Error ? ex.message : "Failed to update client");
            }
            setSaving(false);
        }
    };

    return (
        <ModalShell title="Edit Client" subtitle="Update client information." onClose={onClose}>
            {apiError && <div className="mx-6 mt-4 text-sm text-red-500 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{apiError}</div>}
            <ClientFormBody form={form} setForm={setForm} errors={errors} clearErr={clearErr} />
            <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-foreground/10">
                <button type="button" onClick={onClose} className="px-4 py-2 text-xs rounded-lg border border-foreground/15 text-foreground/70 hover:bg-foreground/5 transition">Discard</button>
                <SaveBtn saving={saving} label="Save Changes" onClick={() => void handleSave()} />
            </div>
        </ModalShell>
    );
}
