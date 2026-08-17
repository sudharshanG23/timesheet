"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getCurrentUser } from "@/lib/auth";
import { hasPageAccess, getRequiredPageKey } from "@/lib/routePermissions";
import { canonicalRole, isSystemAdminRole } from "@/lib/rolePolicy";
import type { User } from "@/types/api";
import { useProject } from "@/contexts/ProjectContext";

// Module-level cache of the last-known authenticated user. Populated on first
// successful ``getCurrentUser()`` call and reused on subsequent navigations so
// the "Verifying access..." spinner only flashes once per page load instead of
// on every route change. Cleared on logout (``clearAuthorisedUserCache``).
let cachedUser: User | null | undefined = undefined;

const EMPLOYEE_BASELINE_PAGES = ["home", "tasks", "timesheets", "timesheet_approvals"] as const;
const PROJECT_MANAGER_BASELINE_PAGES = [...EMPLOYEE_BASELINE_PAGES, "manager_dashboards", "leave_approvals"] as const;

function buildEffectiveAccessiblePages(
  user: User,
  projectRole?: {
    role_name?: string | null;
    role_slug?: string | null;
    is_admin?: number | null;
    accessible_pages?: string[];
  } | null,
  activeProjectId?: number | null,
): Set<string> {
  const globalRole = canonicalRole(user.role_name, user.role_slug, user.is_admin);

  const UTILITY_PAGES = ["home", "help", "support", "extras", "attendance", "leave"];

  // System admins retain all global permissions regardless of project context.
  if (globalRole === "system-admin" || !activeProjectId || !projectRole) {
    const pages = new Set(user.accessible_pages ?? []);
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

export function clearAuthorisedUserCache(): void {
  cachedUser = undefined;
}

/**
 * RoleGuard - Enforces role-based access control on protected routes.
 * Redirects unauthorized users to /unauthorized.
 *
 * Server-side middleware (``frontend/proxy.ts``) is the source of truth for
 * "is the request authenticated"; this component handles the secondary,
 * client-side "is this role allowed on this path" check and caches the user
 * to avoid the content flash highlighted in the QA review.
 */
export function RoleGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { projectRole, activeProjectId, isLoadingRole } = useProject();

  const [status, setStatus] = useState<"loading" | "allowed" | "denied">("loading");

  useEffect(() => {
    let cancelled = false;

    async function checkAccess() {
      try {
        const user: User | null = await getCurrentUser();

        if (cancelled) return;

        cachedUser = user;

        if (!user) {
          // Not authenticated — middleware should have caught this,
          // but just in case, redirect to login
          router.replace("/login");
          return;
        }

        // Merge global access with project-specific access
        const accessiblePages = buildEffectiveAccessiblePages(user, projectRole, activeProjectId);

        let allowed = false;
        
        // Admins always have access
        if (isSystemAdminRole(user.role_name, user.role_slug, user.is_admin)) {
          allowed = true;
        } else {
          const requiredPageKey = getRequiredPageKey(pathname);
          // If a page requires a specific key, check if it's in the merged access list
          if (requiredPageKey) {
            allowed = accessiblePages.has(requiredPageKey);
          } else {
            // If the route has no specific page key rule, fallback to the previous logic
            allowed = hasPageAccess(pathname, user.accessible_pages, user.is_admin);
          }
        }

        if (!allowed && pathname.startsWith("/dashboards/manager")) {
            // Case 1: user has a project-scoped manager role
            if (activeProjectId && projectRole) {
                const scopedRole = canonicalRole(projectRole.role_name, projectRole.role_slug, projectRole.is_admin);
                if (scopedRole === "project-manager") {
                    allowed = true;
                }
            }
            // Case 2: user has a global project-manager role (no project selected)
            if (!activeProjectId) {
                const globalRole = canonicalRole(user.role_name, user.role_slug, user.is_admin);
                if (globalRole === "project-manager") {
                    allowed = true;
                }
            }
        }

        if (cancelled) return;

        if (allowed) {
          setStatus("allowed");
        } else {
          setStatus("denied");
          router.replace("/unauthorized");
        }
      } catch {
        if (!cancelled) {
          setStatus("allowed");
        }
      }
    }

    if (pathname === "/unauthorized") {
      setStatus("allowed");
      return;
    }

    // Wait for project role to load before checking manager dashboard access
    // This prevents a race condition where projectRole is null when checkAccess runs
    if (isLoadingRole) {
        setStatus("loading");
        return;
    }

    checkAccess();

    return () => {
      cancelled = true;
    };
  }, [pathname, router, activeProjectId, projectRole, isLoadingRole]);

  if (status === "loading") {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-foreground/20 border-t-foreground/70 rounded-full animate-spin" />
          <p className="text-sm text-foreground/50">Verifying access...</p>
        </div>
      </div>
    );
  }

  if (status === "denied") {
    return null;
  }

  return <>{children}</>;
}
