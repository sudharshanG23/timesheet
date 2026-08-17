"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { Department } from "@/types/api";

type CostCenter = {
    id: string;
    organization_id?: string | null;
    name: string;
    code: string;
    description?: string | null;
    department_id?: string | null;
    department_name?: string | null;
    budget_amount?: number | null;
    budget_period?: string | null;
    is_active: boolean;
    created_at?: string | null;
};

type CostCenterForm = {
    name: string;
    code: string;
    description: string;
    department_id: string;
    budget_amount: number;
    budget_period: string;
    is_active: boolean;
};

const API = "/api/cost-centers";

export default function CostCentersPage() {
    return (
        <CrudModulePage<CostCenter, CostCenterForm>
            title="Cost Centers"
            description="Manage cost centers used for expense allocation."
            accent="blue"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
            ]}
            searchKeys={["name", "code", "department_name"]}
            columns={[
                { label: "Code", render: (row) => <span className="font-mono text-sm">{row.code}</span> },
                { label: "Name", render: (row) => row.name },
                { label: "Department", render: (row) => row.department_name ?? "—" },
                { label: "Budget", render: (row) => row.budget_amount ? row.budget_amount.toLocaleString() : "0" },
                { label: "Period", render: (row) => row.budget_period ?? "monthly" },
                { label: "Status", render: (row) => (row.is_active ? "Active" : "Inactive") },
            ]}
            fields={[
                { name: "name", label: "Name", type: "text", required: true, placeholder: "e.g. CC-Engineering" },
                { name: "code", label: "Code", type: "text", required: true, placeholder: "e.g. ENG-001" },
                {
                    name: "department_id",
                    label: "Department",
                    type: "searchable",
                    getOptions: (_, auxiliary) => (
                        Array.isArray(auxiliary.departments)
                            ? (auxiliary.departments as Department[]).map((department) => ({ value: department.id, label: department.name }))
                            : []
                    ),
                    placeholder: "Select department",
                },
                { name: "budget_amount", label: "Budget Amount", type: "number", placeholder: "0", valueType: "number" },
                {
                    name: "budget_period",
                    label: "Budget Period",
                    type: "select",
                    options: [
                        { value: "monthly", label: "Monthly" },
                        { value: "quarterly", label: "Quarterly" },
                        { value: "yearly", label: "Yearly" },
                    ],
                },
                { name: "description", label: "Description", type: "textarea", placeholder: "Cost center description", isFullWidth: true },
            ]}
            createEmptyForm={() => ({
                name: "",
                code: "",
                description: "",
                department_id: "",
                budget_amount: 0,
                budget_period: "monthly",
                is_active: true,
            })}
            mapItemToForm={(item) => ({
                name: item.name,
                code: item.code,
                description: item.description ?? "",
                department_id: item.department_id ?? "",
                budget_amount: item.budget_amount ?? 0,
                budget_period: item.budget_period ?? "monthly",
                is_active: item.is_active,
            })}
            listItems={async (_params: ListParams) => {
                const items = await apiGet<CostCenter[]>(API);
                const sorted = [...items].sort((left, right) => left.name.localeCompare(right.name));
                return {
                    items: sorted,
                    total: sorted.length,
                    page: 1,
                    page_size: sorted.length || 1,
                } satisfies PaginatedResult<CostCenter>;
            }}
            createItem={(data) => apiPost(API, data)}
            updateItem={(id, data) => apiPut(`${API}/${id}`, data)}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
            loadAuxiliary={async () => {
                const departments = await apiGet<PaginatedResult<Department>>("/api/departments", {
                    page: 1,
                    page_size: 500,
                    sort_by: "name",
                    sort_order: "asc",
                });
                return { departments: departments.items };
            }}
        />
    );
}
