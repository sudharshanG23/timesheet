"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import Link from "next/link";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { Department, DepartmentCategory, User } from "@/types/api";
import { StatusToggle } from "@/components/timesheet/StatusToggle";

const API = "/api/departments";

type DeptForm = {
    name: string;
    category_id: string | number;
    parent_department_id: string | number;
    manager_ids: number[];
    status: number;
    description?: string;
};

// Normalise form before sending to API — convert "" to null for optional FK fields
function normalisePayload(d: DeptForm): Record<string, unknown> {
    return {
        ...d,
        category_id: d.category_id === "" || d.category_id === 0 || d.category_id === null ? null : Number(d.category_id),
        parent_department_id: d.parent_department_id === "" || d.parent_department_id === 0 || d.parent_department_id === null ? null : Number(d.parent_department_id),
    };
}

function toCategoryOptions(categories: DepartmentCategory[]) {
    return categories.map((c) => ({ value: c.id, label: c.name }));
}

function toUserOptions(users: User[]) {
    return users.map((u) => ({ value: u.id, label: u.name }));
}

function toDepartmentOptions(departments: Department[], excludeId?: number) {
    return departments
        .filter((department) => department.id !== excludeId)
        .map((department) => ({ value: department.id, label: department.name }));
}

function asCategories(auxiliary: Record<string, unknown>): DepartmentCategory[] {
    return Array.isArray(auxiliary.categories) ? (auxiliary.categories as DepartmentCategory[]) : [];
}

function asUsers(auxiliary: Record<string, unknown>): User[] {
    return Array.isArray(auxiliary.users) ? (auxiliary.users as User[]) : [];
}

function asDepartments(auxiliary: Record<string, unknown>): Department[] {
    return Array.isArray(auxiliary.departments) ? (auxiliary.departments as Department[]) : [];
}

export default function DepartmentsPage() {
    return (
        <CrudModulePage<Department, DeptForm>
            title="Departments"
            description="Manage departments and their category assignments."
            accent="blue"
            headerActions={
                <Link
                    href="/department-categories"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-foreground/15 text-foreground/70 text-sm font-semibold hover:bg-foreground/5 transition"
                >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /><polyline points="10 9 9 9 8 9" /></svg>
                    Department Categories
                </Link>
            }
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Category (A-Z)", sort_by: "category_name", sort_order: "asc" },
                { label: "Category (Z-A)", sort_by: "category_name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
            ]}
            searchKeys={["name", "category_name", "created_by_name"]}
            searchPlaceholder="Search by name, category, created by..."
            columns={[
                {
                    label: "Dept Code",
                    render: (r) => r.dept_code ? (
                        <span className="inline-flex items-center rounded-md bg-blue-500/10 px-2 py-0.5 text-xs font-semibold text-blue-500 ring-1 ring-blue-500/20">
                            {r.dept_code}
                        </span>
                    ) : "—",
                },
                { label: "Name", render: (r) => r.name },
                { label: "Description", render: (r) => r.description ?? "—" },
                {
                    label: "Category",
                    render: (r, auxiliary) => {
                        const cats = asCategories(auxiliary);
                        return r.category_name ?? cats.find((c) => c.id === r.category_id)?.name ?? "—";
                    },
                },
                {
                    label: "Parent Dept",
                    render: (r, auxiliary) => {
                        const departments = asDepartments(auxiliary);
                        return r.parent_department_name ?? departments.find((department) => department.id === r.parent_department_id)?.name ?? "—";
                    },
                },
                {
                    label: "Manager(s)",
                    render: (r) => {
                        const names = r.manager_names;
                        if (names && names.length > 0) {
                            return (
                                <div className="flex flex-wrap gap-1">
                                    {names.map((n, i) => (
                                        <span key={i} className="inline-flex items-center rounded-full bg-foreground/8 px-2 py-0.5 text-xs font-medium text-foreground/75">
                                            {n}
                                        </span>
                                    ))}
                                </div>
                            );
                        }
                        return "—";
                    },
                },
                {
                    label: "Status",
                    render: (r, _, refresh) => (
                        <StatusToggle
                            value={r.status ?? 1}
                            onChange={async (next) => {
                                await apiPut(`${API}/${r.id}`, { status: next });
                                refresh();
                            }}
                        />
                    ),
                },
            ]}
            fields={[
                { name: "name", label: "Name", type: "text", required: true, placeholder: "Department name", isFullWidth: true },
                {
                    name: "category_id",
                    label: "Category",
                    type: "select",
                    valueType: "number",
                    getOptions: (_, auxiliary) => toCategoryOptions(asCategories(auxiliary)),
                },
                {
                    name: "parent_department_id",
                    label: "Parent Department",
                    type: "searchable",
                    valueType: "number",
                    getOptions: (form, auxiliary) => toDepartmentOptions(asDepartments(auxiliary), Number((form as Partial<Department>).id)),
                    placeholder: "Select parent department (optional)",
                    isFullWidth: true,
                },
                {
                    name: "manager_ids",
                    label: "Manager(s)",
                    type: "multi-searchable",
                    valueType: "number",
                    getOptions: (_, auxiliary) => toUserOptions(asUsers(auxiliary)),
                    placeholder: "Search and select manager(s)...",
                    isFullWidth: true,
                },
                { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
                { name: "description", label: "Description", type: "textarea", placeholder: "Department description", isFullWidth: true },
            ]}
            createEmptyForm={() => ({ name: "", category_id: "", parent_department_id: "", manager_ids: [], status: 1, description: "" })}
            mapItemToForm={(dept) => ({
                name: dept.name,
                category_id: dept.category_id ?? "",
                parent_department_id: dept.parent_department_id ?? "",
                manager_ids: dept.manager_ids ?? [],
                status: dept.status ?? 1,
                description: dept.description ?? "",
            })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<Department>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={(d) => apiPost(API, normalisePayload(d))}
            updateItem={(id, d) => apiPut(`${API}/${id}`, normalisePayload(d as DeptForm))}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
            validateBeforeDelete={async (item) => {
                const count = item.active_user_count ?? 0;
                if (count > 0) {
                    return `Cannot delete department: ${count} user(s) are assigned to it. Reassign them first.`;
                }
                return null;
            }}
            loadAuxiliary={async () => {
                const [cats, users, departments] = await Promise.all([
                    apiGet<PaginatedResult<DepartmentCategory>>("/api/department-categories", {
                        page: 1,
                        page_size: 500,
                        sort_by: "name",
                        sort_order: "asc",
                    }),
                    apiGet<PaginatedResult<User>>("/api/users", {
                        page: 1,
                        page_size: 1000,
                        sort_by: "name",
                        sort_order: "asc",
                    }),
                    apiGet<PaginatedResult<Department>>("/api/departments", {
                        page: 1,
                        page_size: 500,
                        sort_by: "name",
                        sort_order: "asc",
                    }),
                ]);
                return {
                    categories: cats.items,
                    users: users.items,
                    departments: departments.items,
                };
            }}
        />
    );
}
