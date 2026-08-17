/**
 * Timesheet project reports API service.
 */

import { apiGet, apiPost } from "./api";

export type TimesheetProjectExportFormat = "csv" | "xlsx" | "pdf";
export type ReportExportFormat = "csv" | "xlsx" | "pdf";

export type ReportFilterKey =
  | "date_range"
  | "users"
  | "projects"
  | "clients"
  | "teams"
  | "departments"
  | "sprints"
  | "milestones"
  | "epics"
  | "statuses"
  | "invoice_statuses";

export interface TimesheetProjectReportRequest {
  start_date: string;
  end_date: string;
  user_ids: number[];
  project_ids: number[];
}

export interface TimesheetProjectExportRequest extends TimesheetProjectReportRequest {
  selected_project_ids: number[];
}

export interface TimesheetProjectBucket {
  key: string;
  label: string;
}

export interface TimesheetProjectPeriod {
  start_date: string;
  end_date: string;
  bucket_type: "month";
  buckets: TimesheetProjectBucket[];
}

export interface TimesheetProjectTaskRow {
  task_id: number | null;
  task_key: string;
  task_name: string;
  user_names: string[];
  total_hours: number;
  buckets: Record<string, number>;
}

export interface TimesheetProjectRow {
  project_id: number;
  project_name: string;
  total_hours: number;
  task_count: number;
  user_count: number;
  tasks: TimesheetProjectTaskRow[];
}

export interface TimesheetProjectReportResponse {
  period: TimesheetProjectPeriod;
  summary: {
    total_projects: number;
    total_tasks: number;
    total_hours: number;
  };
  projects: TimesheetProjectRow[];
}

export interface ReportDefinition {
  number: string;
  id: string;
  title: string;
  description: string;
  filter_keys: ReportFilterKey[];
}

export interface ReportModuleDefinition {
  id: string;
  title: string;
  description: string;
  reports: ReportDefinition[];
}

export interface ReportCatalogResponse {
  modules: ReportModuleDefinition[];
}

export interface GenericReportRequest {
  start_date?: string | null;
  end_date?: string | null;
  user_ids: number[];
  project_ids: number[];
  client_ids: number[];
  team_ids: string[];
  department_ids: number[];
  sprint_ids: number[];
  milestone_ids: number[];
  epic_ids: string[];
  statuses: string[];
  invoice_statuses: string[];
  billable?: boolean | null;
}

export interface GenericReportColumn {
  key: string;
  label: string;
  kind?: "text" | "number" | "date" | "currency" | "percent" | string;
  align?: "left" | "right" | "center" | string;
}

export interface GenericReportSummaryItem {
  label: string;
  value: string | number;
  tone?: "default" | "success" | "warning" | "danger" | string;
}

export interface GenericReportResponse {
  report_id: string;
  title: string;
  summary: GenericReportSummaryItem[];
  columns: GenericReportColumn[];
  rows: Array<Record<string, string | number | boolean | null | undefined>>;
  groups: Array<Record<string, unknown>>;
  charts: Array<{ label: string; value: number | string }>;
  generated_at: string;
  filters_applied: Record<string, unknown>;
  source_notes: string[];
}

export interface AccumulatedReportRequest {
  start_date: string;
  end_date: string;
  project_ids: number[];
  user_ids: number[];
  group_company_by: "project";
  group_employee_by: "user";
}

export interface AccumulatedReportPeriod {
  start_date: string;
  end_date: string;
  previous_start_date: string;
  previous_end_date: string;
}

export interface AccumulatedTrendBucket {
  key: string;
  label: string;
  total_hours: number;
  billable_hours: number;
}

export interface AccumulatedCompanyKpis {
  total_hours: number;
  billable_hours: number;
  utilization_percent: number;
  total_projects: number;
}

export interface AccumulatedCompanyDeltas {
  total_hours: number;
  billable_hours: number;
  utilization_percent: number;
  total_projects: number;
}

export interface AccumulatedEmployeeKpis {
  total_users: number;
  total_hours: number;
  avg_hours_per_user: number;
  billable_percent: number;
}

export interface AccumulatedEmployeeDeltas {
  total_users: number;
  total_hours: number;
  avg_hours_per_user: number;
  billable_percent: number;
}

export interface AccumulatedProjectBreakdown {
  project_id: number;
  project_name: string;
  total_hours: number;
  billable_hours: number;
  percent: number;
}

export interface AccumulatedProjectSummaryRow {
  rank: number;
  project_id: number;
  project_name: string;
  total_hours: number;
  billable_hours: number;
  utilization_percent: number;
  users: number;
  trend: number[];
}

export interface AccumulatedTopUser {
  user_id: number;
  user_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  percent: number;
}

export interface AccumulatedUserSummaryRow {
  rank: number;
  user_id: number;
  user_name: string;
  total_hours: number;
  billable_hours: number;
  utilization_percent: number;
  projects: number;
  trend: number[];
}

export interface AccumulatedReportResponse {
  period: AccumulatedReportPeriod;
  company: {
    kpis: AccumulatedCompanyKpis;
    deltas: AccumulatedCompanyDeltas;
    project_breakdown: AccumulatedProjectBreakdown[];
    summary_rows: AccumulatedProjectSummaryRow[];
    trend_buckets: AccumulatedTrendBucket[];
  };
  employee: {
    kpis: AccumulatedEmployeeKpis;
    deltas: AccumulatedEmployeeDeltas;
    top_users: AccumulatedTopUser[];
    summary_rows: AccumulatedUserSummaryRow[];
    trend_buckets: AccumulatedTrendBucket[];
  };
}

export type AccumulatedSourceKey = "timesheet_entry" | "time_log" | "task_time_log" | "weekly_timesheet";
export type AccumulatedResultsView = "projects" | "users" | "entries";

export interface AccumulatedResultsRequest extends AccumulatedReportRequest {
  source_types: AccumulatedSourceKey[];
  approval_statuses: string[];
  billable: boolean | null;
  query: string;
  view: AccumulatedResultsView;
  page: number;
  page_size: number;
  sort_by: string;
  sort_order: "asc" | "desc";
}

export interface AccumulatedProjectResultRow extends AccumulatedProjectSummaryRow {
  entries: number;
}

export interface AccumulatedUserResultRow extends AccumulatedUserSummaryRow {
  entries: number;
}

export interface AccumulatedEntryResultRow {
  source_key: AccumulatedSourceKey;
  entry_id: string;
  timesheet_id?: string | null;
  date: string;
  user_id?: number | null;
  user_name: string;
  project_id: number;
  project_name: string;
  task_id?: number | null;
  task_name: string;
  source: string;
  hours: number;
  billable: boolean;
  approval_status: string;
  notes: string;
}

export interface AccumulatedPagedResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AccumulatedResultsResponse {
  period: AccumulatedReportPeriod;
  summary: {
    total_hours: number;
    billable_hours: number;
    non_billable_hours: number;
    total_projects: number;
    total_users: number;
    total_entries: number;
  };
  projects: AccumulatedPagedResult<AccumulatedProjectResultRow>;
  users: AccumulatedPagedResult<AccumulatedUserResultRow>;
  entries: AccumulatedPagedResult<AccumulatedEntryResultRow>;
}

export interface AccumulatedDetailKpi {
  label: string;
  value: string | number;
  kind: "hours" | "percent" | "count" | "currency" | "text" | string;
  tone: "default" | "success" | "warning" | "danger" | string;
}

export interface AccumulatedDetailResponse {
  type: "project" | "user" | "entry";
  header: {
    id: string | number;
    title: string;
    subtitle?: string;
    status?: string;
    period?: { start_date: string; end_date: string };
    meta?: Record<string, string | number | boolean | null | undefined>;
  };
  kpis: AccumulatedDetailKpi[];
  charts: Record<string, unknown>;
  tables: Record<string, unknown>;
  related: Record<string, string | number | boolean | null | undefined>;
}

export interface AccumulatedDetailParams {
  start_date?: string;
  end_date?: string;
}

export const REPORT_CATALOG_FALLBACK: ReportModuleDefinition[] = [
  {
    id: "timesheet",
    title: "Timesheet Reports",
    description: "Hours, missing logs, approvals, and billability.",
    reports: [
      { number: "1.1", id: "timesheet-employee", title: "Employee Timesheet Report", description: "Employee, project, task, hours logged, and date range.", filter_keys: ["date_range", "users", "projects"] },
      { number: "1.2", id: "timesheet-daily", title: "Daily Timesheet Report", description: "Employee total hours by date.", filter_keys: ["date_range", "users"] },
      { number: "1.3", id: "timesheet-weekly", title: "Weekly Timesheet Report", description: "Employee total hours by week.", filter_keys: ["date_range", "users"] },
      { number: "1.4", id: "timesheet-monthly", title: "Monthly Timesheet Report", description: "Employee total hours by month.", filter_keys: ["date_range", "users"] },
      { number: "1.5", id: "timesheet-missing", title: "Missing Timesheet Report", description: "Employees who have not logged time.", filter_keys: ["date_range", "users", "departments"] },
      { number: "1.6", id: "timesheet-approval", title: "Timesheet Approval Report", description: "Submitted, approved, rejected, and pending time.", filter_keys: ["date_range", "users", "projects", "statuses"] },
      { number: "1.7", id: "timesheet-billable", title: "Billable Hours Report", description: "Billable hours by employee and project.", filter_keys: ["date_range", "users", "projects", "clients"] },
      { number: "1.8", id: "timesheet-non-billable", title: "Non-Billable Hours Report", description: "Internal work, training, and meetings.", filter_keys: ["date_range", "users", "projects"] },
    ],
  },
  {
    id: "task",
    title: "Task Reports",
    description: "Status, assignment, aging, overdue, completion, delegation, and rejection.",
    reports: [
      { number: "2.1", id: "task-status", title: "Task Status Report", description: "To do, in progress, done, and blocked.", filter_keys: ["projects", "users", "statuses"] },
      { number: "2.2", id: "task-assignment", title: "Task Assignment Report", description: "Task, assignee, and reporter.", filter_keys: ["projects", "users"] },
      { number: "2.3", id: "task-aging", title: "Task Aging Report", description: "Open tasks and days open.", filter_keys: ["projects", "users", "statuses"] },
      { number: "2.4", id: "task-overdue", title: "Overdue Tasks Report", description: "Due date passed and not completed.", filter_keys: ["projects", "users"] },
      { number: "2.5", id: "task-completion", title: "Task Completion Report", description: "Completed tasks and completion percentage.", filter_keys: ["projects", "users", "statuses"] },
      { number: "2.6", id: "task-delegation", title: "Task Delegation Report", description: "Delegated tasks by source and destination.", filter_keys: ["date_range", "projects", "users"] },
      { number: "2.7", id: "task-rejection", title: "Task Rejection Report", description: "Rejected tasks and rejection reason.", filter_keys: ["date_range", "projects", "users"] },
    ],
  },
  {
    id: "project",
    title: "Project Reports",
    description: "Project health, team, progress, hours, and cost.",
    reports: [
      { number: "3.1", id: "project-summary", title: "Project Summary Report", description: "Project details, progress, and team members.", filter_keys: ["projects", "clients"] },
      { number: "3.2", id: "project-hours", title: "Project Hours Report", description: "Planned, logged, and remaining hours.", filter_keys: ["date_range", "projects", "clients"] },
      { number: "3.3", id: "project-cost", title: "Project Cost Report", description: "Budget cost and actual cost.", filter_keys: ["date_range", "projects", "clients"] },
      { number: "3.4", id: "project-progress", title: "Project Progress Report", description: "Total tasks, completed tasks, and progress.", filter_keys: ["projects", "clients"] },
      { number: "3.5", id: "project-team", title: "Project Team Report", description: "Team members and roles.", filter_keys: ["projects", "clients"] },
      { number: "3.6", id: "project-health", title: "Project Health Report", description: "Green, amber, and red project health.", filter_keys: ["projects", "clients"] },
    ],
  },
  {
    id: "sprint",
    title: "Sprint Reports",
    description: "Sprint progress, hours, team workload, and completion.",
    reports: [
      { number: "4.1", id: "sprint-summary", title: "Sprint Summary Report", description: "Sprint details, duration, and status.", filter_keys: ["projects", "sprints"] },
      { number: "4.2", id: "sprint-progress", title: "Sprint Progress Report", description: "Completed and remaining tasks.", filter_keys: ["projects", "sprints"] },
      { number: "4.3", id: "sprint-hours", title: "Sprint Hours Report", description: "Planned and actual hours.", filter_keys: ["date_range", "projects", "sprints"] },
      { number: "4.4", id: "sprint-team", title: "Sprint Team Report", description: "Members and workload.", filter_keys: ["projects", "sprints", "users"] },
      { number: "4.5", id: "sprint-completion", title: "Sprint Completion Report", description: "Sprint success rate.", filter_keys: ["projects", "sprints"] },
    ],
  },
  {
    id: "milestone",
    title: "Milestone Reports",
    description: "Milestone due dates, progress, hours, and delivery.",
    reports: [
      { number: "5.1", id: "milestone-summary", title: "Milestone Summary Report", description: "Milestone name, due date, and status.", filter_keys: ["projects", "milestones"] },
      { number: "5.2", id: "milestone-progress", title: "Milestone Progress Report", description: "Completed and remaining percentage.", filter_keys: ["projects", "milestones"] },
      { number: "5.3", id: "milestone-hours", title: "Milestone Hours Report", description: "Planned and actual hours.", filter_keys: ["date_range", "projects", "milestones"] },
      { number: "5.4", id: "milestone-completion", title: "Milestone Completion Report", description: "On time and delayed milestones.", filter_keys: ["projects", "milestones"] },
    ],
  },
  {
    id: "epic",
    title: "Epic Reports",
    description: "Epic status, progress, and hours.",
    reports: [
      { number: "6.1", id: "epic-summary", title: "Epic Summary Report", description: "Epic details and status.", filter_keys: ["projects", "epics"] },
      { number: "6.2", id: "epic-progress", title: "Epic Progress Report", description: "Total and completed tasks.", filter_keys: ["projects", "epics"] },
      { number: "6.3", id: "epic-hours", title: "Epic Hours Report", description: "Planned and actual hours.", filter_keys: ["date_range", "projects", "epics"] },
    ],
  },
  {
    id: "resource",
    title: "Resource Reports",
    description: "Utilization, workload, capacity, and productivity.",
    reports: [
      { number: "7.1", id: "user-utilization", title: "User Utilization Report", description: "Available hours, logged hours, and utilization.", filter_keys: ["date_range", "users", "departments"] },
      { number: "7.2", id: "team-utilization", title: "Department Utilization Report", description: "Department-grouped utilization with optional team filters.", filter_keys: ["date_range", "teams", "departments"] },
      { number: "7.3", id: "workload", title: "Workload Report", description: "Tasks assigned and completed.", filter_keys: ["projects", "users", "departments"] },
      { number: "7.4", id: "resource-capacity", title: "Resource Capacity Report", description: "Available and assigned capacity.", filter_keys: ["projects", "users", "departments"] },
      { number: "7.5", id: "employee-productivity", title: "Employee Productivity Report", description: "Hours logged and tasks completed.", filter_keys: ["date_range", "users", "departments"] },
    ],
  },
  {
    id: "client",
    title: "Client Reports",
    description: "Client projects, consumed hours, and billing.",
    reports: [
      { number: "8.1", id: "client-summary", title: "Client Summary Report", description: "Client details and projects.", filter_keys: ["clients"] },
      { number: "8.2", id: "client-project", title: "Client Project Report", description: "Projects under client.", filter_keys: ["clients", "projects"] },
      { number: "8.3", id: "client-hours", title: "Client Hours Report", description: "Hours consumed.", filter_keys: ["date_range", "clients", "projects"] },
      { number: "8.4", id: "client-billing", title: "Client Billing Report", description: "Billable hours and amount.", filter_keys: ["date_range", "clients", "projects"] },
    ],
  },
  {
    id: "billing",
    title: "Billing Reports",
    description: "Invoices, billable hours, revenue, and profitability.",
    reports: [
      { number: "9.1", id: "invoice-summary", title: "Invoice Summary Report", description: "Invoice number, client, and amount.", filter_keys: ["date_range", "clients", "invoice_statuses"] },
      { number: "9.2", id: "invoice-status", title: "Invoice Status Report", description: "Draft, sent, paid, and overdue.", filter_keys: ["date_range", "clients", "invoice_statuses"] },
      { number: "9.3", id: "billing-billable-hours", title: "Billable Hours Report", description: "Client-wise and project-wise billable hours.", filter_keys: ["date_range", "clients", "projects"] },
      { number: "9.4", id: "revenue", title: "Revenue Report", description: "Paid invoice revenue by month with an annual or selected-period total.", filter_keys: ["date_range", "clients", "invoice_statuses"] },
      { number: "9.5", id: "project-profitability", title: "Project Profitability Report", description: "Revenue, cost, and profit.", filter_keys: ["date_range", "projects", "clients"] },
    ],
  },
  {
    id: "management",
    title: "Management Reports",
    description: "Dashboard, organizational, departmental, manager, and executive KPIs.",
    reports: [
      { number: "10.1", id: "dashboard-summary", title: "Dashboard Summary Report", description: "Active projects, active users, and pending timesheets.", filter_keys: ["date_range"] },
      { number: "10.2", id: "organization-performance", title: "Organization Performance Report", description: "Total projects, total hours, and revenue.", filter_keys: ["date_range"] },
      { number: "10.3", id: "department-performance", title: "Department Performance Report", description: "Hours, productivity, and utilization.", filter_keys: ["date_range", "departments"] },
      { number: "10.4", id: "manager-performance", title: "Manager Performance Report", description: "Projects managed and team utilization.", filter_keys: ["date_range", "users"] },
      { number: "10.5", id: "executive-summary", title: "Executive Summary Report", description: "High-level KPIs, trends, and risks.", filter_keys: ["date_range"] },
    ],
  },
];

function apiUrl(endpoint: string) {
  // Use relative path so Next.js middleware can inject Authorization from HttpOnly cookie
  return endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
}

function filenameFromResponse(response: Response, fallback: string) {
  const disposition = response.headers.get("content-disposition") ?? "";
  const match = /filename="?([^"]+)"?/i.exec(disposition);
  return match?.[1] ?? fallback;
}

export async function searchTimesheetProjectReport(
  request: TimesheetProjectReportRequest,
): Promise<TimesheetProjectReportResponse> {
  return apiPost<TimesheetProjectReportResponse>("/api/reports/timesheet-projects/search", request);
}

export async function exportTimesheetProjectReport(
  request: TimesheetProjectExportRequest,
  format: TimesheetProjectExportFormat,
): Promise<{ blob: Blob; filename: string }> {
  // Authorization injected by Next.js middleware from HttpOnly cookie
  const response = await fetch(apiUrl(`/api/reports/timesheet-projects/export?format=${format}`), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    let message = "Failed to export report";
    try {
      const body = (await response.clone().json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail !== undefined) message = JSON.stringify(body.detail);
    } catch {
      // Non-JSON export errors keep the default message.
    }
    throw new Error(message);
  }

  const extension = format === "xlsx" ? "xlsx" : format;
  const filename = filenameFromResponse(
    response,
    `timesheet-project-report-${request.start_date}-to-${request.end_date}.${extension}`,
  );
  return { blob: await response.blob(), filename };
}

export async function downloadTimesheetProjectReport(
  request: TimesheetProjectExportRequest,
  format: TimesheetProjectExportFormat,
): Promise<void> {
  const { blob, filename } = await exportTimesheetProjectReport(request, format);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export async function getReportCatalog(): Promise<ReportCatalogResponse> {
  try {
    return await apiGet<ReportCatalogResponse>("/api/reports/catalog");
  } catch {
    return { modules: REPORT_CATALOG_FALLBACK };
  }
}

export async function searchCatalogReport(
  reportId: string,
  request: GenericReportRequest,
): Promise<GenericReportResponse> {
  return apiPost<GenericReportResponse>(`/api/reports/catalog/${reportId}/search`, request);
}

export async function exportCatalogReport(
  reportId: string,
  request: GenericReportRequest,
  format: ReportExportFormat,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(apiUrl(`/api/reports/catalog/${reportId}/export?format=${format}`), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    let message = "Failed to export report";
    try {
      const body = (await response.clone().json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail !== undefined) message = JSON.stringify(body.detail);
    } catch {
      // Keep default for non-JSON export errors.
    }
    throw new Error(message);
  }

  const extension = format === "xlsx" ? "xlsx" : format;
  const filename = filenameFromResponse(response, `${reportId}-report.${extension}`);
  return { blob: await response.blob(), filename };
}

export async function downloadCatalogReport(
  reportId: string,
  request: GenericReportRequest,
  format: ReportExportFormat,
): Promise<void> {
  const { blob, filename } = await exportCatalogReport(reportId, request, format);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export async function searchAccumulatedReport(
  request: AccumulatedReportRequest,
): Promise<AccumulatedReportResponse> {
  return apiPost<AccumulatedReportResponse>("/api/reports/accumulated/search", request);
}

export async function searchAccumulatedResults(
  request: AccumulatedResultsRequest,
): Promise<AccumulatedResultsResponse> {
  return apiPost<AccumulatedResultsResponse>("/api/reports/accumulated/results", request);
}

function accumulatedDetailQuery(params?: AccumulatedDetailParams): Record<string, string | undefined> | undefined {
  if (!params) return undefined;
  return {
    start_date: params.start_date,
    end_date: params.end_date,
  };
}

export async function getAccumulatedProjectDetail(
  projectId: string | number,
  params?: AccumulatedDetailParams,
): Promise<AccumulatedDetailResponse> {
  return apiGet<AccumulatedDetailResponse>(`/api/reports/accumulated/project/${projectId}`, accumulatedDetailQuery(params));
}

export async function getAccumulatedUserDetail(
  userId: string | number,
  params?: AccumulatedDetailParams,
): Promise<AccumulatedDetailResponse> {
  return apiGet<AccumulatedDetailResponse>(`/api/reports/accumulated/user/${userId}`, accumulatedDetailQuery(params));
}

export async function getAccumulatedEntryDetail(
  source: string,
  entryId: string | number,
  params?: AccumulatedDetailParams,
): Promise<AccumulatedDetailResponse> {
  return apiGet<AccumulatedDetailResponse>(`/api/reports/accumulated/entry/${source}/${entryId}`, accumulatedDetailQuery(params));
}

export async function exportAccumulatedReport(
  request: AccumulatedReportRequest,
  format: ReportExportFormat,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(apiUrl(`/api/reports/accumulated/export?format=${format}`), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    let message = "Failed to export report";
    try {
      const body = (await response.clone().json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail !== undefined) message = JSON.stringify(body.detail);
    } catch {
      // Keep default for non-JSON export errors.
    }
    throw new Error(message);
  }

  const extension = format === "xlsx" ? "xlsx" : format;
  const filename = filenameFromResponse(response, `accumulated-report.${extension}`);
  return { blob: await response.blob(), filename };
}

export async function downloadAccumulatedReport(
  request: AccumulatedReportRequest,
  format: ReportExportFormat,
): Promise<void> {
  const { blob, filename } = await exportAccumulatedReport(request, format);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
