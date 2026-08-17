import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { ProjectReportingOption, ProjectUser } from "@/types/api";

const BASE_URL = "/api/project-users";

export interface ProjectUserCreate {
  project_id: number;
  user_id: number;
  role_id?: number | null;
  role_key?: "project-manager" | "employee";
  reporting_to?: number | null;
  status?: number;
}

export async function getProjectUsers(projectId?: number): Promise<ProjectUser[]> {
  const params = projectId ? { project_id: projectId } : {};
  return apiGetAll<ProjectUser>(BASE_URL, params);
}

export async function addProjectUser(data: ProjectUserCreate): Promise<ProjectUser> {
  return apiPost<ProjectUser>(BASE_URL, data);
}

export async function updateProjectUser(id: number, data: Partial<ProjectUserCreate>): Promise<ProjectUser> {
  return apiPut<ProjectUser>(`${BASE_URL}/${id}`, data);
}

export async function removeProjectUser(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

export async function getProjectReportingOptions(projectId: number): Promise<ProjectReportingOption[]> {
  return apiGet<ProjectReportingOption[]>(`${BASE_URL}/${projectId}/reporting-options`);
}
