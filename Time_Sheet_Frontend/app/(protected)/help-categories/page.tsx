"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import Link from "next/link";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { HelpCategory } from "@/types/api";

const API = "/api/help-categories";

type CategoryForm = {
    id?: number;
    title: string;
    parent_id: number | null;
    sort_order: number;
    is_active: number;
};

const IS_ACTIVE_OPTIONS = [
    { value: 1, label: "Active" },
    { value: 0, label: "Inactive" },
];

function toCategoryOptions(categories: HelpCategory[], excludeId?: number) {
    return categories
        .filter((c) => c.id !== excludeId)
        .map((c) => ({ value: c.id, label: c.title }));
}

function asCategories(auxiliary: Record<string, unknown>): HelpCategory[] {
    return Array.isArray(auxiliary.categories) ? (auxiliary.categories as HelpCategory[]) : [];
}

const ACTIVE_BADGE = (isActive: number) => (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${isActive === 1 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        {isActive === 1 ? "Active" : "Inactive"}
    </span>
);

export default function HelpCategoriesPage() {
    return (
        <CrudModulePage<HelpCategory, CategoryForm>
            title="Help Categories"
            description="Manage categories and parent nesting for organizing help articles."
            accent="blue"
            headerActions={
                <Link
                    href="/help-articles"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-foreground/15 text-foreground/70 text-sm font-semibold hover:bg-foreground/5 transition"
                >
                    Articles
                </Link>
            }
            defaultSortLabel="Sort Order"
            sortOptions={[
                { label: "Sort Order", sort_by: "sort_order", sort_order: "asc" },
                { label: "Title (A-Z)", sort_by: "title", sort_order: "asc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
            ]}
            searchKeys={["title"]}
            columns={[
                { label: "Title", render: (r) => r.title },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                {
                    label: "Parent Category",
                    render: (r, auxiliary) => {
                        const cats = asCategories(auxiliary);
                        return cats.find((c) => c.id === r.parent_id)?.title ?? "—";
                    },
                },
                { label: "Sort Order", render: (r) => r.sort_order },
                { label: "Status", render: (r) => ACTIVE_BADGE(r.is_active ?? 1) },
            ]}
            fields={[
                { name: "title", label: "Title", type: "text", required: true, placeholder: "Category title", isFullWidth: true },
                {
                    name: "parent_id",
                    label: "Parent Category",
                    type: "select",
                    valueType: "number",
                    getOptions: (form, auxiliary) => toCategoryOptions(asCategories(auxiliary), form ? (form as any).id : undefined),
                },
                { name: "sort_order", label: "Sort Order", type: "number", required: true, placeholder: "0" },
                { name: "is_active", label: "Active", type: "select", options: IS_ACTIVE_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({ title: "", parent_id: null, sort_order: 0, is_active: 1 })}
            mapItemToForm={(item, baseForm) => ({ ...baseForm, id: item.id })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<HelpCategory>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={(d) => apiPost(API, d)}
            updateItem={(id, d) => apiPut(`${API}/${id}`, d)}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
            loadAuxiliary={async () => {
                const cats = await apiGet<PaginatedResult<HelpCategory>>(API, {
                    page: 1,
                    page_size: 500,
                    sort_by: "title",
                    sort_order: "asc",
                });
                return {
                    categories: cats.items,
                };
            }}
        />
    );
}
