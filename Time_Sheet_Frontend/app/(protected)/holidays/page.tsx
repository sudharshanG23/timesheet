"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import type { Holiday } from "@/types/api";

const API = "/api/holidays";
const DUPLICATE_MESSAGE = "holiday with this name already exists";

type HolidayForm = { name: string; date: string; status: number };

function normalizeError(error: unknown): never {
    if (error instanceof ApiError && error.status === 409) {
        throw new Error(DUPLICATE_MESSAGE);
    }
    throw error;
}

const STATUS_BADGE = (status: number) => (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${status === 1 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        {status === 1 ? "Active" : "Inactive"}
    </span>
);

export default function HolidaysPage() {
    return (
        <CrudModulePage<Holiday, HolidayForm>
            title="Holidays"
            description="Manage organisation holidays and non-working days."
            accent="emerald"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Date (Oldest First)", sort_by: "date", sort_order: "asc" },
                { label: "Date (Newest First)", sort_by: "date", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
            ]}
            searchKeys={["name"]}
            columns={[
                { label: "Name", render: (r) => r.name },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                { label: "Date", render: (r) => r.date },
                { label: "Status", render: (r) => STATUS_BADGE(r.status ?? 1) },
            ]}
            fields={[
                { name: "name", label: "Name", type: "text", required: true, placeholder: "e.g. New Year's Day" },
                { name: "date", label: "Date", type: "date", required: true },
                { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({ name: "", date: "", status: 1 })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<Holiday>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={async (d) => {
                try { return await apiPost(API, d); } catch (e) { normalizeError(e); }
            }}
            updateItem={async (id, d) => {
                try { return await apiPut(`${API}/${id}`, d); } catch (e) { normalizeError(e); }
            }}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
        />
    );
}
