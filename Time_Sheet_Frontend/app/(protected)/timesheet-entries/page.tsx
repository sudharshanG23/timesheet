"use client";

import { CrudModulePage } from "@/components/timesheet/CrudModulePage";
import { BILLABLE_OPTIONS, STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { getProjects } from "@/services/projects";
import { getTasks } from "@/services/tasks";
import {
  createTimesheetEntry,
  deleteTimesheetEntry,
  getTimesheetEntries,
  updateTimesheetEntry,
} from "@/services/timesheet-entries";
import type {
  Project,
  Task,
  TimesheetEntry,
  TimesheetEntryCreate,
  TimesheetEntryUpdate,
} from "@/types/api";

interface EntryForm {
  date: string;
  project_id: string;
  task_id: string;
  hours_logged: string;
  description: string;
  billable: number;
  status: number;
}

function toProjectOptions(projects: Project[]) {
  return projects.map((project) => ({ value: project.id, label: project.name }));
}

function toTaskOptions(tasks: Task[]) {
  return tasks.map((task) => ({ value: task.id, label: task.name }));
}

function asProjects(auxiliary: Record<string, unknown>) {
  return Array.isArray(auxiliary.projects) ? (auxiliary.projects as Project[]) : [];
}

function asTasks(auxiliary: Record<string, unknown>) {
  return Array.isArray(auxiliary.tasks) ? (auxiliary.tasks as Task[]) : [];
}

function today() {
  return new Date().toISOString().split("T")[0] ?? "";
}

function toTimesheetPayload(form: EntryForm): TimesheetEntryCreate {
  const payload: TimesheetEntryCreate = {
    date: form.date,
    project_id: Number(form.project_id),
    hours_logged: Number(form.hours_logged),
    billable: Number(form.billable),
    status: Number(form.status),
  };

  if (form.task_id !== "") payload.task_id = Number(form.task_id);
  if (form.description.trim()) payload.description = form.description.trim();

  return payload;
}

function toTimesheetUpdatePayload(form: Partial<EntryForm>): TimesheetEntryUpdate {
  const payload: TimesheetEntryUpdate = {};

  if (form.date !== undefined) payload.date = form.date;
  if (form.project_id !== undefined && form.project_id !== "") payload.project_id = Number(form.project_id);
  if (form.task_id !== undefined) payload.task_id = form.task_id === "" ? null : Number(form.task_id);
  if (form.hours_logged !== undefined) payload.hours_logged = Number(form.hours_logged);
  if (form.description !== undefined) payload.description = form.description.trim() || null;
  if (form.billable !== undefined) payload.billable = Number(form.billable);
  if (form.status !== undefined) payload.status = Number(form.status);

  return payload;
}

function parseEntryDate(value: string | undefined, fallback: number) {
  if (!value) return fallback;
  const timestamp = Date.parse(value);
  return Number.isNaN(timestamp) ? fallback : timestamp;
}

function parseHours(value: number | string | undefined, fallback: number) {
  if (value === undefined) return fallback;
  const numeric = Number(value);
  return Number.isNaN(numeric) ? fallback : numeric;
}

export default function TimesheetEntriesPage() {
  return (
    <CrudModulePage<TimesheetEntry, EntryForm>
      title="Timesheet Entries"
      description="Log and manage work hours against projects and tasks."
      entityName="Timesheet Entry"
      defaultSortLabel="Date (Newest)"
      sortOptions={[
        { label: "Date (Newest)", sort_by: "date", sort_order: "desc" },
        { label: "Date (Oldest)", sort_by: "date", sort_order: "asc" },
        { label: "Hours (High-Low)", sort_by: "hours_logged", sort_order: "desc" },
        { label: "Hours (Low-High)", sort_by: "hours_logged", sort_order: "asc" },
        { label: "Project (A-Z)", sort_by: "project_name", sort_order: "asc" },
      ]}
      searchKeys={["description", "date", "project_name", "task_name"]}
      columns={[
        { label: "Date", render: (row) => row.date },
        {
          label: "Project",
          render: (row, auxiliary) => {
            const projects = asProjects(auxiliary);
            const projectName = row.project_name ?? projects.find((project) => project.id === row.project_id)?.name;
            return projectName ?? "-";
          },
        },
        {
          label: "Task",
          render: (row, auxiliary) => {
            const tasks = asTasks(auxiliary);
            const taskName = row.task_name ?? tasks.find((task) => task.id === row.task_id)?.name;
            return taskName ?? "-";
          },
        },
        {
          label: "Hours",
          render: (row) => `${row.hours_logged}h`,
        },
        {
          label: "Billable",
          render: (row) => (
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${
                row.billable === 1
                  ? "border-blue-500/20 bg-blue-500/10 text-blue-400"
                  : "border-foreground/10 bg-foreground/5 text-foreground/40"
              }`}
            >
              {row.billable === 1 ? "Billable" : "Non-Billable"}
            </span>
          ),
        },
        {
          label: "Status",
          render: (row) => (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                row.status === 1
                  ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-400"
                  : "border-red-500/20 bg-red-500/10 text-red-400"
              }`}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-current" />
              {row.status === 1 ? "Active" : "Inactive"}
            </span>
          ),
        },
      ]}
      fields={[
        { name: "date", label: "Date", type: "date", required: true },
        {
          name: "project_id",
          label: "Project",
          type: "select",
          required: true,
          valueType: "number",
          resetFieldsOnChange: ["task_id"],
          getOptions: (_, auxiliary) => toProjectOptions(asProjects(auxiliary)),
        },
        {
          name: "task_id",
          label: "Task",
          type: "select",
          valueType: "number",
          helpText: "Optional",
          getOptions: (form, auxiliary) => {
            const tasks = asTasks(auxiliary);
            const projectId = Number(form.project_id || 0);
            const visibleTasks = projectId ? tasks.filter((task) => task.project_id === projectId) : tasks;
            return toTaskOptions(visibleTasks);
          },
        },
        {
          name: "hours_logged",
          label: "Hours Logged",
          type: "number",
          required: true,
          step: "0.25",
          valueType: "number",
          placeholder: "e.g. 4.5",
        },
        {
          name: "description",
          label: "Description",
          type: "textarea",
          rows: 3,
          placeholder: "What work was completed?",
        },
        {
          name: "billable",
          label: "Billable",
          type: "select",
          options: BILLABLE_OPTIONS,
          valueType: "number",
        },
        {
          name: "status",
          label: "Status",
          type: "select",
          options: STATUS_OPTIONS,
          valueType: "number",
        },
      ]}
      createEmptyForm={() => ({
        date: today(),
        project_id: "",
        task_id: "",
        hours_logged: "",
        description: "",
        billable: 0,
        status: 1,
      })}
      listItems={async (params) => {
        const items = await getTimesheetEntries(params);
        return {
          items,
          total: items.length,
          page: params.page,
          page_size: params.page_size,
        };
      }}
      createItem={(data) => createTimesheetEntry(toTimesheetPayload(data))}
      updateItem={(id, data) => updateTimesheetEntry(id, toTimesheetUpdatePayload(data))}
      deleteItem={(id) => deleteTimesheetEntry(id)}
      loadAuxiliary={async () => {
        const [projects, tasks] = await Promise.all([getProjects({ limit: 500 }), getTasks()]);
        return { projects, tasks };
      }}
    />
  );
}
