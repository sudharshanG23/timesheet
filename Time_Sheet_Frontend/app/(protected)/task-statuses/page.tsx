"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";
import { ApiError } from "@/lib/fetcher";
import type { TaskStatusBoard } from "@/types/api";

import { StatusToggle } from "@/components/timesheet/StatusToggle";

const API = "/api/task-statuses";
const DUPLICATE_MESSAGE = "task status with this name already exists";

type TaskStatusForm = { name: string; sequence: string; color: string; status: number };

function normalizeError(error: unknown): never {
    if (error instanceof ApiError && error.status === 409) {
        throw new Error(DUPLICATE_MESSAGE);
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

const COLOR_SWATCH = (color: string | null | undefined) =>
    color ? (
        <span className="inline-flex items-center gap-2">
            <span
                className="inline-block w-4 h-4 rounded border border-foreground/10"
                style={{ backgroundColor: color }}
            />
            <span className="font-mono text-xs text-foreground/60">{color}</span>
        </span>
    ) : <span className="text-foreground/30">—</span>;

export default function TaskStatusesPage() {
    return (
        <CrudModulePage<TaskStatusBoard, TaskStatusForm>
            title="Task Statuses"
            description="Configure board columns: To Do, In Progress, Done, and more."
            accent="rose"
            defaultSortLabel="Sequence (Asc)"
            sortOptions={[
                { label: "Sequence (Asc)", sort_by: "sequence", sort_order: "asc" },
                { label: "Sequence (Desc)", sort_by: "sequence", sort_order: "desc" },
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
            ]}
            searchKeys={["name", "created_by_name"]}
            searchPlaceholder="Search by name, created by..."
            columns={[
                { label: "Name", render: (r) => r.name },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                { label: "Sequence", render: (r) => r.sequence ?? "—" },
                { label: "Color", render: (r) => COLOR_SWATCH(r.color) },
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
                { name: "name", label: "Name", type: "text", required: true, placeholder: "e.g. To Do" },
                { name: "sequence", label: "Sequence", type: "number", placeholder: "1", step: "1" },
                { name: "color", label: "Color (Hex)", type: "text", placeholder: "#3b82f6" },
                { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({ name: "", sequence: "", color: "", status: 1 })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<TaskStatusBoard>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={async (d) => {
                try {
                    return await apiPost(API, {
                        ...d,
                        sequence: d.sequence !== "" ? Number(d.sequence) : null,
                        color: d.color || null,
                    });
                } catch (e) { normalizeError(e); }
            }}
            updateItem={async (id, d) => {
                try {
                    return await apiPut(`${API}/${id}`, {
                        ...d,
                        sequence: d.sequence !== undefined && d.sequence !== "" ? Number(d.sequence) : null,
                        color: d.color || null,
                    });
                } catch (e) { normalizeError(e); }
            }}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
        />
    );
}
