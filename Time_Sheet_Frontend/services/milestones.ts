import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Milestone, MilestoneCreate, MilestoneUpdate } from "@/types/api";

const BASE_URL = "/api/milestones";

export async function getMilestones(params?: { project_id?: number }): Promise<Milestone[]> {
  return apiGetAll<Milestone>(BASE_URL, params);
}

export async function getMilestone(id: number): Promise<Milestone> {
  return apiGet<Milestone>(`${BASE_URL}/${id}`);
}

export async function createMilestone(data: MilestoneCreate): Promise<Milestone> {
  return apiPost<Milestone>(BASE_URL, data);
}

export async function updateMilestone(id: number, data: MilestoneUpdate): Promise<Milestone> {
  return apiPut<Milestone>(`${BASE_URL}/${id}`, data);
}

export async function deleteMilestone(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
