import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Project, ProjectCreate, ProjectUpdate } from "@/types/api";

export type { Project, ProjectCreate, ProjectUpdate };

const BASE_URL = "/api/projects";
const PROJECT_REQUEST_TIMEOUT = 90000;

export async function getProjects(params?: {
  client_id?: number;
  project_type_id?: number;
  search?: string;
  limit?: number;
}): Promise<Project[]> {
  const { limit, ...rest } = params ?? {};
  return apiGetAll<Project>(
    BASE_URL,
    { ...rest, ...(limit ? { page_size: limit } : {}) },
    { timeout: PROJECT_REQUEST_TIMEOUT },
  );
}

export async function getProject(id: number | string): Promise<Project> {
  return apiGet<Project>(`${BASE_URL}/${id}`);
}

export async function createProject(data: ProjectCreate): Promise<Project> {
  return apiPost<Project>(BASE_URL, data);
}

export async function updateProject(id: number | string, data: ProjectUpdate): Promise<Project> {
  return apiPut<Project>(`${BASE_URL}/${id}`, data);
}

export async function deleteProject(id: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
