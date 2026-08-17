"use client";

import { createPortal } from "react-dom";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CalendarDays,
  Loader2,
  MoreVertical,
  Pencil,
  Plus,
  RotateCcw,
  Save,
  Send,
  Trash2,
} from "lucide-react";

import {
  createTimesheet,
  getTimesheetByWeek,
  submitNewTimesheet,
  submitTimesheet,
  updateTimesheet,
} from "@/services/timesheets";
import { apiGet } from "@/services/api";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { getProjects } from "@/services/projects";
import type { Project, Timesheet, WeeklyTimesheetRow } from "@/types/api";

const DAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const BILLING_OPTIONS = [
  { value: "Billable", label: "Billable" },
  { value: "Non-Billable", label: "Non-Billable" },
];

type EditableRow = {
  local_id: string;
  line_key?: string | null;
  project_id: string;
  task_id: string;
  milestone_id?: string;
  sprint_id?: string;
  epic_id?: string;
  task_name: string;
  expenditure_type: string;
  notes: string;
  daily_hours: string[];
  approval_status?: string | null;
  manager_feedback?: string | null;
  manager_feedback_by?: string | null;
};

type EditableRowErrors = {
  project_id?: string;
  hierarchy?: string;
  task_name?: string;
  expenditure_type?: string;
  notes?: string;
  daily_hours: Array<string | undefined>;
};

type EditableRowErrorsById = Record<string, EditableRowErrors>;

const FIELD_VALIDATION_MESSAGE = "Please correct the highlighted timesheet fields.";

function makeLocalId(): string {
  return Math.random().toString(36).slice(2, 10);
}

function parseDateOnly(value: string): Date {
  return new Date(`${value}T00:00:00`);
}

function formatDateOnly(dateValue: Date): string {
  const year = dateValue.getFullYear();
  const month = String(dateValue.getMonth() + 1).padStart(2, "0");
  const day = String(dateValue.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function normalizeWeekParam(value: string | null): string | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const parsed = parseDateOnly(value);
  if (Number.isNaN(parsed.getTime())) return null;
  return formatDateOnly(startOfWeek(parsed));
}

function startOfWeek(dateValue: Date): Date {
  const copy = new Date(dateValue.getFullYear(), dateValue.getMonth(), dateValue.getDate());
  const day = copy.getDay();
  copy.setDate(copy.getDate() - day);
  return copy;
}

function addDays(dateValue: Date, days: number): Date {
  const copy = new Date(dateValue.getFullYear(), dateValue.getMonth(), dateValue.getDate());
  copy.setDate(copy.getDate() + days);
  return copy;
}

function formatRangeLabel(weekStart: string): string {
  const start = parseDateOnly(weekStart);
  const end = addDays(start, 6);
  return `${start.toLocaleDateString("en-US", { day: "2-digit", month: "short", year: "numeric" })} - ${end.toLocaleDateString("en-US", { day: "2-digit", month: "short", year: "numeric" })}`;
}

function blankRow(): EditableRow {
  return {
    local_id: makeLocalId(),
    line_key: null,
    project_id: "",
    task_id: "",
    milestone_id: "",
    sprint_id: "",
    epic_id: "",
    task_name: "",
    expenditure_type: "",
    notes: "",
    daily_hours: Array.from({ length: 7 }, () => ""),
    approval_status: null,
    manager_feedback: null,
    manager_feedback_by: null,
  };
}

function ensureMinimumRows(rows: EditableRow[], minimum: number = 1): EditableRow[] {
  const next = [...rows];
  while (next.length < minimum) {
    next.push(blankRow());
  }
  return next;
}

function rowFromApi(row: WeeklyTimesheetRow): EditableRow {
  return {
    local_id: makeLocalId(),
    line_key: row.line_key ?? null,
    project_id: row.project_id ? String(row.project_id) : "",
    task_id: row.task_id ? String(row.task_id) : "",
    milestone_id: row.milestone_id ? String(row.milestone_id) : "",
    sprint_id: row.sprint_id ? String(row.sprint_id) : "",
    epic_id: row.epic_id ? String(row.epic_id) : "",
    task_name: row.task_name ?? "",
    expenditure_type: row.expenditure_type ?? "",
    notes: row.notes ?? "",
    daily_hours: row.daily_hours.map((value) => (value ? String(value) : "")),
    approval_status: row.approval_status ?? null,
    manager_feedback: row.manager_feedback ?? null,
    manager_feedback_by: row.manager_feedback_by ?? null,
  };
}

function validHourValue(value: string): number {
  if (!value.trim()) return 0;
  const numeric = Number(value);
  return Number.isFinite(numeric) && numeric >= 0 && numeric <= 24 ? numeric : 0;
}

function rowTotal(row: EditableRow): number {
  return row.daily_hours.reduce((sum, value) => sum + validHourValue(value), 0);
}

function projectOptions(projects: Project[]) {
  return projects.map((project) => ({ id: project.id, name: project.name }));
}

function normalizeTaskName(value: string): string {
  return value.trim().toLowerCase();
}

function isRowBlank(row: EditableRow): boolean {
  return (
    !row.project_id &&
    !row.task_id &&
    !row.milestone_id &&
    !row.sprint_id &&
    !row.epic_id &&
    !row.task_name.trim() &&
    !row.expenditure_type.trim() &&
    !row.notes.trim() &&
    row.daily_hours.every((value) => !value || Number(value) === 0)
  );
}

function validateEditableRows(
  rows: EditableRow[],
  requireRejectedRowComments: boolean,
  validateBlankRows: boolean = false,
): EditableRowErrorsById {
  const errors: EditableRowErrorsById = {};
  const seen = new Map<string, string>();

  function errorsFor(row: EditableRow): EditableRowErrors {
    if (!errors[row.local_id]) {
      errors[row.local_id] = {
        daily_hours: Array.from({ length: 7 }, () => undefined),
      };
    }
    return errors[row.local_id];
  }

  for (const row of rows) {
    if (isRowBlank(row) && !validateBlankRows) continue;

    const rowErrors = errorsFor(row);
    row.daily_hours.forEach((value, dayIndex) => {
      if (!value.trim()) return;
      const numeric = Number(value);
      if (!Number.isFinite(numeric)) {
        rowErrors.daily_hours[dayIndex] = "Enter a valid number.";
      } else if (numeric < 0) {
        rowErrors.daily_hours[dayIndex] = "Hours cannot be negative.";
      } else if (numeric > 24) {
        rowErrors.daily_hours[dayIndex] = "Hours cannot exceed 24.";
      }
    });

    if (!row.project_id) {
      rowErrors.project_id = "Select a project.";
    }
    if (!row.milestone_id && !row.sprint_id && !row.epic_id) {
      rowErrors.hierarchy = "Select a milestone, sprint, or epic.";
    }
    if (!row.task_name.trim()) {
      rowErrors.task_name = "Select or enter a task.";
    }
    if (!row.expenditure_type.trim()) {
      rowErrors.expenditure_type = "Select a billing type.";
    } else if (
      row.expenditure_type &&
      !BILLING_OPTIONS.some((option) => option.value === row.expenditure_type)
    ) {
      rowErrors.expenditure_type = "Select Billable or Non-Billable.";
    }
    if (
      requireRejectedRowComments &&
      ["denied", "rejected", "returned"].includes(row.approval_status ?? "") &&
      !row.notes.trim()
    ) {
      rowErrors.notes = "Add a comment explaining how the feedback was resolved.";
    }

    const duplicateKey = `${row.project_id}|${normalizeTaskName(row.task_name)}|${row.expenditure_type.trim().toLowerCase()}`;
    if (row.project_id && row.expenditure_type.trim()) {
      const earlierRowId = seen.get(duplicateKey);
      if (earlierRowId) {
        const duplicateMessage = "This project, task, and billing combination is duplicated.";
        rowErrors.expenditure_type = duplicateMessage;
        const earlierRow = rows.find((item) => item.local_id === earlierRowId);
        if (earlierRow) {
          errorsFor(earlierRow).expenditure_type = duplicateMessage;
        }
      } else {
        seen.set(duplicateKey, row.local_id);
      }
    }

    if (
      !rowErrors.project_id &&
      !rowErrors.hierarchy &&
      !rowErrors.task_name &&
      !rowErrors.expenditure_type &&
      !rowErrors.notes &&
      rowErrors.daily_hours.every((item) => !item)
    ) {
      delete errors[row.local_id];
    }
  }

  return errors;
}

function statusClasses(statusValue: string): string {
  switch (statusValue) {
    case "approved":
    case "auto_approved":
      return "border-emerald-500/20 bg-emerald-500/10 text-emerald-500";
    case "pending":
    case "pending_approval":
    case "resubmitted":
      return "border-amber-500/25 bg-amber-500/10 text-amber-600";
    case "denied":
    case "rejected":
      return "border-red-500/20 bg-red-500/10 text-red-500";
    default:
      return "border-slate-500/20 bg-slate-500/10 text-slate-500";
  }
}

function statusLabel(statusValue: string): string {
  if (statusValue === "denied" || statusValue === "rejected") {
    return "Rejected";
  }
  return statusValue.replaceAll("_", " ");
}

function hourCellBorderClasses(row: EditableRow, hasError: boolean = false): string {
  if (hasError) {
    return "border-red-500 focus:border-red-500 focus:ring-2 focus:ring-red-500/15";
  }
  if (!row.line_key) {
    return "border-foreground/10 focus:border-blue-500/40";
  }

  switch (row.approval_status) {
    case "approved":
    case "auto_approved":
      return "border-emerald-500/80 focus:border-emerald-500";
    case "denied":
    case "rejected":
      return "border-red-500/80 focus:border-red-500";
    case "pending":
    case "pending_approval":
    case "resubmitted":
    default:
      return "border-amber-500/80 focus:border-amber-500";
  }
}

function TaskColumns({
  projectId,
  taskName,
  milestoneId,
  sprintId,
  epicId,
  fieldIdPrefix,
  hierarchyError,
  taskError,
  disabled,
  onChange,
}: {
  projectId: string;
  taskName: string;
  milestoneId: string;
  sprintId: string;
  epicId: string;
  fieldIdPrefix: string;
  hierarchyError?: string;
  taskError?: string;
  disabled: boolean;
  onChange: (updates: { task_id?: string; task_name?: string; milestone_id?: string; sprint_id?: string; epic_id?: string; }) => void;
}) {
  const [loading, setLoading] = useState(false);
  const [rawMilestones, setRawMilestones] = useState<any[]>([]);
  const [rawSprints, setRawSprints] = useState<any[]>([]);
  const [rawEpics, setRawEpics] = useState<any[]>([]);
  const [rawTasks, setRawTasks] = useState<any[]>([]);

  const [hierarchyOpen, setHierarchyOpen] = useState(false);
  const [hierarchySearch, setHierarchySearch] = useState("");
  
  const hierarchyRef = useRef<HTMLDivElement>(null);
  const hierarchyTriggerRef = useRef<HTMLButtonElement>(null);
  const hierarchyPanelRef = useRef<HTMLDivElement>(null);
  const [hierarchyPos, setHierarchyPos] = useState({ left: 0, width: 0, top: undefined as number | undefined, bottom: undefined as number | undefined, openAbove: false, listMaxHeight: 192 });

  const [taskOpen, setTaskOpen] = useState(false);
  const [taskSearch, setTaskSearch] = useState("");

  const taskRef = useRef<HTMLDivElement>(null);
  const taskTriggerRef = useRef<HTMLButtonElement>(null);
  const taskPanelRef = useRef<HTMLDivElement>(null);
  const [taskPos, setTaskPos] = useState({ left: 0, width: 0, top: undefined as number | undefined, bottom: undefined as number | undefined, openAbove: false, listMaxHeight: 192 });

  const updateHierarchyPos = useCallback(() => {
    if (!hierarchyTriggerRef.current) return;
    const rect = hierarchyTriggerRef.current.getBoundingClientRect();
    const viewportPadding = 12;
    const availableBelow = window.innerHeight - rect.bottom - viewportPadding;
    const availableAbove = rect.top - viewportPadding;
    const openAbove = availableBelow < 220 && availableAbove > availableBelow;
    const width = Math.min(Math.max(rect.width, 240), window.innerWidth - viewportPadding * 2);
    setHierarchyPos({
      left: rect.left,
      width,
      top: openAbove ? undefined : rect.bottom + 8,
      bottom: openAbove ? window.innerHeight - rect.top + 8 : undefined,
      openAbove,
      listMaxHeight: Math.max(120, Math.min(320, (openAbove ? availableAbove : availableBelow) - 56)),
    });
  }, []);

  const updateTaskPos = useCallback(() => {
    if (!taskTriggerRef.current) return;
    const rect = taskTriggerRef.current.getBoundingClientRect();
    const viewportPadding = 12;
    const availableBelow = window.innerHeight - rect.bottom - viewportPadding;
    const availableAbove = rect.top - viewportPadding;
    const openAbove = availableBelow < 220 && availableAbove > availableBelow;
    const width = Math.min(Math.max(rect.width, 240), window.innerWidth - viewportPadding * 2);
    setTaskPos({
      left: rect.left,
      width,
      top: openAbove ? undefined : rect.bottom + 8,
      bottom: openAbove ? window.innerHeight - rect.top + 8 : undefined,
      openAbove,
      listMaxHeight: Math.max(120, Math.min(320, (openAbove ? availableAbove : availableBelow) - 56)),
    });
  }, []);

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      const target = e.target as Node;
      if (hierarchyRef.current?.contains(target) || hierarchyPanelRef.current?.contains(target)) {
        // click inside hierarchy dropdown
      } else if (hierarchyOpen) {
        setHierarchyOpen(false);
      }

      if (taskRef.current?.contains(target) || taskPanelRef.current?.contains(target)) {
        // click inside task dropdown
      } else if (taskOpen) {
        setTaskOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [hierarchyOpen, taskOpen]);

  useEffect(() => {
    if (!hierarchyOpen && !taskOpen) return undefined;
    if (hierarchyOpen) updateHierarchyPos();
    if (taskOpen) updateTaskPos();
    const handleViewportChange = () => {
      if (hierarchyOpen) updateHierarchyPos();
      if (taskOpen) updateTaskPos();
    };
    window.addEventListener("resize", handleViewportChange);
    window.addEventListener("scroll", handleViewportChange, true);
    return () => {
      window.removeEventListener("resize", handleViewportChange);
      window.removeEventListener("scroll", handleViewportChange, true);
    };
  }, [hierarchyOpen, taskOpen, updateHierarchyPos, updateTaskPos]);

  useEffect(() => {
    if (!projectId || disabled) {
      setRawMilestones([]);
      setRawSprints([]);
      setRawEpics([]);
      setRawTasks([]);
      return;
    }
    async function load() {
      setLoading(true);
      try {
        const [mRes, sRes, eRes, tRes] = await Promise.all([
          apiGet<any>("/api/milestones", { project_id: projectId, limit: 500 }),
          apiGet<any>("/api/sprints", { project_id: projectId, limit: 500 }),
          apiGet<any>("/api/epics", { project_id: projectId, limit: 500 }),
          apiGet<any>("/api/tasks/project-task-options", { project_id: projectId }),
        ]);
        setRawMilestones(Array.isArray(mRes) ? mRes : mRes.items || []);
        setRawSprints(Array.isArray(sRes) ? sRes : sRes.items || []);
        setRawEpics(Array.isArray(eRes) ? eRes : eRes.items || []);
        setRawTasks(Array.isArray(tRes) ? tRes : tRes.items || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [projectId, disabled]);

  const finalTasks = rawTasks.filter((t) => {
    // If the user selected a specific epic/sprint/milestone, and the task IS explicitly assigned
    // to an epic/sprint/milestone, enforce the filter. Otherwise, allow unassigned tasks to show.
    if (epicId && t.epic_id) return String(t.epic_id) === String(epicId);
    if (sprintId && t.sprint_id) return String(t.sprint_id) === String(sprintId);
    if (milestoneId && t.milestone_id) return String(t.milestone_id) === String(milestoneId);
    return true;
  });

  const filteredM = rawMilestones.filter(m => m.name.toLowerCase().includes(hierarchySearch.toLowerCase()));
  const filteredS = rawSprints.filter(s => s.name.toLowerCase().includes(hierarchySearch.toLowerCase()));
  const filteredE = rawEpics.filter(e => e.name.toLowerCase().includes(hierarchySearch.toLowerCase()));

  let displayLabel = "Select milestone, sprint, or epic";
  if (milestoneId) {
    const m = rawMilestones.find(x => String(x.id) === String(milestoneId));
    if (m) displayLabel = `M: ${m.name}`;
  } else if (sprintId) {
    const s = rawSprints.find(x => String(x.id) === String(sprintId));
    if (s) displayLabel = `S: ${s.name}`;
  } else if (epicId) {
    const e = rawEpics.find(x => String(x.id) === String(epicId));
    if (e) displayLabel = `E: ${e.name}`;
  }
  return (
    <>
      <td className="px-3 py-3 align-top min-w-[200px]">
        {loading && !rawMilestones.length && !rawSprints.length && !rawEpics.length ? (
          <div className="flex h-[38px] w-full items-center justify-center rounded-lg border border-foreground/15 bg-background text-foreground/50">
            <Loader2 className="h-4 w-4 animate-spin" />
          </div>
        ) : (
          <div className="relative" ref={hierarchyRef}>
            <button
              ref={hierarchyTriggerRef}
              type="button"
              disabled={disabled || !projectId}
              aria-describedby={hierarchyError ? `${fieldIdPrefix}-hierarchy-error` : undefined}
              className={`flex w-full cursor-pointer items-center justify-between rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none transition ${
                hierarchyError
                  ? "border-red-500 focus:border-red-500 focus:ring-2 focus:ring-red-500/15"
                  : "border-foreground/15 hover:border-foreground/30 focus-within:border-blue-500/50"
              } ${disabled || !projectId ? "cursor-not-allowed opacity-70" : ""}`}
              onClick={() => {
                if (disabled || !projectId) return;
                setHierarchyOpen(o => !o);
              }}
            >
              <div className="max-w-[90%] truncate">{displayLabel}</div>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="m6 9 6 6 6-6" /></svg>
            </button>
            {hierarchyOpen && typeof document !== "undefined" ? createPortal(
              <div
                ref={hierarchyPanelRef}
                className="fixed z-[10050] flex flex-col overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl"
                style={{
                  left: hierarchyPos.left,
                  width: hierarchyPos.width,
                  top: hierarchyPos.openAbove ? undefined : hierarchyPos.top,
                  bottom: hierarchyPos.openAbove ? hierarchyPos.bottom : undefined,
                }}
              >
                <div className="shrink-0 border-b border-foreground/10 p-2">
                  <input
                    type="text"
                    autoFocus
                    className="w-full rounded-md border border-foreground/10 bg-background px-2 py-1.5 text-xs text-foreground outline-none focus:border-blue-500/50"
                    placeholder="Search milestones, sprints, epics..."
                    value={hierarchySearch}
                    onChange={(e) => setHierarchySearch(e.target.value)}
                  />
                </div>
                <div className="overflow-y-auto bg-background" style={{ maxHeight: hierarchyPos.listMaxHeight }}>
                  <button
                    type="button"
                    className="block w-full cursor-pointer px-3 py-2 text-left text-sm font-medium text-blue-600 transition hover:bg-foreground/5"
                    onClick={() => { onChange({ milestone_id: "", sprint_id: "", epic_id: "", task_id: "", task_name: "" }); setHierarchyOpen(false); setHierarchySearch(""); }}
                  >
                    Clear selection
                  </button>
                  {filteredM.length > 0 && (
                    <div className="py-1">
                      <div className="px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-foreground/50 bg-foreground/[0.02]">Milestones</div>
                      {filteredM.map(m => (
                        <button key={m.id} type="button" className="block w-full cursor-pointer px-3 py-1.5 text-left text-sm text-foreground transition hover:bg-foreground/5 pl-5" onClick={() => { onChange({ milestone_id: String(m.id), sprint_id: "", epic_id: "", task_id: "", task_name: "" }); setHierarchyOpen(false); setHierarchySearch(""); }}>
                          {m.name}
                        </button>
                      ))}
                    </div>
                  )}
                  {filteredS.length > 0 && (
                    <div className="py-1">
                      <div className="px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-foreground/50 bg-foreground/[0.02]">Sprints</div>
                      {filteredS.map(s => (
                        <button key={s.id} type="button" className="block w-full cursor-pointer px-3 py-1.5 text-left text-sm text-foreground transition hover:bg-foreground/5 pl-5" onClick={() => { onChange({ milestone_id: "", sprint_id: String(s.id), epic_id: "", task_id: "", task_name: "" }); setHierarchyOpen(false); setHierarchySearch(""); }}>
                          {s.name}
                        </button>
                      ))}
                    </div>
                  )}
                  {filteredE.length > 0 && (
                    <div className="py-1">
                      <div className="px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-foreground/50 bg-foreground/[0.02]">Epics</div>
                      {filteredE.map(e => (
                        <button key={e.id} type="button" className="block w-full cursor-pointer px-3 py-1.5 text-left text-sm text-foreground transition hover:bg-foreground/5 pl-5" onClick={() => { onChange({ milestone_id: "", sprint_id: "", epic_id: String(e.id), task_id: "", task_name: "" }); setHierarchyOpen(false); setHierarchySearch(""); }}>
                          {e.name}
                        </button>
                      ))}
                    </div>
                  )}
                  {filteredM.length === 0 && filteredS.length === 0 && filteredE.length === 0 && (
                    <div className="px-3 py-3 text-center text-xs text-foreground/50">No options found</div>
                  )}
                </div>
              </div>,
              document.body
            ) : null}
          </div>
        )}
      </td>
      <td className="px-3 py-3 align-top min-w-[200px]">
        {loading && !rawTasks.length ? (
          <div className="flex h-[38px] w-full items-center justify-center rounded-lg border border-foreground/15 bg-background text-foreground/50">
            <Loader2 className="h-4 w-4 animate-spin" />
          </div>
        ) : (
          <div className="relative" ref={taskRef}>
            <button
              ref={taskTriggerRef}
              type="button"
              disabled={disabled || !projectId || loading}
              aria-describedby={taskError ? `${fieldIdPrefix}-task-error` : undefined}
              className={`flex w-full cursor-pointer items-center justify-between rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none transition ${
                taskError
                  ? "border-red-500 focus:border-red-500 focus:ring-2 focus:ring-red-500/15"
                  : "border-foreground/15 hover:border-foreground/30 focus-within:border-blue-500/50"
              } ${disabled || !projectId ? "cursor-not-allowed opacity-70" : ""}`}
              onClick={() => {
                if (disabled || !projectId) return;
                setTaskSearch(""); // Reset search when opening
                setTaskOpen(o => !o);
              }}
            >
              <div className={`max-w-[90%] truncate ${!taskName ? "text-foreground/50" : ""}`}>
                 {taskName || (projectId ? "Select or type task..." : "Select project first")}
              </div>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="m6 9 6 6 6-6" /></svg>
            </button>
            {taskError ? (
              <p id={`${fieldIdPrefix}-task-error`} role="alert" className="mt-1.5 text-xs leading-4 text-red-500">
                {taskError}
              </p>
            ) : null}
            {hierarchyError ? (
              <p id={`${fieldIdPrefix}-hierarchy-error`} role="alert" className="mt-1.5 text-xs leading-4 text-red-500">
                {hierarchyError}
              </p>
            ) : null}

            {taskOpen && typeof document !== "undefined" ? createPortal(
              <div
                ref={taskPanelRef}
                className="fixed z-[10050] flex flex-col overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl"
                style={{
                  left: taskPos.left,
                  width: taskPos.width,
                  top: taskPos.openAbove ? undefined : taskPos.top,
                  bottom: taskPos.openAbove ? taskPos.bottom : undefined,
                }}
              >
                <div className="shrink-0 border-b border-foreground/10 p-2">
                  <input
                    type="text"
                    autoFocus
                    className="w-full rounded-md border border-foreground/10 bg-background px-2 py-1.5 text-xs text-foreground outline-none focus:border-blue-500/50"
                    placeholder="Search or enter custom task..."
                    value={taskSearch}
                    onChange={(e) => setTaskSearch(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && taskSearch.trim()) {
                        e.preventDefault();
                        onChange({ task_id: "", task_name: taskSearch.trim() });
                        setTaskOpen(false);
                      }
                    }}
                  />
                </div>
                <div className="overflow-y-auto bg-background" style={{ maxHeight: taskPos.listMaxHeight }}>
                  {taskSearch.trim() && !finalTasks.some(t => t.name.toLowerCase() === taskSearch.trim().toLowerCase()) && (
                    <button
                      type="button"
                      className="block w-full cursor-pointer px-3 py-2 text-left text-sm font-medium text-blue-600 transition hover:bg-foreground/5 border-b border-foreground/5"
                      onClick={() => {
                        onChange({ task_id: "", task_name: taskSearch.trim() });
                        setTaskOpen(false);
                      }}
                    >
                      Use "{taskSearch.trim()}"
                    </button>
                  )}
                  {finalTasks.filter(t => t.name.toLowerCase().includes(taskSearch.toLowerCase())).map(t => (
                    <button
                      key={t.id}
                      type="button"
                      className="block w-full cursor-pointer px-3 py-2 text-left text-sm text-foreground transition hover:bg-foreground/5"
                      onClick={() => {
                        onChange({ task_id: String(t.id), task_name: t.name });
                        setTaskOpen(false);
                      }}
                    >
                      {t.name}
                    </button>
                  ))}
                  {finalTasks.filter(t => t.name.toLowerCase().includes(taskSearch.toLowerCase())).length === 0 && !taskSearch.trim() && (
                    <div className="px-3 py-3 text-center text-xs text-foreground/50">
                      {projectId && finalTasks.length === 0 ? "No saved tasks. Type to add custom." : "No matching tasks found"}
                    </div>
                  )}
                </div>
              </div>,
              document.body
            ) : null}
          </div>
        )}
      </td>
    </>
  );
}

type RowActionsMenuProps = {
  canEdit: boolean;
  canReset: boolean;
  canDelete: boolean;
  isEditing: boolean;
  onEdit: () => void;
  onReset: () => void;
  onDelete: () => void;
};

function RowActionsMenu({
  canEdit,
  canReset,
  canDelete,
  isEditing,
  onEdit,
  onReset,
  onDelete,
}: RowActionsMenuProps) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0, openAbove: false });
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const updatePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;

    const rect = trigger.getBoundingClientRect();
    const menuWidth = 176;
    const menuHeight = 132;
    const viewportPadding = 12;
    const left = Math.min(
      Math.max(viewportPadding, rect.right - menuWidth),
      window.innerWidth - menuWidth - viewportPadding,
    );
    const openAbove =
      window.innerHeight - rect.bottom < menuHeight + viewportPadding &&
      rect.top > menuHeight + viewportPadding;

    setPosition({
      left,
      top: openAbove ? rect.top - menuHeight - 6 : rect.bottom + 6,
      openAbove,
    });
  }, []);

  useEffect(() => {
    if (!open) return;
    updatePosition();

    function handlePointerDown(event: MouseEvent) {
      const target = event.target as Node;
      if (!triggerRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }

    function handleViewportChange() {
      updatePosition();
    }

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("resize", handleViewportChange);
    window.addEventListener("scroll", handleViewportChange, true);

    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("resize", handleViewportChange);
      window.removeEventListener("scroll", handleViewportChange, true);
    };
  }, [open, updatePosition]);

  function runAction(action: () => void) {
    setOpen(false);
    action();
  }

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        aria-label="Row actions"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => {
          if (!open) updatePosition();
          setOpen((current) => !current);
        }}
        className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-foreground/10 text-foreground/60 transition hover:bg-foreground/[0.06] focus:outline-none focus:ring-2 focus:ring-blue-500/30"
      >
        <MoreVertical className="h-4 w-4" />
      </button>
      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={menuRef}
              role="menu"
              aria-label="Timesheet row actions"
              className="fixed z-[10100] w-44 overflow-hidden rounded-xl border border-foreground/10 bg-background p-1.5 shadow-2xl"
              style={{ left: position.left, top: position.top }}
            >
              <button
                type="button"
                role="menuitem"
                disabled={!canEdit || isEditing}
                onClick={() => runAction(onEdit)}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-foreground/75 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-45"
              >
                <Pencil className="h-4 w-4" />
                {isEditing ? "Editing row" : "Edit row"}
              </button>
              <button
                type="button"
                role="menuitem"
                disabled={!canReset}
                onClick={() => runAction(onReset)}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-foreground/75 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-45"
              >
                <RotateCcw className="h-4 w-4" />
                Reset row
              </button>
              <div className="my-1 border-t border-foreground/10" />
              <button
                type="button"
                role="menuitem"
                disabled={!canDelete}
                onClick={() => runAction(onDelete)}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-red-500 transition hover:bg-red-500/10 disabled:cursor-not-allowed disabled:opacity-45"
              >
                <Trash2 className="h-4 w-4" />
                Delete row
              </button>
            </div>,
            document.body,
          )
        : null}
    </>
  );
}


function NewTimesheetContent() {
  const searchParams = useSearchParams();
  const freshRequested = searchParams.get("fresh") === "1";
  const freshRequestHandled = useRef(false);
  const appliedWeekStarting =
    normalizeWeekParam(searchParams.get("week_starting")) ?? formatDateOnly(startOfWeek(new Date()));
  const [rows, setRows] = useState<EditableRow[]>(ensureMinimumRows([]));
  const [timesheet, setTimesheet] = useState<Timesheet | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [showRequiredErrors, setShowRequiredErrors] = useState(false);
  const [hoursSubmissionAttempted, setHoursSubmissionAttempted] = useState(false);
  const [editingRowIds, setEditingRowIds] = useState<Set<string>>(() => new Set());
  const [achievement, setAchievement] = useState("");
  const [resolutionComment, setResolutionComment] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isLocked = !!timesheet && ["pending_approval", "submitted", "approved"].includes(timesheet.status);
  const isResubmission = !!timesheet && ["denied", "rejected", "returned"].includes(timesheet.status);

  const weekDates = useMemo(() => {
    const start = parseDateOnly(appliedWeekStarting);
    return Array.from({ length: 7 }, (_, index) => addDays(start, index));
  }, [appliedWeekStarting]);

  const totalsByDay = useMemo(
    () =>
      Array.from({ length: 7 }, (_, dayIndex) =>
        rows.reduce((sum, row) => sum + validHourValue(row.daily_hours[dayIndex]), 0),
      ),
    [rows],
  );

  const grandTotal = useMemo(() => totalsByDay.reduce((sum, value) => sum + value, 0), [totalsByDay]);
  const rowValidationErrors = useMemo(
    () => validateEditableRows(rows, isResubmission, showRequiredErrors),
    [isResubmission, rows, showRequiredErrors],
  );
  const hasRowValidationErrors = Object.keys(rowValidationErrors).length > 0;

  async function loadReferenceData() {
    const projectItems = await getProjects({ limit: 500 });
    setProjects(projectItems);
  }

  async function loadWeek(selectedWeek: string) {
    setLoading(true);
    setShowRequiredErrors(false);
    setHoursSubmissionAttempted(false);
    setEditingRowIds(new Set());
    setError(null);
    setMessage(null);
    try {
      const currentTimesheet = await getTimesheetByWeek(selectedWeek);
      setTimesheet(currentTimesheet);
      setRows(ensureMinimumRows(currentTimesheet?.rows?.map(rowFromApi) ?? []));
      setAchievement(currentTimesheet?.achievement ?? "");
      setResolutionComment(currentTimesheet?.resolution_comment ?? "");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load timesheet");
      setTimesheet(null);
      setRows(ensureMinimumRows([]));
      setAchievement("");
      setResolutionComment("");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadReferenceData();
  }, []);

  useEffect(() => {
    if (freshRequested && !freshRequestHandled.current) {
      freshRequestHandled.current = true;
      setTimesheet(null);
      setRows(ensureMinimumRows([]));
      setShowRequiredErrors(false);
      setHoursSubmissionAttempted(false);
      setEditingRowIds(new Set());
      setAchievement("");
      setResolutionComment("");
      setError(null);
      setMessage(null);
      setLoading(false);
      return;
    }
    void loadWeek(appliedWeekStarting);
  }, [appliedWeekStarting, freshRequested]);

  useEffect(() => {
    if (grandTotal >= 40 && hoursSubmissionAttempted) {
      setHoursSubmissionAttempted(false);
    }
  }, [grandTotal, hoursSubmissionAttempted]);

  function updateRow(localId: string, updater: (row: EditableRow) => EditableRow) {
    if (error === FIELD_VALIDATION_MESSAGE) {
      setError(null);
    }
    setRows((currentRows) => currentRows.map((row) => (row.local_id === localId ? updater(row) : row)));
  }

  function validateClientRows(): string | null {
    setShowRequiredErrors(true);
    const currentErrors = validateEditableRows(rows, isResubmission, true);
    return Object.keys(currentErrors).length > 0 ? FIELD_VALIDATION_MESSAGE : null;
  }

  function buildPayload() {
    return {
      week_starting: appliedWeekStarting,
      achievement: achievement.trim() || null,
      rows: rows
        .filter((row) => !isRowBlank(row))
        .map((row) => ({
          line_key: row.line_key ?? null,
          project_id: row.project_id ? Number(row.project_id) : null,
          task_id: row.task_id ? Number(row.task_id) : null,
          task_name: row.task_name.trim() || null,
          milestone_id: row.milestone_id ? Number(row.milestone_id) : null,
          sprint_id: row.sprint_id ? Number(row.sprint_id) : null,
          epic_id: row.epic_id || null,
          expenditure_type: row.expenditure_type.trim() || null,
          notes: row.notes.trim() || null,
          daily_hours: row.daily_hours.map((value) => Number(value || 0)),
        })),
    };
  }

  async function persistDraft(): Promise<Timesheet | null> {
    const clientError = validateClientRows();
    if (clientError) {
      setError(clientError);
      return null;
    }

    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const payload = buildPayload();
      const saved = timesheet
        ? await updateTimesheet(timesheet.id, payload)
        : await createTimesheet(payload);
      setTimesheet(saved);
      setRows(ensureMinimumRows(saved.rows.map(rowFromApi)));
      setAchievement(saved.achievement ?? "");
      setResolutionComment(saved.resolution_comment ?? "");
      setMessage("Draft saved.");
      return saved;
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Failed to save timesheet");
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function handleSubmit() {
    if (grandTotal < 40) {
      setMessage(null);
      setHoursSubmissionAttempted(true);
      const clientError = validateClientRows();
      setError(clientError);
      return;
    }
    const clientError = validateClientRows();
    if (clientError) {
      setError(clientError);
      return;
    }
    if (isResubmission && !resolutionComment.trim()) {
      setError("A resolution comment is required before resubmission.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      let submitted: Timesheet;
      if (timesheet) {
        const draft = await persistDraft();
        if (!draft) return;
        submitted = await submitTimesheet(draft.id, resolutionComment);
      } else {
        submitted = await submitNewTimesheet(buildPayload());
      }
      setTimesheet(submitted);
      setRows(ensureMinimumRows(submitted.rows.map(rowFromApi)));
      setAchievement(submitted.achievement ?? "");
      setResolutionComment(submitted.resolution_comment ?? "");
      setEditingRowIds(new Set());
      setMessage("Timesheet submitted for project manager approval.");
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Failed to submit timesheet");
    } finally {
      setSubmitting(false);
    }
  }

  async function resetFromServer() {
    setError(null);
    setMessage(null);
    if (!timesheet) {
      setShowRequiredErrors(false);
      setHoursSubmissionAttempted(false);
      setEditingRowIds(new Set());
      setAchievement("");
      setResolutionComment("");
      setRows(ensureMinimumRows([]));
      setMessage("Draft reset.");
      return;
    }
    setResetting(true);
    try {
      const reset = await updateTimesheet(timesheet.id, {
        week_starting: appliedWeekStarting,
        achievement: null,
        rows: [],
      });
      setTimesheet(reset);
      setShowRequiredErrors(false);
      setHoursSubmissionAttempted(false);
      setEditingRowIds(new Set());
      setAchievement(reset.achievement ?? "");
      setResolutionComment(reset.resolution_comment ?? "");
      setRows(ensureMinimumRows(reset.rows.map(rowFromApi)));
      setMessage("Draft reset.");
    } catch (resetError) {
      setError(resetError instanceof Error ? resetError.message : "Failed to reset timesheet");
    } finally {
      setResetting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-foreground/60">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Loading timesheet...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <div>
          <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-foreground/10 bg-background px-3 py-1 text-xs text-foreground/60">
            <CalendarDays className="h-3.5 w-3.5" />
            Weekly time card
          </div>
          <h1 className="text-3xl font-semibold tracking-tight text-foreground">New Timesheet</h1>
          <p className="mt-2 max-w-2xl text-sm text-foreground/60">
            Log project hours for the week, save draft progress, and submit once the weekly total reaches at least 40 hours.
          </p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-3 rounded-2xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {message && (
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {message}
        </div>
      )}

      {isResubmission && !isLocked ? (
        <div className="rounded-2xl border border-amber-500/20 bg-amber-500/10 p-4">
          <label htmlFor="resolution-comment" className="block text-xs font-semibold uppercase tracking-[0.2em] text-amber-700 dark:text-amber-400">
            Resolution Comment
          </label>
          <p className="mt-1 text-sm text-foreground/60">
            Explain what was corrected before resubmitting this timesheet.
          </p>
          <textarea
            id="resolution-comment"
            value={resolutionComment}
            onChange={(event) => setResolutionComment(event.target.value)}
            rows={3}
            placeholder="Summarize the corrections made for the rejected rows..."
            className="mt-3 w-full rounded-xl border border-amber-500/25 bg-background px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-foreground/40 focus:border-amber-500/50 focus:ring-2 focus:ring-amber-500/15"
          />
        </div>
      ) : null}

      <div className="rounded-[28px] border border-foreground/10 bg-background shadow-sm">
        <div className="border-b border-foreground/10 px-5 py-5">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-semibold text-foreground">Weekly Timesheet</h2>
              {timesheet && (
                <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium capitalize ${statusClasses(timesheet.status)}`}>
                  {statusLabel(timesheet.status)}
                </span>
              )}
            </div>
            <p className="text-sm text-foreground/55">Week of {formatRangeLabel(appliedWeekStarting)}</p>
            <p className="text-sm font-medium text-foreground">Total Hours: {grandTotal.toFixed(2)}</p>
          </div>
        </div>

        <div className="px-5 py-5">
          {hoursSubmissionAttempted && grandTotal < 40 && !isLocked ? (
            <div
              role="alert"
              className="mb-5 rounded-2xl border border-blue-500/20 bg-blue-500/10 px-4 py-3 text-sm text-blue-700 ring-2 ring-blue-500/20 transition dark:text-blue-300"
            >
              Add {(40 - grandTotal).toFixed(2)} more hours to enable submission. You can save this timesheet as a draft at any time.
            </div>
          ) : null}

          <div className="mb-5 rounded-2xl border border-foreground/10 bg-background p-4">
            <label htmlFor="weekly-achievement" className="block text-xs font-semibold uppercase tracking-[0.2em] text-foreground/45">
              Weekly Notes
            </label>
            <textarea
              id="weekly-achievement"
              value={achievement}
              onChange={(event) => setAchievement(event.target.value)}
              rows={3}
              disabled={isLocked || saving || resetting || submitting}
              placeholder="Summarize notable accomplishments, blockers, or context for this week."
              className="mt-3 w-full rounded-xl border border-foreground/15 bg-background px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-foreground/40 focus:border-blue-500/40 disabled:cursor-not-allowed disabled:opacity-70"
            />
          </div>

          <div className="overflow-x-auto rounded-2xl border border-foreground/10">
            <table className="min-w-[1480px] w-full border-collapse">
              <thead className="bg-foreground/[0.04]">
                <tr>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40 min-w-[200px]">Project</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Milestone / Sprint / Epic</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Task</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Billing</th>
                  {weekDates.map((dateValue, index) => (
                    <th key={index} className="px-3 py-3 text-center text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">
                      <div>{DAY_LABELS[index]}</div>
                      <div className="mt-1 text-[11px] font-normal tracking-normal text-foreground/50">
                        {dateValue.toLocaleDateString("en-US", { day: "2-digit", month: "short" })}
                      </div>
                    </th>
                  ))}
                  <th className="px-3 py-3 text-center text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Row Total</th>
                  <th className="min-w-[280px] px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">
                    Comment
                  </th>
                  <th className="px-3 py-3 text-right text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Actions</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const normalizedApprovalStatus = row.approval_status?.trim().toLowerCase() ?? "";
                  const isRejectedSavedRow =
                    Boolean(row.line_key) &&
                    (["denied", "rejected", "returned"].includes(normalizedApprovalStatus) ||
                      (isResubmission && Boolean(row.manager_feedback)) ||
                      (isResubmission && !normalizedApprovalStatus));
                  const isDirectlyEditable = !isLocked && (!isResubmission || !row.line_key);
                  const rowIsEditable =
                    isDirectlyEditable || (!isLocked && isRejectedSavedRow && editingRowIds.has(row.local_id));
                  const canModifyRow = isDirectlyEditable || (!isLocked && isRejectedSavedRow);

                  return (
                  <tr
                    key={row.local_id}
                    className={`border-t border-foreground/10 align-top ${
                      isRejectedSavedRow && !rowIsEditable ? "bg-red-500/[0.025]" : ""
                    }`}
                  >
                    <td className="px-3 py-3 align-top min-w-[200px]">
                      <SearchableDropdown
                        value={row.project_id}
                        onChange={(value) =>
                          updateRow(row.local_id, (currentRow) => ({
                            ...currentRow,
                            project_id: value,
                            task_id: "",
                            task_name: "", // reset task and filter on project change
                            milestone_id: "",
                            sprint_id: "",
                            epic_id: "",
                          }))
                        }
                        options={projectOptions(projects)}
                        placeholder="Select project"
                        disabled={!rowIsEditable}
                        error={rowValidationErrors[row.local_id]?.project_id}
                      />
                    </td>
                    <TaskColumns
                      projectId={row.project_id}
                      taskName={row.task_name}
                      milestoneId={row.milestone_id || ""}
                      sprintId={row.sprint_id || ""}
                      epicId={row.epic_id || ""}
                      fieldIdPrefix={row.local_id}
                      hierarchyError={rowValidationErrors[row.local_id]?.hierarchy}
                      taskError={rowValidationErrors[row.local_id]?.task_name}
                      disabled={!rowIsEditable}
                      onChange={(updates) => {
                        updateRow(row.local_id, (currentRow) => ({
                          ...currentRow,
                          ...updates,
                        }));
                      }}
                    />
                    <td className="px-3 py-3 align-top">
                      <select
                        value={row.expenditure_type}
                        disabled={!rowIsEditable}
                        aria-invalid={Boolean(rowValidationErrors[row.local_id]?.expenditure_type)}
                        aria-describedby={
                          rowValidationErrors[row.local_id]?.expenditure_type
                            ? `${row.local_id}-billing-error`
                            : undefined
                        }
                        onChange={(event) =>
                          updateRow(row.local_id, (currentRow) => ({
                            ...currentRow,
                            expenditure_type: event.target.value,
                          }))
                        }
                        className={`w-full rounded-xl border bg-background px-3 py-2 text-sm text-foreground outline-none transition disabled:cursor-not-allowed ${
                          rowValidationErrors[row.local_id]?.expenditure_type
                            ? "border-red-500 focus:border-red-500 focus:ring-2 focus:ring-red-500/15"
                            : "border-foreground/10 focus:border-blue-500/40"
                        }`}
                      >
                        <option value="">Select billing</option>
                        {BILLING_OPTIONS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                      {rowValidationErrors[row.local_id]?.expenditure_type && (
                        <p
                          id={`${row.local_id}-billing-error`}
                          role="alert"
                          className="mt-1.5 max-w-48 text-xs leading-4 text-red-500"
                        >
                          {rowValidationErrors[row.local_id]?.expenditure_type}
                        </p>
                      )}
                    </td>
                    {row.daily_hours.map((value, index) => {
                      const hourError = rowValidationErrors[row.local_id]?.daily_hours[index];
                      const errorId = `${row.local_id}-day-${index}-error`;
                      return (
                        <td key={index} className="min-w-[116px] px-3 py-3 align-top">
                          <input
                            type="number"
                            min="0"
                            max="24"
                            step="0.25"
                            value={value}
                            disabled={!rowIsEditable}
                            aria-invalid={Boolean(hourError)}
                            aria-describedby={hourError ? errorId : undefined}
                            onChange={(event) =>
                              updateRow(row.local_id, (currentRow) => ({
                                ...currentRow,
                                daily_hours: currentRow.daily_hours.map((dayValue, dayIndex) =>
                                  dayIndex === index ? event.target.value : dayValue,
                                ),
                              }))
                            }
                            className={`w-full rounded-xl border bg-background px-3 py-2 text-center text-sm text-foreground outline-none transition disabled:cursor-not-allowed ${hourCellBorderClasses(row, Boolean(hourError))}`}
                          />
                          {hourError && (
                            <p id={errorId} role="alert" className="mt-1.5 text-xs leading-4 text-red-500">
                              {hourError}
                            </p>
                          )}
                        </td>
                      );
                    })}
                    <td className="px-3 py-3 text-center text-sm font-semibold text-foreground">
                      {rowTotal(row).toFixed(2)}
                    </td>
                    <td className="px-3 py-3 align-top text-sm text-foreground/70">
                      {row.manager_feedback ? (
                        <div className="mb-2 max-w-[300px] rounded-xl border border-red-500/15 bg-red-500/[0.05] px-3 py-2">
                          <p className="mb-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-red-500">
                            Project Manager
                          </p>
                          <p className="leading-5">{row.manager_feedback}</p>
                          {row.manager_feedback_by ? (
                            <p className="mt-1 text-xs text-foreground/45">— {row.manager_feedback_by}</p>
                          ) : null}
                        </div>
                      ) : null}
                      <label htmlFor={`${row.local_id}-employee-comment`} className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.18em] text-foreground/45">
                        Employee
                      </label>
                      <textarea
                        id={`${row.local_id}-employee-comment`}
                        value={row.notes}
                        disabled={!rowIsEditable}
                        rows={3}
                        aria-invalid={Boolean(rowValidationErrors[row.local_id]?.notes)}
                        aria-describedby={
                          rowValidationErrors[row.local_id]?.notes
                            ? `${row.local_id}-comment-error`
                            : undefined
                        }
                        onChange={(event) =>
                          updateRow(row.local_id, (currentRow) => ({
                            ...currentRow,
                            notes: event.target.value,
                          }))
                        }
                        placeholder={
                          row.manager_feedback
                            ? "Reply to the manager's feedback..."
                            : "Add a comment..."
                        }
                        className={`w-full min-w-[260px] resize-y rounded-xl border bg-background px-3 py-2 text-sm text-foreground outline-none transition placeholder:text-foreground/35 disabled:cursor-not-allowed disabled:opacity-70 ${
                          rowValidationErrors[row.local_id]?.notes
                            ? "border-red-500 focus:border-red-500 focus:ring-2 focus:ring-red-500/15"
                            : "border-foreground/15 focus:border-blue-500/40"
                        }`}
                      />
                      {rowValidationErrors[row.local_id]?.notes ? (
                        <p id={`${row.local_id}-comment-error`} role="alert" className="mt-1.5 text-xs leading-4 text-red-500">
                          {rowValidationErrors[row.local_id]?.notes}
                        </p>
                      ) : null}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex justify-end">
                        <RowActionsMenu
                          canEdit={isRejectedSavedRow}
                          canReset={canModifyRow}
                          canDelete={canModifyRow}
                          isEditing={rowIsEditable}
                          onEdit={() =>
                            setEditingRowIds((current) => {
                              const next = new Set(current);
                              next.add(row.local_id);
                              return next;
                            })
                          }
                          onReset={() => {
                            const originalRow = timesheet?.rows?.find(
                              (original) => original.line_key === row.line_key,
                            );
                            if (originalRow) {
                              updateRow(row.local_id, () => ({
                                ...rowFromApi(originalRow),
                                local_id: row.local_id,
                              }));
                            } else {
                              updateRow(row.local_id, () => ({
                                ...blankRow(),
                                local_id: row.local_id,
                              }));
                            }
                            setEditingRowIds((current) => {
                              const next = new Set(current);
                              next.delete(row.local_id);
                              return next;
                            });
                          }}
                          onDelete={() => {
                            setRows((currentRows) =>
                              ensureMinimumRows(
                                currentRows.filter((item) => item.local_id !== row.local_id),
                              ),
                            );
                            setEditingRowIds((current) => {
                              const next = new Set(current);
                              next.delete(row.local_id);
                              return next;
                            });
                          }}
                        />
                      </div>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
              <tfoot className="border-t border-foreground/10 bg-background">
                <tr>
                  <td colSpan={4} className="px-3 py-3 text-sm font-semibold text-foreground">
                    Total Hours
                  </td>
                  {totalsByDay.map((value, index) => (
                    <td key={index} className="px-3 py-3 text-center text-sm font-semibold text-foreground">
                      {value.toFixed(2)}
                    </td>
                  ))}
                  <td className="px-3 py-3 text-center text-base font-semibold text-foreground">{grandTotal.toFixed(2)}</td>
                  <td />
                  <td />
                </tr>
              </tfoot>
            </table>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              disabled={isLocked}
              onClick={() => setRows((currentRows) => [...currentRows, blankRow()])}
              className="inline-flex items-center gap-2 rounded-xl border border-foreground/10 px-4 py-2 text-sm text-foreground/70 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed"
            >
              <Plus className="h-4 w-4" />
              Add Row
            </button>
            <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
              {isLocked ? (
                <p className="mr-2 text-sm text-foreground/55">
                  This time card is locked because it is {timesheet?.status === "approved" ? "approved" : "pending approval"}.
                </p>
              ) : null}
              <button
                type="button"
                onClick={() => void resetFromServer()}
                disabled={isLocked || saving || resetting || submitting}
                className="inline-flex items-center gap-2 rounded-xl border border-foreground/10 px-4 py-2 text-sm text-foreground/70 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {resetting ? <Loader2 className="h-4 w-4 animate-spin" /> : <RotateCcw className="h-4 w-4" />}
                Reset
              </button>
              <button
                type="button"
                onClick={() => void persistDraft()}
                disabled={isLocked || saving || resetting || submitting}
                className="inline-flex items-center gap-2 rounded-xl border border-foreground/10 px-4 py-2 text-sm text-foreground/70 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                Save Draft
              </button>
              <button
                type="button"
                onClick={() => void handleSubmit()}
                disabled={
                  isLocked ||
                  saving ||
                  resetting ||
                  submitting ||
                  hasRowValidationErrors ||
                  (isResubmission && !resolutionComment.trim())
                }
                title={
                  hasRowValidationErrors
                    ? "Correct the highlighted fields before submitting"
                    : isResubmission && !resolutionComment.trim()
                      ? "A resolution comment is required before resubmission"
                      : grandTotal < 40
                      ? "At least 40 total hours are required before submission"
                      : undefined
                }
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                Submit
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function NewTimesheetPage() {
  return (
    <Suspense
      fallback={(
        <div className="flex min-h-[260px] items-center justify-center text-sm text-foreground/55">
          <Loader2 className="mr-3 h-5 w-5 animate-spin" />
          Loading timesheet…
        </div>
      )}
    >
      <NewTimesheetContent />
    </Suspense>
  );
}
