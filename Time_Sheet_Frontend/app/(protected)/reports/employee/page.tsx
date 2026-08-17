"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ChevronDown,
  ChevronRight,
  Loader2,
  Search,
  SlidersHorizontal,
  X,
  FolderKanban,
  Milestone,
  Zap,
  CheckSquare,
  CalendarDays,
  User as UserIcon,
  Download
} from "lucide-react";
import { apiPost } from "@/services/api";
import { getProjects } from "@/services/projects";
import { getUsers } from "@/services/users";
import type { Project, User } from "@/types/api";
import { subscribeToMetricChanges } from "@/services/metricRevision";

type LookupOption = {
  id: string;
  label: string;
  detail?: string | null;
};

type LookupState = {
  users: LookupOption[];
  projects: LookupOption[];
};

const EMPTY_LOOKUPS: LookupState = {
  users: [],
  projects: [],
};

interface EmployeeReportUserHours {
  user_id: number;
  user_name: string;
  hours: number;
  billable_hours: number;
  non_billable_hours: number;
}

interface EmployeeReportTask {
  task_id: number | null;
  task_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  user_names: string[];
  epic_id?: string | null;
  epic_name?: string | null;
  user_hours?: EmployeeReportUserHours[];
}

interface EmployeeReportSprint {
  sprint_id: number | null;
  sprint_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  tasks: EmployeeReportTask[];
}

interface EmployeeReportMilestone {
  milestone_id: number | null;
  milestone_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  sprints: EmployeeReportSprint[];
}

interface EmployeeReportProject {
  project_id: number;
  project_name: string;
  start_date: string | null;
  end_date: string | null;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  status: string;
  milestones: EmployeeReportMilestone[];
}

interface EmployeeReportResponse {
  projects: EmployeeReportProject[];
}

function numberIds(values: string[]) {
  return values.map((value) => Number(value)).filter((value) => Number.isFinite(value));
}

function buildUserOptions(users: User[]): LookupOption[] {
  return users
    .map((user) => ({
      id: String(user.id),
      label: String(user.full_name || user.name || user.email || user.id),
      detail: user.email ? String(user.email) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function buildProjectOptions(projects: Project[]): LookupOption[] {
  return projects
    .map((project) => ({
      id: String(project.id),
      label: String(project.name || project.code || project.id),
      detail: project.code ? String(project.code) : null,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function SearchableMultiSelect({
  label,
  allLabel,
  options,
  selectedIds,
  onChange,
  placeholder,
}: {
  label: string;
  allLabel: string;
  options: LookupOption[];
  selectedIds: string[];
  onChange: (ids: string[]) => void;
  placeholder: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return undefined;
    const onOutsideClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onOutsideClick);
    return () => document.removeEventListener("mousedown", onOutsideClick);
  }, [open]);

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);
  const filteredOptions = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return options;
    return options.filter((option) =>
      `${option.label} ${option.detail ?? ""}`.toLowerCase().includes(normalized),
    );
  }, [options, query]);

  const triggerText = useMemo(() => {
    if (selectedIds.length === 0) return allLabel;
    if (selectedIds.length === 1) {
      return options.find((option) => option.id === selectedIds[0])?.label ?? "1 selected";
    }
    return `${selectedIds.length} selected`;
  }, [allLabel, options, selectedIds]);

  const toggle = (id: string) => {
    if (selectedSet.has(id)) onChange(selectedIds.filter((selectedId) => selectedId !== id));
    else onChange([...selectedIds, id]);
  };

  return (
    <div ref={ref} className="relative min-w-[220px] flex-1">
      <label className="mb-1.5 block text-xs font-medium text-foreground/60">{label}</label>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="flex h-10 w-full items-center justify-between gap-2 rounded-lg border border-foreground/15 bg-foreground/[0.03] px-3 text-left text-sm text-foreground/80 outline-none transition hover:border-foreground/25 focus:border-blue-500/40"
      >
        <span className="truncate">{triggerText}</span>
        <ChevronDown size={14} className={`shrink-0 text-foreground/40 transition ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div className="absolute left-0 right-0 top-full z-40 mt-2 overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl">
          <div className="border-b border-foreground/10 p-2">
            <div className="relative">
              <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-foreground/35" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={placeholder}
                className="w-full rounded-lg border border-foreground/10 bg-foreground/[0.03] py-1.5 pl-8 pr-8 text-xs text-foreground outline-none placeholder:text-foreground/35 focus:border-blue-500/40"
                autoFocus
              />
              {query ? (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-foreground/35 transition hover:text-foreground/70"
                >
                  <X size={12} />
                </button>
              ) : null}
            </div>
          </div>

          <div className="max-h-64 overflow-y-auto py-1">
            <button
              type="button"
              onClick={() => onChange([])}
              className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs transition hover:bg-foreground/[0.05] ${
                selectedIds.length === 0 ? "text-blue-500" : "text-foreground/70"
              }`}
            >
              {allLabel}
              {selectedIds.length === 0 ? <span className="text-[10px] font-semibold">Active</span> : null}
            </button>

            {filteredOptions.length === 0 ? (
              <p className="px-3 py-5 text-center text-xs text-foreground/40">No matches found.</p>
            ) : (
              filteredOptions.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => toggle(option.id)}
                  className="flex w-full items-center gap-3 px-3 py-2 text-left transition hover:bg-foreground/[0.05]"
                >
                  <input
                    type="checkbox"
                    checked={selectedSet.has(option.id)}
                    readOnly
                    className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-medium text-foreground/80">{option.label}</span>
                    {option.detail ? <span className="block truncate text-[10px] text-foreground/40">{option.detail}</span> : null}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function HierarchyTable({ project, groupBy }: { project: EmployeeReportProject; groupBy: "milestone" | "sprint" | "epic" | "task" | "employee" }) {
  const [expandedKeys, setExpandedKeys] = useState<Record<string, boolean>>({});

  const toggleExpand = (key: string) => {
    setExpandedKeys((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  };

  // 1. Group By Milestone (Milestone -> Sprint -> Task)
  if (groupBy === "milestone") {
    const realMilestones = project.milestones.filter((m) => m.milestone_id !== null);
    const noMilestone = project.milestones.find((m) => m.milestone_id === null);

    const renderTaskRow = (task: EmployeeReportTask, depth: number) => {
      let indentClass = "pl-4";
      if (depth === 1) indentClass = "pl-8";
      if (depth === 2) indentClass = "pl-16";

      return (
        <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
          <td className={`px-4 py-2.5 text-xs ${indentClass}`}>
            <div className="flex items-center gap-2">
              <CheckSquare size={12} className="text-foreground/40" />
              <a
                href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                target="_blank"
                rel="noopener noreferrer"
                className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
              >
                {task.task_name}
              </a>
            </div>
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
            {task.billable_hours.toFixed(2)}
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
            {task.non_billable_hours.toFixed(2)}
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
            {task.total_hours.toFixed(2)}
          </td>
          <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
            {task.user_names.join(", ") || "-"}
          </td>
        </tr>
      );
    };

    const renderSprintRow = (sprint: EmployeeReportSprint, mId: number | null, depth: number) => {
      const sKey = `milestone-${mId}-sprint-${sprint.sprint_id}`;
      const isSExpanded = expandedKeys[sKey];
      const indentClass = depth === 1 ? "pl-8" : "pl-4";

      return (
        <React.Fragment key={sKey}>
          {/* Sprint Row */}
          <tr className="bg-foreground/[0.01] text-foreground/80 font-medium">
            <td className={`px-4 py-3 text-xs ${indentClass}`}>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => toggleExpand(sKey)}
                  className="p-1 rounded hover:bg-foreground/10 transition flex items-center justify-center font-bold"
                >
                  {isSExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                </button>
                <Zap size={13} className="text-purple-500" />
                <span>{sprint.sprint_name}</span>
              </div>
            </td>
            <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
              {sprint.billable_hours.toFixed(2)}
            </td>
            <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500">
              {sprint.non_billable_hours.toFixed(2)}
            </td>
            <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-semibold">
              {sprint.total_hours.toFixed(2)}
            </td>
            <td className="px-4 py-3 text-xs text-foreground/45 italic">
            </td>
          </tr>

          {/* Tasks inside Sprint */}
          {isSExpanded && sprint.tasks.map((task) => renderTaskRow(task, depth + 1))}
        </React.Fragment>
      );
    };

    return (
      <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 border-b border-foreground/10 bg-background">
              <tr>
                <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Name (Milestone / Sprint / Task)
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Non-Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Total Hours
                </th>
                <th className="min-w-[200px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Logged By
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {/* 1. Real Milestones */}
              {realMilestones.map((milestone) => {
                const mKey = `milestone-${milestone.milestone_id}`;
                const isMExpanded = expandedKeys[mKey];

                return (
                  <React.Fragment key={mKey}>
                    <tr className="bg-foreground/[0.03] font-semibold text-foreground/90">
                      <td className="px-4 py-3 text-xs">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => toggleExpand(mKey)}
                            className="p-1 rounded hover:bg-foreground/10 transition flex items-center justify-center font-bold"
                          >
                            {isMExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                          </button>
                          <Milestone size={14} className="text-blue-500" />
                          <span>{milestone.milestone_name}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                        {milestone.billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500">
                        {milestone.non_billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-bold">
                        {milestone.total_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-foreground/45 italic">
                      </td>
                    </tr>

                    {/* Sprints or Tasks inside Milestone */}
                    {isMExpanded && (
                      <>
                        {milestone.sprints.filter(s => s.sprint_id !== null).map((sprint) => renderSprintRow(sprint, milestone.milestone_id, 1))}
                        {milestone.sprints.find(s => s.sprint_id === null)?.tasks.map((task) => renderTaskRow(task, 1))}
                      </>
                    )}
                  </React.Fragment>
                );
              })}

              {/* 2. No Milestone children rendered directly under the Project */}
              {noMilestone && (
                <>
                  {noMilestone.sprints.filter(s => s.sprint_id !== null).map((sprint) => renderSprintRow(sprint, null, 0))}
                  {noMilestone.sprints.find(s => s.sprint_id === null)?.tasks.map((task) => renderTaskRow(task, 0))}
                </>
              )}

              {/* 3. Empty State fallback */}
              {realMilestones.length === 0 && (!noMilestone || noMilestone.sprints.length === 0 || (noMilestone.sprints.length === 1 && noMilestone.sprints[0].tasks.length === 0)) && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-xs text-foreground/40">
                    No logged hours found for this project.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // 2. Group By Sprint (Sprint -> Task)
  if (groupBy === "sprint") {
    const sprintsMap: Record<string, {
      sprint_id: number | null;
      sprint_name: string;
      total_hours: number;
      billable_hours: number;
      non_billable_hours: number;
      tasks: EmployeeReportTask[];
    }> = {};

    project.milestones.forEach((m) => {
      m.sprints.forEach((s) => {
        const key = s.sprint_name;
        if (!sprintsMap[key]) {
          sprintsMap[key] = {
            sprint_id: s.sprint_id,
            sprint_name: s.sprint_name,
            total_hours: 0,
            billable_hours: 0,
            non_billable_hours: 0,
            tasks: [],
          };
        }
        sprintsMap[key].total_hours += s.total_hours;
        sprintsMap[key].billable_hours += s.billable_hours;
        sprintsMap[key].non_billable_hours += s.non_billable_hours;

        s.tasks.forEach((t) => {
          const existingTask = sprintsMap[key].tasks.find((x) => x.task_id === t.task_id);
          if (existingTask) {
            existingTask.total_hours += t.total_hours;
            existingTask.billable_hours += t.billable_hours;
            existingTask.non_billable_hours += t.non_billable_hours;
            existingTask.user_names = [...existingTask.user_names];
            t.user_names.forEach((u) => {
              if (!existingTask.user_names.includes(u)) {
                existingTask.user_names.push(u);
              }
            });
          } else {
            sprintsMap[key].tasks.push({ ...t, user_names: [...t.user_names] });
          }
        });
      });
    });

    const sprintsList = Object.values(sprintsMap).sort((a, b) =>
      a.sprint_name === "No Sprint" ? 1 : b.sprint_name === "No Sprint" ? -1 : a.sprint_name.localeCompare(b.sprint_name)
    );

    const realSprints = sprintsList.filter((s) => s.sprint_id !== null);
    const noSprint = sprintsList.find((s) => s.sprint_id === null);

    return (
      <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 border-b border-foreground/10 bg-background">
              <tr>
                <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Name (Sprint / Task)
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Non-Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Total Hours
                </th>
                <th className="min-w-[200px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Logged By
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {/* 1. Real Sprints */}
              {realSprints.map((sprint) => {
                const sKey = `sprint-only-${sprint.sprint_id}-${sprint.sprint_name}`;
                const isSExpanded = expandedKeys[sKey];

                return (
                  <React.Fragment key={sKey}>
                    <tr className="bg-foreground/[0.03] font-semibold text-foreground/90">
                      <td className="px-4 py-3 text-xs">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => toggleExpand(sKey)}
                            className="p-1 rounded hover:bg-foreground/10 transition flex items-center justify-center font-bold"
                          >
                            {isSExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                          </button>
                          <Zap size={14} className="text-purple-500" />
                          <span>{sprint.sprint_name}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                        {sprint.billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500">
                        {sprint.non_billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-semibold">
                        {sprint.total_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-foreground/45 italic">
                      </td>
                    </tr>

                    {isSExpanded &&
                      sprint.tasks.map((task) => (
                        <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                          <td className="px-4 py-2.5 text-xs pl-12">
                            <div className="flex items-center gap-2">
                              <CheckSquare size={12} className="text-foreground/40" />
                              <a
                                href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                              >
                                {task.task_name}
                              </a>
                            </div>
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                            {task.billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
                            {task.non_billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                            {task.total_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
                            {task.user_names.join(", ") || "-"}
                          </td>
                        </tr>
                      ))}
                  </React.Fragment>
                );
              })}

              {/* 2. Tasks with No Sprint */}
              {noSprint && noSprint.tasks.map((task) => (
                <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                  <td className="px-4 py-2.5 text-xs pl-4">
                    <div className="flex items-center gap-2">
                      <CheckSquare size={12} className="text-foreground/40" />
                      <a
                        href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                      >
                        {task.task_name}
                      </a>
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                    {task.billable_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
                    {task.non_billable_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                    {task.total_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
                    {task.user_names.join(", ") || "-"}
                  </td>
                </tr>
              ))}

              {/* 3. Empty Fallback */}
              {realSprints.length === 0 && (!noSprint || noSprint.tasks.length === 0) && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-xs text-foreground/40">
                    No logged hours found for this project.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // 4. Group By Epic (Epic -> Task)
  if (groupBy === "epic") {
    const epicsMap: Record<string, {
      epic_id: string | null;
      epic_name: string;
      total_hours: number;
      billable_hours: number;
      non_billable_hours: number;
      tasks: EmployeeReportTask[];
    }> = {};

    project.milestones.forEach((m) => {
      m.sprints.forEach((s) => {
        s.tasks.forEach((t) => {
          const key = t.epic_name || "No Epic";
          if (!epicsMap[key]) {
            epicsMap[key] = {
              epic_id: t.epic_id || null,
              epic_name: key,
              total_hours: 0,
              billable_hours: 0,
              non_billable_hours: 0,
              tasks: [],
            };
          }
          epicsMap[key].total_hours += t.total_hours;
          epicsMap[key].billable_hours += t.billable_hours;
          epicsMap[key].non_billable_hours += t.non_billable_hours;

          const existingTask = epicsMap[key].tasks.find((x) => x.task_id === t.task_id);
          if (existingTask) {
            existingTask.total_hours += t.total_hours;
            existingTask.billable_hours += t.billable_hours;
            existingTask.non_billable_hours += t.non_billable_hours;
            existingTask.user_names = [...existingTask.user_names];
            t.user_names.forEach((u) => {
              if (!existingTask.user_names.includes(u)) {
                existingTask.user_names.push(u);
              }
            });
          } else {
            epicsMap[key].tasks.push({ ...t, user_names: [...t.user_names] });
          }
        });
      });
    });

    const epicsList = Object.values(epicsMap).sort((a, b) =>
      a.epic_name === "No Epic" ? 1 : b.epic_name === "No Epic" ? -1 : a.epic_name.localeCompare(b.epic_name)
    );

    const realEpics = epicsList.filter((e) => e.epic_id !== null);
    const noEpic = epicsList.find((e) => e.epic_id === null);

    return (
      <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 border-b border-foreground/10 bg-background">
              <tr>
                <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Name (Epic / Task)
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Non-Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Total Hours
                </th>
                <th className="min-w-[200px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Logged By
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {/* 1. Real Epics */}
              {realEpics.map((epic) => {
                const eKey = `epic-only-${epic.epic_id}-${epic.epic_name}`;
                const isEExpanded = expandedKeys[eKey];

                return (
                  <React.Fragment key={eKey}>
                    <tr className="bg-foreground/[0.03] font-semibold text-foreground/90">
                      <td className="px-4 py-3 text-xs">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => toggleExpand(eKey)}
                            className="p-1 rounded hover:bg-foreground/10 transition flex items-center justify-center font-bold"
                          >
                            {isEExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                          </button>
                          <Zap size={14} className="text-orange-500" />
                          <span>{epic.epic_name}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                        {epic.billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500">
                        {epic.non_billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-bold">
                        {epic.total_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-xs text-foreground/45 italic">
                      </td>
                    </tr>

                    {isEExpanded &&
                      epic.tasks.map((task) => (
                        <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                          <td className="px-4 py-2.5 text-xs pl-12">
                            <div className="flex items-center gap-2">
                              <CheckSquare size={12} className="text-foreground/40" />
                              <a
                                href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                              >
                                {task.task_name}
                              </a>
                            </div>
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                            {task.billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
                            {task.non_billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                            {task.total_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
                            {task.user_names.join(", ") || "-"}
                          </td>
                        </tr>
                      ))}
                  </React.Fragment>
                );
              })}

              {/* 2. Tasks with No Epic */}
              {noEpic && noEpic.tasks.map((task) => (
                <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                  <td className="px-4 py-2.5 text-xs pl-4">
                    <div className="flex items-center gap-2">
                      <CheckSquare size={12} className="text-foreground/40" />
                      <a
                        href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                      >
                        {task.task_name}
                      </a>
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                    {task.billable_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
                    {task.non_billable_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                    {task.total_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
                    {task.user_names.join(", ") || "-"}
                  </td>
                </tr>
              ))}

              {/* 3. Empty Fallback */}
              {realEpics.length === 0 && (!noEpic || noEpic.tasks.length === 0) && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-xs text-foreground/40">
                    No logged hours found for this project.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // 3. Group By Task (Flat Task List)
  const tasksMap: Record<string, EmployeeReportTask> = {};
  project.milestones.forEach((m) => {
    m.sprints.forEach((s) => {
      s.tasks.forEach((t) => {
        const key = t.task_name;
        if (!tasksMap[key]) {
          tasksMap[key] = {
            task_id: t.task_id,
            task_name: t.task_name,
            total_hours: 0,
            billable_hours: 0,
            non_billable_hours: 0,
            user_names: [],
          };
        }
        tasksMap[key].total_hours += t.total_hours;
        tasksMap[key].billable_hours += t.billable_hours;
        tasksMap[key].non_billable_hours += t.non_billable_hours;
        t.user_names.forEach((u) => {
          if (!tasksMap[key].user_names.includes(u)) {
            tasksMap[key].user_names.push(u);
          }
        });
      });
    });
  });

  const tasksList = Object.values(tasksMap).sort((a, b) =>
    a.task_name === "Unassigned task" ? 1 : b.task_name === "Unassigned task" ? -1 : a.task_name.localeCompare(b.task_name)
  );

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 border-b border-foreground/10 bg-background">
            <tr>
              <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Task Name
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Billable Hours
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Non-Billable Hours
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Total Hours
              </th>
              <th className="min-w-[200px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Logged By
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {tasksList.map((task) => (
              <tr key={`task-only-${task.task_id}-${task.task_name}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                <td className="px-4 py-3 text-xs">
                  <div className="flex items-center gap-2">
                    <CheckSquare size={13} className="text-blue-500" />
                    <a
                      href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                    >
                      {task.task_name}
                    </a>
                  </div>
                </td>
                <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500/80">
                  {task.billable_hours.toFixed(2)}
                </td>
                <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500/80">
                  {task.non_billable_hours.toFixed(2)}
                </td>
                <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/60">
                  {task.total_hours.toFixed(2)}
                </td>
                <td className="px-4 py-3 text-xs text-foreground/65 max-w-[200px] truncate">
                  {task.user_names.join(", ") || "-"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

interface EmployeeProjectTask {
  task_id: number | null;
  task_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  epic_id?: string | null;
  epic_name?: string | null;
}

interface EmployeeProject {
  project_id: number;
  project_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  tasks: EmployeeProjectTask[];
}

interface EmployeeGroup {
  user_id: number;
  user_name: string;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  projects: EmployeeProject[];
}

function EmployeeTable({ employee }: { employee: EmployeeGroup }) {
  const [expandedKeys, setExpandedKeys] = useState<Record<string, boolean>>({});

  const toggleExpand = (key: string) => {
    setExpandedKeys((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  };

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 border-b border-foreground/10 bg-background">
            <tr>
              <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Name (Project / Task)
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Billable Hours
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Non-Billable Hours
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Total Hours
              </th>
              <th className="min-w-[200px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Epic
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {employee.projects.map((project) => {
              const pKey = `project-${project.project_id}`;
              const isPExpanded = expandedKeys[pKey];

              return (
                <React.Fragment key={pKey}>
                  {/* Project Row */}
                  <tr className="bg-foreground/[0.03] font-semibold text-foreground/90">
                    <td className="px-4 py-3 text-xs">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => toggleExpand(pKey)}
                          className="p-1 rounded hover:bg-foreground/10 transition flex items-center justify-center"
                        >
                          {isPExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                        </button>
                        <FolderKanban size={14} className="text-blue-500" />
                        <span>{project.project_name}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                      {project.billable_hours.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-xs text-right tabular-nums text-orange-500">
                      {project.non_billable_hours.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-bold">
                      {project.total_hours.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-xs text-foreground/45 italic">
                    </td>
                  </tr>

                  {/* Tasks inside Project */}
                  {isPExpanded &&
                    project.tasks.map((task) => (
                      <tr key={`task-${task.task_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                        <td className="px-4 py-2.5 text-xs pl-12">
                          <div className="flex items-center gap-2">
                            <CheckSquare size={12} className="text-foreground/40" />
                            <a
                              href={`/tasks?project_id=${project.project_id}&task=${task.task_id}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="hover:underline text-blue-500/90 font-medium transition cursor-pointer"
                            >
                              {task.task_name}
                            </a>
                          </div>
                        </td>
                        <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                          {task.billable_hours.toFixed(2)}
                        </td>
                        <td className="px-4 py-2.5 text-xs text-right tabular-nums text-orange-500/80">
                          {task.non_billable_hours.toFixed(2)}
                        </td>
                        <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                          {task.total_hours.toFixed(2)}
                        </td>
                        <td className="px-4 py-2.5 text-xs text-foreground/65 max-w-[200px] truncate">
                          {task.epic_name || "-"}
                        </td>
                      </tr>
                    ))}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function EmployeeReportPageContent() {
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>([]);
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [groupBy, setGroupBy] = useState<"milestone" | "sprint" | "epic" | "task" | "employee">("milestone");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<EmployeeReportResponse | null>(null);
  const [exportingId, setExportingId] = useState<string | number | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);

    Promise.allSettled([
      getUsers({ limit: 500, sort_by: "name", sort_order: "asc" }),
      getProjects({ limit: 500 }),
    ])
      .then((results) => {
        if (cancelled) return;
        const [usersResult, projectsResult] = results;

        setLookups({
          users: usersResult.status === "fulfilled" ? buildUserOptions(usersResult.value) : [],
          projects: projectsResult.status === "fulfilled" ? buildProjectOptions(projectsResult.value) : [],
        });
      })
      .catch(() => {
        if (!cancelled) setError("Failed to load filters.");
      })
      .finally(() => {
        if (!cancelled) setLookupsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const runSearch = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const response = await apiPost<EmployeeReportResponse>("/api/reports/employee-report/search", {
        start_date: startDate || null,
        end_date: endDate || null,
        user_ids: numberIds(selectedUserIds),
        project_ids: numberIds(selectedProjectIds),
      });
      setReport(response);
    } catch (err) {
      setReport(null);
      setError(err instanceof Error ? err.message : "Failed to load report.");
    } finally {
      setLoading(false);
    }
  }, [endDate, selectedProjectIds, selectedUserIds, startDate]);

  useEffect(() => subscribeToMetricChanges(() => {
    if (report) void runSearch();
  }), [report, runSearch]);

  const employeesList = useMemo(() => {
    if (!report || groupBy !== "employee") return [];

    const empMap: Record<number, EmployeeGroup> = {};

    report.projects.forEach((project) => {
      project.milestones.forEach((milestone) => {
        milestone.sprints.forEach((sprint) => {
          sprint.tasks.forEach((task) => {
            const userHours = task.user_hours || [];
            userHours.forEach((uh) => {
              const uId = uh.user_id;
              const uName = uh.user_name || `User ${uId}`;
              
              if (!empMap[uId]) {
                empMap[uId] = {
                  user_id: uId,
                  user_name: uName,
                  total_hours: 0,
                  billable_hours: 0,
                  non_billable_hours: 0,
                  projects: [],
                };
              }

              const emp = empMap[uId];
              emp.total_hours += uh.hours;
              emp.billable_hours += uh.billable_hours;
              emp.non_billable_hours += uh.non_billable_hours;

              let empProj = emp.projects.find((p) => p.project_id === project.project_id);
              if (!empProj) {
                empProj = {
                  project_id: project.project_id,
                  project_name: project.project_name,
                  total_hours: 0,
                  billable_hours: 0,
                  non_billable_hours: 0,
                  tasks: [],
                };
                emp.projects.push(empProj);
              }

              empProj.total_hours += uh.hours;
              empProj.billable_hours += uh.billable_hours;
              empProj.non_billable_hours += uh.non_billable_hours;

              const empTask = empProj.tasks.find((t) => t.task_id === task.task_id);
              if (empTask) {
                empTask.total_hours += uh.hours;
                empTask.billable_hours += uh.billable_hours;
                empTask.non_billable_hours += uh.non_billable_hours;
              } else {
                empProj.tasks.push({
                  task_id: task.task_id,
                  task_name: task.task_name,
                  total_hours: uh.hours,
                  billable_hours: uh.billable_hours,
                  non_billable_hours: uh.non_billable_hours,
                  epic_id: task.epic_id,
                  epic_name: task.epic_name,
                });
              }
            });
          });
        });
      });
    });

    return Object.values(empMap)
      .map((emp) => {
        emp.projects.sort((a, b) => a.project_name.localeCompare(b.project_name));
        emp.projects.forEach((proj) => {
          proj.tasks.sort((a, b) => {
            if (a.task_name === "Unassigned task") return 1;
            if (b.task_name === "Unassigned task") return -1;
            return a.task_name.localeCompare(b.task_name);
          });
        });
        return emp;
      })
      .sort((a, b) => a.user_name.localeCompare(b.user_name));
  }, [report, groupBy]);

  const handleExport = useCallback(async (overrides?: { project_ids?: number[]; user_ids?: number[] }, targetId?: string | number) => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }

    if (targetId !== undefined) {
      setExportingId(targetId);
    }
    setError(null);
    try {
      const blob = await apiPost<Blob>("/api/reports/employee-report/export", {
        start_date: startDate || null,
        end_date: endDate || null,
        user_ids: overrides?.user_ids !== undefined ? overrides.user_ids : numberIds(selectedUserIds),
        project_ids: overrides?.project_ids !== undefined ? overrides.project_ids : numberIds(selectedProjectIds),
      }, { responseType: "blob" });

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      
      let filename = `employee-report_${new Date().toISOString().split('T')[0]}.xlsx`;
      if (overrides?.project_ids && overrides.project_ids.length === 1 && report) {
        const projName = report.projects.find(p => p.project_id === overrides.project_ids?.[0])?.project_name || `project-${overrides.project_ids[0]}`;
        const sanitizedProjName = projName.replace(/[^a-z0-9]/gi, '_').toLowerCase();
        filename = `project-report_${sanitizedProjName}_${new Date().toISOString().split('T')[0]}.xlsx`;
      } else if (overrides?.user_ids && overrides.user_ids.length === 1 && report) {
        const empName = employeesList.find(e => e.user_id === overrides.user_ids?.[0])?.user_name || `employee-${overrides.user_ids[0]}`;
        const sanitizedEmpName = empName.replace(/[^a-z0-9]/gi, '_').toLowerCase();
        filename = `employee-report_${sanitizedEmpName}_${new Date().toISOString().split('T')[0]}.xlsx`;
      }

      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export report.");
    } finally {
      if (targetId !== undefined) {
        setExportingId(null);
      }
    }
  }, [endDate, selectedProjectIds, selectedUserIds, startDate, report, employeesList]);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6 pb-8">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold text-foreground">Employee Reports</h1>
        <p className="mt-1 text-sm text-foreground/55">
          Detailed project time and log hierarchy grouped by milestone, sprint, and task.
        </p>
      </div>

      {/* Filter Bar */}
      <section className="rounded-lg border border-foreground/10 bg-foreground/[0.02] p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/45">
          <SlidersHorizontal size={13} />
          Filters
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3 xl:grid-cols-6">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground/60">Start Date (Optional)</label>
            <input
              type="date"
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
              className="h-10 w-full rounded-lg border border-foreground/15 bg-foreground/[0.03] px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground/60">End Date (Optional)</label>
            <input
              type="date"
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
              className="h-10 w-full rounded-lg border border-foreground/15 bg-foreground/[0.03] px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
            />
          </div>
          <SearchableMultiSelect
            label="Employees"
            allLabel={lookupsLoading ? "Loading employees..." : "All Employees"}
            options={lookups.users}
            selectedIds={selectedUserIds}
            onChange={setSelectedUserIds}
            placeholder="Search employees..."
          />
          <SearchableMultiSelect
            label="Projects"
            allLabel={lookupsLoading ? "Loading projects..." : "All Projects"}
            options={lookups.projects}
            selectedIds={selectedProjectIds}
            onChange={setSelectedProjectIds}
            placeholder="Search projects..."
          />
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground/60">Group By</label>
            <select
              value={groupBy}
              onChange={(event) => setGroupBy(event.target.value as "milestone" | "sprint" | "epic" | "task" | "employee")}
              className="h-10 w-full rounded-lg border border-foreground/15 bg-foreground/[0.03] px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
            >
              <option value="milestone">Milestone</option>
              <option value="sprint">Sprint</option>
              <option value="epic">Epic</option>
              <option value="task">Task</option>
              <option value="employee">Employee</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => void runSearch()}
              disabled={loading || exportingId !== null}
              className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
            >
              {loading ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
              Search
            </button>
          </div>
        </div>
      </section>

      {/* Error */}
      {error && (
        <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      )}

      {/* Report Results */}
      {loading ? (
        <div className="flex items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20">
          <Loader2 size={28} className="animate-spin text-blue-400" />
        </div>
      ) : report && report.projects.length > 0 ? (
        groupBy === "employee" ? (
          <div className="space-y-8 animate-in fade-in duration-200">
            {employeesList.length > 0 ? (
              employeesList.map((employee) => (
                <div key={employee.user_id} className="space-y-4 rounded-xl border border-foreground/10 p-5 bg-background shadow-sm">
                  {/* Employee Card Header */}
                  <div className="flex flex-wrap items-center justify-between gap-4 border-b border-foreground/10 pb-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <UserIcon className="text-blue-500" size={20} />
                        <h2 className="text-lg font-bold text-foreground">{employee.user_name}</h2>
                      </div>
                      <div className="mt-1 flex items-center gap-1.5 text-xs text-foreground/45">
                        <span>Projects: {employee.projects.length}</span>
                      </div>
                    </div>
                    {/* Stats & Actions */}
                    <div className="flex flex-wrap items-center gap-3">
                      <div className="rounded-lg bg-foreground/[0.03] px-3 py-1.5 text-center">
                        <span className="block text-[10px] uppercase font-semibold text-foreground/40">Total Hours</span>
                        <span className="text-sm font-bold tabular-nums text-foreground/80">{employee.total_hours.toFixed(2)}</span>
                      </div>
                      <div className="rounded-lg bg-green-500/5 border border-green-500/10 px-3 py-1.5 text-center">
                        <span className="block text-[10px] uppercase font-semibold text-green-500/60">Billable</span>
                        <span className="text-sm font-bold tabular-nums text-green-500">{employee.billable_hours.toFixed(2)}</span>
                      </div>
                      <div className="rounded-lg bg-orange-500/5 border border-orange-500/10 px-3 py-1.5 text-center">
                        <span className="block text-[10px] uppercase font-semibold text-orange-500/60">Non-Billable</span>
                        <span className="text-sm font-bold tabular-nums text-orange-500">{employee.non_billable_hours.toFixed(2)}</span>
                      </div>
                      <button
                        type="button"
                        disabled={exportingId !== null}
                        onClick={() => void handleExport({ user_ids: [employee.user_id] }, `employee-${employee.user_id}`)}
                        className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-foreground/15 bg-background px-3 text-xs font-semibold text-foreground/80 transition hover:bg-foreground/[0.03] disabled:opacity-50"
                      >
                        {exportingId === `employee-${employee.user_id}` ? (
                          <Loader2 size={13} className="animate-spin text-blue-500" />
                        ) : (
                          <Download size={13} />
                        )}
                        Export
                      </button>
                    </div>
                  </div>

                  {/* Employee Table */}
                  <EmployeeTable employee={employee} />
                </div>
              ))
            ) : (
              <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20 text-center">
                <UserIcon size={44} className="mb-3 text-foreground/20" />
                <p className="text-sm font-semibold text-foreground/65">No hours logged by employees</p>
                <p className="mt-1 max-w-md text-xs text-foreground/40">
                  No time logs found matching the filters.
                </p>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-8 animate-in fade-in duration-200">
            {report.projects.map((project) => (
              <div key={project.project_id} className="space-y-4 rounded-xl border border-foreground/10 p-5 bg-background shadow-sm">
                {/* Project Card Header */}
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-foreground/10 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <FolderKanban className="text-blue-500" size={20} />
                      <h2 className="text-lg font-bold text-foreground">{project.project_name}</h2>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-foreground/45">
                      {project.start_date && (
                        <div className="flex items-center gap-1.5">
                          <CalendarDays size={12} />
                          <span>Start Date: {project.start_date}</span>
                        </div>
                      )}
                      {project.end_date && (
                        <div className="flex items-center gap-1.5">
                          <CalendarDays size={12} />
                          <span>End Date: {project.end_date}</span>
                        </div>
                      )}
                    </div>
                  </div>
                  {/* Stats & Actions */}
                  <div className="flex flex-wrap items-center gap-3">
                    {/* Project Status */}
                    <div className={`rounded-lg px-3 py-1.5 text-center border ${
                      project.status === "Late"
                        ? "bg-red-500/5 border-red-500/10 text-red-500"
                        : project.status === "At Risk"
                          ? "bg-orange-500/5 border-orange-500/10 text-orange-500"
                          : "bg-green-500/5 border-green-500/10 text-green-500"
                    }`}>
                      <span className={`block text-[10px] uppercase font-semibold ${
                        project.status === "Late"
                          ? "text-red-500/60"
                          : project.status === "At Risk"
                            ? "text-orange-500/60"
                            : "text-green-500/60"
                      }`}>Project Status</span>
                      <span className="text-sm font-bold">{project.status}</span>
                    </div>

                    {/* Task Completion % */}
                    {project.total_tasks > 0 && (
                      <div className="rounded-lg bg-blue-500/5 border border-blue-500/10 px-3 py-1.5 text-center">
                        <span className="block text-[10px] uppercase font-semibold text-blue-500/60">Task Completion</span>
                        <span className="text-sm font-bold tabular-nums text-blue-500">
                          {Math.round((project.completed_tasks / project.total_tasks) * 100)}% ({project.completed_tasks}/{project.total_tasks})
                        </span>
                      </div>
                    )}

                    <div className="rounded-lg bg-foreground/[0.03] px-3 py-1.5 text-center">
                      <span className="block text-[10px] uppercase font-semibold text-foreground/40">Total Hours</span>
                      <span className="text-sm font-bold tabular-nums text-foreground/80">{project.total_hours.toFixed(2)}</span>
                    </div>
                    <div className="rounded-lg bg-green-500/5 border border-green-500/10 px-3 py-1.5 text-center">
                      <span className="block text-[10px] uppercase font-semibold text-green-500/60">Billable</span>
                      <span className="text-sm font-bold tabular-nums text-green-500">{project.billable_hours.toFixed(2)}</span>
                    </div>
                    <div className="rounded-lg bg-orange-500/5 border border-orange-500/10 px-3 py-1.5 text-center">
                      <span className="block text-[10px] uppercase font-semibold text-orange-500/60">Non-Billable</span>
                      <span className="text-sm font-bold tabular-nums text-orange-500">{project.non_billable_hours.toFixed(2)}</span>
                    </div>
                    <button
                      type="button"
                      disabled={exportingId !== null}
                      onClick={() => void handleExport({ project_ids: [project.project_id] }, `project-${project.project_id}`)}
                      className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-foreground/15 bg-background px-3 text-xs font-semibold text-foreground/80 transition hover:bg-foreground/[0.03] disabled:opacity-50"
                    >
                      {exportingId === `project-${project.project_id}` ? (
                        <Loader2 size={13} className="animate-spin text-blue-500" />
                      ) : (
                        <Download size={13} />
                      )}
                      Export
                    </button>
                  </div>
                </div>

                {/* Hierarchy Table */}
                <HierarchyTable project={project} groupBy={groupBy} />
              </div>
            ))}
          </div>
        )
      ) : report ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20 text-center">
          <FolderKanban size={44} className="mb-3 text-foreground/20" />
          <p className="text-sm font-semibold text-foreground/65">No projects found</p>
          <p className="mt-1 max-w-md text-xs text-foreground/40">
            Try choosing a different project or relaxing the filters.
          </p>
        </div>
      ) : (
        <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20 text-center">
          <CalendarDays size={44} className="mb-3 text-foreground/20" />
          <p className="text-sm font-semibold text-foreground/65">Choose filters and click search</p>
          <p className="mt-1 max-w-md text-xs text-foreground/40">
            Your custom hierarchy report will appear here with milestones, sprints, and tasks logged hours.
          </p>
        </div>
      )}
    </div>
  );
}

export default function EmployeeReportPage() {
  return (
    <Suspense fallback={null}>
      <EmployeeReportPageContent />
    </Suspense>
  );
}
