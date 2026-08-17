import { apiDelete, apiGet, apiPost, apiPut } from "./api";
import type {
  TimesheetEntry,
  TimesheetEntryCreate,
  TimesheetEntryUpdate,
} from "@/types/api";

const BASE_URL = "/api/timesheet-entries";

export async function getTimesheetEntries(params?: {
  user_id?: number;
  project_id?: number;
  task_id?: number;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  search?: string;
}): Promise<TimesheetEntry[]> {
  return apiGet<TimesheetEntry[]>(BASE_URL, params);
}

export async function getTimesheetEntry(id: number): Promise<TimesheetEntry> {
  return apiGet<TimesheetEntry>(`${BASE_URL}/${id}`);
}

export async function createTimesheetEntry(
  data: TimesheetEntryCreate,
): Promise<TimesheetEntry> {
  return apiPost<TimesheetEntry>(BASE_URL, data);
}

export async function updateTimesheetEntry(
  id: number,
  data: TimesheetEntryUpdate,
): Promise<TimesheetEntry> {
  return apiPut<TimesheetEntry>(`${BASE_URL}/${id}`, data);
}

export async function deleteTimesheetEntry(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
