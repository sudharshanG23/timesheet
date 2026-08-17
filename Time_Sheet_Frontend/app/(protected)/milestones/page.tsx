"use client";

import { useEffect, useState } from "react";
import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { createMilestone, deleteMilestone, updateMilestone } from "@/services/milestones";
import { apiGet } from "@/services/api";
import { useProject } from "@/contexts/ProjectContext";
import { FeatureDisabledBanner } from "@/components/FeatureDisabledBanner";
import { getCurrentUser } from "@/lib/auth";
import { canonicalRole, isSystemAdminRole } from "@/lib/rolePolicy";
import type { Milestone, MilestoneCreate, MilestoneUpdate, Project, User } from "@/types/api";

interface MilestoneForm {
  project_id: string;
  name: string;
  description: string;
  start_date: string;
  due_date: string;
  budget_hours: string;
  status: number;
}

function normalizeOptionalText(value: string | null | undefined) {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed || null;
}

function toProjectOptions(projects: Project[]) {
  return projects.map((project) => ({ value: project.id, label: project.name }));
}

function asProjects(auxiliary: Record<string, unknown>) {
  return Array.isArray(auxiliary.projects) ? (auxiliary.projects as Project[]) : [];
}

function toMilestonePayload(form: MilestoneForm): MilestoneCreate {
  const payload: MilestoneCreate = {
    project_id: Number(form.project_id),
    name: form.name.trim(),
    status: Number(form.status),
  };

  const description = normalizeOptionalText(form.description);
  if (description) payload.description = description;
  if (form.start_date) payload.start_date = form.start_date;
  if (form.due_date) payload.due_date = form.due_date;
  if (form.budget_hours !== "") payload.budget_hours = Number(form.budget_hours);

  return payload;
}

function toMilestoneUpdatePayload(form: Partial<MilestoneForm>): MilestoneUpdate {
  const payload: MilestoneUpdate = {};

  if (form.project_id !== undefined && form.project_id !== "") payload.project_id = Number(form.project_id);
  if (form.name !== undefined) payload.name = form.name.trim();
  if (form.description !== undefined) payload.description = normalizeOptionalText(form.description);
  if (form.start_date !== undefined) payload.start_date = form.start_date || null;
  if (form.due_date !== undefined) payload.due_date = form.due_date || null;
  if (form.budget_hours !== undefined) payload.budget_hours = form.budget_hours === "" ? null : Number(form.budget_hours);
  if (form.status !== undefined) payload.status = Number(form.status);

  return payload;
}


export default function MilestonesPage() {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const { activeProjectId, projectRole, projectSettings } = useProject();
  const isOrgAdmin = isSystemAdminRole(currentUser?.role_name, currentUser?.role_slug, currentUser?.is_admin);
  const canManageMilestones = isOrgAdmin || !activeProjectId || canonicalRole(projectRole?.role_name, projectRole?.role_slug, projectRole?.is_admin) !== "employee";

  useEffect(() => {
    getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
  }, []);

  // Show feature-disabled screen if the milestone feature is off for this project
  if (!isOrgAdmin && activeProjectId && projectSettings && projectSettings.milestone === 0) {
    return <FeatureDisabledBanner feature="Milestones" />;
  }

  return (
    <CrudModulePage<Milestone, MilestoneForm>
      key={activeProjectId ?? "all"}
      title="Milestones"
      description="Track project milestones with due dates and budget allocations."
      entityName="Milestone"
      defaultSortLabel="Newest First"
      sortOptions={[
        { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
        { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
        { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
        { label: "Due Date (Earliest)", sort_by: "due_date", sort_order: "asc" },
        { label: "Due Date (Latest)", sort_by: "due_date", sort_order: "desc" },
      ]}
      searchKeys={["name", "description", "project_name"]}
      columns={[
        { label: "Milestone Name", render: (row) => row.name },
        { label: "Slug", render: (row) => <span className="font-mono text-xs text-foreground/50">{row.slug ?? "—"}</span> },
        {
          label: "Project",
          render: (row, auxiliary) => {
            const projects = asProjects(auxiliary);
            const projectName = row.project_name ?? projects.find((project) => project.id === row.project_id)?.name;
            return projectName ?? "-";
          },
        },
        { label: "Start Date", render: (row) => row.start_date || "-" },
        { label: "Due Date", render: (row) => row.due_date || "-" },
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
        {
          name: "project_id",
          label: "Project",
          type: "searchable",
          required: true,
          valueType: "number",
          getOptions: (_, auxiliary) => toProjectOptions(asProjects(auxiliary)),
        },
        { name: "name", label: "Milestone Name", type: "text", required: true, placeholder: "e.g. Phase 1 Complete", minLength: 4 },
        { name: "description", label: "Description", type: "textarea", rows: 3, placeholder: "Describe this milestone" },
        { name: "start_date", label: "Start Date", type: "date" },
        { name: "due_date", label: "Due Date", type: "date" },
        { name: "budget_hours", label: "Budget (Hours)", type: "number", step: "0.5", placeholder: "0" },
        { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
      ]}
      createEmptyForm={() => ({
        project_id: "",
        name: "",
        description: "",
        start_date: "",
        due_date: "",
        budget_hours: "",
        status: 1,
      })}
      listItems={(p: ListParams) => apiGet<PaginatedResult<Milestone>>("/api/milestones", { page: p.page, page_size: p.page_size, sort_by: p.sort_by, sort_order: p.sort_order, ...(p.search ? { search: p.search } : {}), ...(activeProjectId ? { project_id: activeProjectId } : {}) })}
      createItem={(data) => createMilestone(toMilestonePayload(data))}
      updateItem={(id, data) => updateMilestone(id, toMilestoneUpdatePayload(data))}
      deleteItem={(id) => deleteMilestone(id)}
      hideCreateButton={!canManageMilestones}
      canEditItem={() => canManageMilestones}
      canDeleteItem={() => canManageMilestones}
      loadAuxiliary={async () => {
        const result = await apiGet<PaginatedResult<Project>>("/api/projects", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" });
        return { projects: result.items };
      }}
    />
  );
}
