"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { ExpenseCategory } from "@/services/expenses";

type ExpenseCategoryForm = {
    name: string;
    code: string;
    description: string;
    requires_receipt: number;
    is_active: number;
};

const API = "/api/expense-categories";

export default function ExpenseCategoriesPage() {
    return (
        <CrudModulePage<ExpenseCategory, ExpenseCategoryForm>
            title="Expense Categories"
            description="Manage expense categories available in the expense claim form."
            accent="blue"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
            ]}
            searchKeys={["name", "code", "description"]}
            columns={[
                { label: "Name", render: (row) => row.name },
                { label: "Code", render: (row) => <span className="font-mono text-sm">{row.code}</span> },
                { label: "Receipt", render: (row) => (row.requires_receipt ? "Required" : "Optional") },
                { label: "Status", render: (row) => (row.is_active ? "Active" : "Inactive") },
            ]}
            fields={[
                { name: "name", label: "Name", type: "text", required: true, placeholder: "e.g. Travel" },
                { name: "code", label: "Code", type: "text", placeholder: "Leave blank to auto-generate" },
                { name: "description", label: "Description", type: "textarea", placeholder: "Optional description", isFullWidth: true },
                { name: "requires_receipt", label: "Requires Receipt", type: "toggle" },
                { name: "is_active", label: "Active", type: "toggle" },
            ]}
            createEmptyForm={() => ({
                name: "",
                code: "",
                description: "",
                requires_receipt: 0,
                is_active: 1,
            })}
            mapItemToForm={(item) => ({
                name: item.name,
                code: item.code,
                description: item.description ?? "",
                requires_receipt: item.requires_receipt ? 1 : 0,
                is_active: item.is_active ? 1 : 0,
            })}
            listItems={async (_params: ListParams) => {
                const items = await apiGet<ExpenseCategory[]>(API, { active_only: false });
                const sorted = [...items].sort((left, right) => left.name.localeCompare(right.name));
                return {
                    items: sorted,
                    total: sorted.length,
                    page: 1,
                    page_size: sorted.length || 1,
                } satisfies PaginatedResult<ExpenseCategory>;
            }}
            createItem={(data) =>
                apiPost(API, {
                    ...data,
                    requires_receipt: data.requires_receipt === 1,
                    is_active: data.is_active === 1,
                })
            }
            updateItem={(id, data) =>
                apiPut(`${API}/${id}`, {
                    ...data,
                    ...(data.requires_receipt !== undefined ? { requires_receipt: data.requires_receipt === 1 } : {}),
                    ...(data.is_active !== undefined ? { is_active: data.is_active === 1 } : {}),
                })
            }
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
        />
    );
}
