export interface LeaveType {
    id: string;
    organization_id: number;
    name: string;
    code: string;
    is_paid: boolean;
    accrual_frequency?: "monthly" | "yearly" | "none";
    accrual_amount?: number;
    max_balance?: number;
    carry_forward_limit?: number;
    requires_document: boolean;
    color?: string;
    is_active: boolean;
    created_at: string;
    updated_at: string;
}

export interface LeaveBalance {
    id: string;
    organization_id: number;
    user_id: number;
    leave_type_id: string;
    period_year: number;
    opening_balance: number;
    accrued: number;
    used: number;
    adjusted: number;
    closing_balance: number;
    updated_at: string;
    
    // Optional joined data
    leave_type?: LeaveType;
}

export interface LeaveRequest {
    id: string;
    organization_id: number;
    user_id: number;
    leave_type_id: string;
    start_date: string;
    end_date: string;
    is_half_day: boolean;
    total_days: number;
    reason?: string;
    status: "draft" | "pending" | "approved" | "rejected" | "cancelled";
    current_approval_level: number;
    required_approval_levels: number;
    submitted_at?: string;
    decided_at?: string;
    created_at: string;
    updated_at: string;
    
    // Optional joined data
    leave_type?: LeaveType;
    user?: {
        id: number;
        first_name: string;
        last_name: string;
        email: string;
    };
}
