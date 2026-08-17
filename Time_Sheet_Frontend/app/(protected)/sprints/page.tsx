"use client";

import { useEffect, useState } from "react";
import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { SPRINT_STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import { useProject } from "@/contexts/ProjectContext";
import { FeatureDisabledBanner } from "@/components/FeatureDisabledBanner";
import { getCurrentUser } from "@/lib/auth";
import { canonicalRole, isSystemAdminRole } from "@/lib/rolePolicy";
import type { Project, Sprint, Milestone, User } from "@/types/api";

const API = "/api/sprints";
const DUPLICATE_MESSAGE = "sprint with this name already exists";

type SprintForm = {
    project_id: string;
    milestone_id: string;
    name: string;
    goal: string;
    start_date: string;
    end_date: string;
    status: number;
};

function normalizeError(error: unknown): never {
    if (error instanceof ApiError && error.status === 409) {
        throw new Error(DUPLICATE_MESSAGE);
    }
    throw error;
}

function asProjects(auxiliary: Record<string, unknown>): Project[] {
    return Array.isArray(auxiliary.projects) ? (auxiliary.projects as Project[]) : [];
}

function asMilestones(auxiliary: Record<string, unknown>): Milestone[] {
    return Array.isArray(auxiliary.milestones) ? (auxiliary.milestones as Milestone[]) : [];
}

const SPRINT_STATUS_BADGE = (status: number) => {
    const s = status === 1
        ? { label: "Active", cls: "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" }
        : { label: "Inactive", cls: "bg-red-500/10 text-red-400 border border-red-500/20" };
    return (
        <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${s.cls}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-current" />
            {s.label}
        </span>
    );
};

export default function SprintsPage() {
    const [currentUser, setCurrentUser] = useState<User | null>(null);
    const { activeProjectId, projectRole, projectSettings } = useProject();
    const isOrgAdmin = isSystemAdminRole(currentUser?.role_name, currentUser?.role_slug, currentUser?.is_admin);
    const canManageSprints = isOrgAdmin || !activeProjectId || canonicalRole(projectRole?.role_name, projectRole?.role_slug, projectRole?.is_admin) !== "employee";

    useEffect(() => {
        getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
    }, []);

    // Show feature-disabled screen if the sprint feature is off for this project
    if (!isOrgAdmin && activeProjectId && projectSettings && projectSettings.sprint === 0) {
        return <FeatureDisabledBanner feature="Sprints" />;
    }

    return (
        <CrudModulePage<Sprint, SprintForm>
            key={activeProjectId ?? "all"}
            title="Sprints"
            description="Plan and track project sprints."
            accent="blue"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Start Date (Asc)", sort_by: "start_date", sort_order: "asc" },
                { label: "Start Date (Desc)", sort_by: "start_date", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
            ]}
            searchKeys={["name", "project_name"]}
            columns={[
                { label: "Name", render: (r) => r.name },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                { label: "Project", render: (r) => r.project_name ?? "—" },
                { label: "Milestone", render: (r) => r.milestone_name ?? "—" },
                { label: "Start", render: (r) => r.start_date ?? "—" },
                { label: "End", render: (r) => r.end_date ?? "—" },
                { label: "Status", render: (r) => SPRINT_STATUS_BADGE(r.status ?? 0) },
            ]}
            fields={[
                {
                    name: "project_id",
                    label: "Project",
                    type: "searchable",
                    required: true,
                    valueType: "number",
                    getOptions: (_, aux) => asProjects(aux).map((p) => ({ value: p.id, label: p.name })),
                    placeholder: "Select project..."
                },
                {
                    name: "milestone_id",
                    label: "Milestone",
                    type: "searchable",
                    valueType: "number",
                    getOptions: (form, aux) => {
                        const allMilestones = asMilestones(aux);
                        if (!form.project_id) return allMilestones.map((m) => ({ value: m.id, label: m.name }));
                        return allMilestones
                            .filter(m => m.project_id === Number(form.project_id))
                            .map((m) => ({ value: m.id, label: m.name }));
                    },
                    placeholder: "Select milestone..."
                },
                { name: "name", label: "Name", type: "text", required: true, placeholder: "Sprint name" },
                { name: "goal", label: "Goal", type: "textarea", placeholder: "Sprint goal…", rows: 3 },
                { name: "start_date", label: "Start Date", type: "date" },
                { name: "end_date", label: "End Date", type: "date" },
                { name: "status", label: "Status", type: "select", options: SPRINT_STATUS_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({ project_id: "", milestone_id: "", name: "", goal: "", start_date: "", end_date: "", status: 1 })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<Sprint>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                    ...(activeProjectId ? { project_id: activeProjectId } : {}),
                })
            }
            createItem={async (d) => {
                try { return await apiPost(API, d); } catch (e) { normalizeError(e); }
            }}
            updateItem={async (id, d) => {
                try { return await apiPut(`${API}/${id}`, d); } catch (e) { normalizeError(e); }
            }}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
            hideCreateButton={!canManageSprints}
            canEditItem={() => canManageSprints}
            canDeleteItem={() => canManageSprints}
            loadAuxiliary={async () => {
                const [projects, milestones] = await Promise.all([
                    apiGet<PaginatedResult<Project>>("/api/projects", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }),
                    apiGet<PaginatedResult<Milestone>>("/api/milestones", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" })
                ]);
                return { projects: projects.items, milestones: milestones.items };
            }}
            mapItemToForm={(item, baseForm) => ({
                ...baseForm,
                project_id: item.project_id ? String(item.project_id) : "",
                milestone_id: item.milestone_id ? String(item.milestone_id) : "",
                name: item.name ?? "",
                goal: item.goal ?? "",
                start_date: item.start_date ?? "",
                end_date: item.end_date ?? "",
                status: item.status === 1 ? 1 : 0,
            })}
        />
    );
}
