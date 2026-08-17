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
  Layers,
  CalendarDays,
  Download,
  TrendingUp,
  Activity,
  Gauge,
  Ban,
  Clock,
  Sparkles
} from "lucide-react";
import { apiPost } from "@/services/api";
import { getProjects } from "@/services/projects";
import type { Project } from "@/types/api";
import { subscribeToMetricChanges } from "@/services/metricRevision";

type LookupOption = {
  id: string;
  label: string;
  detail?: string | null;
};

type LookupState = {
  projects: LookupOption[];
};

const EMPTY_LOOKUPS: LookupState = {
  projects: [],
};

interface ProjectReportEpic {
  epic_id: string | null;
  epic_name: string;
  priority: string;
  status: string;
  start_date: string | null;
  target_date: string | null;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  progress_percent: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
}

interface ProjectReportSprint {
  sprint_id: number | null;
  sprint_name: string;
  start_date: string | null;
  end_date: string | null;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  progress_percent: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  epics: ProjectReportEpic[];
}

interface ProjectReportMilestone {
  milestone_id: number | null;
  milestone_name: string;
  start_date: string | null;
  due_date: string | null;
  total_hours: number;
  billable_hours: number;
  non_billable_hours: number;
  progress_percent: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  sprints: ProjectReportSprint[];
}

interface ProjectReportProject {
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
  progress_percent: number;
  budget_hours: number;
  remaining_hours: number;
  avg_weekly_velocity: number;
  estimated_completion_date: string | null;
  planned_task_hours: number;
  estimate_variance_hours: number;
  estimate_variance_percent: number | null;
  forecast_variance_days: number | null;
  delayed_milestones: number;
  blocked_tasks: number;
  dependency_blocked_tasks: number;
  stale_open_tasks: number;
  unassigned_open_tasks: number;
  unestimated_open_tasks: number;
  open_tasks_without_milestone: number;
  open_tasks_without_sprint: number;
  open_tasks_without_epic: number;
  open_tasks_count: number;
  remaining_estimated_open_hours: number;
  due_next_7_days: number;
  total_milestones_count: number;
  completed_milestones_count: number;
  active_open_assignees: number;
  tasks_completed_last_7_days: number;
  avg_cycle_time_days: number | null;
  health: string;
  milestones: ProjectReportMilestone[];
}

interface ProjectReportResponse {
  projects: ProjectReportProject[];
}

function formatSignedNumber(value: number, digits = 1) {
  if (!Number.isFinite(value)) return "0";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}${Math.abs(value).toFixed(digits)}`;
}

function formatSignedHours(value: number) {
  return `${formatSignedNumber(value, 1)}h`;
}

function formatSignedPercent(value: number | null) {
  if (value === null || !Number.isFinite(value)) return "n/a";
  return `${formatSignedNumber(value, 1)}%`;
}

function formatScheduleVarianceLabel(days: number | null) {
  if (days === null) return "Target date unavailable";
  if (days > 0) return `Late by ${days} day${days === 1 ? "" : "s"}`;
  if (days < 0) {
    const aheadDays = Math.abs(days);
    return `Ahead by ${aheadDays} day${aheadDays === 1 ? "" : "s"}`;
  }
  return "On target date";
}

function formatCountLabel(value: number, singular: string, plural: string) {
  return `${value} ${value === 1 ? singular : plural}`;
}

function numberIds(values: string[]) {
  return values.map((value) => Number(value)).filter((value) => Number.isFinite(value));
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

function ProjectHierarchyTable({ project, groupBy }: { project: ProjectReportProject; groupBy: "milestone" | "sprint" | "epic" }) {
  const [expandedKeys, setExpandedKeys] = useState<Record<string, boolean>>({});

  const toggleExpand = (key: string) => {
    setExpandedKeys((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  };

  // 1. Group By Milestone Hierarchy (Milestone -> Sprint -> Epic)
  if (groupBy === "milestone") {
    const realMilestones = project.milestones.filter((m) => m.milestone_id !== null);
    const noMilestone = project.milestones.find((m) => m.milestone_id === null);

    const renderEpicRow = (epic: ProjectReportEpic, depth: number) => {
      if (epic.epic_id === null) return null;

      let indentClass = "pl-4";
      if (depth === 1) indentClass = "pl-8";
      if (depth === 2) indentClass = "pl-16";

      return (
        <tr key={`epic-${epic.epic_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
          <td className={`px-4 py-2.5 text-xs ${indentClass}`}>
            <div className="flex items-center gap-2">
              <Layers size={12} className="text-foreground/45 text-orange-500" />
              <span className="font-medium">{epic.epic_name}</span>
              {epic.priority && (
                <span className={`text-[9px] px-1.5 py-0.5 rounded border leading-none ${
                  epic.priority === "high" 
                    ? "bg-red-500/5 border-red-500/10 text-red-500" 
                    : epic.priority === "low"
                      ? "bg-foreground/5 border-foreground/10 text-foreground/60"
                      : "bg-orange-500/5 border-orange-500/10 text-orange-500"
                }`}>
                  {epic.priority}
                </span>
              )}
            </div>
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/55">
            {epic.total_tasks > 0 ? (
              `${Math.round(epic.progress_percent)}% (${epic.completed_tasks}/${epic.total_tasks})`
            ) : (
              "-"
            )}
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
            {epic.billable_hours.toFixed(2)}
          </td>
          <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
            {epic.total_hours.toFixed(2)}
          </td>
        </tr>
      );
    };

    const renderSprintRow = (sprint: ProjectReportSprint, mId: number | null, depth: number) => {
      if (sprint.sprint_id === null) return null;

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
            <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/60">
              {sprint.total_tasks > 0 ? (
                `${Math.round(sprint.progress_percent)}% (${sprint.completed_tasks}/${sprint.total_tasks})`
              ) : (
                "-"
              )}
            </td>
            <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500/90">
              {sprint.billable_hours.toFixed(2)}
            </td>
            <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-semibold">
              {sprint.total_hours.toFixed(2)}
            </td>
          </tr>

          {/* Epics inside Sprint */}
          {isSExpanded && sprint.epics.map((epic) => renderEpicRow(epic, depth + 1))}
        </React.Fragment>
      );
    };

    const hasRealMilestones = realMilestones.length > 0;
    const hasRealSprintsInNoMilestone = noMilestone ? noMilestone.sprints.some(s => s.sprint_id !== null) : false;
    const hasRealEpicsInNoMilestone = noMilestone ? noMilestone.sprints.some(s => s.epics.some(e => e.epic_id !== null)) : false;

    const isEmpty = !hasRealMilestones && !hasRealSprintsInNoMilestone && !hasRealEpicsInNoMilestone;

    return (
      <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 border-b border-foreground/10 bg-background">
              <tr>
                <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Name (Milestone / Sprint / Epic)
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Progress
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Total Hours
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {isEmpty ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-xs text-foreground/40">
                    No milestones, sprints, or epics found for this project.
                  </td>
                </tr>
              ) : (
                <>
                  {/* 1. Real Milestones */}
                  {realMilestones.map((milestone) => {
                    const mKey = `milestone-${milestone.milestone_id}`;
                    const isMExpanded = expandedKeys[mKey];

                    return (
                      <React.Fragment key={mKey}>
                        {/* Milestone Row */}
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
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/70 font-semibold">
                            {milestone.total_tasks > 0 ? (
                              `${Math.round(milestone.progress_percent)}% (${milestone.completed_tasks}/${milestone.total_tasks})`
                            ) : (
                              "-"
                            )}
                          </td>
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                            {milestone.billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-bold">
                            {milestone.total_hours.toFixed(2)}
                          </td>
                        </tr>

                        {/* Sprints or Epics inside Milestone */}
                        {isMExpanded && (
                          <>
                            {milestone.sprints.filter((s) => s.sprint_id !== null).map((sprint) => renderSprintRow(sprint, milestone.milestone_id, 1))}
                            {milestone.sprints.find((s) => s.sprint_id === null)?.epics.map((epic) => renderEpicRow(epic, 1))}
                          </>
                        )}
                      </React.Fragment>
                    );
                  })}

                  {/* 2. No Milestone children rendered directly under the Project */}
                  {noMilestone && (
                    <>
                      {noMilestone.sprints.filter((s) => s.sprint_id !== null).map((sprint) => renderSprintRow(sprint, null, 0))}
                      {noMilestone.sprints.find((s) => s.sprint_id === null)?.epics.map((epic) => renderEpicRow(epic, 0))}
                    </>
                  )}
                </>
              )}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // 2. Group By Sprint Hierarchy (Sprint -> Epic)
  if (groupBy === "sprint") {
    const sprintsMap: Record<string, ProjectReportSprint> = {};

    project.milestones.forEach((m) => {
      m.sprints.forEach((s) => {
        const key = s.sprint_name;
        if (!sprintsMap[key]) {
          sprintsMap[key] = {
            sprint_id: s.sprint_id,
            sprint_name: s.sprint_name,
            start_date: s.start_date,
            end_date: s.end_date,
            total_hours: 0,
            billable_hours: 0,
            non_billable_hours: 0,
            progress_percent: 0,
            total_tasks: 0,
            completed_tasks: 0,
            overdue_tasks: 0,
            epics: [],
          };
        }
        sprintsMap[key].total_hours += s.total_hours;
        sprintsMap[key].billable_hours += s.billable_hours;
        sprintsMap[key].non_billable_hours += s.non_billable_hours;
        sprintsMap[key].total_tasks += s.total_tasks;
        sprintsMap[key].completed_tasks += s.completed_tasks;
        sprintsMap[key].overdue_tasks += s.overdue_tasks;

        s.epics.forEach((e) => {
          const existingEpic = sprintsMap[key].epics.find((x) => x.epic_id === e.epic_id);
          if (existingEpic) {
            existingEpic.total_hours += e.total_hours;
            existingEpic.billable_hours += e.billable_hours;
            existingEpic.non_billable_hours += e.non_billable_hours;
            existingEpic.total_tasks += e.total_tasks;
            existingEpic.completed_tasks += e.completed_tasks;
            existingEpic.overdue_tasks += e.overdue_tasks;
          } else {
            sprintsMap[key].epics.push({ ...e });
          }
        });
      });
    });

    const sprintsList = Object.values(sprintsMap).map(s => {
      s.progress_percent = s.total_tasks > 0 ? (s.completed_tasks / s.total_tasks) * 100 : 0;
      s.epics.forEach(e => {
        e.progress_percent = e.total_tasks > 0 ? (e.completed_tasks / e.total_tasks) * 100 : 0;
      });
      s.epics.sort((a, b) => a.epic_name === "No Epic" ? 1 : b.epic_name === "No Epic" ? -1 : a.epic_name.localeCompare(b.epic_name));
      return s;
    }).sort((a, b) =>
      a.sprint_name === "No Sprint" ? 1 : b.sprint_name === "No Sprint" ? -1 : a.sprint_name.localeCompare(b.sprint_name)
    );

    const realSprints = sprintsList.filter((s) => s.sprint_id !== null);
    const noSprint = sprintsList.find((s) => s.sprint_id === null);

    const hasRealEpicsInNoSprint = noSprint ? noSprint.epics.some(e => e.epic_id !== null) : false;
    const isEmpty = realSprints.length === 0 && !hasRealEpicsInNoSprint;

    return (
      <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 border-b border-foreground/10 bg-background">
              <tr>
                <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                  Name (Sprint / Epic)
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Progress
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Billable Hours
                </th>
                <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                  Total Hours
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {isEmpty ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-xs text-foreground/40">
                    No sprints or epics found for this project.
                  </td>
                </tr>
              ) : (
                <>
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
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/70">
                            {sprint.total_tasks > 0 ? (
                              `${Math.round(sprint.progress_percent)}% (${sprint.completed_tasks}/${sprint.total_tasks})`
                            ) : (
                              "-"
                            )}
                          </td>
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500">
                            {sprint.billable_hours.toFixed(2)}
                          </td>
                          <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/80 font-bold">
                            {sprint.total_hours.toFixed(2)}
                          </td>
                        </tr>

                        {isSExpanded &&
                          sprint.epics.filter(e => e.epic_id !== null).map((epic) => (
                            <tr key={`epic-${epic.epic_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                              <td className="px-4 py-2.5 text-xs pl-12">
                                <div className="flex items-center gap-2">
                                  <Layers size={12} className="text-foreground/45 text-orange-500" />
                                  <span className="font-medium">{epic.epic_name}</span>
                                  {epic.priority && (
                                    <span className={`text-[9px] px-1.5 py-0.5 rounded border leading-none ${
                                      epic.priority === "high" 
                                        ? "bg-red-500/5 border-red-500/10 text-red-500" 
                                        : "bg-foreground/5 border-foreground/10 text-foreground/60"
                                    }`}>
                                      {epic.priority}
                                    </span>
                                  )}
                                </div>
                              </td>
                              <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/55">
                                {epic.total_tasks > 0 ? (
                                  `${Math.round(epic.progress_percent)}% (${epic.completed_tasks}/${epic.total_tasks})`
                                ) : (
                                  "-"
                                )}
                              </td>
                              <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                                {epic.billable_hours.toFixed(2)}
                              </td>
                              <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                                {epic.total_hours.toFixed(2)}
                              </td>
                            </tr>
                          ))
                        }
                      </React.Fragment>
                    );
                  })}

                  {/* 2. Epics with No Sprint */}
                  {noSprint && noSprint.epics.filter(e => e.epic_id !== null).map((epic) => (
                    <tr key={`epic-${epic.epic_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                      <td className="px-4 py-2.5 text-xs pl-4">
                        <div className="flex items-center gap-2">
                          <Layers size={12} className="text-foreground/45 text-orange-500" />
                          <span className="font-medium">{epic.epic_name}</span>
                          {epic.priority && (
                            <span className={`text-[9px] px-1.5 py-0.5 rounded border leading-none ${
                              epic.priority === "high" 
                                ? "bg-red-500/5 border-red-500/10 text-red-500" 
                                : "bg-foreground/5 border-foreground/10 text-foreground/60"
                            }`}>
                              {epic.priority}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/55">
                        {epic.total_tasks > 0 ? (
                          `${Math.round(epic.progress_percent)}% (${epic.completed_tasks}/${epic.total_tasks})`
                        ) : (
                          "-"
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-right tabular-nums text-green-500/80">
                        {epic.billable_hours.toFixed(2)}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-right tabular-nums text-foreground/60">
                        {epic.total_hours.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </>
              )}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // 3. Group By Epic (Flat Epic List)
  const epicsMap: Record<string, ProjectReportEpic> = {};
  project.milestones.forEach((m) => {
    m.sprints.forEach((s) => {
      s.epics.forEach((e) => {
        const key = e.epic_name;
        if (!epicsMap[key]) {
          epicsMap[key] = {
            epic_id: e.epic_id,
            epic_name: e.epic_name,
            priority: e.priority,
            status: e.status,
            start_date: e.start_date,
            target_date: e.target_date,
            total_hours: 0,
            billable_hours: 0,
            non_billable_hours: 0,
            progress_percent: 0,
            total_tasks: 0,
            completed_tasks: 0,
            overdue_tasks: 0,
          };
        }
        epicsMap[key].total_hours += e.total_hours;
        epicsMap[key].billable_hours += e.billable_hours;
        epicsMap[key].non_billable_hours += e.non_billable_hours;
        epicsMap[key].total_tasks += e.total_tasks;
        epicsMap[key].completed_tasks += e.completed_tasks;
        epicsMap[key].overdue_tasks += e.overdue_tasks;
      });
    });
  });

  const epicsList = Object.values(epicsMap).map(e => {
    e.progress_percent = e.total_tasks > 0 ? (e.completed_tasks / e.total_tasks) * 100 : 0;
    return e;
  }).sort((a, b) =>
    a.epic_name === "No Epic" ? 1 : b.epic_name === "No Epic" ? -1 : a.epic_name.localeCompare(b.epic_name)
  );

  const realEpics = epicsList.filter((e) => e.epic_id !== null);

  return (
    <div className="overflow-hidden rounded-lg border border-foreground/10 bg-foreground/[0.02]">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 border-b border-foreground/10 bg-background">
            <tr>
              <th className="min-w-[300px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Epic Name
              </th>
              <th className="min-w-[100px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Priority
              </th>
              <th className="min-w-[100px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-left">
                Status
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Progress
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Billable Hours
              </th>
              <th className="min-w-[120px] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/40 text-right">
                Total Hours
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-foreground/5">
            {realEpics.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-xs text-foreground/40">
                  No epics found for this project.
                </td>
              </tr>
            ) : (
              realEpics.map((epic) => (
                <tr key={`epic-only-${epic.epic_id}`} className="text-foreground/75 hover:bg-foreground/[0.01]">
                  <td className="px-4 py-3 text-xs">
                    <div className="flex items-center gap-2">
                      <Layers size={13} className="text-orange-500" />
                      <span className="font-semibold text-foreground/90">{epic.epic_name}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs capitalize text-foreground/60">{epic.priority}</td>
                  <td className="px-4 py-3 text-xs capitalize text-foreground/60">{epic.status}</td>
                  <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/75 font-medium">
                    {epic.total_tasks > 0 ? (
                      `${Math.round(epic.progress_percent)}% (${epic.completed_tasks}/${epic.total_tasks})`
                    ) : (
                      "-"
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-right tabular-nums text-green-500/80">
                    {epic.billable_hours.toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-xs text-right tabular-nums text-foreground/60">
                    {epic.total_hours.toFixed(2)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ProjectReportPageContent() {
  const [lookups, setLookups] = useState<LookupState>(EMPTY_LOOKUPS);
  const [lookupsLoading, setLookupsLoading] = useState(true);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [groupBy, setGroupBy] = useState<"milestone" | "sprint" | "epic">("milestone");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ProjectReportResponse | null>(null);
  const [exportingId, setExportingId] = useState<string | number | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLookupsLoading(true);

    getProjects({ limit: 500 })
      .then((res) => {
        if (cancelled) return;
        setLookups({
          projects: buildProjectOptions(res),
        });
      })
      .catch(() => {
        if (!cancelled) setError("Failed to load project filters.");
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
      const response = await apiPost<ProjectReportResponse>("/api/reports/project-report/search", {
        start_date: startDate || null,
        end_date: endDate || null,
        project_ids: numberIds(selectedProjectIds),
      });
      setReport(response);
    } catch (err) {
      setReport(null);
      setError(err instanceof Error ? err.message : "Failed to load project hierarchy report.");
    } finally {
      setLoading(false);
    }
  }, [endDate, selectedProjectIds, startDate]);

  useEffect(() => subscribeToMetricChanges(() => {
    if (report) void runSearch();
  }), [report, runSearch]);

  const handleExport = useCallback(async (overrides?: { project_ids?: number[] }, targetId?: string | number) => {
    if (startDate && endDate && startDate > endDate) {
      setError("date-range validation error");
      return;
    }

    if (targetId !== undefined) {
      setExportingId(targetId);
    }
    setError(null);
    try {
      const blob = await apiPost<Blob>("/api/reports/project-report/export", {
        start_date: startDate || null,
        end_date: endDate || null,
        project_ids: overrides?.project_ids !== undefined ? overrides.project_ids : numberIds(selectedProjectIds),
      }, { responseType: "blob" });

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      
      let filename = `project-report_${new Date().toISOString().split('T')[0]}.xlsx`;
      if (overrides?.project_ids && overrides.project_ids.length === 1 && report) {
        const projName = report.projects.find(p => p.project_id === overrides.project_ids?.[0])?.project_name || `project-${overrides.project_ids[0]}`;
        const sanitizedProjName = projName.replace(/[^a-z0-9]/gi, '_').toLowerCase();
        filename = `project-hierarchy-report_${sanitizedProjName}_${new Date().toISOString().split('T')[0]}.xlsx`;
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
  }, [endDate, selectedProjectIds, startDate, report]);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6 pb-8">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold text-foreground">Project Hierarchy Reports</h1>
        <p className="mt-1 text-sm text-foreground/55">
          Detailed project hierarchy, schedules, milestones, sprints, and epic-level time aggregates.
        </p>
      </div>

      {/* Filter Bar */}
      <section className="rounded-lg border border-foreground/10 bg-foreground/[0.02] p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-foreground/45">
          <SlidersHorizontal size={13} />
          Filters
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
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
              onChange={(event) => setGroupBy(event.target.value as "milestone" | "sprint" | "epic")}
              className="h-10 w-full rounded-lg border border-foreground/15 bg-foreground/[0.03] px-3 text-sm text-foreground outline-none transition focus:border-blue-500/40"
            >
              <option value="milestone">Milestone Hierarchy</option>
              <option value="sprint">Sprint Hierarchy</option>
              <option value="epic">Epic (Flat list)</option>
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
        <div className="space-y-8 animate-in fade-in duration-200">
          {report.projects.map((project) => (
            <div key={project.project_id} className="space-y-5 rounded-xl border border-foreground/10 p-5 bg-background shadow-sm">
              
              {/* Project Title and Stats Header */}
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
                        <span>Target End Date: {project.end_date}</span>
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  {/* Project Status */}
                  <div className={`rounded-lg px-3 py-1.5 text-center border ${
                    project.status === "Late"
                      ? "bg-red-500/5 border-red-500/10 text-red-500"
                      : project.status === "At Risk"
                        ? "bg-orange-500/5 border-orange-500/10 text-orange-500"
                        : "bg-green-500/5 border-green-500/10 text-green-500"
                  }`}>
                    <span className="block text-[10px] uppercase font-semibold text-foreground/40">Status</span>
                    <span className="text-sm font-bold">{project.status}</span>
                  </div>

                  {/* Task Completion % */}
                  {project.total_tasks > 0 && (
                    <div className="rounded-lg bg-blue-500/5 border border-blue-500/10 px-3 py-1.5 text-center">
                      <span className="block text-[10px] uppercase font-semibold text-blue-500/60">Task Progress</span>
                      <span className="text-sm font-bold tabular-nums text-blue-500">
                        {Math.round(project.progress_percent)}% ({project.completed_tasks}/{project.total_tasks})
                      </span>
                    </div>
                  )}

                  {/* Budget Hours */}
                  {project.budget_hours > 0 && (
                    <div className="rounded-lg bg-foreground/[0.03] px-3 py-1.5 text-center">
                      <span className="block text-[10px] uppercase font-semibold text-foreground/40">Budget Hours</span>
                      <span className="text-sm font-bold tabular-nums text-foreground/75">{project.budget_hours.toFixed(1)}</span>
                    </div>
                  )}

                  {/* Logged Hours */}
                  <div className="rounded-lg bg-foreground/[0.03] px-3 py-1.5 text-center">
                    <span className="block text-[10px] uppercase font-semibold text-foreground/40">Total Logged</span>
                    <span className="text-sm font-bold tabular-nums text-foreground/80">{project.total_hours.toFixed(2)}</span>
                  </div>

                  {/* Remaining Effort */}
                  <div className="rounded-lg bg-yellow-500/5 border border-yellow-500/10 px-3 py-1.5 text-center">
                    <span className="block text-[10px] uppercase font-semibold text-yellow-500/70">Remaining Effort</span>
                    <span className="text-sm font-bold tabular-nums text-yellow-500">{project.remaining_hours.toFixed(2)} hrs</span>
                  </div>

                  {/* Export Button */}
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

              {/* Advanced PM Forecasting Insights */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 bg-foreground/[0.02] rounded-lg p-3 border border-foreground/5 text-xs text-foreground/75">
                <div className="flex items-center gap-2">
                  <TrendingUp size={14} className="text-blue-500 shrink-0" />
                  <span>
                    <strong>Avg Weekly Velocity:</strong> {project.avg_weekly_velocity.toFixed(1)} hrs/week
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <CalendarDays size={14} className="text-purple-500 shrink-0" />
                  <span>
                    <strong>Forecasted Completion:</strong> {project.estimated_completion_date || "N/A"}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <Activity size={14} className={`shrink-0 ${
                    project.health === "Red" 
                      ? "text-red-500" 
                      : project.health === "Amber" 
                        ? "text-orange-400" 
                        : "text-green-500"
                  }`} />
                  <span>
                    <strong>Project Health Indicator:</strong>{" "}
                    <span className={`font-semibold ${
                      project.health === "Red" 
                        ? "text-red-500" 
                        : project.health === "Amber" 
                          ? "text-orange-500" 
                          : "text-green-500"
                    }`}>
                      {project.health} ({project.overdue_tasks} overdue tasks)
                    </span>
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
                <div className="md:col-span-2 xl:col-span-5">
                  <div className="mb-1 text-[10px] font-bold uppercase tracking-[0.14em] text-foreground/35">
                    Key Project Signals
                  </div>
                </div>

                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-blue-500/[0.04] p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-blue-500/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Remaining Scope
                    </span>
                    <div className="rounded-lg bg-blue-500/10 p-1.5 text-blue-500">
                      <Layers size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className="text-xl font-bold tracking-tight text-foreground">
                      {formatCountLabel(project.open_tasks_count, "open task", "open tasks")}
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      <strong>{project.remaining_estimated_open_hours.toFixed(1)}h</strong> estimated remaining
                    </div>
                  </div>
                </div>

                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-red-500/[0.03] p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-red-500/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Delivery Pressure
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.overdue_tasks > 0 ? "bg-red-500/10 text-red-500" : "bg-amber-500/10 text-amber-500"
                    }`}>
                      <CalendarDays size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${project.overdue_tasks > 0 ? "text-red-500" : "text-foreground"}`}>
                      {formatCountLabel(project.overdue_tasks, "overdue task", "overdue tasks")}
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      {formatCountLabel(project.due_next_7_days, "task due in 7 days", "tasks due in 7 days")}
                    </div>
                  </div>
                </div>

                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-green-500/[0.03] p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-green-500/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Milestone Delivery
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.delayed_milestones > 0 ? "bg-red-500/10 text-red-500" : "bg-green-500/10 text-green-600 dark:text-green-500"
                    }`}>
                      <Milestone size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className="text-xl font-bold tracking-tight text-foreground">
                      {project.completed_milestones_count}/{project.total_milestones_count} complete
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      {formatCountLabel(project.delayed_milestones, "delayed milestone", "delayed milestones")}
                    </div>
                  </div>
                </div>

                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-orange-500/[0.03] p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-orange-500/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Execution Risk
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.blocked_tasks + project.dependency_blocked_tasks > 0
                        ? "bg-red-500/10 text-red-500"
                        : "bg-foreground/5 text-foreground/60"
                    }`}>
                      <Ban size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.blocked_tasks + project.dependency_blocked_tasks > 0 ? "text-red-500" : "text-foreground"
                    }`}>
                      {project.blocked_tasks} blocked, {project.dependency_blocked_tasks} dependency-blocked
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      <strong>{project.unassigned_open_tasks}</strong> unassigned across <strong>{project.active_open_assignees}</strong> active owners
                    </div>
                  </div>
                </div>

                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-emerald-500/[0.03] p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-emerald-500/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Recent Throughput
                    </span>
                    <div className="rounded-lg bg-green-500/10 p-1.5 text-green-600 dark:text-green-500">
                      <TrendingUp size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className="text-xl font-bold tracking-tight text-foreground">
                      {project.tasks_completed_last_7_days} completed in 7d
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      Avg cycle time: <strong>{project.avg_cycle_time_days !== null ? `${project.avg_cycle_time_days.toFixed(1)}d` : "n/a"}</strong>
                    </div>
                  </div>
                </div>

                <div className="hidden">
                {/* Remaining Scope Card */}
                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-background/50 p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Estimate Accuracy
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.estimate_variance_hours > 0
                        ? "bg-red-500/10 text-red-500"
                        : project.estimate_variance_hours < 0
                          ? "bg-green-500/10 text-green-600 dark:text-green-500"
                          : "bg-foreground/5 text-foreground/60"
                    }`}>
                      <Gauge size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.estimate_variance_hours > 0
                        ? "text-red-500"
                        : project.estimate_variance_hours < 0
                          ? "text-green-600 dark:text-green-400"
                          : "text-foreground"
                    }`}>
                      {project.estimate_variance_percent === 0
                        ? "Perfect"
                        : formatSignedPercent(project.estimate_variance_percent)}
                    </span>
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs text-foreground/65">
                      <span>Planned: <strong>{project.planned_task_hours.toFixed(1)}h</strong></span>
                      <span className="text-foreground/30">•</span>
                      <span>Var: <strong>{formatSignedHours(project.estimate_variance_hours)}</strong></span>
                    </div>
                  </div>
                </div>

                {/* Schedule Variance Card */}
                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-background/50 p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Schedule Variance
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.forecast_variance_days !== null && project.forecast_variance_days > 0
                        ? "bg-red-500/10 text-red-500"
                        : project.forecast_variance_days !== null && project.forecast_variance_days < 0
                          ? "bg-green-500/10 text-green-600 dark:text-green-500"
                          : "bg-foreground/5 text-foreground/60"
                    }`}>
                      <CalendarDays size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.forecast_variance_days !== null && project.forecast_variance_days > 0
                        ? "text-red-500"
                        : project.forecast_variance_days !== null && project.forecast_variance_days < 0
                          ? "text-green-600 dark:text-green-400"
                          : "text-foreground"
                    }`}>
                      {project.forecast_variance_days === 0
                        ? "On Schedule"
                        : formatScheduleVarianceLabel(project.forecast_variance_days)}
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      <span>
                        <strong>{project.delayed_milestones}</strong> delayed milestone{project.delayed_milestones === 1 ? "" : "s"}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Blocked Work Card */}
                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-background/50 p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Blocked Work
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.blocked_tasks > 0
                        ? "bg-red-500/10 text-red-500 animate-pulse"
                        : "bg-foreground/5 text-foreground/60"
                    }`}>
                      <Ban size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.blocked_tasks > 0 ? "text-red-500" : "text-foreground"
                    }`}>
                      {project.blocked_tasks} Blocked Task{project.blocked_tasks === 1 ? "" : "s"}
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      <span>
                        <strong>{project.dependency_blocked_tasks}</strong> dependency-blocked
                      </span>
                    </div>
                  </div>
                </div>

                {/* Stale Work Card */}
                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-background/50 p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Stale Work
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.stale_open_tasks > 0
                        ? "bg-amber-500/10 text-amber-500"
                        : "bg-foreground/5 text-foreground/60"
                    }`}>
                      <Clock size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.stale_open_tasks > 0 ? "text-amber-500" : "text-foreground"
                    }`}>
                      {project.stale_open_tasks} Stale Task{project.stale_open_tasks === 1 ? "" : "s"}
                    </span>
                    <div className="mt-1.5 text-xs text-foreground/65">
                      <span>Open tasks inactive &gt; 7 days</span>
                    </div>
                  </div>
                </div>

                {/* Work Hygiene Card */}
                <div className="group relative flex flex-col justify-between rounded-xl border border-foreground/10 bg-background/50 p-4 shadow-sm backdrop-blur-sm transition-all duration-300 hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md">
                  <div className="flex items-start justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-foreground/40">
                      Work Hygiene
                    </span>
                    <div className={`rounded-lg p-1.5 ${
                      project.unassigned_open_tasks > 0 || project.unestimated_open_tasks > 0
                        ? "bg-amber-500/10 text-amber-500"
                        : "bg-green-500/10 text-green-600 dark:text-green-500"
                    }`}>
                      <Sparkles size={16} />
                    </div>
                  </div>
                  <div className="mt-3">
                    <span className={`text-xl font-bold tracking-tight ${
                      project.unassigned_open_tasks > 0 || project.unestimated_open_tasks > 0
                        ? "text-amber-500"
                        : "text-green-600 dark:text-green-400"
                    }`}>
                      {project.unassigned_open_tasks === 0 && project.unestimated_open_tasks === 0
                        ? "Excellent"
                        : `${project.unassigned_open_tasks + project.unestimated_open_tasks} Issue${(project.unassigned_open_tasks + project.unestimated_open_tasks) === 1 ? "" : "s"}`
                      }
                    </span>
                    <div className="mt-1 flex flex-col gap-0.5 text-xs text-foreground/65">
                      <div>
                        <strong>{project.unassigned_open_tasks}</strong> unassigned • <strong>{project.unestimated_open_tasks}</strong> unestimated
                      </div>
                      <div className="text-[10px] text-foreground/50">
                        Missing M/S/E: <strong>{project.open_tasks_without_milestone}</strong>/<strong>{project.open_tasks_without_sprint}</strong>/<strong>{project.open_tasks_without_epic}</strong>
                      </div>
                    </div>
                  </div>
                </div>
                </div>
              </div>

              {/* Hierarchy Table */}
              <ProjectHierarchyTable project={project} groupBy={groupBy} />
            </div>
          ))}
        </div>
      ) : report ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20 text-center">
          <FolderKanban size={44} className="mb-3 text-foreground/20" />
          <p className="text-sm font-semibold text-foreground/65">No projects found</p>
          <p className="mt-1 max-w-md text-xs text-foreground/40">
            Try choosing a different project or checking the dates.
          </p>
        </div>
      ) : (
        <div className="flex flex-col items-center justify-center rounded-lg border border-foreground/10 bg-foreground/[0.02] py-20 text-center">
          <FolderKanban size={44} className="mb-3 text-foreground/20" />
          <p className="text-sm font-semibold text-foreground/65">Choose filters and click search</p>
          <p className="mt-1 max-w-md text-xs text-foreground/40">
            Select dates and project scopes to view your Milestone ➔ Sprint ➔ Epic hierarchy breakdown.
          </p>
        </div>
      )}
    </div>
  );
}

export default function ProjectReportPage() {
  return (
    <Suspense fallback={null}>
      <ProjectReportPageContent />
    </Suspense>
  );
}
