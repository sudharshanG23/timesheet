export interface BaseEntity {
  id: number;
  status: number;
  is_deleted: number;
  created_at?: string | null;
  updated_at?: string | null;
  deleted_at?: string | null;
}

export interface Organization extends BaseEntity {
  name: string;
  slug?: string;
  domain?: string | null;
  timezone?: string | null;
  currency?: string | null;
  subscription_plan?: string | null;
  subscription_status?: number | null;
  billing_cycle_start?: string | null;
}

export interface OrganizationCreate {
  name: string;
  domain?: string | null;
  timezone?: string | null;
  currency?: string | null;
  subscription_plan?: string | null;
  subscription_status?: number | null;
  billing_cycle_start?: string | null;
  status?: number;
}

export interface ActivityLog {
  id: string;
  organization_id?: number | null;
  module: string;
  action: string;
  user_id?: number | null;
  user_name?: string | null;
  time?: string | null;
  meta_value?: Record<string, any> | null;
}

export type OrganizationUpdate = Partial<OrganizationCreate>;

export interface Permission {
  id: number;
  key: string;
  name?: string | null;
  display_name?: string | null;
  description?: string | null;
  resource_type?: string | null;
  action?: string | null;
  category?: string | null;
}

export interface Role extends BaseEntity {
  organization_id: number;
  name: string;
  slug?: string;
  accessible_pages?: string | string[];
  is_admin_role?: number;
  permissions?: Permission[];
  permission_ids?: number[];
  permission_keys?: string[];
  created_by_name?: string | null;
  updated_by_name?: string | null;
}

export interface RoleCreate {
  name: string;
  accessible_pages?: string | string[];
  status?: number;
  is_admin_role?: number;
  permission_ids?: number[];
  permission_keys?: string[];
}

export type RoleUpdate = Partial<RoleCreate>;

export interface DepartmentCategory extends BaseEntity {
  organization_id: number;
  name: string;
  slug?: string;
  created_by_name?: string | null;
  updated_by_name?: string | null;
}

export interface DepartmentCategoryCreate {
  name: string;
  status?: number;
}

export type DepartmentCategoryUpdate = Partial<DepartmentCategoryCreate>;

export interface Department extends BaseEntity {
  organization_id: number;
  dept_code?: string | null;
  name: string;
  slug?: string;
  description?: string | null;
  category_id?: number | null;
  parent_department_id?: number | null;
  manager_id?: number | null;
  manager_ids?: number[];
  created_by?: number | null;
  updated_by?: number | null;
  created_by_name?: string | null;
  updated_by_name?: string | null;
  // Enriched fields from API
  category_name?: string | null;
  parent_department_name?: string | null;
  manager_name?: string | null;
  manager_names?: string[];
  active_user_count?: number;
}

export interface DepartmentCreate {
  name: string;
  description?: string | null;
  category_id?: number | null;
  parent_department_id?: number | null;
  manager_id?: number | null;
  status?: number;
}

export type DepartmentUpdate = Partial<DepartmentCreate>;

/** Represents a user shaped as a department member (used in member panels). */
export interface DepartmentMember {
  id: number;
  full_name: string;
  employee_code?: string | null;
  position?: string | null;   // maps to designation
  role?: string | null;       // maps to role_name
  is_primary?: boolean;
  start_date?: string | null;
  employee_name?: string | null;
}

/** Represents a project shaped for the department projects panel. */
export interface DepartmentProject {
  id: number;
  name: string;
  managed_by?: string | null;   // maps to project_manager_name
  business_sector?: string | null;
  status: string;               // human-readable status string
}

export interface User extends BaseEntity {
  organization_id: number;
  name: string;
  first_name?: string | null;
  middle_name?: string | null;
  last_name?: string | null;
  slug?: string;
  email: string;
  role_id?: number | null;
  user_roles?: number | null;
  role_ids?: number[];
  primary_role_id?: number | null;
  roles?: Role[];
  department_id?: number | null;
  designation?: string | null;
  hourly_rate?: number | string | null;
  cost?: number | string | null;
  country_code?: string | null;
  employment_type?: string | null;
  last_login_at?: string | null;
  created_by_name?: string | null;
  updated_by_name?: string | null;
  // Enriched fields from API
  full_name?: string | null;
  role?: string | null;
  role_name?: string | null;
  role_slug?: string | null;
  department_name?: string | null;
  organization_name?: string | null;
  accessible_pages?: string[] | null;
  is_admin?: number | null;
}

export interface UserCreate {
  name: string;
  first_name?: string | null;
  middle_name?: string | null;
  last_name?: string | null;
  report_to?: number | null;
  employee_id_display?: string | null;
  email: string;
  password?: string | null;
  role_id?: number | null;
  user_roles?: number | null;
  role_ids?: number[];
  primary_role_id?: number | null;
  department_id?: number | null;
  designation?: string | null;
  hourly_rate?: number | null;
  cost?: number | null;
  country_code?: string | null;
  employment_type?: string | null;
  status?: number;
}

export interface UserUpdate {
  name?: string;
  first_name?: string | null;
  middle_name?: string | null;
  last_name?: string | null;
  email?: string;
  role_id?: number | null;
  user_roles?: number | null;
  role_ids?: number[];
  primary_role_id?: number | null;
  department_id?: number | null;
  designation?: string | null;
  hourly_rate?: number | null;
  cost?: number | null;
  country_code?: string | null;
  employment_type?: string | null;
  status?: number;
}

export interface ProjectUser extends BaseEntity {
  organization_id: number;
  project_id: number;
  user_id: number;
  role_id?: number | null;
  reporting_to?: number | null;
  user_name?: string;
  project_name?: string;
  role_name?: string;
  reporting_to_name?: string | null;
}

export interface ProjectInvite {
  id: number;
  organization_id: number;
  project_id: number;
  project_name?: string | null;
  email: string;
  role_id: number;
  reporting_to?: number | null;
  reporting_to_name?: string | null;
  role_name?: string | null;
  status: "pending" | "accepted" | "expired" | "cancelled" | string;
  invite_date: string;
  expire_date: string;
  invited_by?: number | null;
  invited_by_name?: string | null;
  created_at: string;
  updated_at: string;
  email_sent?: boolean | null;
}

export interface ProjectInvitePublic {
  organization_id: number;
  organization_name?: string | null;
  project_id: number;
  project_name?: string | null;
  email: string;
  role_id: number;
  role_name?: string | null;
  status: "pending" | "accepted" | "expired" | "cancelled" | string;
  invite_date: string;
  expire_date: string;
  invited_by_name?: string | null;
  has_existing_account?: boolean;
}

export interface ProjectInviteAcceptResponse {
  message: string;
  invite_status: string;
  project_user_id: number;
  project_id: number;
}

export interface ProjectReportingOption {
  id: number;
  name: string;
  role_name?: string | null;
}

export interface HelpCategory {
  id: number;
  status?: number | null;
  is_deleted?: number | null;
  title: string;
  slug?: string | null;
  parent_id?: number | null;
  sort_order?: number;
  is_active?: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface HelpArticle {
  id: number;
  status?: number | null;
  is_deleted?: number | null;
  title: string;
  slug?: string | null;
  category_id: number;
  content: string;
  attachments?: string | null;
  sort_order?: number;
  is_published?: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface Country extends BaseEntity {
  id_code: string;
  name: string;
}

export interface Client extends BaseEntity {
  organization_id: number;
  client_id: string;
  name: string;
  short_name?: string | null;
  description?: string | null;
  slug?: string;
  alias?: string | null;
  contact_person?: string | null;
  email?: string | null;
  phone?: string | null;
  billing_address?: string | null;
  region?: string | null;
  business_sector?: string | null;
  notes?: string | null;
  contacts?: string | null;
  contact_numbers?: string[] | null;
  country_id?: number | null;
  country_name?: string | null;
  country?: Country | null;
  created_by_name?: string | null;
  updated_by_name?: string | null;
}

/** A project shaped for the client's related-projects panel. */
export interface ClientProject {
  id: number;
  name: string;
  managed_by?: string | null;    // project_manager_name
  business_sector?: string | null;
  status: string;                // human-readable
}

export interface ClientCreate {
  client_id: string;
  name: string;
  short_name?: string | null;
  description?: string | null;
  contact_person?: string | null;
  email?: string | null;
  phone?: string | null;
  billing_address?: string | null;
  country_id?: number | null;
  status?: number;
}

export type ClientUpdate = Partial<ClientCreate>;

export interface ProjectType extends BaseEntity {
  organization_id: number;
  name: string;
  slug?: string;
  created_by_name?: string | null;
  updated_by_name?: string | null;
}

export interface ProjectTypeCreate {
  name: string;
  status?: number;
}

export type ProjectTypeUpdate = Partial<ProjectTypeCreate>;

export interface ProjectSetting {
    id: number;
    project_id: number;
    milestone: number;
    epic: number;
    sprint: number;
    timesheet: number;
    task: number;
}

export interface Project extends BaseEntity {
  organization_id: number;
  name: string;
  short_name?: string | null;
  country_code?: string | null;
  slug?: string;
  code?: string | null;
  client_id?: number | null;
  project_type_id?: number | null;
  description?: string | null;
  billing_type?: string | null;
  budget_hours?: number | string | null;
  budget_cost?: number | string | null;
  start_date?: string | null;
  end_date?: string | null;
  notes?: string | null;
  project_manager_id?: number | null;
  created_by_name?: string | null;
  updated_by_name?: string | null;
  member_count?: number;
  // Enriched fields from API
  client_name?: string | null;
  project_type_name?: string | null;
  project_manager_name?: string | null;
  project_managers?: Array<{
    id?: number | string | null;
    employee_name?: string | null;
    full_name?: string | null;
    role?: string | null;
  }>;
  settings?: ProjectSetting | null;
}

export interface ProjectCreate {
  name: string;
  short_name?: string | null;
  country_code?: string | null;
  code?: string | null;
  client_id?: number | null;
  project_type_id?: number | null;
  description?: string | null;
  billing_type?: string | null;
  budget_hours?: number | null;
  budget_cost?: number | null;
  start_date?: string | null;
  end_date?: string | null;
  project_manager_id?: number | null;
  status?: number;
  settings?: ProjectSetting | null;
}

export type ProjectUpdate = Partial<ProjectCreate>;

export interface Milestone extends BaseEntity {
  project_id: number;
  name: string;
  slug?: string;
  description?: string | null;
  start_date?: string | null;
  due_date?: string | null;
  budget_hours?: number | string | null;
  // Enriched fields from API
  project_name?: string | null;
}

export interface MilestoneCreate {
  project_id: number;
  name: string;
  description?: string | null;
  start_date?: string | null;
  due_date?: string | null;
  budget_hours?: number | null;
  status?: number;
}

export type MilestoneUpdate = Partial<MilestoneCreate>;

export interface Task extends BaseEntity {
  project_id: number;
  milestone_id?: number | null;
  sprint_id?: number | null;
  epic_id?: string | null;
  parent_task_id?: number | null;
  status_id?: number | null;
  name: string;
  description?: string | null;
  assigned_to?: number | null;
  created_by?: number | null;
  reporting_to?: number | null;
  assignment_status?: number | null;
  estimated_hours?: number | string | null;
  priority?: number | null;
  start_date?: string | null;
  due_date?: string | null;
  // Enriched fields from API
  project_name?: string | null;
  milestone_name?: string | null;
  assignee_name?: string | null;
  sprint_name?: string | null;
  epic_name?: string | null;
  status_name?: string | null;
  status_color?: string | null;
  created_by_name?: string | null;
  reporting_to_name?: string | null;
  parent_task_name?: string | null;
  attachment_count?: number;
}

export interface TaskCreate {
  project_id: number;
  milestone_id?: number | null;
  sprint_id?: number | null;
  epic_id?: string | null;
  parent_task_id?: number | null;
  status_id?: number | null;
  status?: number;
  name: string;
  description?: string | null;
  assigned_to?: number | null;
  created_by?: number | null;
  reporting_to?: number | null;
  assignment_status?: number | null;
  estimated_hours?: number | null;
  priority?: number | null;
  start_date?: string | null;
  due_date?: string | null;
}

export type TaskUpdate = Partial<TaskCreate>;

export interface TaskAssignmentLog {
  id: number;
  organization_id?: number | null;
  task_id?: number | null;
  from_user_id?: number | null;
  to_user_id?: number | null;
  action?: number | null;
  remarks?: string | null;
  created_at?: string | null;
  from_user_name?: string | null;
  to_user_name?: string | null;
}

// ─── Task Detail Sub-Resources ──────────────────────────────────────────────

export interface CommentReaction {
  emoji: string;
  reaction?: string;
  count: number;
  reacted?: boolean;
}

export interface TaskComment {
  id: number;
  task_id: number;
  user_id: number;
  comment: string;
  content?: string | null;
  parent_id?: number | null;
  parent_comment_id?: number | null;
  status?: number;
  is_deleted?: number;
  created_at?: string | null;
  updated_at?: string | null;
  user_name?: string | null;
  author_name?: string | null;
  replies_count?: number;
  reactions?: CommentReaction[];
  reaction_counts?: Record<string, number>;
  user_reactions?: string[];
}

export interface TaskCommentCreate {
  comment?: string;
  content?: string;
  parent_id?: number | null;
  parent_comment_id?: number | null;
}

export interface TaskAttachment {
  id: number;
  task_id: number;
  uploaded_by: number;
  file_name?: string | null;
  file_path?: string | null;
  file_type?: string | null;
  file_size?: number | null;
  created_at?: string | null;
  user_name?: string | null;
}

export interface TaskActivity {
  id: string;
  task_id: number;
  user_id: number;
  action: string;
  field_name?: string | null;
  old_value?: string | null;
  new_value?: string | null;
  created_at?: string | null;
  user_name?: string | null;
}

export interface TaskStatusLog {
  id: number;
  task_id: number;
  from_status_id?: number | null;
  to_status_id?: number | null;
  changed_by?: number | null;
  changed_at?: string | null;
  created_at?: string | null;
  from_status_name?: string | null;
  to_status_name?: string | null;
  changed_by_name?: string | null;
}

export interface TaskTimeLog {
  id: number | string;
  task_id: number;
  user_id: number;
  start_time?: string | null;
  end_time?: string | null;
  duration?: number | null;
  description?: string | null;
  created_at?: string | null;
  user_name?: string | null;
}

export interface Holiday extends BaseEntity {
  organization_id: number;
  name: string;
  slug?: string;
  date: string;
}

export interface HolidayCreate {
  name: string;
  date: string;
  status?: number;
}

export type HolidayUpdate = Partial<HolidayCreate>;

export interface Sprint extends BaseEntity {
  organization_id: number;
  project_id: number;
  name: string;
  slug?: string;
  milestone_id?: number | null;
  goal?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  // Enriched
  project_name?: string | null;
  milestone_name?: string | null;
}

export interface SprintCreate {
  project_id: number;
  milestone_id?: number | null;
  name: string;
  goal?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  status?: number;
}

export type SprintUpdate = Partial<SprintCreate>;

export interface Epic {
    id: string;
    project_id: number;
    name: string;
    slug?: string;
    sprint_id?: number | null;
    description?: string | null;
    start_date?: string | null;
    target_date?: string | null;
    end_date?: string | null;
    status?: string | null;
    created_at?: string | null;
    updated_at?: string | null;
    project_name?: string | null;
    sprint_name?: string | null;
}

export interface EpicCreate {
  project_id: number;
  sprint_id?: number | null;
  name: string;
  description?: string | null;
  start_date?: string | null;
  target_date?: string | null;
  end_date?: string | null;
  status?: string | null;
}

export type EpicUpdate = Partial<EpicCreate>;

export interface TaskStatusBoard extends BaseEntity {
  organization_id: number;
  name: string;
  slug?: string;
  sequence?: number | null;
  color?: string | null;
  created_by_name?: string | null;
  updated_by_name?: string | null;
}

export interface TaskStatusBoardCreate {
  name: string;
  sequence?: number | null;
  color?: string | null;
  status?: number;
}

export type TaskStatusBoardUpdate = Partial<TaskStatusBoardCreate>;

export interface OrgSetting extends BaseEntity {
  organization_id: number;
  key: string;
  slug?: string;
  value: string;
}

export interface OrgSettingCreate {
  key: string;
  value: string;
  status?: number;
}

export type OrgSettingUpdate = Partial<OrgSettingCreate>;

export interface TimesheetEntry extends BaseEntity {
  organization_id: number;
  user_id: number;
  project_id: number;
  task_id?: number | null;
  date: string;
  hours_logged: number | string;
  description?: string | null;
  billable: number;
  approved_by?: number | null;
  approved_at?: string | null;
  rejection_reason?: string | null;
  // Enriched fields from API
  user_name?: string | null;
  project_name?: string | null;
  task_name?: string | null;
}

export interface TimesheetEntryCreate {
  date: string;
  project_id: number;
  task_id?: number | null;
  hours_logged: number;
  description?: string | null;
  billable?: number;
  status?: number;
}

export type TimesheetEntryUpdate = Partial<TimesheetEntryCreate>;

export interface WeeklyTimesheetRow {
  line_key?: string | null;
  project_id?: number | null;
  task_id?: number | null;
  project_name?: string | null;
  task_name?: string | null;
  milestone_id?: number | null;
  milestone_name?: string | null;
  sprint_id?: number | null;
  sprint_name?: string | null;
  epic_id?: string | null;
  epic_name?: string | null;
  expenditure_type?: string | null;
  notes?: string | null;
  daily_hours: number[];
  row_total: number;
  approval_status?: string;
  approver_user_id?: number | null;
  approver_name?: string | null;
  can_take_action?: boolean;
  approval_comment?: string | null;
  approval_actor_user_id?: number | null;
  approval_actor_name?: string | null;
  approval_acted_at?: string | null;
  manager_feedback?: string | null;
  manager_feedback_by?: string | null;
  manager_feedback_at?: string | null;
}

export interface WeeklyTimesheetApproval {
  id: string;
  timesheet_id: string;
  approver_user_id?: number | null;
  actor_user_id?: number | null;
  decision: string;
  comment?: string | null;
  created_at?: string | null;
  acted_at?: string | null;
  approver_name?: string | null;
  actor_name?: string | null;
}

export interface Timesheet {
  id: string;
  organization_id?: number | null;
  user_id: number;
  user_name?: string | null;
  week_starting: string;
  week_ending: string;
  status: string;
  total_hours: number;
  achievement?: string | null;
  decision_comment?: string | null;
  resolution_comment?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  submitted_at?: string | null;
  approved_at?: string | null;
  denied_at?: string | null;
  returned_at?: string | null;
  last_resubmitted_at?: string | null;
  approval_owner_project_id?: number | null;
  approval_owner_user_id?: number | null;
  approval_owner_name?: string | null;
  rows: WeeklyTimesheetRow[];
  approval_history: WeeklyTimesheetApproval[];
  can_take_action?: boolean;
  can_edit: boolean;
}

export interface TimesheetCreate {
  week_starting: string;
  achievement?: string | null;
  rows: Array<{
    line_key?: string | null;
    project_id?: number | null;
    task_id?: number | null;
    task_name?: string | null;
    milestone_id?: number | null;
    sprint_id?: number | null;
    epic_id?: string | null;
    expenditure_type?: string | null;
    notes?: string | null;
    daily_hours: number[];
  }>;
}

export interface TimesheetUpdate {
  week_starting?: string;
  status?: string;
  achievement?: string | null;
  rows?: Array<{
    line_key?: string | null;
    project_id?: number | null;
    task_id?: number | null;
    task_name?: string | null;
    milestone_id?: number | null;
    sprint_id?: number | null;
    epic_id?: string | null;
    expenditure_type?: string | null;
    notes?: string | null;
    daily_hours: number[];
  }>;
}

export interface DocumentScanResult {
  file_name: string;
  file_type: string;
  raw_text?: string | null;
  vendor_name?: string | null;
  date?: string | null;
  total_amount?: number | null;
  currency?: string | null;
  category?: string | null;
  description?: string | null;
  summary?: string | null;
  confidence?: "low" | "medium" | "high" | string | null;
}
