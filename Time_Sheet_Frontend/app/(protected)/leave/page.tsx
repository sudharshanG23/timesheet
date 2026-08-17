"use client";

import { useEffect, useState } from "react";
import { Calendar, Plus, FileText, CheckCircle, XCircle, Clock, Edit2, Trash2 } from "lucide-react";
import { clsx, type ClassValue } from "clsx";
import { getLeaveBalances, getLeaveRequests, createMockLeaveRequest, updateMockLeaveRequest, deleteMockLeaveRequest } from "@/services/leaveService";
import { LeaveBalance, LeaveRequest } from "@/types/leave";
import { getCurrentUser } from "@/services/auth";

function cn(...inputs: ClassValue[]) {
    return clsx(inputs);
}

export default function LeavePage() {
    const [balances, setBalances] = useState<LeaveBalance[]>([]);
    const [requests, setRequests] = useState<LeaveRequest[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isApplying, setIsApplying] = useState(false);
    
    // Modal state
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [editingId, setEditingId] = useState<string | null>(null);
    const [formData, setFormData] = useState({
        leave_type_id: "",
        start_date: new Date().toISOString().split('T')[0],
        end_date: new Date().toISOString().split('T')[0],
        reason: ""
    });

    const openCreateModal = () => {
        setEditingId(null);
        setFormData({
            leave_type_id: balances.length > 0 ? balances[0].leave_type_id : "",
            start_date: new Date().toISOString().split('T')[0],
            end_date: new Date().toISOString().split('T')[0],
            reason: ""
        });
        setIsModalOpen(true);
    };

    const openEditModal = (request: LeaveRequest) => {
        setEditingId(request.id);
        setFormData({
            leave_type_id: request.leave_type_id,
            start_date: request.start_date,
            end_date: request.end_date,
            reason: request.reason || ""
        });
        setIsModalOpen(true);
    };

    const handleDelete = async (id: string) => {
        if (!confirm("Are you sure you want to delete this leave request?")) return;
        try {
            await deleteMockLeaveRequest(id);
            await loadData();
        } catch (error) {
            console.error("Failed to delete request", error);
        }
    };



    const loadData = async () => {
        setIsLoading(true);
        try {
            const user = await getCurrentUser();
            const [balanceData, requestData] = await Promise.all([
                getLeaveBalances(),
                getLeaveRequests()
            ]);
            
            // Only show the user's own requests on their personal leave page
            const myRequests = requestData.filter((req) => user && req.user_id === user.id);
            
            setBalances(balanceData);
            setRequests(myRequests);
        } catch (error) {
            console.error("Failed to fetch leave data", error);
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        loadData();
    }, []);

    const handleApplyLeave = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsApplying(true);
        try {
            if (editingId) {
                await updateMockLeaveRequest(editingId, formData);
            } else {
                await createMockLeaveRequest(formData);
            }
            await loadData();
            setIsModalOpen(false);
        } catch (error) {
            console.error("Failed to apply/update leave", error);
        } finally {
            setIsApplying(false);
        }
    };

    return (
        <div className="w-full flex flex-col h-[calc(100vh-140px)] max-w-7xl mx-auto overflow-y-auto pr-2">
            {/* Header */}
            <div className="flex items-center justify-between shrink-0 mb-6">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
                        Leave Requests
                    </h1>
                    <p className="text-sm text-foreground/60 mt-1">
                        View your leave balances and request time off.
                    </p>
                </div>
                <div>
                    <button 
                        onClick={openCreateModal}
                        className="h-10 px-5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg flex items-center gap-2 transition-colors shadow-sm"
                    >
                        <Plus size={16} />
                        Apply Leave
                    </button>
                </div>
            </div>

            {/* Leave Balances Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6 shrink-0">
                {isLoading ? (
                    <div className="col-span-full text-sm text-foreground/50 py-4">Loading balances...</div>
                ) : balances.map(balance => (
                    <div key={balance.id} className="bg-white dark:bg-[#1C1C1C] rounded-xl border border-foreground/10 p-5 shadow-sm">
                        <div className="flex items-center justify-between mb-2">
                            <span className="text-sm font-semibold text-foreground/80">{balance.leave_type?.name}</span>
                            <div className="w-8 h-8 rounded-full bg-blue-50 dark:bg-blue-500/10 flex items-center justify-center text-blue-600 dark:text-blue-400">
                                <Calendar size={14} />
                            </div>
                        </div>
                        <div className="text-3xl font-bold text-foreground mb-1">{balance.closing_balance}</div>
                        <div className="text-[11px] text-foreground/50">Days Available (of {balance.accrued})</div>
                    </div>
                ))}
            </div>

            {/* Leave Requests Table */}
            <div className="flex-1 min-h-0 bg-white dark:bg-[#1C1C1C] rounded-2xl border border-foreground/10 shadow-sm flex flex-col overflow-hidden">
                <div className="px-6 py-4 border-b border-foreground/10 shrink-0">
                    <h2 className="text-sm font-semibold text-foreground/80">Recent Leave Requests</h2>
                </div>
                <div className="flex-1 overflow-auto">
                    <table className="w-full text-left border-collapse">
                        <thead>
                            <tr className="border-b border-foreground/10">
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Date Applied</th>
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Leave Type</th>
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-48">Period</th>
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 w-32">Days</th>
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10">Status</th>
                                <th className="px-6 py-4 text-[10px] font-bold text-foreground/50 uppercase tracking-wider sticky top-0 bg-white dark:bg-[#1C1C1C] z-10 text-right w-24">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-foreground/5">
                            {isLoading ? (
                                <tr>
                                    <td colSpan={5} className="p-8 text-center text-foreground/50 text-sm">Loading requests...</td>
                                </tr>
                            ) : requests.length === 0 ? (
                                <tr>
                                    <td colSpan={5} className="p-8 text-center text-foreground/50 text-sm">No leave requests found.</td>
                                </tr>
                            ) : (
                                requests.map((request) => (
                                    <tr key={request.id} className="hover:bg-background transition-colors group">
                                        <td className="px-6 py-4">
                                            <div className="flex items-center gap-3">
                                                <div className="w-8 h-8 rounded-full bg-foreground/5 flex items-center justify-center shrink-0 group-hover:bg-blue-500/10 transition-colors">
                                                    <Clock size={14} className="text-foreground/40 group-hover:text-blue-500 transition-colors" />
                                                </div>
                                                <div>
                                                    <div className="text-xs font-semibold text-foreground/80">{request.submitted_at ? new Date(request.submitted_at).toLocaleDateString() : "--"}</div>
                                                </div>
                                            </div>
                                        </td>
                                        <td className="px-6 py-4 text-sm font-medium text-foreground/80">
                                            {request.leave_type?.name || "Unknown"}
                                        </td>
                                        <td className="px-6 py-4 text-xs text-foreground/70">
                                            {request.start_date} to {request.end_date}
                                        </td>
                                        <td className="px-6 py-4 text-sm font-semibold text-foreground/80">
                                            {request.total_days}
                                        </td>
                                        <td className="px-6 py-4">
                                            <div className={cn(
                                                "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border",
                                                request.status === "approved" ? "bg-emerald-50 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-100 dark:border-emerald-500/20" :
                                                request.status === "rejected" ? "bg-red-50 dark:bg-red-500/10 text-red-600 dark:text-red-400 border-red-100 dark:border-red-500/20" :
                                                request.status === "pending" ? "bg-amber-50 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-100 dark:border-amber-500/20" :
                                                "bg-slate-50 dark:bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-100 dark:border-slate-500/20"
                                            )}>
                                                {request.status === "approved" && <CheckCircle size={12} />}
                                                {request.status === "rejected" && <XCircle size={12} />}
                                                {request.status === "pending" && <Clock size={12} />}
                                                <span className="text-[11px] font-semibold tracking-wide capitalize">
                                                    {request.status}
                                                </span>
                                            </div>
                                        </td>
                                        <td className="px-6 py-4 text-right">
                                            <div className="flex items-center justify-end gap-2">
                                                {request.status === "pending" && (
                                                    <>
                                                        <button 
                                                            onClick={() => openEditModal(request)}
                                                            className="p-1.5 text-foreground/40 hover:text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-500/10 rounded-md transition-colors"
                                                        >
                                                            <Edit2 size={14} />
                                                        </button>
                                                        <button 
                                                            onClick={() => handleDelete(request.id)}
                                                            className="p-1.5 text-foreground/40 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-md transition-colors"
                                                        >
                                                            <Trash2 size={14} />
                                                        </button>
                                                    </>
                                                )}
                                            </div>
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            </div>

            {/* Leave Application Modal */}
            {isModalOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
                    <div className="bg-white dark:bg-[#1C1C1C] rounded-2xl border border-foreground/10 shadow-2xl w-full max-w-md overflow-hidden">
                        <div className="px-6 py-4 border-b border-foreground/10 flex justify-between items-center">
                            <h2 className="text-lg font-bold text-foreground">{editingId ? "Edit Leave Request" : "Apply for Leave"}</h2>
                            <button onClick={() => setIsModalOpen(false)} className="text-foreground/50 hover:text-foreground">
                                <XCircle size={20} />
                            </button>
                        </div>
                        <form onSubmit={handleApplyLeave} className="p-6 flex flex-col gap-4">
                            <div>
                                <label className="block text-xs font-medium text-foreground/70 mb-1.5">Leave Type</label>
                                <select 
                                    className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                                    value={formData.leave_type_id}
                                    onChange={(e) => setFormData({...formData, leave_type_id: e.target.value})}
                                    required
                                >
                                    {balances.map(b => (
                                        <option key={b.leave_type_id} value={b.leave_type_id}>{b.leave_type?.name}</option>
                                    ))}
                                </select>
                            </div>
                            <div className="flex gap-4">
                                <div className="flex-1">
                                    <label className="block text-xs font-medium text-foreground/70 mb-1.5">Start Date</label>
                                    <input 
                                        type="date" 
                                        className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                                        value={formData.start_date}
                                        onChange={(e) => setFormData({...formData, start_date: e.target.value})}
                                        required
                                    />
                                </div>
                                <div className="flex-1">
                                    <label className="block text-xs font-medium text-foreground/70 mb-1.5">End Date</label>
                                    <input 
                                        type="date" 
                                        className="w-full h-10 px-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                                        value={formData.end_date}
                                        onChange={(e) => setFormData({...formData, end_date: e.target.value})}
                                        required
                                        min={formData.start_date}
                                    />
                                </div>
                            </div>
                            <div>
                                <label className="block text-xs font-medium text-foreground/70 mb-1.5">Reason</label>
                                <textarea 
                                    className="w-full p-3 rounded-lg border border-foreground/10 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 min-h-[100px] resize-none"
                                    placeholder="Briefly explain the reason for your leave..."
                                    value={formData.reason}
                                    onChange={(e) => setFormData({...formData, reason: e.target.value})}
                                    required
                                />
                            </div>
                            <div className="flex justify-end gap-3 mt-2">
                                <button 
                                    type="button" 
                                    onClick={() => setIsModalOpen(false)}
                                    className="h-10 px-5 text-foreground/70 hover:text-foreground text-sm font-medium rounded-lg transition-colors"
                                >
                                    Cancel
                                </button>
                                <button 
                                    type="submit"
                                    disabled={isApplying}
                                    className="h-10 px-5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium rounded-lg flex items-center gap-2 transition-colors shadow-sm"
                                >
                                    {isApplying ? "Submitting..." : "Submit Request"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
