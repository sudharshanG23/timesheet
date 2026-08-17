import { apiDelete, apiGet, apiPost } from "./api";
import type { ProjectInvite, ProjectInviteAcceptResponse, ProjectInvitePublic } from "@/types/api";

const BASE_URL = "/api/project-invites";

export interface ProjectInviteCreateRequest {
  email: string;
  project_id: number;
  role_id?: number;
  role_key?: "project-manager" | "employee";
  reporting_to?: number | null;
}

export interface ProjectInviteListParams extends Record<string, string | number | boolean | undefined> {
  page?: number;
  page_size?: number;
  project_id?: number;
  status?: string;
  search?: string;
}

export interface PaginatedProjectInvites {
  items: ProjectInvite[];
  total: number;
  page: number;
  page_size: number;
}

export async function listProjectInvites(params: ProjectInviteListParams = {}): Promise<PaginatedProjectInvites> {
  return apiGet<PaginatedProjectInvites>(BASE_URL, params);
}

export async function createProjectInvite(data: ProjectInviteCreateRequest): Promise<ProjectInvite> {
  return apiPost<ProjectInvite>(BASE_URL, data);
}

export async function resendProjectInvite(id: number): Promise<ProjectInvite> {
  return apiPost<ProjectInvite>(`${BASE_URL}/${id}/resend`);
}

export async function cancelProjectInvite(id: number): Promise<ProjectInvite> {
  return apiPost<ProjectInvite>(`${BASE_URL}/${id}/cancel`);
}

export async function deleteProjectInvite(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

export async function getProjectInvitePublic(invitationCode: string): Promise<ProjectInvitePublic> {
  return apiGet<ProjectInvitePublic>(`${BASE_URL}/${encodeURIComponent(invitationCode)}`);
}

export async function acceptProjectInvite(invitationCode: string): Promise<ProjectInviteAcceptResponse> {
  return apiPost<ProjectInviteAcceptResponse>(`${BASE_URL}/accept`, {
    invitation_code: invitationCode,
  });
}
