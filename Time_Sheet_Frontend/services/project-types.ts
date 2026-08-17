import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { ProjectType, ProjectTypeCreate, ProjectTypeUpdate } from "@/types/api";

const BASE_URL = "/api/project-types";

export async function getProjectTypes(): Promise<ProjectType[]> {
  return apiGetAll<ProjectType>(BASE_URL);
}

export async function getProjectType(id: number): Promise<ProjectType> {
  return apiGet<ProjectType>(`${BASE_URL}/${id}`);
}

export async function createProjectType(data: ProjectTypeCreate): Promise<ProjectType> {
  return apiPost<ProjectType>(BASE_URL, data);
}

export async function updateProjectType(id: number, data: ProjectTypeUpdate): Promise<ProjectType> {
  return apiPut<ProjectType>(`${BASE_URL}/${id}`, data);
}

export async function deleteProjectType(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
