"use client";

import { useCallback, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Suspense } from "react";
import TaskListPage from "@/components/TaskListPage";
import DateFilterDropdown, { type DateRange, type FilterPreset } from "@/components/DateFilterDropdown";

// ─── Helpers ─────────────────────────────────────────────────────────────────

function toISO(d: Date): string {
    return d.toISOString().split("T")[0];
}

function getPresetRange(preset: FilterPreset): DateRange {
    const now = new Date();
    if (preset === "today") {
        const t = toISO(now);
        return { startDate: t, endDate: t };
    }
    if (preset === "this_week") {
        const day = now.getDay();
        const monday = new Date(now);
        monday.setDate(now.getDate() - ((day + 6) % 7));
        const sunday = new Date(monday);
        sunday.setDate(monday.getDate() + 6);
        return { startDate: toISO(monday), endDate: toISO(sunday) };
    }
    // this_month (default)
    const start = new Date(now.getFullYear(), now.getMonth(), 1);
    const end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
    return { startDate: toISO(start), endDate: toISO(end) };
}

function detectPreset(start: string, end: string): FilterPreset {
    const todayRange = getPresetRange("today");
    if (start === todayRange.startDate && end === todayRange.endDate) return "today";
    const weekRange = getPresetRange("this_week");
    if (start === weekRange.startDate && end === weekRange.endDate) return "this_week";
    const monthRange = getPresetRange("this_month");
    if (start === monthRange.startDate && end === monthRange.endDate) return "this_month";
    return "custom";
}

// ─── Page Content ─────────────────────────────────────────────────────────────

function DueTasksContent() {
    const searchParams = useSearchParams();
    const router = useRouter();

    const urlStart = searchParams.get("start_date");
    const urlEnd = searchParams.get("end_date");

    const defaultRange = getPresetRange("this_month");
    const initialStart = urlStart || defaultRange.startDate;
    const initialEnd = urlEnd || defaultRange.endDate;
    const initialPreset = urlStart && urlEnd ? detectPreset(urlStart, urlEnd) : "this_month";

    const [dateFilter, setDateFilter] = useState({ startDate: initialStart, endDate: initialEnd });

    const handleFilterChange = useCallback((range: DateRange, _preset: FilterPreset) => {
        setDateFilter({ startDate: range.startDate, endDate: range.endDate });
        const params = new URLSearchParams();
        params.set("start_date", range.startDate);
        params.set("end_date", range.endDate);
        router.replace(`/tasks/due?${params.toString()}`);
    }, [router]);

    return (
        <div className="space-y-5 max-w-[1400px] mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between gap-4 flex-wrap">
                <h1 className="text-2xl font-bold text-foreground">Due Tasks</h1>
                <DateFilterDropdown
                    initialPreset={initialPreset}
                    onFilterChange={handleFilterChange}
                />
            </div>

            <TaskListPage
                title="Due Tasks"
                fetchUrl="/api/tasks/my"
                fetchParams={{ active_only: "true" }}
                dateFilter={{ ...dateFilter, label: "" }}
                hideHeader={true}
            />
        </div>
    );
}

export default function DueTasksPage() {
    return (
        <Suspense fallback={<div className="p-10 text-center text-foreground/50">Loading due tasks...</div>}>
            <DueTasksContent />
        </Suspense>
    );
}
