"use client";

import { useEffect, useState } from "react";
import { Clock, Timer, LogIn, LogOut, FileText, Edit2, Trash2 } from "lucide-react";
import { clsx, type ClassValue } from "clsx";
import { getAttendanceRecords, clockIn, clockOut, updateAttendanceRecord, deleteAttendanceRecord } from "@/services/attendanceService";
import { AttendanceRecord } from "@/types/attendance";
import { Modal } from "@/components/ui/Modal";

function cn(...inputs: ClassValue[]) {
    return clsx(inputs);
}

export default function AttendancePage() {
    const [records, setRecords] = useState<AttendanceRecord[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isActionLoading, setIsActionLoading] = useState(false);
    const [editingRecord, setEditingRecord] = useState<AttendanceRecord | null>(null);
    const [editForm, setEditForm] = useState({ check_in_at: "", check_out_at: "", status: "" });

    const handleEditClick = (record: AttendanceRecord) => {
        setEditingRecord(record);
        setEditForm({
            check_in_at: record.check_in_at ? new Date(new Date(record.check_in_at).getTime() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "",
            check_out_at: record.check_out_at ? new Date(new Date(record.check_out_at).getTime() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "",
            status: record.status || ""
        });
    };

    const handleEditSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!editingRecord) return;
        setIsActionLoading(true);
        try {
            await updateAttendanceRecord(editingRecord.id, {
                check_in_at: editForm.check_in_at ? new Date(editForm.check_in_at).toISOString() : undefined,
                check_out_at: editForm.check_out_at ? new Date(editForm.check_out_at).toISOString() : undefined,
                status: editForm.status as any,
            });
            setEditingRecord(null);
            await loadRecords();
        } catch (error) {
            console.error("Edit failed", error);
        } finally {
            setIsActionLoading(false);
        }
    };

    const handleDeleteClick = async (recordId: string) => {
        if (!window.confirm("Are you sure you want to delete this attendance record?")) return;
        setIsActionLoading(true);
        try {
            await deleteAttendanceRecord(recordId);
            await loadRecords();
        } catch (error) {
            console.error("Delete failed", error);
        } finally {
            setIsActionLoading(false);
        }
    };

    const loadRecords = async () => {
        setIsLoading(true);
        try {
            const data = await getAttendanceRecords();
            setRecords(data);
        } catch (error) {
            console.error("Failed to fetch attendance records", error);
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        loadRecords();
    }, []);

    const handleClockIn = async () => {
        setIsActionLoading(true);
        try {
            await clockIn();
            await loadRecords(); // Refresh data
        } catch (error) {
            console.error("Clock In failed", error);
        } finally {
            setIsActionLoading(false);
        }
    };

    const handleClockOut = async () => {
        setIsActionLoading(true);
        try {
            await clockOut();
            await loadRecords(); // Refresh data
        } catch (error) {
            console.error("Clock Out failed", error);
        } finally {
            setIsActionLoading(false);
        }
    };

    return (
        <div className="w-full flex flex-col h-[calc(100vh-140px)] max-w-7xl mx-auto">
            <div className="flex-1 min-h-0 flex flex-col w-full gap-4">
                {/* Header */}
                <div className="flex items-center justify-between shrink-0">
                    <div>
                        <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
                            Attendance
                        </h1>
                        <p className="text-sm text-foreground/60 mt-1">
                            Manage your daily attendance and view history.
                        </p>
                    </div>
                    <div className="flex gap-3">
                        <button
                            onClick={handleClockIn}
                            disabled={isActionLoading}
                            className="h-10 px-5 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-sm font-medium rounded-lg flex items-center gap-2 transition-colors shadow-sm"
                        >
                            <LogIn size={16} />
                            Clock In
                        </button>
                        <button
                            onClick={handleClockOut}
                            disabled={isActionLoading}
                            className="h-10 px-5 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white text-sm font-medium rounded-lg flex items-center gap-2 transition-colors shadow-sm"
                        >
                            <LogOut size={16} />
                            Clock Out
                        </button>
                    </div>
                </div>

                {/* Table */}
                <div className="flex-1 min-h-0 bg-white dark:bg-[#1C1C1C] rounded-2xl border border-foreground/10 shadow-sm flex flex-col overflow-hidden mt-4">
                    <div className="flex-1 overflow-auto">
                        <table className="w-full text-left border-collapse">
                            <thead>
                                <tr className="border-b border-foreground/10">
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Date</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Check In</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Check Out</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Status</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10">Working Hours</th>
                                    <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-24">Actions</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-foreground/5">
                                {isLoading ? (
                                    <tr>
                                        <td colSpan={6} className="p-8 text-center text-foreground/50 text-sm">Loading attendance...</td>
                                    </tr>
                                ) : records.length === 0 ? (
                                    <tr>
                                        <td colSpan={6} className="p-8 text-center text-foreground/50 text-sm">No attendance records found.</td>
                                    </tr>
                                ) : (
                                    records.map((record) => (
                                        <tr key={record.id} className="hover:bg-background transition-colors group">
                                            <td className="px-6 py-4">
                                                <div className="flex items-center gap-3">
                                                    <div className="w-8 h-8 rounded-full bg-foreground/5 flex items-center justify-center shrink-0 group-hover:bg-blue-500/10 transition-colors">
                                                        <Clock size={14} className="text-foreground/40 group-hover:text-blue-500 transition-colors" />
                                                    </div>
                                                    <div>
                                                        <div className="text-xs font-semibold text-foreground/80">{record.date}</div>
                                                    </div>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 text-sm font-medium text-foreground/80">
                                                {record.check_in_at ? new Date(record.check_in_at).toLocaleTimeString() : "--:--"}
                                            </td>
                                            <td className="px-6 py-4 text-sm font-medium text-foreground/80">
                                                {record.check_out_at ? new Date(record.check_out_at).toLocaleTimeString() : "--:--"}
                                            </td>
                                            <td className="px-6 py-4">
                                                <div className={cn(
                                                    "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border",
                                                    record.status === "present" ? "bg-emerald-50 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-100 dark:border-emerald-500/20" :
                                                    record.status === "absent" ? "bg-red-50 dark:bg-red-500/10 text-red-600 dark:text-red-400 border-red-100 dark:border-red-500/20" :
                                                    "bg-slate-50 dark:bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-100 dark:border-slate-500/20"
                                                )}>
                                                    <div className="w-1.5 h-1.5 rounded-full bg-current opacity-60" />
                                                    <span className="text-[11px] font-semibold tracking-wide capitalize">
                                                        {record.status || "Unknown"}
                                                    </span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4">
                                                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-50 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-100 dark:border-indigo-500/20">
                                                    <Timer size={12} />
                                                    <span className="text-[11px] font-semibold tracking-wide">{record.working_hours || 0} hrs</span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4">
                                                <div className="flex items-center gap-1">
                                                    <button
                                                        onClick={() => handleEditClick(record)}
                                                        className="p-1.5 text-foreground/50 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-500/10 rounded-md transition-colors"
                                                    >
                                                        <Edit2 size={16} />
                                                    </button>
                                                    <button
                                                        onClick={() => handleDeleteClick(record.id)}
                                                        className="p-1.5 text-foreground/50 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-md transition-colors"
                                                    >
                                                        <Trash2 size={16} />
                                                    </button>
                                                </div>
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>

            <Modal
                isOpen={!!editingRecord}
                onClose={() => setEditingRecord(null)}
                title="Edit Attendance"
            >
                <form onSubmit={handleEditSubmit} className="space-y-4">
                    <div>
                        <label className="block text-sm font-medium text-foreground mb-1">Check In Time</label>
                        <input
                            type="datetime-local"
                            value={editForm.check_in_at}
                            onChange={(e) => setEditForm(prev => ({ ...prev, check_in_at: e.target.value }))}
                            className="w-full h-10 px-3 bg-white dark:bg-[#1C1C1C] border border-foreground/20 rounded-lg text-sm focus:outline-none focus:border-foreground/50 text-foreground"
                        />
                    </div>
                    <div>
                        <label className="block text-sm font-medium text-foreground mb-1">Check Out Time</label>
                        <input
                            type="datetime-local"
                            value={editForm.check_out_at}
                            onChange={(e) => setEditForm(prev => ({ ...prev, check_out_at: e.target.value }))}
                            className="w-full h-10 px-3 bg-white dark:bg-[#1C1C1C] border border-foreground/20 rounded-lg text-sm focus:outline-none focus:border-foreground/50 text-foreground"
                        />
                    </div>
                    <div>
                        <label className="block text-sm font-medium text-foreground mb-1">Status</label>
                        <select
                            value={editForm.status}
                            onChange={(e) => setEditForm(prev => ({ ...prev, status: e.target.value }))}
                            className="w-full h-10 px-3 bg-white dark:bg-[#1C1C1C] border border-foreground/20 rounded-lg text-sm focus:outline-none focus:border-foreground/50 text-foreground"
                        >
                            <option value="present">Present</option>
                            <option value="absent">Absent</option>
                            <option value="half_day">Half Day</option>
                            <option value="on_leave">On Leave</option>
                        </select>
                    </div>
                    <div className="flex justify-end gap-3 pt-4 border-t border-foreground/10">
                        <button
                            type="button"
                            onClick={() => setEditingRecord(null)}
                            className="px-4 py-2 text-sm font-medium text-foreground bg-foreground/5 hover:bg-foreground/10 rounded-lg transition-colors"
                        >
                            Cancel
                        </button>
                        <button
                            type="submit"
                            disabled={isActionLoading}
                            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded-lg transition-colors"
                        >
                            Save Changes
                        </button>
                    </div>
                </form>
            </Modal>
        </div>
    );
}
