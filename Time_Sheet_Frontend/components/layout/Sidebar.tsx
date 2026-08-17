"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { clsx, type ClassValue } from "clsx";
import { useTheme } from "next-themes";

import { NAV_ITEMS } from "@/lib/navigation";
import { canonicalRole, isSystemAdminRole, ROLE_LABELS } from "@/lib/rolePolicy";
import type { NavItem } from "@/types/constants";
import { getCurrentUser, type User } from "@/lib/auth";
import { useProject } from "@/contexts/ProjectContext";

function cn(...inputs: ClassValue[]) {
  return clsx(inputs);
}

const EMPLOYEE_BASELINE_PAGES = ["home", "tasks", "timesheets"] as const;
const PROJECT_MANAGER_BASELINE_PAGES = [...EMPLOYEE_BASELINE_PAGES, "manager_dashboards", "leave_approvals"] as const;
const PROJECT_CONTEXT_PAGE_KEYS = new Set([
  "home",
  "projects",
  "milestones",
  "sprints",
  "epics",
  "project_users",
  "tasks",
  "timesheets",
  "timesheet_approvals",
  "reports",
  "manager_dashboards",
  "executive_dashboards",
  "activity_logs",
  "attendance",
  "leave",
  "leave_approvals",
]);

function buildEffectiveAccessiblePages(
  user: User | null,
  projectRole: {
    role_name?: string | null;
    role_slug?: string | null;
    is_admin?: number | null;
    accessible_pages?: string[];
  } | null,
  activeProjectId: number | null,
): Set<string> {
  const globalRole = canonicalRole(user?.role_name, user?.role_slug, user?.is_admin);

  const UTILITY_PAGES = ["home", "help", "support", "extras", "attendance", "leave"];

  // System admins retain all global permissions regardless of project context.
  if (globalRole === "system-admin" || !activeProjectId || !projectRole) {
    const pages = new Set(user?.accessible_pages ?? []);
    const globalBaseline = globalRole === "project-manager" ? PROJECT_MANAGER_BASELINE_PAGES : EMPLOYEE_BASELINE_PAGES;
    globalBaseline.forEach((page) => pages.add(page));
    UTILITY_PAGES.forEach((page) => pages.add(page));
    return pages;
  }

  // When a project is selected, restrict non-system-admins strictly to their scoped role.
  const pages = new Set(projectRole.accessible_pages ?? []);
  const scopedRole = canonicalRole(projectRole.role_name, projectRole.role_slug, projectRole.is_admin);
  const scopedBaseline = scopedRole === "project-manager" ? PROJECT_MANAGER_BASELINE_PAGES : EMPLOYEE_BASELINE_PAGES;
  scopedBaseline.forEach((page) => pages.add(page));

  // Ensure personal/global utility pages remain accessible even in a restricted project context
  UTILITY_PAGES.forEach(page => pages.add(page));

  return pages;
}

function withProjectContextHref(
  href: string | undefined,
  pageKey: string | undefined,
  activeProjectId: number | null,
): string | undefined {
  if (!href || !pageKey || !activeProjectId || !PROJECT_CONTEXT_PAGE_KEYS.has(pageKey)) {
    return href;
  }

  const [pathWithQuery, hash = ""] = href.split("#", 2);
  const [path, query = ""] = pathWithQuery.split("?", 2);
  const params = new URLSearchParams(query);
  if (!params.has("project_id")) {
    params.set("project_id", String(activeProjectId));
  }
  const nextHref = params.toString() ? `${path}?${params.toString()}` : path;
  return hash ? `${nextHref}#${hash}` : nextHref;
}

export function Sidebar() {
  const pathname = usePathname();
  const { theme } = useTheme();
  const { activeProjectId, projectSettings, isLoadingRole, projectRole } = useProject();
  const [mounted, setMounted] = useState(false);
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [openItem, setOpenItem] = useState<string | null>(null);

  useEffect(() => setMounted(true), []);
  useEffect(() => {
    getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
    const handleUserUpdated = () => {
      getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
    };
    window.addEventListener("user-updated", handleUserUpdated);
    return () => window.removeEventListener("user-updated", handleUserUpdated);
  }, []);

  if (!mounted) return null;

  const isDark = theme === "dark";
  const isUserLoading = currentUser === null;
  const globalRole = canonicalRole(currentUser?.role_name, currentUser?.role_slug, currentUser?.is_admin);
  const scopedRole = (activeProjectId && projectRole && !isLoadingRole)
    ? canonicalRole(projectRole.role_name, projectRole.role_slug, projectRole.is_admin)
    : null;
  const displayRole = globalRole === "system-admin" ? globalRole : scopedRole ?? globalRole;
  const roleLabel = (isUserLoading || isLoadingRole) ? "Loading..." : (ROLE_LABELS[displayRole] ?? displayRole);
  
  const accessiblePages = buildEffectiveAccessiblePages(currentUser, projectRole, activeProjectId);

  const isVisible = (item: NavItem): boolean => {
    // Project settings are feature switches for non-admin users. A disabled
    // feature is absent from navigation until System Admin enables it.
    if (globalRole !== "system-admin" && activeProjectId && projectSettings) {
      if (item.pageKey === "milestones" && projectSettings.milestone === 0) return false;
      if (item.pageKey === "sprints" && projectSettings.sprint === 0) return false;
      if (item.pageKey === "epics" && projectSettings.epic === 0) return false;
      if (item.pageKey === "tasks" && projectSettings.task === 0) return false;
    }

    if (isSystemAdminRole(currentUser?.role_name, currentUser?.role_slug, currentUser?.is_admin)) return true;

    const hasDirectAccess = item.pageKey ? accessiblePages.has(item.pageKey) : true;

    if (item.children?.length) {
      return hasDirectAccess || item.children.some(isVisible);
    }

    return hasDirectAccess;
  };

    const renderNavItem = (item: NavItem) => {
        if (!isVisible(item)) return null;
        const Icon = item.icon;
        const visibleChildren = item.children?.filter(isVisible) ?? [];
        const hasChildren = visibleChildren.length > 0;
        let itemHref = withProjectContextHref(item.href, item.pageKey, activeProjectId);
        if (item.name === "Dashboard") {
          if (globalRole === "system-admin") {
            itemHref = "/dashboards/executive";
          } else if (activeProjectId && displayRole === "project-manager") {
            itemHref = `/dashboards/manager?project_id=${activeProjectId}`;
          }
        }
    const baseItemHref = itemHref?.split("?")[0];
    const isActive = Boolean(baseItemHref && pathname === baseItemHref);
    const hasActiveChild = visibleChildren.some((child) => child.href && pathname.startsWith(child.href));
    const isSectionActive = isActive || hasActiveChild;
    const isOpen = openItem === item.name;

    return (
      <div key={item.name} className="mb-1 flex w-full flex-col items-center px-2">
        {hasChildren ? (
          <button
            type="button"
            onClick={() => setOpenItem(isOpen ? null : item.name)}
            className={cn(
              "flex h-20 w-20 flex-col items-center justify-center rounded-xl border-2 transition-all duration-200",
              isSectionActive ? "border-blue-500/40 bg-blue-500/5 shadow-sm" : "border-transparent hover:bg-foreground/5",
            )}
          >
            <Icon size={24} className={isSectionActive ? "text-blue-500" : "text-foreground/60"} />
            <span className="mt-1.5 w-full truncate px-1 text-center text-[10px] font-semibold leading-tight">{item.name}</span>
            <span className={cn("mt-0.5 text-[8px] transition-transform", isOpen && "rotate-180")}>▾</span>
          </button>
        ) : (
          <Link
            href={itemHref!}
            className={cn(
              "flex h-20 w-20 flex-col items-center justify-center rounded-xl border-2 transition-all duration-200",
              isActive ? "border-blue-500/40 bg-blue-500/5 shadow-sm" : "border-transparent hover:bg-foreground/5",
            )}
          >
            <Icon size={24} className={isActive ? "text-blue-500" : "text-foreground/60"} />
            <span className="mt-1.5 w-full truncate px-1 text-center text-[10px] font-semibold leading-tight">{item.name}</span>
          </Link>
        )}

        {hasChildren && isOpen && (
          <div className="mt-1 flex w-full flex-col gap-0.5 rounded-xl border border-foreground/10 bg-foreground/[0.04] p-1.5">
            {visibleChildren.map((child) => {
              const ChildIcon = child.icon;
              const childHref = withProjectContextHref(child.href, child.pageKey, activeProjectId);
              const isChildActive = pathname === child.href;
              return (
                <Link
                  key={child.name}
                  href={childHref!}
                  className={cn(
                    "flex flex-col items-center justify-center rounded-lg py-2 transition-all",
                    isChildActive ? "bg-blue-500/10 font-bold text-blue-500" : "text-foreground/60 hover:bg-foreground/10 hover:text-foreground",
                  )}
                >
                  <ChildIcon size={16} className="mb-0.5" />
                  <span className="w-full text-center text-[9px] leading-tight">{child.name}</span>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    );
  };

  return (
    <aside className={cn("font-poppins z-50 flex h-full w-28 flex-col items-center overflow-y-auto border-r border-foreground/10 py-4", isDark ? "bg-[#191919]" : "bg-gray-100/50")}>
      {currentUser?.organization_name ? (
        <div className="mb-3 w-full px-2">
          <div className="rounded-lg border border-foreground/10 bg-background/70 px-2 py-1.5 text-center text-[9px] font-semibold uppercase tracking-[0.18em] text-foreground/55">
            {currentUser.organization_name}
          </div>
        </div>
      ) : null}
      <div className="mb-3 w-full px-2">
        <div className={cn("break-words whitespace-normal leading-[1.2] rounded-lg border border-blue-500/20 bg-blue-500/10 px-1 py-1.5 text-center text-[8px] font-bold uppercase tracking-wider text-blue-400", (isUserLoading || isLoadingRole) && "text-foreground/40")}>
          {roleLabel}
        </div>
      </div>
      <nav className="flex w-full flex-col items-center">{NAV_ITEMS.map(renderNavItem)}</nav>
    </aside>
  );
}
