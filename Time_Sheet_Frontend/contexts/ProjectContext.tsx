"use client";

import { createContext, useContext, useEffect, useState, useCallback, ReactNode } from "react";
import { isAuthenticated } from "@/lib/auth";
import { usePathname } from "next/navigation";
import { apiGet } from "@/services/api";
import { canonicalRole } from "@/lib/rolePolicy";

interface ProjectRole {
  project_id: number;
  user_id: number;
  role_name: string | null;
  role_slug?: string | null;
  is_admin: number;
  accessible_pages?: string[];
}

const EMPLOYEE_BASELINE_PAGES = ["home", "tasks", "timesheets", "timesheet_approvals"] as const;
const PROJECT_MANAGER_BASELINE_PAGES = [...EMPLOYEE_BASELINE_PAGES, "manager_dashboards"] as const;

function withRoleBaselinePages(
  pages: string[] | undefined,
  roleName?: string | null,
  roleSlug?: string | null,
  isAdmin?: number | null,
): string[] {
  const merged = new Set(pages ?? []);
  const role = canonicalRole(roleName, roleSlug, isAdmin);
  const baseline = role === "project-manager" ? PROJECT_MANAGER_BASELINE_PAGES : EMPLOYEE_BASELINE_PAGES;
  baseline.forEach((page) => merged.add(page));
  return Array.from(merged);
}

export interface ProjectSettings {
  milestone: number;   // 0 = disabled, 1 = enabled
  epic: number;
  sprint: number;
  timesheet: number;   // always 1 (mandatory)
  task: number;
}

interface ProjectContextValue {
  activeProjectId: number | null;
  setActiveProjectId: (id: number | null) => void;
  projectRole: ProjectRole | null;   // Role for the active project
  projectSettings: ProjectSettings | null;  // Feature flags for the active project
  isLoadingRole: boolean;
  refreshRole: () => void;           // Manually trigger role re-fetch
}

const ProjectContext = createContext<ProjectContextValue>({
  activeProjectId: null,
  setActiveProjectId: () => {},
  projectRole: null,
  projectSettings: null,
  isLoadingRole: false,
  refreshRole: () => {},
});

export function ProjectProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [activeProjectId, setActiveProjectIdState] = useState<number | null>(() => {
    if (typeof window === "undefined") return null;
    const match = window.location.pathname.match(/\/(?:home|projects|tasks|milestones|sprints|epics|project-users)\/(\d+)/);
    if (match) return Number(match[1]);
    const projectId = new URLSearchParams(window.location.search).get("project_id");
    if (projectId) return Number(projectId);
    return null;
  });
  const [projectRole, setProjectRole]               = useState<ProjectRole | null>(null);
  const [projectSettings, setProjectSettings]       = useState<ProjectSettings | null>(null);
  const [isLoadingRole, setIsLoadingRole]           = useState(() => {
    if (typeof window === "undefined") return false;
    const match = window.location.pathname.match(/\/(?:home|projects|tasks|milestones|sprints|epics|project-users)\/(\d+)/);
    if (match) return true;
    const projectId = new URLSearchParams(window.location.search).get("project_id");
    return Boolean(projectId);
  });

  // Sync from URL on initial load
  useEffect(() => {
    const match = pathname.match(/\/(?:home|projects|tasks|milestones|sprints|epics|project-users)\/(\d+)/);
    
    if (match) {
      setActiveProjectIdState(Number(match[1]));
    } else {
      const projectId = new URLSearchParams(window.location.search).get("project_id");
      if (projectId) {
        setActiveProjectIdState(Number(projectId));
      } else {
        setActiveProjectIdState(null);
      }
    }
  }, [pathname]);

  // Extract role + settings fetch into a stable callback so it can be reused
  const fetchRole = useCallback((projectId: number) => {
    if (!isAuthenticated()) return;

    setIsLoadingRole(true);

    // Fetch role and project settings in parallel
    Promise.all([
      apiGet<ProjectRole | null>(`/api/project-users/my-role/${projectId}`).catch(() => null),
      apiGet<any>(`/api/projects/${projectId}`).catch(() => null),
    ])
      .then(([roleData, projectData]: [ProjectRole | null, any]) => {
        setProjectRole(
          roleData
            ? {
                ...roleData,
                accessible_pages: withRoleBaselinePages(
                  roleData.accessible_pages,
                  roleData.role_name,
                  roleData.role_slug,
                  roleData.is_admin,
                ),
              }
            : null,
        );
        if (projectData?.settings) {
          setProjectSettings({
            milestone:  projectData.settings.milestone  ?? 0,
            epic:       projectData.settings.epic       ?? 0,
            sprint:     projectData.settings.sprint     ?? 0,
            timesheet:  1,  // Always mandatory — ignore stored value
            task:       projectData.settings.task       ?? 0,
          });
        } else {
          setProjectSettings(null);
        }
      })
      .catch(() => {
        setProjectRole(null);
        setProjectSettings(null);
      })
      .finally(() => setIsLoadingRole(false));
  }, []);

  // Fetch the current user's role and settings for the active project
  useEffect(() => {
    if (!activeProjectId) {
      setProjectRole(null);
      setProjectSettings(null);
      setIsLoadingRole(false);
      return;
    }

    fetchRole(activeProjectId);

    // Re-fetch role every 5 minutes to catch permission changes
    const interval = setInterval(() => {
      fetchRole(activeProjectId);
    }, 5 * 60 * 1000);

    return () => clearInterval(interval);
  }, [activeProjectId, fetchRole]);

  const setActiveProjectId = useCallback((id: number | null) => {
    setActiveProjectIdState(id);
  }, []);

  const refreshRole = useCallback(() => {
    if (activeProjectId) fetchRole(activeProjectId);
  }, [activeProjectId, fetchRole]);

  // Listen for server-side permission change events dispatched by useWebSocket
  useEffect(() => {
    const handler = () => { if (activeProjectId) fetchRole(activeProjectId); };
    window.addEventListener("permission-changed", handler);
    return () => window.removeEventListener("permission-changed", handler);
  }, [activeProjectId, fetchRole]);

  return (
    <ProjectContext.Provider value={{ activeProjectId, setActiveProjectId, projectRole, projectSettings, isLoadingRole, refreshRole }}>
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  return useContext(ProjectContext);
}
