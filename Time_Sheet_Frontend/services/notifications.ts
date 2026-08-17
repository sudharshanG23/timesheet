/**
 * Notifications API Service
 */

import { apiGet, apiPut, apiPost, apiDelete } from "./api";

const BASE_URL = "/api/notifications";
const NOTIFICATION_REQUEST_TIMEOUT = 90000;

// =============== Types ===============

export type NotificationType = "task" | "mention" | "comment" | "system" | "reminder" | "approval" | "task_assigned" | "due_soon" | "overdue" | "TASK_ASSIGNED" | "TASK_ACCEPTED" | "TASK_REJECTED" | "TASK_DELEGATED" | "TASK_COMMENTED" | "TIMESHEET_SUBMITTED" | "TIMESHEET_APPROVED";

export interface NotificationData {
    task_id?: number;
    comment_id?: number;
    task_name?: string;
    actor_id?: number;
    actor_name?: string;
    assignee_id?: number;
    reporting_to?: number;
    assignment_status?: number;
    remarks?: string;
    delegated_to_id?: number;
    delegated_to_name?: string;
    [key: string]: unknown;
}

export interface Notification {
    id: string;
    type: NotificationType | string;
    title: string;
    message?: string;
    link?: string;
    entity_type?: string;
    entity_id?: number;
    is_read: boolean;
    created_at: string;
    read_at?: string;
    data?: NotificationData;
}

export interface NotificationsResponse {
    items: Notification[];
    total: number;
    unread_count: number;
}

type NotificationLinkSource = {
    link?: string;
    data?: NotificationData;
    entity_type?: string;
    entity_id?: number | string | null;
};

export function buildTaskNotificationLink(taskId: number | string, commentId?: number | string | null): string {
    const params = new URLSearchParams({ task: String(taskId) });
    if (commentId !== undefined && commentId !== null && String(commentId).trim()) {
        params.set("comment", String(commentId));
    }
    return `/tasks?${params.toString()}`;
}

export function resolveNotificationLink(notification: NotificationLinkSource): string | undefined {
    const taskId = notification.data?.task_id
        ?? (notification.entity_type === "task" ? notification.entity_id : undefined);
    const commentId = notification.data?.comment_id;

    if (taskId !== undefined && taskId !== null && String(taskId).trim()) {
        return buildTaskNotificationLink(taskId, commentId);
    }

    const rawLink = notification.link?.trim();
    if (!rawLink) return undefined;

    const taskPathMatch = rawLink.match(/^\/tasks\/(\d+)$/);
    if (taskPathMatch) {
        return buildTaskNotificationLink(taskPathMatch[1]);
    }

    if (rawLink.startsWith("/tasks")) {
        try {
            const normalized = new URL(rawLink, "https://local.invalid");
            const normalizedTaskId = normalized.searchParams.get("task") ?? normalized.searchParams.get("id");
            const normalizedCommentId = normalized.searchParams.get("comment");
            if (normalizedTaskId) {
                return buildTaskNotificationLink(normalizedTaskId, normalizedCommentId);
            }
        } catch {
            return rawLink;
        }
    }

    return rawLink;
}

// =============== API Functions ===============

/**
 * Get notifications for current user (paginated).
 *
 * The backend expects `page` / `page_size`. The legacy `skip` / `limit`
 * params are still accepted here and translated for one release window so
 * older callers don't break — prefer `page`/`page_size` going forward.
 */
export async function getNotifications(params?: {
    page?: number;
    page_size?: number;
    /** @deprecated use `page` */
    skip?: number;
    /** @deprecated use `page_size` */
    limit?: number;
    unread_only?: boolean;
}): Promise<NotificationsResponse> {
    const { skip, limit, page, page_size, unread_only } = params ?? {};
    const effectivePageSize = page_size ?? limit ?? 50;
    let effectivePage = page;
    if (effectivePage === undefined) {
        if (skip !== undefined && effectivePageSize > 0) {
            effectivePage = Math.floor(skip / effectivePageSize) + 1;
        } else {
            effectivePage = 1;
        }
    }
    const queryParams: Record<string, string | number | boolean | undefined> = {
        page: effectivePage,
        page_size: effectivePageSize,
    };
    if (unread_only !== undefined) queryParams.unread_only = unread_only;
    return apiGet<NotificationsResponse>(BASE_URL, queryParams, { timeout: NOTIFICATION_REQUEST_TIMEOUT });
}

/**
 * Get unread notification count
 */
export async function getUnreadCount(): Promise<number> {
    const response = await apiGet<{ unread_count: number }>(`${BASE_URL}/unread-count`, undefined, { timeout: NOTIFICATION_REQUEST_TIMEOUT });
    return response.unread_count;
}

/**
 * Mark a notification as read
 */
export async function markAsRead(id: string): Promise<{ message: string }> {
    return apiPut<{ message: string }>(`${BASE_URL}/${id}/read`, {});
}

/**
 * Mark all notifications as read
 */
export async function markAllAsRead(): Promise<void> {
    await apiPut(`${BASE_URL}/mark-all-read`, {});
}

/**
 * Delete a notification
 */
export async function deleteNotification(id: string): Promise<void> {
    return apiDelete(`${BASE_URL}/${id}`);
}

/**
 * Create sample notifications for testing
 */
export async function createSampleNotifications(): Promise<{ message: string; count: number }> {
    return apiPost<{ message: string; count: number }>(`${BASE_URL}/sample`, {});
}

