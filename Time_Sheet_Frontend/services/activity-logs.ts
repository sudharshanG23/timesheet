import { apiGet, apiPost } from "./api";

export type ActivityLog = {
  id: string;
  organization_id?: number | null;
  module: string;
  action: string;
  user_id?: number | null;
  user_name?: string | null;
  time?: string | null;
  meta_value?: Record<string, any> | null;
};

export type FetchActivityLogsParams = {
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  search?: string;
  module?: string;
  action?: string;
  start_date?: string;
  end_date?: string;
};

export type PaginatedResponse = {
  logs: ActivityLog[];
  total: number;
  skip: number;
  limit: number;
};

export async function getActivityLogs(params: FetchActivityLogsParams = {}) {
  const { page = 1, page_size = 50, sort_by = "time", sort_order = "desc", ...rest } = params;
  return apiGet<PaginatedResponse>("/api/activity-logs/logs", {
    skip: (page - 1) * page_size,
    limit: page_size,
    sort_by,
    sort_order,
    ...(Object.keys(rest).length ? rest : {}),
  });
}

export async function getActivityModules() {
  return apiGet<string[]>("/api/activity-logs/modules/list");
}

export async function getActivityActions() {
  return apiGet<string[]>("/api/activity-logs/actions/list");
}

export async function getActivityLogDetail(logId: string) {
  return apiGet<ActivityLog>(`/api/activity-logs/logs/${encodeURIComponent(logId)}`);
}
