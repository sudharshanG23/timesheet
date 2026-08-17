import { apiFetch, apiGet, apiPut } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface GDPRConsent {
    marketing_emails: boolean;
    analytics_tracking: boolean;
}

export interface GDPRExportData {
    user: Record<string, unknown>;
    tasks?: unknown[];
    timesheets?: unknown[];
    comments?: unknown[];
    [key: string]: unknown;
}

// ─── GDPR Endpoints ───────────────────────────────────────────────────────────

export async function exportMyData(format: "json" | "zip" = "json"): Promise<GDPRExportData> {
    return apiGet("/api/gdpr/my-data", { format });
}

export async function deleteMyData(confirm: boolean, keepAnonymized = true): Promise<{ success: boolean; message?: string }> {
    return apiFetch("/api/gdpr/my-data", {
        method: "DELETE",
        body: JSON.stringify({ confirm, keep_anonymized: keepAnonymized }),
    });
}

export async function getConsent(): Promise<GDPRConsent> {
    return apiGet("/api/gdpr/consent");
}

export async function updateConsent(data: Partial<GDPRConsent>): Promise<GDPRConsent> {
    return apiPut("/api/gdpr/consent", data);
}

export async function getAccessLog(limit = 50): Promise<unknown[]> {
    const data = await apiGet<unknown>(`/api/gdpr/access-log`, { limit });
    return Array.isArray(data) ? data : ((data as any)?.items ?? []);
}
