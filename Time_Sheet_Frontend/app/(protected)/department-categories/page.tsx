"use client";

import Link from "next/link";
import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import type { DepartmentCategory } from "@/types/api";

import { StatusToggle } from "@/components/timesheet/StatusToggle";

const API = "/api/department-categories";
const DUPLICATE_CATEGORY_MESSAGE = "department category already exists";

type DeptCatForm = { name: string; status: number };

function normalizeDepartmentCategoryError(error: unknown): never {
    if (
        error instanceof ApiError &&
        error.status === 409 &&
        error.message.toLowerCase().includes("already exists")
    ) {
        throw new Error(DUPLICATE_CATEGORY_MESSAGE);
    }
    throw error;
}

function formatDate(value?: string | null) {
  if (!value) return "—";
  try {
    return new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  } catch {
    return "—";
  }
}

export default function DepartmentCategoriesPage() {
    return (
        <CrudModulePage<DepartmentCategory, DeptCatForm>
            title="Department Categories"
            description="Classify departments into logical categories."
            accent="blue"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
            ]}
            searchKeys={["name", "created_by_name"]}
            searchPlaceholder="Search by name, created by..."
            headerActions={
                <Link
                    href="/departments"
                    className="inline-flex items-center gap-2 rounded-lg border border-foreground/15 px-4 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                >
                    Add Department
                </Link>
            }
            columns={[
                { label: "Name", render: (r) => r.name },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                { label: "Created By", render: (r) => r.created_by_name ?? "—" },
                { label: "Created On", render: (r) => formatDate(r.created_at) },
                { label: "Updated By", render: (r) => r.updated_by_name ?? "—" },
                { label: "Updated On", render: (r) => formatDate(r.updated_at) },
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
                { name: "name", label: "Name", type: "text", required: true, placeholder: "Category name" },
                { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({ name: "", status: 1 })}
            listItems={(p: ListParams) => apiGet<PaginatedResult<DepartmentCategory>>(API, { page: p.page, page_size: p.page_size, sort_by: p.sort_by, sort_order: p.sort_order, ...(p.search ? { search: p.search } : {}) })}
            createItem={async (d) => {
                try {
                    return await apiPost(API, d);
                } catch (error) {
                    normalizeDepartmentCategoryError(error);
                }
            }}
            updateItem={async (id, d) => {
                try {
                    return await apiPut(`${API}/${id}`, d);
                } catch (error) {
                    normalizeDepartmentCategoryError(error);
                }
            }}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
        />
    );
}
