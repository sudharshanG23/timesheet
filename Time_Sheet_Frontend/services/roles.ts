import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Role, RoleCreate, RoleUpdate } from "@/types/api";

const BASE_URL = "/api/roles";

export async function getRoles(): Promise<Role[]> {
  return apiGetAll<Role>(BASE_URL);
}

export async function getRole(id: number): Promise<Role> {
  return apiGet<Role>(`${BASE_URL}/${id}`);
}

export async function createRole(data: RoleCreate): Promise<Role> {
  return apiPost<Role>(BASE_URL, data);
}

export async function updateRole(id: number, data: RoleUpdate): Promise<Role> {
  return apiPut<Role>(`${BASE_URL}/${id}`, data);
}

export async function deleteRole(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
