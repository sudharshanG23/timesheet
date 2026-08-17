import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Department, DepartmentCreate, DepartmentUpdate, DepartmentMember, DepartmentProject, User, Project } from "@/types/api";

const BASE_URL = "/api/departments";

export async function getDepartments(): Promise<Department[]> {
  return apiGetAll<Department>(BASE_URL);
}

export async function getDepartment(id: number | string): Promise<Department> {
  return apiGet<Department>(`${BASE_URL}/${id}`);
}

export async function createDepartment(data: DepartmentCreate): Promise<Department> {
  return apiPost<Department>(BASE_URL, data);
}

export async function updateDepartment(id: number | string, data: DepartmentUpdate): Promise<Department> {
  return apiPut<Department>(`${BASE_URL}/${id}`, data);
}

export async function deleteDepartment(id: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

/** Fetch users belonging to a department, mapped to DepartmentMember shape. */
export async function getDepartmentMembers(departmentId: number | string): Promise<DepartmentMember[]> {
  const users = await apiGetAll<User>("/api/users", { department_id: Number(departmentId) });
  return users.map((u) => ({
    id: u.id,
    full_name: u.name,
    employee_code: null,
    position: u.designation ?? null,
    role: u.role_name ?? null,
    is_primary: false,
    start_date: u.created_at ?? null,
    employee_name: u.name,
  }));
}

const STATUS_MAP: Record<number, string> = {
  1: "active",
  0: "inactive",
  2: "in_progress",
  3: "on_hold",
  4: "completed",
  5: "draft",
};

/** Fetch projects linked to a department, mapped to DepartmentProject shape. */
export async function getDepartmentProjects(departmentId: number | string): Promise<DepartmentProject[]> {
  // Backend now supports server-side filtering via the EXISTS query on
  // ProjectUser → User.department_id. This replaces the previous client-side
  // filter which silently truncated results to the first page (~500 rows).
  const projects = await apiGetAll<Project>("/api/projects", { department_id: Number(departmentId) });
  return projects.map((p) => ({
    id: p.id,
    name: p.name,
    managed_by: p.project_manager_name ?? null,
    business_sector: null,
    status: STATUS_MAP[p.status] ?? "draft",
  }));
}
