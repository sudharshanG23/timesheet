"use client";

export interface RoutePageRule {
  path: string;
  pageKey?: string;
  startsWith?: boolean;
}

export const ROUTE_PAGE_RULES: RoutePageRule[] = [
  { path: "/unauthorized" },
  { path: "/home", pageKey: "home", startsWith: true },
  { path: "/tasks", pageKey: "tasks", startsWith: true },
  { path: "/reports", pageKey: "reports", startsWith: true },
  { path: "/help", pageKey: "help", startsWith: true },
  { path: "/settings", pageKey: "settings", startsWith: true },
  { path: "/support", pageKey: "support", startsWith: true },
  { path: "/my-expense", pageKey: "my_expense", startsWith: true },
  { path: "/departments", pageKey: "departments", startsWith: true },
  { path: "/department-categories", pageKey: "department_categories", startsWith: true },
  { path: "/clients", pageKey: "clients", startsWith: true },
  { path: "/project-types", pageKey: "project_types", startsWith: true },
  { path: "/projects", pageKey: "projects", startsWith: true },
  { path: "/roles", pageKey: "roles", startsWith: true },
  { path: "/employees", pageKey: "employees", startsWith: true },
  { path: "/organization-chart", pageKey: "employees", startsWith: true },
  { path: "/task-statuses", pageKey: "task_statuses", startsWith: true },
  { path: "/help-articles", pageKey: "help_articles", startsWith: true },
  { path: "/help-categories", pageKey: "help_categories", startsWith: true },
  { path: "/milestones", pageKey: "milestones", startsWith: true },
  { path: "/sprints", pageKey: "sprints", startsWith: true },
  { path: "/epics", pageKey: "epics", startsWith: true },
  { path: "/project-users", pageKey: "project_users", startsWith: true },
  { path: "/timesheets/approvals", pageKey: "timesheet_approvals", startsWith: true },
  { path: "/timesheets", pageKey: "timesheets", startsWith: true },
  { path: "/org-settings", pageKey: "org_settings", startsWith: true },
  { path: "/dashboards/manager", pageKey: "manager_dashboards", startsWith: true },
  { path: "/dashboards/executive", pageKey: "executive_dashboards", startsWith: true },
  { path: "/capacity", pageKey: "capacity", startsWith: true },
  { path: "/templates", pageKey: "templates", startsWith: true },
  { path: "/automation", pageKey: "automation", startsWith: true },
  { path: "/ai", pageKey: "ai", startsWith: true },
  { path: "/holidays", pageKey: "holidays", startsWith: true },
  { path: "/timesheet-entries", pageKey: "timesheet_entries", startsWith: true },
  { path: "/email_logs", pageKey: "email_logs", startsWith: true },
  { path: "/activity-logs", pageKey: "activity_logs", startsWith: true },
  { path: "/teams", pageKey: "teams", startsWith: true },
  { path: "/admin/approvals", pageKey: "approvals", startsWith: true },
  { path: "/attendance", pageKey: "attendance", startsWith: true },
  { path: "/leave", pageKey: "leave", startsWith: true },
  { path: "/leave-approvals", pageKey: "leave_approvals", startsWith: true },
  { path: "/search" },
  { path: "/notifications" },
  { path: "/privacy" },
];

export function getRequiredPageKey(pathname: string): string | null {
  for (const rule of ROUTE_PAGE_RULES) {
    const matches = rule.startsWith
      ? pathname === rule.path || pathname.startsWith(`${rule.path}/`)
      : pathname === rule.path;

    if (matches) {
      return rule.pageKey ?? null;
    }
  }

  return null;
}

export function hasPageAccess(
  pathname: string,
  accessiblePages: string[] | null | undefined,
  isAdmin?: number | null,
): boolean {
  if (isAdmin === 1) return true;

  const requiredPageKey = getRequiredPageKey(pathname);
  if (!requiredPageKey) return pathname === "/unauthorized";

  return (accessiblePages ?? []).includes(requiredPageKey);
}
