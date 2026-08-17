import { AttendanceRecord, AttendanceShift, AttendanceRegularizationRequest } from "@/types/attendance";
import { apiGet, apiPost } from "./api";

// In-memory mock data
let mockRecords: AttendanceRecord[] = [
    {
        id: "1",
        organization_id: 1,
        user_id: 1,
        date: new Date().toISOString().split('T')[0],
        check_in_at: new Date(new Date().setHours(9, 0, 0, 0)).toISOString(),
        status: "present",
        working_hours: 4,
        late_minutes: 0,
        early_leave_minutes: 0,
        is_regularized: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
    },
    {
        id: "2",
        organization_id: 1,
        user_id: 1,
        date: new Date(Date.now() - 86400000).toISOString().split('T')[0],
        check_in_at: new Date(new Date(Date.now() - 86400000).setHours(9, 5, 0, 0)).toISOString(),
        check_out_at: new Date(new Date(Date.now() - 86400000).setHours(18, 0, 0, 0)).toISOString(),
        status: "present",
        working_hours: 8,
        late_minutes: 5,
        early_leave_minutes: 0,
        is_regularized: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
    }
];

export async function getAttendanceRecords(): Promise<AttendanceRecord[]> {
    // Return a copy sorted by most recently updated
    return [...mockRecords].sort((a, b) => new Date(b.updated_at || b.created_at).getTime() - new Date(a.updated_at || a.created_at).getTime());
}

export async function clockIn(): Promise<AttendanceRecord> {
    const newRecord: AttendanceRecord = {
        id: `new_${Date.now()}`,
        organization_id: 1,
        user_id: 1,
        date: new Date().toISOString().split('T')[0],
        check_in_at: new Date().toISOString(),
        status: "present",
        working_hours: 0,
        late_minutes: 0,
        early_leave_minutes: 0,
        is_regularized: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
    };
    mockRecords.push(newRecord);
    return newRecord;
}

export async function clockOut(): Promise<AttendanceRecord> {
    const today = new Date().toISOString().split('T')[0];
    const index = mockRecords.findIndex(r => r.date === today && !r.check_out_at);
    
    if (index !== -1) {
        mockRecords[index].check_out_at = new Date().toISOString();
        mockRecords[index].working_hours = 8;
        mockRecords[index].updated_at = new Date().toISOString();
        return mockRecords[index];
    }
    
    const newRecord: AttendanceRecord = {
        id: `new_${Date.now()}`,
        organization_id: 1,
        user_id: 1,
        date: today,
        check_in_at: new Date(new Date().setHours(9, 0, 0, 0)).toISOString(),
        check_out_at: new Date().toISOString(),
        status: "present",
        working_hours: 8,
        late_minutes: 0,
        early_leave_minutes: 0,
        is_regularized: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
    };
    mockRecords.push(newRecord);
    return newRecord;
}

export async function updateAttendanceRecord(id: string, updates: Partial<AttendanceRecord>): Promise<AttendanceRecord> {
    const index = mockRecords.findIndex(r => r.id === id);
    if (index !== -1) {
        mockRecords[index] = { ...mockRecords[index], ...updates, updated_at: new Date().toISOString() };
        return mockRecords[index];
    }
    throw new Error("Record not found");
}

export async function deleteAttendanceRecord(id: string): Promise<void> {
    const index = mockRecords.findIndex(r => r.id === id);
    if (index !== -1) {
        mockRecords.splice(index, 1);
        return;
    }
    throw new Error("Record not found");
}
