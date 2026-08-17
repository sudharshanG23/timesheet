import { apiDelete, apiGet, apiPost, apiPut } from "./api";
import type { Timesheet, TimesheetCreate, TimesheetUpdate } from "@/types/api";

const BASE_URL = "/api/timesheets";

export async function getTimesheets(params?: {
  week_starting?: string;
  user_id?: number;
  status_filter?: string;
}): Promise<Timesheet[]> {
  return apiGet<Timesheet[]>(BASE_URL, params);
}

export async function getMyTimesheets(params?: {
  week_starting?: string;
  status_filter?: string;
}): Promise<Timesheet[]> {
  return apiGet<Timesheet[]>(`${BASE_URL}/my`, params);
}

export async function getTimesheet(id: string): Promise<Timesheet> {
  return apiGet<Timesheet>(`${BASE_URL}/${id}`);
}

export async function getTimesheetByWeek(weekStarting: string): Promise<Timesheet | null> {
  const items = await getMyTimesheets({ week_starting: weekStarting });
  return items[0] ?? null;
}

export async function createTimesheet(data: TimesheetCreate): Promise<Timesheet> {
  return apiPost<Timesheet>(BASE_URL, data);
}

export async function updateTimesheet(id: string, data: TimesheetUpdate): Promise<Timesheet> {
  return apiPut<Timesheet>(`${BASE_URL}/${id}`, data);
}

export async function deleteTimesheet(id: string): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

export async function submitTimesheet(id: string, resolutionComment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(
    `${BASE_URL}/${id}/submit`,
    resolutionComment?.trim() ? { resolution_comment: resolutionComment.trim() } : {},
  );
}

export async function submitNewTimesheet(data: TimesheetCreate): Promise<Timesheet> {
  return apiPost<Timesheet>(`${BASE_URL}/submit-new`, data);
}

export async function getTimesheetApprovals(
  filters:
    | string
    | {
        status_filter?: string;
        project_id?: number | string | null;
        user_id?: number | string | null;
        week_starting?: string | null;
      } = { status_filter: "all" },
): Promise<Timesheet[]> {
  if (typeof filters === "string") {
    return apiGet<Timesheet[]>(`${BASE_URL}/approvals`, { status_filter: filters });
  }

  return apiGet<Timesheet[]>(`${BASE_URL}/approvals`, {
    status_filter: filters.status_filter ?? "all",
    ...(filters.project_id ? { project_id: filters.project_id } : {}),
    ...(filters.user_id ? { user_id: filters.user_id } : {}),
    ...(filters.week_starting ? { week_starting: filters.week_starting } : {}),
  });
}

export async function getTimesheetApproval(id: string): Promise<Timesheet> {
  return apiGet<Timesheet>(`${BASE_URL}/approvals/${id}`);
}

export async function approveTimesheet(id: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(`${BASE_URL}/approvals/${id}/approve`, comment ? { comment } : {});
}

export async function denyTimesheet(id: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(
    `${BASE_URL}/approvals/${id}/deny`,
    comment?.trim() ? { comment: comment.trim() } : {},
  );
}

export async function approveTimesheetRow(id: string, lineKey: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(
    `${BASE_URL}/approvals/${id}/rows/${encodeURIComponent(lineKey)}/approve`,
    comment ? { comment } : {},
  );
}

export async function denyTimesheetRow(id: string, lineKey: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(
    `${BASE_URL}/approvals/${id}/rows/${encodeURIComponent(lineKey)}/deny`,
    comment?.trim() ? { comment: comment.trim() } : {},
  );
}

export async function approveAllTimesheetRows(id: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(`${BASE_URL}/approvals/${id}/rows/approve-all`, comment ? { comment } : {});
}

export async function denyAllTimesheetRows(id: string, comment?: string): Promise<Timesheet> {
  return apiPost<Timesheet>(
    `${BASE_URL}/approvals/${id}/rows/deny-all`,
    comment?.trim() ? { comment: comment.trim() } : {},
  );
}
