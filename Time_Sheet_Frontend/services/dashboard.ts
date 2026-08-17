/**
 * Dashboard API service
 */

import { apiGet } from "./api";

// ============ Types ============

export interface UpcomingDeadline {
    task_id: string;
    task_name: string;
    due_date: string;
    priority: string;
    project_id: number | null;
    project_name: string | null;
}

export interface RecentActivity {
    id: string;
    type: string;
    message: string;
    timestamp: string;
    link: string | null;
}

export interface DashboardTaskItem {
    id: string;
    name: string;
    description: string | null;
    status_name: string | null;
    status_color: string | null;
    assignment_status: number | null;
    project_name: string | null;
    assignee_name: string | null;
    due_date: string | null;
    priority: number | null;
}

export interface PersonalDashboard {
    my_tasks_count: number;
    today_tasks_count: number;
    due_tasks_count: number;
    overdue_tasks_count: number;
    completed_today_count: number;
    completed_tasks_count: number;
    upcoming_deadlines: UpcomingDeadline[];
    hours_logged_today: number;
    hours_logged_this_week: number;
    tasks_by_status: Record<string, number>;
    status_colors?: Record<string, string>;
    recent_activity: RecentActivity[];
    ongoing_tasks: DashboardTaskItem[];
    ongoing_tasks_count: number;
    pending_tasks: DashboardTaskItem[];
    pending_tasks_count: number;
    tasks_by_assignee: { assignee_name: string; total_tasks: number; open_tasks: number }[];
    completed_this_week_tasks: DashboardTaskItem[];
}

export interface DateFilter {
    startDate?: string; // YYYY-MM-DD
    endDate?: string;   // YYYY-MM-DD
    search?: string;
    project_id?: number | string;
}

// ============ API Functions ============

export async function getPersonalDashboard(filter?: DateFilter): Promise<PersonalDashboard> {
    const params = new URLSearchParams();
    if (filter?.startDate) params.set("start_date", filter.startDate);
    if (filter?.endDate) params.set("end_date", filter.endDate);
    if (filter?.search) params.set("search", filter.search);
    if (filter?.project_id) params.set("project_id", String(filter.project_id));
    const qs = params.toString();
    return apiGet<PersonalDashboard>(`/api/dashboard/personal${qs ? `?${qs}` : ""}`);
}

