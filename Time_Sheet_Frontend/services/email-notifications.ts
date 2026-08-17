/**
 * Email Notification Service
 * Handles email notification preferences and sending
 */

import { apiGet, apiPost, apiPut, apiDelete } from "./api";

const BASE_URL = "/api/email-notifications";

// =============== Types ===============

export interface EmailNotificationPreferences {
    taskAssignments: boolean;
    taskComments: boolean;
    taskMentions: boolean;
    taskDueReminders: boolean;
    taskOverdue: boolean;
    projectUpdates: boolean;
    weeklyDigest: boolean;
    dailySummary: boolean;
    approvalRequests: boolean;
    systemAlerts: boolean;
}

export interface EmailTemplate {
    id: string;
    name: string;
    subject: string;
    bodyHtml: string;
    bodyText: string;
    variables: string[];
    isActive: boolean;
    createdAt: string;
    updatedAt: string;
}

export interface EmailLog {
    id: string;
    recipientEmail: string;
    recipientName: string;
    subject: string;
    templateId?: string;
    status: "pending" | "sent" | "failed" | "bounced";
    sentAt?: string;
    errorMessage?: string;
    metadata?: Record<string, unknown>;
}

export interface SendEmailRequest {
    to: string | string[];
    subject: string;
    templateId?: string;
    templateData?: Record<string, unknown>;
    htmlContent?: string;
    textContent?: string;
    priority?: "low" | "normal" | "high";
    scheduledFor?: string;
}

interface EmailNotificationPreferencesApi {
    task_assignments: boolean;
    task_comments: boolean;
    task_mentions: boolean;
    task_due_reminders: boolean;
    task_overdue: boolean;
    project_updates: boolean;
    weekly_digest: boolean;
    daily_summary: boolean;
    approval_requests: boolean;
    system_alerts: boolean;
}

interface EmailLogApi {
    id: string;
    recipient_email: string;
    recipient_name: string;
    subject: string;
    template_id?: string;
    status: "pending" | "sent" | "failed" | "bounced";
    sent_at?: string;
    error_message?: string;
    metadata?: Record<string, unknown>;
}

interface EmailTemplateApi {
    id: string;
    name: string;
    subject: string;
    body_html: string;
    body_text: string;
    variables: string[];
    is_active: boolean;
    created_at: string;
    updated_at: string | null;
}

interface ReminderSettingsApi {
    enabled: boolean;
    days_before_due: number[];
    time: string;
    timezone: string;
}

interface DigestSettingsApi {
    enabled: boolean;
    frequency: "daily" | "weekly" | "monthly";
    day_of_week?: number;
    day_of_month?: number;
    time: string;
    timezone: string;
    include_overdue: boolean;
    include_upcoming: boolean;
    include_completed: boolean;
}

function mapPreferences(data: EmailNotificationPreferencesApi): EmailNotificationPreferences {
    return {
        taskAssignments: data.task_assignments,
        taskComments: data.task_comments,
        taskMentions: data.task_mentions,
        taskDueReminders: data.task_due_reminders,
        taskOverdue: data.task_overdue,
        projectUpdates: data.project_updates,
        weeklyDigest: data.weekly_digest,
        dailySummary: data.daily_summary,
        approvalRequests: data.approval_requests,
        systemAlerts: data.system_alerts,
    };
}

function toPreferencesApi(data: Partial<EmailNotificationPreferences>): Partial<EmailNotificationPreferencesApi> {
    return {
        task_assignments: data.taskAssignments,
        task_comments: data.taskComments,
        task_mentions: data.taskMentions,
        task_due_reminders: data.taskDueReminders,
        task_overdue: data.taskOverdue,
        project_updates: data.projectUpdates,
        weekly_digest: data.weeklyDigest,
        daily_summary: data.dailySummary,
        approval_requests: data.approvalRequests,
        system_alerts: data.systemAlerts,
    };
}

function mapReminderSettings(data: ReminderSettingsApi): ReminderSettings {
    return {
        enabled: data.enabled,
        daysBeforeDue: data.days_before_due,
        time: data.time,
        timezone: data.timezone,
    };
}

function toReminderSettingsApi(data: Partial<ReminderSettings>): Partial<ReminderSettingsApi> {
    return {
        enabled: data.enabled,
        days_before_due: data.daysBeforeDue,
        time: data.time,
        timezone: data.timezone,
    };
}

function mapDigestSettings(data: DigestSettingsApi): DigestSettings {
    return {
        enabled: data.enabled,
        frequency: data.frequency,
        dayOfWeek: data.day_of_week,
        dayOfMonth: data.day_of_month,
        time: data.time,
        timezone: data.timezone,
        includeOverdue: data.include_overdue,
        includeUpcoming: data.include_upcoming,
        includeCompleted: data.include_completed,
    };
}

function toDigestSettingsApi(data: Partial<DigestSettings>): Partial<DigestSettingsApi> {
    return {
        enabled: data.enabled,
        frequency: data.frequency,
        day_of_week: data.dayOfWeek,
        day_of_month: data.dayOfMonth,
        time: data.time,
        timezone: data.timezone,
        include_overdue: data.includeOverdue,
        include_upcoming: data.includeUpcoming,
        include_completed: data.includeCompleted,
    };
}

function mapEmailLog(log: EmailLogApi): EmailLog {
    return {
        id: log.id,
        recipientEmail: log.recipient_email,
        recipientName: log.recipient_name,
        subject: log.subject,
        templateId: log.template_id,
        status: log.status,
        sentAt: log.sent_at,
        errorMessage: log.error_message,
        metadata: log.metadata,
    };
}

function mapEmailTemplate(template: EmailTemplateApi): EmailTemplate {
    return {
        id: template.id,
        name: template.name,
        subject: template.subject,
        bodyHtml: template.body_html,
        bodyText: template.body_text,
        variables: template.variables,
        isActive: template.is_active,
        createdAt: template.created_at,
        updatedAt: template.updated_at ?? "",
    };
}

function compact(data: object): Record<string, unknown> {
    return Object.fromEntries(Object.entries(data).filter(([, value]) => value !== undefined));
}

export interface ReminderSettings {
    enabled: boolean;
    daysBeforeDue: number[];
    time: string; // HH:mm format
    timezone: string;
}

export interface DigestSettings {
    enabled: boolean;
    frequency: "daily" | "weekly" | "monthly";
    dayOfWeek?: number; // 0-6 for weekly
    dayOfMonth?: number; // 1-31 for monthly
    time: string;
    timezone: string;
    includeOverdue: boolean;
    includeUpcoming: boolean;
    includeCompleted: boolean;
}

// =============== API Functions ===============

/**
 * Get email notification preferences
 */
export async function getEmailPreferences(): Promise<EmailNotificationPreferences> {
    return mapPreferences(await apiGet<EmailNotificationPreferencesApi>(`${BASE_URL}/preferences`));
}

/**
 * Update email notification preferences
 */
export async function updateEmailPreferences(
    preferences: Partial<EmailNotificationPreferences>
): Promise<EmailNotificationPreferences> {
    const data = await apiPut<EmailNotificationPreferencesApi>(
        `${BASE_URL}/preferences`,
        compact(toPreferencesApi(preferences))
    );
    return mapPreferences(data);
}

/**
 * Get reminder settings
 */
export async function getReminderSettings(): Promise<ReminderSettings> {
    return mapReminderSettings(await apiGet<ReminderSettingsApi>(`${BASE_URL}/reminders`));
}

/**
 * Update reminder settings
 */
export async function updateReminderSettings(
    settings: Partial<ReminderSettings>
): Promise<ReminderSettings> {
    const data = await apiPut<ReminderSettingsApi>(
        `${BASE_URL}/reminders`,
        compact(toReminderSettingsApi(settings))
    );
    return mapReminderSettings(data);
}

/**
 * Get digest settings
 */
export async function getDigestSettings(): Promise<DigestSettings> {
    return mapDigestSettings(await apiGet<DigestSettingsApi>(`${BASE_URL}/digest`));
}

/**
 * Update digest settings
 */
export async function updateDigestSettings(
    settings: Partial<DigestSettings>
): Promise<DigestSettings> {
    const data = await apiPut<DigestSettingsApi>(
        `${BASE_URL}/digest`,
        compact(toDigestSettingsApi(settings))
    );
    return mapDigestSettings(data);
}

/**
 * Send a test email to verify settings
 */
export async function sendTestEmail(): Promise<{ success: boolean; message: string }> {
    return apiPost<{ success: boolean; message: string }>(
        `${BASE_URL}/test`,
        {}
    );
}

/**
 * Get email logs for current user
 */
export async function getEmailLogs(
    page: number = 1,
    limit: number = 20
): Promise<{ logs: EmailLog[]; total: number; pages: number }> {
    const data = await apiGet<{ logs: EmailLogApi[]; total: number; pages: number }>(
        `${BASE_URL}/logs`,
        { page, limit }
    );
    return { ...data, logs: data.logs.map(mapEmailLog) };
}

/**
 * Send a custom email (admin only)
 */
export async function sendEmail(
    request: SendEmailRequest
): Promise<{ success: boolean; emailId: string }> {
    const data = await apiPost<{ success: boolean; email_id: string }>(
        `${BASE_URL}/send`,
        compact({
            to: Array.isArray(request.to) ? request.to : [request.to],
            subject: request.subject,
            template_id: request.templateId,
            template_data: request.templateData,
            html_content: request.htmlContent,
            text_content: request.textContent,
            priority: request.priority,
            scheduled_for: request.scheduledFor,
        })
    );
    return { success: data.success, emailId: data.email_id };
}

/**
 * Get available email templates
 */
export async function getEmailTemplates(): Promise<EmailTemplate[]> {
    const data = await apiGet<EmailTemplateApi[]>(`${BASE_URL}/templates`);
    return data.map(mapEmailTemplate);
}

/**
 * Schedule a reminder for a task
 */
export async function scheduleTaskReminder(
    taskId: string,
    reminderDate: string,
    message?: string
): Promise<{ success: boolean; reminderId: string }> {
    return apiPost<{ success: boolean; reminderId: string }>(
        `/api/tasks/${taskId}/reminders`,
        { reminderDate, message }
    );
}

/**
 * Cancel a scheduled reminder
 */
export async function cancelTaskReminder(
    taskId: string,
    reminderId: string
): Promise<void> {
    return apiDelete(`/api/tasks/${taskId}/reminders/${reminderId}`);
}

/**
 * Unsubscribe from a specific notification type via token
 */
export async function unsubscribeWithToken(
    token: string,
    type: keyof EmailNotificationPreferences
): Promise<{ success: boolean }> {
    return apiPost<{ success: boolean }>(
        `${BASE_URL}/unsubscribe?token=${encodeURIComponent(token)}&notification_type=${encodeURIComponent(type)}`,
        {}
    );
}

// =============== Default Preferences ===============

export const defaultEmailPreferences: EmailNotificationPreferences = {
    taskAssignments: true,
    taskComments: true,
    taskMentions: true,
    taskDueReminders: true,
    taskOverdue: true,
    projectUpdates: false,
    weeklyDigest: true,
    dailySummary: false,
    approvalRequests: true,
    systemAlerts: true,
};

export const defaultReminderSettings: ReminderSettings = {
    enabled: true,
    daysBeforeDue: [1, 3],
    time: "09:00",
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
};

export const defaultDigestSettings: DigestSettings = {
    enabled: true,
    frequency: "weekly",
    dayOfWeek: 1, // Monday
    time: "08:00",
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    includeOverdue: true,
    includeUpcoming: true,
    includeCompleted: false,
};
