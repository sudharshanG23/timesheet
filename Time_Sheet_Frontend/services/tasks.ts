import { apiDelete, apiGet, apiPost, apiPut, apiUpload } from "./api";
import type {
  Task,
  TaskCreate,
  TaskUpdate,
  TaskComment,
  TaskCommentCreate,
  TaskAttachment,
  TaskActivity,
  TaskTimeLog,
  TaskAssignmentLog,
} from "@/types/api";
import { markMetricsChanged } from "./metricRevision";

const BASE_URL = "/api/tasks";

// ─── Pagination Result ───────────────────────────────────────────────────────

export interface PaginatedTasks {
  items: Task[];
  total: number;
  page: number;
  page_size: number;
}

// ─── Task CRUD ───────────────────────────────────────────────────────────────

export async function getTasks(params?: {
  project_id?: number;
  milestone_id?: number;
  parent_task_id?: number;
  search?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedTasks> {
  const result = await apiGet<Task[] | { items: Task[]; total?: number; page?: number; page_size?: number }>(BASE_URL, params);
  if (Array.isArray(result)) {
    return { items: result, total: result.length, page: 1, page_size: result.length };
  }
  return {
    items: result.items,
    total: result.total ?? result.items.length,
    page: result.page ?? 1,
    page_size: result.page_size ?? result.items.length,
  };
}

export async function getTask(id: number | string): Promise<Task> {
  return apiGet<Task>(`${BASE_URL}/${id}`);
}

export async function createTask(data: TaskCreate): Promise<Task> {
  const task = await apiPost<Task>(BASE_URL, data);
  markMetricsChanged("task-created");
  return task;
}

export async function updateTask(id: number | string, data: TaskUpdate): Promise<Task> {
  const task = await apiPut<Task>(`${BASE_URL}/${id}`, data);
  markMetricsChanged("task-updated");
  return task;
}

export async function deleteTask(id: number | string): Promise<void> {
  await apiDelete(`${BASE_URL}/${id}`);
  markMetricsChanged("task-deleted");
}

export async function acceptAssignment(id: number | string): Promise<Task> {
  const task = await apiPost<Task>(`${BASE_URL}/${id}/assignment/accept`, {});
  markMetricsChanged("task-assignment-accepted");
  return task;
}

export async function rejectAssignment(id: number | string, remarks: string): Promise<Task> {
  const task = await apiPost<Task>(`${BASE_URL}/${id}/assignment/reject`, { remarks });
  markMetricsChanged("task-assignment-rejected");
  return task;
}

export async function delegateAssignment(
  id: number | string,
  data: { to_user_id: number; remarks: string }
): Promise<Task> {
  const task = await apiPost<Task>(`${BASE_URL}/${id}/assignment/delegate`, data);
  markMetricsChanged("task-assignment-delegated");
  return task;
}

export async function getAssignmentLogs(taskId: number | string): Promise<TaskAssignmentLog[]> {
  return apiGet<TaskAssignmentLog[]>(`${BASE_URL}/${taskId}/assignment/logs`);
}

// ─── Subtasks ────────────────────────────────────────────────────────────────

export async function getSubtasks(taskId: number | string): Promise<Task[]> {
  return apiGet<Task[]>(`${BASE_URL}/${taskId}/subtasks`);
}

// ─── Comments ────────────────────────────────────────────────────────────────

export async function getComments(taskId: number | string): Promise<TaskComment[]> {
  return apiGet<TaskComment[]>(`${BASE_URL}/${taskId}/comments`);
}

export async function addComment(taskId: number | string, data: TaskCommentCreate): Promise<TaskComment> {
  return apiPost<TaskComment>(`${BASE_URL}/${taskId}/comments`, data);
}

export async function deleteComment(taskId: number | string, commentId: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${taskId}/comments/${commentId}`);
}

export async function toggleCommentReaction(
  taskId: number | string,
  commentId: number | string,
  reaction: string,
): Promise<Pick<TaskComment, "reactions" | "reaction_counts" | "user_reactions">> {
  return apiPost<Pick<TaskComment, "reactions" | "reaction_counts" | "user_reactions">>(
    `${BASE_URL}/${taskId}/comments/${commentId}/reactions`,
    { reaction, emoji: reaction },
  );
}

// ─── Attachments ─────────────────────────────────────────────────────────────

export async function getAttachments(taskId: number | string): Promise<TaskAttachment[]> {
  return apiGet<TaskAttachment[]>(`${BASE_URL}/${taskId}/attachments`);
}

export async function uploadAttachment(taskId: number | string, file: File): Promise<TaskAttachment> {
  const formData = new FormData();
  formData.append("file", file);
  return apiUpload<TaskAttachment>(`${BASE_URL}/${taskId}/attachments`, formData);
}

export async function deleteAttachment(taskId: number | string, attachmentId: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${taskId}/attachments/${attachmentId}`);
}

// ─── Activity ────────────────────────────────────────────────────────────────

export async function getActivity(taskId: number | string): Promise<TaskActivity[]> {
  return apiGet<TaskActivity[]>(`${BASE_URL}/${taskId}/activity`);
}

// ─── Time Logs ───────────────────────────────────────────────────────────────

export async function getTimeLogs(taskId: number | string): Promise<TaskTimeLog[]> {
  return apiGet<TaskTimeLog[]>(`${BASE_URL}/${taskId}/time-logs`);
}

export async function addTimeLog(
  taskId: number | string,
  data: { start_time?: string; end_time?: string; duration?: number; description?: string }
): Promise<TaskTimeLog> {
  const log = await apiPost<TaskTimeLog>(`${BASE_URL}/${taskId}/time-logs`, data);
  markMetricsChanged("task-time-added");
  return log;
}

export async function updateTimeLog(
  taskId: number | string,
  logId: number | string,
  data: { duration?: number; description?: string }
): Promise<TaskTimeLog> {
  const log = await apiPut<TaskTimeLog>(`${BASE_URL}/${taskId}/time-logs/${logId}`, data);
  markMetricsChanged("task-time-updated");
  return log;
}

export async function deleteTimeLog(
  taskId: number | string,
  logId: number | string
): Promise<void> {
  await apiDelete(`${BASE_URL}/${taskId}/time-logs/${logId}`);
  markMetricsChanged("task-time-deleted");
}

