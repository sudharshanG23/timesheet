"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { apiGet } from "@/services/api";
import { ActivityLog } from "@/types/api";
import { Clock, Search, RotateCcw, User, FileText, Activity } from "lucide-react";
import { clsx, type ClassValue } from "clsx";

function cn(...inputs: ClassValue[]) {
    return clsx(inputs);
}

function formatDateWithTime(value?: string | null) {
    if (!value) return { dateStr: "—", timeStr: "" };
    try {
        const d = new Date(value);
        const dateStr = d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
        const timeStr = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
        return { dateStr, timeStr };
    } catch {
        return { dateStr: value, timeStr: "" };
    }
}

type LogsResponse = {
    logs: ActivityLog[];
    total: number;
    skip: number;
    limit: number;
};

export default function ActivityLogsPage() {
    const [logs, setLogs] = useState<ActivityLog[]>([]);
    const [total, setTotal] = useState(0);
    const [isLoading, setIsLoading] = useState(true);

    // Filters
    const [search, setSearch] = useState("");
    const [moduleFilter, setModuleFilter] = useState("");
    const [actionFilter, setActionFilter] = useState("");
    const [startDate, setStartDate] = useState("");
    const [endDate, setEndDate] = useState("");

    // Pagination
    const [page, setPage] = useState(1);
    const pageSize = 15;

    // Dropdown options
    const [moduleOptions, setModuleOptions] = useState<string[]>([]);
    const [actionOptions, setActionOptions] = useState<string[]>([]);

    // Searchable dropdown state
    const [isModuleDropdownOpen, setIsModuleDropdownOpen] = useState(false);
    const [moduleSearchTerm, setModuleSearchTerm] = useState("");
    const moduleDropdownRef = useRef<HTMLDivElement>(null);

    const filteredModules = moduleOptions.filter(m => 
        m.toLowerCase().includes(moduleSearchTerm.toLowerCase())
    );

    useEffect(() => {
        function handleClickOutside(event: MouseEvent) {
            if (moduleDropdownRef.current && !moduleDropdownRef.current.contains(event.target as Node)) {
                setIsModuleDropdownOpen(false);
            }
        }
        document.addEventListener("mousedown", handleClickOutside);
        return () => document.removeEventListener("mousedown", handleClickOutside);
    }, []);

    const loadOptions = async () => {
        try {
            const [modules, actions] = await Promise.all([
                apiGet<string[]>("/api/activity-logs/modules/list"),
                apiGet<string[]>("/api/activity-logs/actions/list")
            ]);
            setModuleOptions(modules);
            setActionOptions(actions);
        } catch (error) {
            console.error("Failed to load filter options", error);
        }
    };

    const loadLogs = useCallback(async () => {
        setIsLoading(true);
        try {
            const query: Record<string, string | number> = {
                skip: (page - 1) * pageSize,
                limit: pageSize,
                sort_by: "time",
                sort_order: "desc"
            };
            if (search) query.search = search;
            if (moduleFilter) query.module = moduleFilter;
            if (actionFilter) query.action = actionFilter;
            if (startDate) query.start_date = new Date(startDate).toISOString();
            if (endDate) query.end_date = new Date(endDate + "T23:59:59").toISOString();

            const res = await apiGet<LogsResponse>("/api/activity-logs/logs", query);
            setLogs(res.logs || []);
            setTotal(res.total || 0);
        } catch (error) {
            console.error("Failed to fetch logs", error);
        } finally {
            setIsLoading(false);
        }
    }, [page, pageSize, search, moduleFilter, actionFilter, startDate, endDate]);

    useEffect(() => {
        loadOptions();
        loadLogs();
    }, [loadLogs]);

    const handleSearch = () => {
        setPage(1);
        loadLogs();
    };

    const handleReset = () => {
        setSearch("");
        setModuleFilter("");
        setActionFilter("");
        setStartDate("");
        setEndDate("");
        setPage(1);
    };

    const totalPages = Math.ceil(total / pageSize);

    return (
        <div className="w-full flex flex-col h-[calc(100vh-140px)] max-w-7xl mx-auto">
            <div className="flex-1 min-h-0 flex flex-col w-full gap-4">
                {/* Header */}
                <div className="flex items-center justify-between shrink-0">
                    <div>
                        <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
                            Activity Logs
                        </h1>
                        <p className="text-sm text-foreground/60 mt-1">
                            View and manage system activity logs.
                        </p>
                    </div>
                </div>

                {/* Filters */}
                <div className="bg-white dark:bg-[#1C1C1C] rounded-2xl border border-foreground/10 p-4 shrink-0 shadow-sm">
                    <div className="flex flex-wrap items-end gap-4">
                        <div className="flex-1 min-w-[200px]">
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">Search Logs</label>
                            <input
                                type="text"
                                value={search}
                                onChange={(e) => setSearch(e.target.value)}
                                placeholder="Search logs..."
                                className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                            />
                        </div>
                        <div className="relative w-[180px]" ref={moduleDropdownRef}>
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">Module</label>
                            <div 
                                className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm flex items-center justify-between cursor-pointer focus-within:ring-2 focus-within:ring-blue-500/20 focus-within:border-blue-500 transition-colors"
                                onClick={() => setIsModuleDropdownOpen(!isModuleDropdownOpen)}
                            >
                                <span className={moduleFilter ? "text-foreground" : "text-foreground/60"} title={moduleFilter || "All Modules"}>
                                    {moduleFilter ? (moduleFilter.length > 18 ? moduleFilter.substring(0, 15) + "..." : moduleFilter) : "All Modules"}
                                </span>
                                <span className="text-foreground/40 text-[10px]">▼</span>
                            </div>

                            {isModuleDropdownOpen && (
                                <div className="absolute top-full left-0 mt-1 w-full max-h-60 bg-white dark:bg-[#1C1C1C] border border-foreground/10 rounded-lg shadow-lg z-50 flex flex-col overflow-hidden">
                                    <div className="p-2 border-b border-foreground/10 shrink-0">
                                        <input
                                            type="text"
                                            placeholder="Search modules..."
                                            value={moduleSearchTerm}
                                            onChange={(e) => setModuleSearchTerm(e.target.value)}
                                            onClick={(e) => e.stopPropagation()}
                                            className="w-full h-8 px-2 text-xs rounded bg-foreground/5 border-none focus:outline-none focus:ring-1 focus:ring-blue-500"
                                            autoFocus
                                        />
                                    </div>
                                    <div className="overflow-y-auto flex-1">
                                        <div
                                            className="px-3 py-2 text-sm hover:bg-blue-50 dark:hover:bg-blue-900/20 cursor-pointer"
                                            onClick={() => { setModuleFilter(""); setIsModuleDropdownOpen(false); setModuleSearchTerm(""); }}
                                        >
                                            All Modules
                                        </div>
                                        {filteredModules.map(m => (
                                            <div
                                                key={m}
                                                className="px-3 py-2 text-sm hover:bg-blue-50 dark:hover:bg-blue-900/20 cursor-pointer truncate"
                                                onClick={() => { setModuleFilter(m); setIsModuleDropdownOpen(false); setModuleSearchTerm(""); }}
                                            >
                                                {m}
                                            </div>
                                        ))}
                                        {filteredModules.length === 0 && (
                                            <div className="px-3 py-2 text-sm text-foreground/50 text-center">No modules found</div>
                                        )}
                                    </div>
                                </div>
                            )}
                        </div>
                        <div className="w-[180px]">
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">Action</label>
                            <select
                                value={actionFilter}
                                onChange={(e) => setActionFilter(e.target.value)}
                                className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                            >
                                <option value="">All Actions</option>
                                {actionOptions.map(a => (
                                    <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>
                                ))}
                            </select>
                        </div>
                        <div className="w-[150px]">
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">Start Date</label>
                            <input
                                type="date"
                                value={startDate}
                                onChange={(e) => setStartDate(e.target.value)}
                                className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                            />
                        </div>
                        <div className="w-[150px]">
                            <label className="block text-xs font-medium text-foreground/60 mb-1.5">End Date</label>
                            <input
                                type="date"
                                value={endDate}
                                onChange={(e) => setEndDate(e.target.value)}
                                className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                            />
                        </div>
                        <button
                            onClick={handleSearch}
                            className="h-10 px-5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg flex items-center gap-2 transition-colors shadow-sm"
                        >
                            <Search size={16} />
                            Search
                        </button>
                        <button
                            onClick={handleReset}
                            className="h-10 w-10 flex items-center justify-center text-foreground/60 hover:text-foreground hover:bg-foreground/5 border border-foreground/10 rounded-lg transition-colors"
                            title="Reset filters"
                        >
                            <RotateCcw size={16} />
                        </button>
                    </div>
                </div>

                {/* Table */}
                <div className="flex-1 min-h-0 bg-white dark:bg-[#1C1C1C] rounded-2xl border border-foreground/10 shadow-sm flex flex-col overflow-hidden">
                    <div className="flex-1 overflow-auto">
                        <table className="w-full text-left border-collapse">
                            <thead>
                                <tr className="border-b border-foreground/10">
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Timestamp</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">User</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Module</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Action</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10">Details</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-foreground/5">
                                {isLoading ? (
                                    <tr>
                                        <td colSpan={5} className="p-8 text-center text-foreground/50 text-sm">Loading logs...</td>
                                    </tr>
                                ) : logs.length === 0 ? (
                                    <tr>
                                        <td colSpan={5} className="p-8 text-center text-foreground/50 text-sm">No activity logs found.</td>
                                    </tr>
                                ) : (
                                    logs.map((log) => {
                                        const { dateStr, timeStr } = formatDateWithTime(log.time);
                                        return (
                                            <tr key={log.id} className="hover:bg-background transition-colors group">
                                                <td className="px-6 py-4">
                                                    <div className="flex items-center gap-3">
                                                        <div className="w-8 h-8 rounded-full bg-foreground/5 flex items-center justify-center shrink-0 group-hover:bg-blue-500/10 transition-colors">
                                                            <Clock size={14} className="text-foreground/40 group-hover:text-blue-500 transition-colors" />
                                                        </div>
                                                        <div>
                                                            <div className="text-xs font-semibold text-foreground/80">{dateStr}</div>
                                                            <div className="text-[10px] text-foreground/50">{timeStr}</div>
                                                        </div>
                                                    </div>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <div className="flex items-center gap-2">
                                                        <div className="w-6 h-6 rounded-full bg-blue-100 dark:bg-blue-900/30 flex items-center justify-center shrink-0 text-blue-600 dark:text-blue-400 font-medium text-[10px]">
                                                            {log.user_name ? log.user_name.charAt(0).toUpperCase() : "S"}
                                                        </div>
                                                        <span className="text-sm font-medium text-foreground/80">{log.user_name || "System"}</span>
                                                    </div>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-50 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-100 dark:border-indigo-500/20">
                                                        <FileText size={12} />
                                                        <span className="text-[11px] font-semibold tracking-wide">{log.module}</span>
                                                    </div>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <div className={cn(
                                                        "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border",
                                                        log.action.includes('delete') || log.action.includes('remove') 
                                                            ? "bg-red-50 dark:bg-red-500/10 text-red-600 dark:text-red-400 border-red-100 dark:border-red-500/20"
                                                            : log.action.includes('create') || log.action.includes('add')
                                                            ? "bg-emerald-50 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-100 dark:border-emerald-500/20"
                                                            : log.action.includes('update') || log.action.includes('edit')
                                                            ? "bg-amber-50 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-100 dark:border-amber-500/20"
                                                            : "bg-slate-50 dark:bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-100 dark:border-slate-500/20"
                                                    )}>
                                                        <div className="w-1.5 h-1.5 rounded-full bg-current opacity-60" />
                                                        <span className="text-[11px] font-semibold tracking-wide capitalize">
                                                            {log.action.replace(/_/g, ' ')}
                                                        </span>
                                                    </div>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <div className="text-[11px] font-mono text-foreground/60 max-w-[300px] truncate bg-foreground/5 px-2 py-1.5 rounded-md border border-foreground/10">
                                                        {log.meta_value ? JSON.stringify(log.meta_value) : "{}"}
                                                    </div>
                                                </td>
                                            </tr>
                                        );
                                    })
                                )}
                            </tbody>
                        </table>
                    </div>

                    {/* Pagination */}
                    {totalPages > 0 && (
                        <div className="px-6 py-4 border-t border-foreground/10 flex items-center justify-between bg-foreground/[0.01]">
                            <div className="text-xs text-foreground/60 font-medium">
                                Showing {total === 0 ? 0 : ((page - 1) * pageSize) + 1} to {Math.min(page * pageSize, total)} of {total} logs
                            </div>
                            <div className="flex gap-1.5">
                                <button
                                    onClick={() => setPage(p => Math.max(1, p - 1))}
                                    disabled={page === 1}
                                    className="px-3 py-1.5 rounded border border-foreground/10 text-xs font-semibold text-foreground/70 hover:bg-foreground/5 disabled:opacity-50 disabled:hover:bg-transparent transition-colors"
                                >
                                    Previous
                                </button>
                                <button
                                    onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                                    disabled={page === totalPages}
                                    className="px-3 py-1.5 rounded border border-foreground/10 text-xs font-semibold text-foreground/70 hover:bg-foreground/5 disabled:opacity-50 disabled:hover:bg-transparent transition-colors"
                                >
                                    Next
                                </button>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
