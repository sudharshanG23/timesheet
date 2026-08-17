import { LeaveBalance, LeaveRequest, LeaveType } from "@/types/leave";
import { apiGet, apiPost, apiPut, apiDelete } from "@/services/api";

export async function getLeaveBalances(): Promise<LeaveBalance[]> {
    return apiGet<LeaveBalance[]>("/api/leave/balances");
}

export async function getLeaveRequests(): Promise<LeaveRequest[]> {
    return apiGet<LeaveRequest[]>("/api/leave/requests");
}

export async function createLeaveRequest(data: { leave_type_id: string; start_date: string; end_date: string; reason: string }): Promise<LeaveRequest> {
    return apiPost<LeaveRequest>("/api/leave/requests", data);
}

export async function approveLeaveRequest(id: string): Promise<LeaveRequest> {
    return apiPut<LeaveRequest>(`/api/leave/requests/${id}/approve`, {});
}

export async function rejectLeaveRequest(id: string): Promise<LeaveRequest> {
    return apiPut<LeaveRequest>(`/api/leave/requests/${id}/reject`, {});
}

export async function getLeaveTypes(): Promise<LeaveType[]> {
    return apiGet<LeaveType[]>("/api/leave/types");
}

// Keep the mock signatures for backward compatibility if needed, but route to real API
export async function createMockLeaveRequest(data?: { leave_type_id: string; start_date: string; end_date: string; reason: string }): Promise<LeaveRequest> {
    if (!data) {
        throw new Error("Data is required to create a real leave request");
    }
    return createLeaveRequest(data);
}

export async function updateMockLeaveRequest(id: string, data: { leave_type_id: string; start_date: string; end_date: string; reason: string }): Promise<LeaveRequest> {
    // Backend doesn't support generic update yet, but we'll stub it
    throw new Error("Updating leave requests is not implemented on the backend yet.");
}

export async function deleteMockLeaveRequest(id: string): Promise<void> {
    return apiDelete(`/api/leave/requests/${id}`);
}
