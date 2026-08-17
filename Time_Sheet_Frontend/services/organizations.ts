import { apiDelete, apiGet, apiPost, apiPut } from "./api";
import type { Organization, OrganizationCreate, OrganizationUpdate } from "@/types/api";

const BASE_URL = "/api/organizations";

export async function getOrganizations(): Promise<Organization[]> {
  return apiGet<Organization[]>(BASE_URL);
}

export async function getOrganization(id: number): Promise<Organization> {
  return apiGet<Organization>(`${BASE_URL}/${id}`);
}

export async function createOrganization(data: OrganizationCreate): Promise<Organization> {
  return apiPost<Organization>(BASE_URL, data);
}

export async function updateOrganization(id: number, data: OrganizationUpdate): Promise<Organization> {
  return apiPut<Organization>(`${BASE_URL}/${id}`, data);
}

export async function deleteOrganization(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
