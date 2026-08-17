"use client";

import { useEffect, useState } from "react";
import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import { useProject } from "@/contexts/ProjectContext";
import { FeatureDisabledBanner } from "@/components/FeatureDisabledBanner";
import { getCurrentUser } from "@/lib/auth";
import { canonicalRole, isSystemAdminRole } from "@/lib/rolePolicy";
import type { Epic, Project, Sprint, User } from "@/types/api";

const API = "/api/epics";
const DUPLICATE_MESSAGE = "epic with this name already exists in the project";

type EpicForm = {
    project_id: string;
    sprint_id: string;
    name: string;
    description: string;
    start_date: string;
    end_date: string;
    status: string;
};

const EPIC_STATUS_OPTIONS = [
    { value: "active", label: "Active" },
    { value: "inactive", label: "Inactive" },
];

function normalizeError(error: unknown): never {
    if (error instanceof ApiError && error.status === 409) {
        throw new Error(DUPLICATE_MESSAGE);
    }
    throw error;
}

function asProjects(auxiliary: Record<string, unknown>): Project[] {
    return Array.isArray(auxiliary.projects) ? (auxiliary.projects as Project[]) : [];
}

function asSprints(auxiliary: Record<string, unknown>): Sprint[] {
    return Array.isArray(auxiliary.sprints) ? (auxiliary.sprints as Sprint[]) : [];
}

function normalizeEpicStatus(status: string | number | null | undefined) {
    const normalized = String(status ?? "").trim().toLowerCase();
    return ["", "1", "active", "open", "in_progress"].includes(normalized) ? "active" : "inactive";
}

const STATUS_BADGE = (status: string | number | null | undefined) => (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${normalizeEpicStatus(status) === "active" ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        {normalizeEpicStatus(status) === "active" ? "Active" : "Inactive"}
    </span>
);

export default function EpicsPage() {
    const [currentUser, setCurrentUser] = useState<User | null>(null);
    const { activeProjectId, projectRole, projectSettings } = useProject();
    const isOrgAdmin = isSystemAdminRole(currentUser?.role_name, currentUser?.role_slug, currentUser?.is_admin);
    const canManageEpics = isOrgAdmin || !activeProjectId || canonicalRole(projectRole?.role_name, projectRole?.role_slug, projectRole?.is_admin) !== "employee";

    useEffect(() => {
        getCurrentUser().then(setCurrentUser).catch(() => setCurrentUser(null));
    }, []);

    // Show feature-disabled screen if the epic feature is off for this project
    if (!isOrgAdmin && activeProjectId && projectSettings && projectSettings.epic === 0) {
        return <FeatureDisabledBanner feature="Epics" />;
    }

    return (
        <CrudModulePage<Epic, EpicForm>
            key={activeProjectId ?? "all"}
            title="Epics"
            description="Group related tasks into high-level epics for project planning."
            accent="amber"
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
                { label: "Sprint", render: (r) => r.sprint_name ?? "—" },
                { label: "Start", render: (r) => r.start_date ?? "—" },
                { label: "End", render: (r) => r.end_date ?? "—" },
                { label: "Status", render: (r) => STATUS_BADGE(r.status) },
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
                    name: "sprint_id",
                    label: "Sprint",
                    type: "searchable",
                    valueType: "number",
                    getOptions: (form, aux) => {
                        const allSprints = asSprints(aux);
                        if (!form.project_id) return allSprints.map((s) => ({ value: s.id, label: s.name }));
                        return allSprints
                            .filter(s => s.project_id === Number(form.project_id))
                            .map((s) => ({ value: s.id, label: s.name }));
                    },
                    placeholder: "Select sprint..."
                },
                { name: "name", label: "Name", type: "text", required: true, placeholder: "Epic name" },
                { name: "description", label: "Description", type: "textarea", placeholder: "Describe this epic…", rows: 3 },
                { name: "start_date", label: "Start Date", type: "date" },
                { name: "end_date", label: "End Date", type: "date" },
                { name: "status", label: "Status", type: "select", options: EPIC_STATUS_OPTIONS },
            ]}
            createEmptyForm={() => ({ project_id: "", sprint_id: "", name: "", description: "", start_date: "", end_date: "", status: "active" })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<Epic>>(API, {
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
            hideCreateButton={!canManageEpics}
            canEditItem={() => canManageEpics}
            canDeleteItem={() => canManageEpics}
            loadAuxiliary={async () => {
                const [projects, sprints] = await Promise.all([
                    apiGet<PaginatedResult<Project>>("/api/projects", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }),
                    apiGet<PaginatedResult<Sprint>>("/api/sprints", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" })
                ]);
                return { projects: projects.items, sprints: sprints.items };
            }}
            mapItemToForm={(item, baseForm) => ({
                ...baseForm,
                project_id: item.project_id ? String(item.project_id) : "",
                sprint_id: item.sprint_id ? String(item.sprint_id) : "",
                name: item.name ?? "",
                description: item.description ?? "",
                start_date: item.start_date ?? "",
                end_date: item.end_date ?? "",
                status: normalizeEpicStatus(item.status),
            })}
        />
    );
}
