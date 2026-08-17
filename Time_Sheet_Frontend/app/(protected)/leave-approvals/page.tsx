"use client";

import { useEffect, useState } from "react";
import { CheckCircle, XCircle, Clock } from "lucide-react";
import { clsx, type ClassValue } from "clsx";
import { getLeaveRequests, approveLeaveRequest, rejectLeaveRequest } from "@/services/leaveService";
import { LeaveRequest } from "@/types/leave";
import { getCurrentUser, type User } from "@/services/auth";

function cn(...inputs: ClassValue[]) {
    return clsx(inputs);
}

export default function LeaveApprovalsPage() {
    const [requests, setRequests] = useState<LeaveRequest[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [currentUser, setCurrentUser] = useState<User | null>(null);

    const loadData = async () => {
        setIsLoading(true);
        try {
            const user = await getCurrentUser();
            setCurrentUser(user);

            const requestData = await getLeaveRequests();
            // Filter to only show pending requests submitted by OTHERS
            const pendingApprovals = requestData.filter(
                (req) => req.status === "pending" && user && req.user_id !== user.id
            );
            setRequests(pendingApprovals);
        } catch (error) {
            console.error("Failed to fetch leave approvals", error);
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        loadData();
    }, []);

    const handleApprove = async (id: string) => {
        try {
            await approveLeaveRequest(id);
            await loadData();
        } catch (error) {
            console.error("Failed to approve request", error);
        }
    };

    const handleReject = async (id: string) => {
        try {
            await rejectLeaveRequest(id);
            await loadData();
        } catch (error) {
            console.error("Failed to reject request", error);
        }
    };

    if (isLoading) {
        return (
            <div className="flex h-full items-center justify-center">
                <div className="h-8 w-8 animate-spin rounded-full border-4 border-blue-500 border-t-transparent" />
            </div>
        );
    }

    return (
        <div className="flex h-full flex-col p-8">
            <div className="mb-8 flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight text-foreground">Leave Approvals</h1>
                    <p className="text-sm text-foreground/60">Review and process leave requests from your team.</p>
                </div>
                <div className="flex items-center gap-2 rounded-full bg-blue-50 px-4 py-2 text-sm font-medium text-blue-600 dark:bg-blue-500/10">
                    <Clock size={16} />
                    {requests.length} Pending
                </div>
            </div>

            <div className="flex-1 overflow-hidden rounded-xl border border-foreground/10 bg-background/50 backdrop-blur-xl">
                {requests.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center text-foreground/40">
                        <CheckCircle size={48} className="mb-4 opacity-20" />
                        <p>No pending leave requests to approve.</p>
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="bg-foreground/5 text-xs font-semibold uppercase tracking-wider text-foreground/50">
                                <tr>
                                    <th className="px-6 py-4">Employee</th>
                                    <th className="px-6 py-4">Leave Type</th>
                                    <th className="px-6 py-4">Period</th>
                                    <th className="px-6 py-4">Days</th>
                                    <th className="px-6 py-4">Reason</th>
                                    <th className="px-6 py-4 text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-foreground/5">
                                {requests.map((request) => (
                                    <tr key={request.id} className="hover:bg-foreground/5 transition-colors">
                                        <td className="px-6 py-4">
                                            <div className="font-medium text-foreground">
                                                {request.user?.first_name} {request.user?.last_name}
                                            </div>
                                            <div className="text-xs text-foreground/50">
                                                ID: {request.user?.id} | {request.user?.email}
                                            </div>
                                        </td>
                                        <td className="px-6 py-4 font-medium">{request.leave_type?.name}</td>
                                        <td className="px-6 py-4 text-foreground/70">
                                            {request.start_date} to {request.end_date}
                                        </td>
                                        <td className="px-6 py-4 text-foreground/70">{request.total_days}</td>
                                        <td className="px-6 py-4">
                                            <p className="max-w-xs truncate text-foreground/70" title={request.reason}>
                                                {request.reason || "-"}
                                            </p>
                                        </td>
                                        <td className="px-6 py-4 text-right">
                                            <div className="flex items-center justify-end gap-2">
                                                <button 
                                                    onClick={() => handleApprove(request.id)}
                                                    className="flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-600 transition-colors hover:bg-emerald-100 dark:bg-emerald-500/10 dark:hover:bg-emerald-500/20"
                                                >
                                                    <CheckCircle size={14} /> Accept
                                                </button>
                                                <button 
                                                    onClick={() => handleReject(request.id)}
                                                    className="flex items-center gap-1.5 rounded-lg bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-600 transition-colors hover:bg-red-100 dark:bg-red-500/10 dark:hover:bg-red-500/20"
                                                >
                                                    <XCircle size={14} /> Reject
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
