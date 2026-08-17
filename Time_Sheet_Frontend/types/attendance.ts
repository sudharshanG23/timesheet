export interface AttendanceShift {
    id: string;
    organization_id: number;
    name: string;
    code?: string;
    start_time: string;
    end_time: string;
    break_minutes: number;
    grace_minutes: number;
    working_days?: number[];
    is_active: boolean;
    created_at: string;
    updated_at: string;
}

export interface AttendanceRecord {
    id: string;
    organization_id: number;
    user_id: number;
    shift_id?: string;
    date: string;
    check_in_at?: string;
    check_out_at?: string;
    source?: string;
    status?: "present" | "absent" | "half_day" | "late" | "on_leave" | "holiday" | "weekend";
    working_hours?: number;
    late_minutes: number;
    early_leave_minutes: number;
    is_regularized: boolean;
    notes?: string;
    created_at: string;
    updated_at: string;
}

export interface AttendanceRegularizationRequest {
    id: string;
    organization_id: number;
    attendance_record_id: string;
    user_id: number;
    requested_check_in?: string;
    requested_check_out?: string;
    reason: string;
    status: "pending" | "approved" | "rejected";
    decided_by?: number;
    decided_at?: string;
    created_at: string;
    updated_at: string;
}
