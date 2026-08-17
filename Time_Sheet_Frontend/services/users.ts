import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Project, ProjectUser as ProjectMembership, User, UserCreate, UserUpdate } from "@/types/api";

const BASE_URL = "/api/users";
const USER_REQUEST_TIMEOUT = 90000;

const STATUS_MAP: Record<number, string> = {
  1: "active",
  0: "inactive",
  2: "in_progress",
  3: "on_hold",
  4: "completed",
  5: "draft",
};

export interface UsersParams {
  role_id?: number;
  department_id?: number;
  search?: string;
  limit?: number;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

export interface UserProject {
  id: number | string;
  name: string;
  role: "Manager" | "Contributor";
  business_sector?: string | null;
  status: string;
}

export async function getCurrentUser(): Promise<User> {
  return apiGet<User>(`${BASE_URL}/me`, undefined, { timeout: USER_REQUEST_TIMEOUT });
}

export async function getUsers(params?: UsersParams): Promise<User[]> {
  const { limit, ...rest } = params ?? {};
  return apiGetAll<User>(
    BASE_URL,
    { ...rest, ...(limit !== undefined ? { page_size: limit } : {}) } as Record<string, string | number | boolean | undefined>,
    { timeout: USER_REQUEST_TIMEOUT },
  );
}

export async function getUser(id: number | string): Promise<User> {
  return apiGet<User>(`${BASE_URL}/${id}`);
}

export async function createUser(data: UserCreate): Promise<User> {
  return apiPost<User>(BASE_URL, data);
}

export async function updateUser(id: number | string, data: UserUpdate): Promise<User> {
  return apiPut<User>(`${BASE_URL}/${id}`, data);
}

export async function deleteUser(id: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

export interface UsersExportParams {
  role_id?: number;
  department_id?: number;
  status?: number;
  search?: string;
}

/**
 * Triggers a server-side CSV download of all matching users.
 * Requires org-admin privileges.
 */
export async function exportUsersCSV(params?: UsersExportParams): Promise<void> {
  const query = new URLSearchParams();
  if (params?.role_id !== undefined) query.set("role_id", String(params.role_id));
  if (params?.department_id !== undefined) query.set("department_id", String(params.department_id));
  if (params?.status !== undefined) query.set("status", String(params.status));
  if (params?.search) query.set("search", params.search);

  const qs = query.toString();
  const url = `${BASE_URL}/export${qs ? `?${qs}` : ""}`;

  // Authorization injected by Next.js middleware from HttpOnly cookie
  const response = await fetch(url);
  if (!response.ok) {
    const text = await response.text().catch(() => "");
    throw new Error(text || `Export failed: ${response.status}`);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = "users.csv";
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(objectUrl);
}

export async function getUserProjects(userId: number | string): Promise<UserProject[]> {
  const targetUserId = String(userId);
  const [projects, memberships] = await Promise.all([
    apiGetAll<Project>("/api/projects"),
    apiGetAll<ProjectMembership>("/api/project-users", { user_id: targetUserId }),
  ]);

  const projectById = new Map(projects.map((project) => [String(project.id), project]));
  const relatedProjects = new Map<string, UserProject>();

  const addRelatedProject = (project: Project, role: UserProject["role"]) => {
    const projectId = String(project.id);
    const existing = relatedProjects.get(projectId);
    const resolvedRole = existing?.role === "Manager" || role === "Manager" ? "Manager" : "Contributor";

    relatedProjects.set(projectId, {
      id: project.id,
      name: project.name,
      role: resolvedRole,
      business_sector: (project as Project & { business_sector?: string | null }).business_sector ?? null,
      status: STATUS_MAP[Number(project.status)] ?? "draft",
    });
  };

  memberships
    .filter((membership) => membership.is_deleted !== 1)
    .forEach((membership) => {
      const project = projectById.get(String(membership.project_id));
      if (!project) return;

      const isManager = String(project.project_manager_id ?? "") === targetUserId;
      addRelatedProject(project, isManager ? "Manager" : "Contributor");
    });

  projects
    .filter((project) => String((project as Project & { project_manager_id?: number | string | null }).project_manager_id ?? "") === targetUserId)
    .forEach((project) => {
      addRelatedProject(project, "Manager");
    });

  return Array.from(relatedProjects.values());
}

export async function exportUsers(
  ids: (number | string)[],
  _format: "csv" | "excel" = "csv"
): Promise<Blob> {
  const users = await apiGetAll<User>(BASE_URL);
  const selectedIds = new Set(ids.map(String));
  const selectedUsers = users.filter((user) => selectedIds.has(String(user.id)));

  const header = ["ID", "Full Name", "Email", "Role", "Department", "Position"];
  const rows = selectedUsers.map((user) => {
    const record = user as User & {
      full_name?: string | null;
      role?: string | null;
      role_name?: string | null;
      department_name?: string | null;
      position?: string | null;
      designation?: string | null;
    };

    return [
      String(record.id ?? ""),
      record.full_name ?? record.name ?? "",
      record.email ?? "",
      record.role ?? record.role_name ?? "",
      record.department_name ?? "",
      record.position ?? record.designation ?? "",
    ];
  });

  const csv = [header, ...rows]
    .map((row) => row.map((value) => `"${String(value).replace(/"/g, '""')}"`).join(","))
    .join("\n");

  return new Blob([csv], { type: "text/csv;charset=utf-8;" });
}
