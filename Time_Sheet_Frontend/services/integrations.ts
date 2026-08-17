import { apiFetch, apiGet, apiPost, apiPut, apiDelete } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface Webhook {
    id: string;
    name: string;
    url: string;
    events: string[];
    is_active: boolean;
    last_triggered_at?: string;
    failure_count: number;
    created_at: string;
}

export interface WebhookCreate {
    name: string;
    url: string;
    events: string[];
    secret?: string;
    project_id?: string;
}

export interface WebhookLog {
    id: string;
    event_type: string;
    status_code?: number;
    is_success: boolean;
    response_time_ms?: number;
    error_message?: string;
    created_at: string;
}

export interface Integration {
    id: string;
    name: string;
    type: string;
    provider: string;
    is_active: boolean;
    last_sync_at?: string;
    created_at: string;
}

export interface IntegrationCreate {
    name: string;
    type: string;
    provider: string;
    config?: Record<string, unknown>;
}

// ─── Webhook Endpoints ────────────────────────────────────────────────────────

export async function listWebhooks(projectId?: string): Promise<Webhook[]> {
    const data = await apiGet<unknown>("/api/integrations/webhooks", projectId ? { project_id: projectId } : undefined);
    return Array.isArray(data) ? data : [];
}

export async function createWebhook(data: WebhookCreate): Promise<Webhook> {
    return apiPost("/api/integrations/webhooks", data);
}

export async function updateWebhook(id: string, data: Partial<WebhookCreate & { is_active: boolean }>): Promise<Webhook> {
    return apiPut(`/api/integrations/webhooks/${id}`, data);
}

export async function deleteWebhook(id: string): Promise<void> {
    return apiDelete(`/api/integrations/webhooks/${id}`);
}

export async function testWebhook(id: string): Promise<{ message: string }> {
    return apiPost(`/api/integrations/webhooks/${id}/test`);
}

export async function getWebhookLogs(id: string, limit = 20): Promise<WebhookLog[]> {
    const data = await apiGet<unknown>(`/api/integrations/webhooks/${id}/logs`, { limit });
    return Array.isArray(data) ? data : [];
}

// ─── Integration Endpoints ────────────────────────────────────────────────────

export async function listIntegrations(type?: string): Promise<Integration[]> {
    const data = await apiGet<unknown>("/api/integrations/integrations", type ? { type_filter: type } : undefined);
    return Array.isArray(data) ? data : [];
}

export async function createIntegration(data: IntegrationCreate): Promise<Integration> {
    return apiPost("/api/integrations/integrations", data);
}

export async function deleteIntegration(id: string): Promise<void> {
    return apiDelete(`/api/integrations/integrations/${id}`);
}
