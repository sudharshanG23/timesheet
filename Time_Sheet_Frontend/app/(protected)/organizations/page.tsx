"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import {
    CURRENCY_OPTIONS,
    STATUS_OPTIONS,
    SUBSCRIPTION_PLAN_OPTIONS,
    SUBSCRIPTION_STATUS_OPTIONS,
    TIMEZONE_OPTIONS,
} from "@/components/timesheet/lookups";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import type { Organization } from "@/types/api";

const API = "/api/organizations";

type OrgForm = {
    name: string;
    domain: string;
    timezone: string;
    currency: string;
    subscription_plan: string;
    subscription_status: string;
    billing_cycle_start: string;
    status: number;
};

const STATUS_BADGE = (status: number) => (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${status === 1 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        {status === 1 ? "Active" : "Inactive"}
    </span>
);

export default function OrganizationsPage() {
    return (
        <CrudModulePage<Organization, OrgForm>
            title="Organizations"
            description="Manage tenant organizations and their subscription details."
            accent="blue"
            defaultSortLabel="Name (A-Z)"
            sortOptions={[
                { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" },
                { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
            ]}
            searchKeys={["name"]}
            columns={[
                { label: "Name", render: (r) => r.name },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "—"}</span> },
                { label: "Domain", render: (r) => r.domain || "—" },
                { label: "Plan", render: (r) => r.subscription_plan || "—" },
                { label: "Status", render: (r) => STATUS_BADGE(r.status ?? 1) },
            ]}
            fields={[
                { name: "name", label: "Name", type: "text", required: true, placeholder: "Organization name" },
                { name: "domain", label: "Domain", type: "text", placeholder: "e.g. company.com" },
                { name: "timezone", label: "Timezone", type: "select", options: TIMEZONE_OPTIONS },
                { name: "currency", label: "Currency", type: "select", options: CURRENCY_OPTIONS },
                { name: "subscription_plan", label: "Subscription Plan", type: "select", options: SUBSCRIPTION_PLAN_OPTIONS },
                { name: "subscription_status", label: "Subscription Status", type: "select", options: SUBSCRIPTION_STATUS_OPTIONS },
                { name: "billing_cycle_start", label: "Billing Cycle Start", type: "date" },
                { name: "status", label: "Status", type: "select", options: STATUS_OPTIONS, valueType: "number" },
            ]}
            createEmptyForm={() => ({
                name: "",
                domain: "",
                timezone: "utc",
                currency: "usd",
                subscription_plan: "default",
                subscription_status: "default",
                billing_cycle_start: "",
                status: 1,
            })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<Organization>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={(d) => apiPost(API, { ...d, subscription_status: d.subscription_status === "default" ? null : d.subscription_status })}
            updateItem={(id, d) => apiPut(`${API}/${id}`, { ...d, subscription_status: d.subscription_status === "default" ? null : d.subscription_status })}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
        />
    );
}
