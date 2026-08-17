"""Pydantic schemas for the Excel-spec Timesheet application."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Generic, List, Optional, TypeVar, Union

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, model_validator


class DateRangeValidationMixin(BaseModel):
    @model_validator(mode="after")
    def validate_date_range(self) -> "DateRangeValidationMixin":
        start = getattr(self, "start_date", None)
        end = getattr(self, "end_date", None)
        if hasattr(self, "due_date"):
            end = getattr(self, "due_date", None) or end
        if hasattr(self, "target_date"):
            end = getattr(self, "target_date", None) or end

        if start and end and start > end:
            raise ValueError("Start date cannot be after end date.")
        return self


class ORMModel(BaseModel):
    """Base schema with SQLAlchemy compatibility."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class TimestampedResponse(ORMModel):
    """Shared response fields exposed by all spec resources."""

    id: int
    status: Optional[int] = None
    is_deleted: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


_T = TypeVar("_T")


class PaginatedResponse(BaseModel, Generic[_T]):
    """Generic paginated list response returned by all list endpoints."""

    items: List[_T]
    total: int
    page: int
    page_size: int


class Token(BaseModel):
    access_token: str
    token_type: str
    force_password_reset: bool = False


class LoginRequest(BaseModel):
    # Login must accept already-provisioned internal/demo domains such as
    # ``lightidea.test``; registration continues to use strict EmailStr.
    email: str
    password: str


# ─── Organization ────────────────────────────────────────────────────────────


class OrganizationBase(BaseModel):
    name: str
    domain: Optional[str] = None
    timezone: Optional[str] = "UTC"
    currency: Optional[str] = "USD"
    subscription_plan: Optional[str] = None
    subscription_status: Optional[int] = 1
    billing_cycle_start: Optional[date] = None
    status: int = 1


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    domain: Optional[str] = None
    timezone: Optional[str] = None
    currency: Optional[str] = None
    subscription_plan: Optional[str] = None
    subscription_status: Optional[int] = None
    billing_cycle_start: Optional[date] = None
    status: Optional[int] = None


class OrganizationResponse(TimestampedResponse):
    name: str
    slug: str = ""
    domain: Optional[str] = None
    timezone: Optional[str] = None
    currency: Optional[str] = None
    subscription_plan: Optional[str] = None
    subscription_status: Optional[int] = None
    billing_cycle_start: Optional[date] = None


# ─── Role ────────────────────────────────────────────────────────────────────


class PermissionSummary(ORMModel):
    id: int
    key: str
    name: Optional[str] = None
    display_name: Optional[str] = None
    description: Optional[str] = None
    resource_type: Optional[str] = None
    action: Optional[str] = None
    category: Optional[str] = None


class RoleBase(BaseModel):
    name: str
    accessible_pages: Optional[List[str] | str] = "[]"
    status: int = 1
    is_admin_role: int = 0
    permission_ids: Optional[List[int]] = None
    permission_keys: Optional[List[str]] = None


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    name: Optional[str] = None
    accessible_pages: Optional[List[str] | str] = None
    status: Optional[int] = None
    is_admin_role: Optional[int] = None
    permission_ids: Optional[List[int]] = None
    permission_keys: Optional[List[str]] = None


class RoleResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str = ""
    accessible_pages: Optional[str] = "[]"
    is_admin_role: int = 0
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    permissions: Optional[List[PermissionSummary]] = []
    permission_ids: Optional[List[int]] = []
    permission_keys: Optional[List[str]] = []


class AssignedRoleSummary(ORMModel):
    id: int
    role_id: int
    name: Optional[str] = None
    role_name: Optional[str] = None
    slug: Optional[str] = None
    display_name: Optional[str] = None
    is_primary: bool = False
    is_admin_role: int = 0
    permissions: Optional[List[PermissionSummary]] = []
    permission_keys: Optional[List[str]] = []


# ─── Department Category ────────────────────────────────────────────────────


class DepartmentCategoryBase(BaseModel):
    name: str
    status: int = 1


class DepartmentCategoryCreate(DepartmentCategoryBase):
    pass


class DepartmentCategoryUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[int] = None


class DepartmentCategoryResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None


# ─── Department ──────────────────────────────────────────────────────────────


class DepartmentBase(BaseModel):
    name: str
    description: Optional[str] = None
    category_id: Optional[int] = None
    parent_department_id: Optional[int] = None
    manager_ids: List[int] = Field(default_factory=list)
    status: int = 1


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[int] = None
    parent_department_id: Optional[int] = None
    manager_ids: Optional[List[int]] = None
    status: Optional[int] = None


class DepartmentResponse(TimestampedResponse):
    organization_id: int
    dept_code: Optional[str] = None
    name: str
    slug: str = ""
    description: Optional[str] = None
    category_id: Optional[int] = None
    parent_department_id: Optional[int] = None
    manager_ids: List[int] = Field(default_factory=list)
    manager_id: Optional[int] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None

    # Enriched names resolved by the router
    category_name: Optional[str] = None
    parent_department_name: Optional[str] = None
    manager_name: Optional[str] = None
    manager_names: List[str] = Field(default_factory=list)
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    active_user_count: int = 0


# ─── User ────────────────────────────────────────────────────────────────────


class UserBase(BaseModel):
    name: str
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    report_to: Optional[int] = None
    employee_id_display: Optional[str] = None
    email: EmailStr
    role_id: Optional[int] = None
    user_roles: Optional[int] = None
    role_ids: Optional[List[int]] = None
    primary_role_id: Optional[int] = None
    department_id: Optional[int] = None
    designation: Optional[str] = None
    hourly_rate: Optional[Decimal] = None
    cost: Optional[Decimal] = None
    country_code: Optional[str] = None
    employment_type: Optional[str] = None
    status: int = 1
    is_admin: int = 0


class UserCreate(UserBase):
    password: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    report_to: Optional[int] = None
    employee_id_display: Optional[str] = None
    email: Optional[EmailStr] = None
    role_id: Optional[int] = None
    user_roles: Optional[int] = None
    role_ids: Optional[List[int]] = None
    primary_role_id: Optional[int] = None
    department_id: Optional[int] = None
    designation: Optional[str] = None
    hourly_rate: Optional[Decimal] = None
    cost: Optional[Decimal] = None
    country_code: Optional[str] = None
    employment_type: Optional[str] = None
    status: Optional[int] = None
    is_admin: Optional[int] = None


class UserResponse(TimestampedResponse):
    organization_id: int
    name: str
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    report_to: Optional[int] = None
    employee_id_display: Optional[str] = None
    slug: str = ""
    # Response values may use reserved test domains (for example, the seeded
    # ``@lightidea.test`` accounts). Input models remain EmailStr-validated.
    email: str
    role_id: Optional[int] = None
    user_roles: Optional[int] = None
    role_ids: Optional[List[int]] = []
    primary_role_id: Optional[int] = None
    roles: Optional[List[AssignedRoleSummary]] = []
    department_id: Optional[int] = None
    designation: Optional[str] = None
    hourly_rate: Optional[Decimal] = None
    cost: Optional[Decimal] = None
    country_code: Optional[str] = None
    employment_type: Optional[str] = None
    last_login_at: Optional[datetime] = None
    is_admin: int = 0
    created_by: Optional[int] = None
    updated_by: Optional[int] = None

    # Enriched names
    role_name: Optional[str] = None
    role_slug: Optional[str] = None
    department_name: Optional[str] = None
    organization_name: Optional[str] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    accessible_pages: Optional[List[str]] = []


# Help Center
class HelpCategoryBase(BaseModel):
    title: str
    parent_id: Optional[int] = None
    sort_order: int = 0
    is_active: int = 1


class HelpCategoryCreate(HelpCategoryBase):
    pass


class HelpCategoryUpdate(BaseModel):
    title: Optional[str] = None
    parent_id: Optional[int] = None
    sort_order: Optional[int] = None
    is_active: Optional[int] = None


class HelpCategoryResponse(TimestampedResponse):
    title: str
    slug: str
    parent_id: Optional[int] = None
    sort_order: int = 0
    is_active: int = 1


class HelpArticleBase(BaseModel):
    title: str
    category_id: int
    content: str
    attachments: Optional[str] = None
    sort_order: int = 0
    is_published: int = 0


class HelpArticleCreate(HelpArticleBase):
    pass


class HelpArticleUpdate(BaseModel):
    title: Optional[str] = None
    category_id: Optional[int] = None
    content: Optional[str] = None
    attachments: Optional[str] = None
    sort_order: Optional[int] = None
    is_published: Optional[int] = None


class HelpArticleResponse(TimestampedResponse):
    title: str
    slug: str
    category_id: int
    content: str
    attachments: Optional[str] = None
    sort_order: int = 0
    is_published: int = 0


# ─── Country ─────────────────────────────────────────────────────────────────


class CountryResponse(TimestampedResponse):
    id_code: str
    name: str


# ─── Client ──────────────────────────────────────────────────────────────────


class ClientBase(BaseModel):
    name: str = Field(..., min_length=2)
    short_name: Optional[str] = None
    description: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    billing_address: Optional[str] = None
    country_id: Optional[int] = None
    country_name: Optional[str] = None
    status: int = 1


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    name: Optional[str] = None
    short_name: Optional[str] = None
    description: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    billing_address: Optional[str] = None
    country_id: Optional[int] = None
    country_name: Optional[str] = None
    status: Optional[int] = None


class ClientResponse(TimestampedResponse):
    organization_id: int
    client_id: str
    name: str
    short_name: Optional[str] = None
    description: Optional[str] = None
    slug: str = ""
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    billing_address: Optional[str] = None
    country_id: Optional[int] = None
    country_name: Optional[str] = None
    country: Optional[CountryResponse] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None


# ─── Project Type ────────────────────────────────────────────────────────────


class ProjectTypeBase(BaseModel):
    name: str = Field(..., min_length=2)
    status: int = 1


class ProjectTypeCreate(ProjectTypeBase):
    pass


class ProjectTypeUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[int] = None


class ProjectTypeResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str = ""
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None


# ─── Project ─────────────────────────────────────────────────────────────────


class ProjectBase(DateRangeValidationMixin):
    name: str
    code: Optional[str] = None
    short_name: Optional[str] = None
    country_code: Optional[str] = None
    client_id: Optional[int] = None
    project_manager_id: Optional[int] = None
    project_type_id: Optional[int] = None
    description: Optional[str] = None
    billing_type: Optional[str] = None
    budget_hours: Optional[Decimal] = None
    budget_cost: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: int = 1


class ProjectSettingBase(BaseModel):
    milestone: int = 0
    epic: int = 0
    sprint: int = 0
    timesheet: int = 0
    task: int = 0

class ProjectCreate(ProjectBase):
    settings: Optional[ProjectSettingBase] = None


class ProjectUpdate(DateRangeValidationMixin):
    name: Optional[str] = None
    short_name: Optional[str] = None
    country_code: Optional[str] = None
    client_id: Optional[int] = None
    project_manager_id: Optional[int] = None
    project_type_id: Optional[int] = None
    description: Optional[str] = None
    billing_type: Optional[str] = None
    budget_hours: Optional[Decimal] = None
    budget_cost: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[int] = None
    settings: Optional[ProjectSettingBase] = None

class ProjectSettingResponse(ProjectSettingBase):
    id: int
    project_id: int

class ProjectResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str = ""
    code: Optional[str] = None
    short_name: Optional[str] = None
    country_code: Optional[str] = None
    client_id: Optional[int] = None
    project_manager_id: Optional[int] = None
    project_type_id: Optional[int] = None
    description: Optional[str] = None
    billing_type: Optional[str] = None
    budget_hours: Optional[Decimal] = None
    budget_cost: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None

    # Enriched names
    client_name: Optional[str] = None
    project_type_name: Optional[str] = None
    project_manager_name: Optional[str] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None

    # Project settings (feature flags)
    settings: Optional[ProjectSettingResponse] = None
    member_count: int = 0


# ─── Milestone ───────────────────────────────────────────────────────────────


class MilestoneBase(BaseModel):
    project_id: int
    name: str
    description: Optional[str] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    budget_hours: Optional[Decimal] = None
    status: int = 1


class MilestoneCreate(MilestoneBase):
    pass


class MilestoneUpdate(DateRangeValidationMixin):
    project_id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    budget_hours: Optional[Decimal] = None
    status: Optional[int] = None


class MilestoneResponse(TimestampedResponse):
    project_id: int
    name: str
    slug: str = ""
    description: Optional[str] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    budget_hours: Optional[Decimal] = None

    # Enriched names
    project_name: Optional[str] = None


# ─── Task ────────────────────────────────────────────────────────────────────


class TaskBase(BaseModel):
    project_id: int
    milestone_id: Optional[int] = None
    sprint_id: Optional[int] = None
    epic_id: Optional[str] = None
    parent_task_id: Optional[int] = None
    status_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    reporting_to: Optional[int] = None
    assignment_status: Optional[int] = 0
    estimated_hours: Optional[Decimal] = None
    priority: Optional[int] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    allow_delegate: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("allow_delegate", "allow_deligate"),
    )
    status: Optional[int] = 1


class TaskCreate(TaskBase):
    pass


class TaskUpdate(DateRangeValidationMixin):
    project_id: Optional[int] = None
    milestone_id: Optional[int] = None
    sprint_id: Optional[int] = None
    epic_id: Optional[str] = None
    parent_task_id: Optional[int] = None
    status_id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    reporting_to: Optional[int] = None
    assignment_status: Optional[int] = None
    estimated_hours: Optional[Decimal] = None
    priority: Optional[int] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    allow_delegate: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("allow_delegate", "allow_deligate"),
    )
    status: Optional[int] = None


class TaskResponse(TimestampedResponse):
    project_id: int
    milestone_id: Optional[int] = None
    sprint_id: Optional[int] = None
    epic_id: Optional[str] = None
    parent_task_id: Optional[int] = None
    status_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    reporting_to: Optional[int] = None
    assignment_status: Optional[int] = 0
    estimated_hours: Optional[Decimal] = None
    priority: Optional[int] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    allow_delegate: int = Field(
        default=0,
        validation_alias=AliasChoices("allow_delegate", "allow_deligate"),
    )
    status: int = 1

    # Enriched names
    project_name: Optional[str] = None
    milestone_name: Optional[str] = None
    assignee_name: Optional[str] = None
    sprint_name: Optional[str] = None
    epic_name: Optional[str] = None
    status_name: Optional[str] = None
    status_color: Optional[str] = None
    created_by_name: Optional[str] = None
    reporting_to_name: Optional[str] = None
    parent_task_name: Optional[str] = None
    attachment_count: int = 0
    logged_hours: float = 0.0


class TaskGroupResponse(BaseModel):
    key: str
    label: str
    group_type: str
    count: int
    items: List[TaskResponse]


class TaskGroupedResponse(BaseModel):
    group_by: str
    total: int
    groups: List[TaskGroupResponse]


class TaskAssignmentRemarksRequest(BaseModel):
    remarks: str


class TaskAssignmentDelegateRequest(BaseModel):
    to_user_id: int
    remarks: str


class TaskAssignmentLogResponse(ORMModel):
    id: int
    organization_id: Optional[int] = None
    task_id: Optional[int] = None
    from_user_id: Optional[int] = None
    to_user_id: Optional[int] = None
    action: Optional[int] = None
    remarks: Optional[str] = None
    created_at: Optional[datetime] = None
    from_user_name: Optional[str] = None
    to_user_name: Optional[str] = None


# ─── Task Detail Sub-Resource Schemas ─────────────────────────────────────────


class TaskCommentCreate(BaseModel):
    comment: Optional[str] = None
    content: Optional[str] = None
    parent_id: Optional[int] = None
    parent_comment_id: Optional[int] = None


class TaskCommentResponse(ORMModel):
    id: int
    task_id: int
    user_id: int
    comment: str
    content: Optional[str] = None
    parent_id: Optional[int] = None
    parent_comment_id: Optional[int] = None
    status: Optional[int] = 1
    is_deleted: Optional[int] = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    user_name: Optional[str] = None
    author_name: Optional[str] = None
    replies_count: Optional[int] = 0
    reactions: Optional[List[dict[str, Any]]] = None
    reaction_counts: Optional[dict[str, int]] = None
    user_reactions: Optional[List[str]] = None


class TaskAttachmentResponse(ORMModel):
    id: int
    task_id: int
    uploaded_by: int
    file_name: Optional[str] = None
    filename: Optional[str] = None
    file_path: Optional[str] = None
    file_type: Optional[str] = None
    content_type: Optional[str] = None
    file_size: Optional[int] = None
    size: Optional[int] = None
    created_at: Optional[datetime] = None
    uploaded_at: Optional[datetime] = None
    url: Optional[str] = None
    user_name: Optional[str] = None


class TaskActivityResponse(ORMModel):
    id: str
    task_id: int
    user_id: int
    action: str
    field_name: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    created_at: Optional[datetime] = None
    user_name: Optional[str] = None


class TaskStatusLogResponse(ORMModel):
    id: int
    task_id: int
    from_status_id: Optional[int] = None
    to_status_id: Optional[int] = None
    changed_by: Optional[int] = None
    changed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    from_status_name: Optional[str] = None
    to_status_name: Optional[str] = None
    changed_by_name: Optional[str] = None


class TaskTimeLogCreate(BaseModel):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    description: Optional[str] = None


class TaskTimeLogUpdate(BaseModel):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    description: Optional[str] = None


class TaskTimeLogResponse(ORMModel):
    id: Union[int, str]
    task_id: int
    user_id: int
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    user_name: Optional[str] = None



# ─── Timesheet Entry ────────────────────────────────────────────────────────


class TimesheetEntryBase(BaseModel):
    date: date
    project_id: int
    task_id: Optional[int] = None
    hours_logged: Decimal
    description: Optional[str] = None
    billable: int = 0
    status: int = 0


class TimesheetEntryCreate(TimesheetEntryBase):
    pass


class TimesheetEntryUpdate(BaseModel):
    date: Optional[date] = None
    project_id: Optional[int] = None
    task_id: Optional[int] = None
    hours_logged: Optional[Decimal] = None
    description: Optional[str] = None
    billable: Optional[int] = None
    status: Optional[int] = None


class TimesheetEntryResponse(TimestampedResponse):
    organization_id: int
    user_id: int
    project_id: int
    task_id: Optional[int] = None
    date: date
    hours_logged: Decimal
    description: Optional[str] = None
    billable: Optional[int] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    # Enriched names
    user_name: Optional[str] = None
    project_name: Optional[str] = None
    task_name: Optional[str] = None


# ─── Expense Schemas ──────────────────────────────────────────────────────────

class ExpenseItemCreate(BaseModel):
    date: str
    expense_type: Optional[str] = "other"
    category_id: Optional[str] = None
    amount: float
    currency: Optional[str] = "EGP"
    currency_rate: Optional[float] = 1.0
    description: Optional[str] = None
    vendor: Optional[str] = None
    attachment_url: Optional[str] = None


class ExpenseCreate(BaseModel):
    title: str
    description: Optional[str] = None
    project_id: Optional[str] = None
    cost_center_id: Optional[str] = None
    currency: Optional[str] = "EGP"
    vendor: Optional[str] = None
    payment_method: Optional[str] = "cash"
    items: Optional[list] = []


class ExpenseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    project_id: Optional[str] = None
    cost_center_id: Optional[str] = None
    currency: Optional[str] = None
    vendor: Optional[str] = None
    payment_method: Optional[str] = None
    items: Optional[list] = None


class ExpenseItemResponse(BaseModel):
    id: str
    expense_id: str
    date: Optional[str] = None
    expense_type: Optional[str] = None
    category_id: Optional[str] = None
    amount: float
    currency: Optional[str] = None
    description: Optional[str] = None
    vendor: Optional[str] = None
    attachment_url: Optional[str] = None

    class Config:
        from_attributes = True


class ExpenseCategoryBase(BaseModel):
    name: str
    code: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    default_budget: Optional[float] = None
    requires_receipt: bool = False
    is_active: bool = True


class ExpenseCategoryCreate(ExpenseCategoryBase):
    pass


class ExpenseCategoryUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    default_budget: Optional[float] = None
    requires_receipt: Optional[bool] = None
    is_active: Optional[bool] = None


class ExpenseCategoryResponse(BaseModel):
    id: str
    organization_id: Optional[int] = None
    name: str
    code: str
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    default_budget: Optional[float] = None
    requires_receipt: bool = False
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ExpenseResponse(BaseModel):
    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    project_id: Optional[str] = None
    cost_center_id: Optional[str] = None
    total_amount: Optional[float] = None
    currency: Optional[str] = None
    vendor: Optional[str] = None
    payment_method: Optional[str] = None
    status: Optional[str] = None
    rejection_reason: Optional[str] = None
    return_reason: Optional[str] = None
    current_approval_level: Optional[int] = None
    required_approval_levels: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    items: Optional[list] = []
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    project_name: Optional[str] = None

    class Config:
        from_attributes = True


class ExpenseRejectAction(BaseModel):
    reason: str


class ExpenseReturnAction(BaseModel):
    reason: str


class ExpenseApprovalResponse(BaseModel):
    id: str
    expense_id: str
    approver_id: str
    level: int
    status: str
    decision_at: Optional[datetime] = None
    comments: Optional[str] = None
    created_at: Optional[datetime] = None
    approver_name: Optional[str] = None

    class Config:
        from_attributes = True


class ExpenseAuditLogResponse(BaseModel):
    id: str
    expense_id: str
    user_id: str
    action: str
    old_values: Optional[dict] = None
    new_values: Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: Optional[datetime] = None
    user_name: Optional[str] = None

    class Config:
        from_attributes = True


# ─── Chatbot Schemas ──────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    message: str


class ChatResponse(BaseModel):
    response: str
    context_used: Optional[str] = None
    attachments: Optional[list] = None


class ChatHistoryItem(BaseModel):
    id: str
    role: str
    content: str
    attachments: Optional[list] = None
    metadata: Optional[dict] = None
    created_at: Optional[datetime] = None


class DocumentScanResult(BaseModel):
    file_name: str
    file_type: str
    raw_text: Optional[str] = None
    vendor_name: Optional[str] = None
    date: Optional[str] = None
    total_amount: Optional[float] = None
    currency: Optional[str] = "EGP"
    category: Optional[str] = None
    description: Optional[str] = None
    summary: Optional[str] = None
    confidence: Optional[str] = "medium"


class DocumentScanResponse(BaseModel):
    success: bool
    message: str
    results: list


class SaveToActivityRequest(BaseModel):
    activity_type: str  # "expense" or "task"
    title: str
    description: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = "EGP"
    date: Optional[str] = None
    vendor: Optional[str] = None
    category: Optional[str] = None
    project_id: Optional[str] = None


class SaveToActivityResponse(BaseModel):
    success: bool
    message: str
    activity_id: Optional[str] = None
    activity_type: Optional[str] = None


# ─── Brief/Compact Schemas (used as nested types) ────────────────────────────

class UserBrief(BaseModel):
    id: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    role: Optional[str] = None
    position: Optional[str] = None

    class Config:
        from_attributes = True


class ProjectBrief(BaseModel):
    id: str
    name: str
    status: Optional[str] = None
    color: Optional[str] = None

    class Config:
        from_attributes = True


class ClientBrief(BaseModel):
    id: str
    name: str

    class Config:
        from_attributes = True


# ─── Comment Schemas ──────────────────────────────────────────────────────────

class CommentCreate(BaseModel):
    content: str
    parent_comment_id: Optional[str] = None
    mentions: Optional[list] = None


class CommentResponse(BaseModel):
    id: str
    task_id: str
    user_id: str
    content: str
    parent_comment_id: Optional[str] = None
    mentions: Optional[list] = None
    is_edited: Optional[bool] = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    user: Optional[UserBrief] = None
    replies: Optional[list] = []

    class Config:
        from_attributes = True


# ─── Cost Center Schemas ──────────────────────────────────────────────────────

class CostCenterCreate(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    department_id: Optional[str] = None
    budget_amount: Optional[float] = 0.0
    budget_period: Optional[str] = "monthly"
    is_active: Optional[bool] = True


class CostCenterUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    department_id: Optional[str] = None
    budget_amount: Optional[float] = None
    budget_period: Optional[str] = None
    is_active: Optional[bool] = None


class CostCenterResponse(BaseModel):
    id: str
    organization_id: Optional[str] = None
    name: str
    code: str
    description: Optional[str] = None
    department_id: Optional[str] = None
    budget_amount: Optional[float] = None
    budget_period: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    department_name: Optional[str] = None

    class Config:
        from_attributes = True


# ─── Support Schemas ──────────────────────────────────────────────────────────

class SupportRequestCreate(BaseModel):
    subject: Optional[str] = None
    message: str
    priority: Optional[str] = "normal"
    related_module: Optional[str] = None
    image_url: Optional[str] = None
    is_draft: Optional[bool] = False
    recipient_ids: Optional[list] = None


class SupportRequestUpdate(BaseModel):
    subject: Optional[str] = None
    message: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    related_module: Optional[str] = None
    image_url: Optional[str] = None
    is_draft: Optional[bool] = None


class SupportRequestResponse(BaseModel):
    id: str
    user_id: str
    subject: Optional[str] = None
    message: str
    priority: Optional[str] = None
    related_module: Optional[str] = None
    image_url: Optional[str] = None
    is_draft: Optional[bool] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    user_avatar: Optional[str] = None

    class Config:
        from_attributes = True


# ─── Timesheet Schemas ────────────────────────────────────────────────────────

class TimesheetRowBase(BaseModel):
    line_key: Optional[str] = None
    project_id: Optional[int] = None
    task_id: Optional[int] = None
    task_name: Optional[str] = None
    milestone_id: Optional[int] = None
    sprint_id: Optional[int] = None
    epic_id: Optional[str] = None
    expenditure_type: Optional[str] = None
    notes: Optional[str] = None
    daily_hours: List[float] = Field(default_factory=lambda: [0.0] * 7, min_length=7, max_length=7)


class TimesheetRowCreate(TimesheetRowBase):
    pass


class TimesheetRowResponse(TimesheetRowBase):
    project_name: Optional[str] = None
    task_name: Optional[str] = None
    milestone_name: Optional[str] = None
    sprint_name: Optional[str] = None
    epic_name: Optional[str] = None
    row_total: float = 0.0
    approval_status: str = "pending"
    approval_comment: Optional[str] = None
    approver_user_id: Optional[int] = None
    approver_name: Optional[str] = None
    approval_actor_user_id: Optional[int] = None
    approval_actor_name: Optional[str] = None
    approval_acted_at: Optional[datetime] = None
    manager_feedback: Optional[str] = None
    manager_feedback_by: Optional[str] = None
    manager_feedback_at: Optional[datetime] = None
    can_take_action: bool = False


class TimeEntryCreate(BaseModel):
    project_id: Optional[str] = None
    task_id: Optional[str] = None
    day: str
    hours: float
    notes: Optional[str] = None


class TimesheetApprovalAction(BaseModel):
    comment: Optional[str] = None


class TimesheetRowApprovalAction(BaseModel):
    comment: Optional[str] = None


class TimesheetSubmitAction(BaseModel):
    resolution_comment: Optional[str] = None


class TimesheetApprovalResponse(ORMModel):
    id: str
    timesheet_id: str
    approver_user_id: Optional[int] = None
    actor_user_id: Optional[int] = None
    decision: str
    comment: Optional[str] = None
    created_at: Optional[datetime] = None
    acted_at: Optional[datetime] = None
    approver_name: Optional[str] = None
    actor_name: Optional[str] = None


class TimesheetCreate(BaseModel):
    week_starting: date
    achievement: Optional[str] = None
    rows: List[TimesheetRowCreate] = Field(default_factory=list)


class TimesheetUpdate(BaseModel):
    week_starting: Optional[date] = None
    status: Optional[str] = None
    achievement: Optional[str] = None
    rows: Optional[List[TimesheetRowCreate]] = None


class TimesheetResponse(ORMModel):
    id: str
    organization_id: Optional[int] = None
    user_id: int
    user_name: Optional[str] = None
    week_starting: date
    week_ending: date
    status: str
    total_hours: float = 0.0
    achievement: Optional[str] = None
    decision_comment: Optional[str] = None
    resolution_comment: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    denied_at: Optional[datetime] = None
    returned_at: Optional[datetime] = None
    last_resubmitted_at: Optional[datetime] = None
    approval_owner_project_id: Optional[int] = None
    approval_owner_user_id: Optional[int] = None
    approval_owner_name: Optional[str] = None
    rows: List[TimesheetRowResponse] = Field(default_factory=list)
    approval_history: List[TimesheetApprovalResponse] = Field(default_factory=list)
    can_edit: bool = False
    can_take_action: bool = False


# ─── Expense Analytics/Dashboard Schemas ─────────────────────────────────────

class ExpenseStats(BaseModel):
    total_expenses: int
    total_amount: float
    pending_count: int
    pending_amount: float
    approved_count: int
    approved_amount: float
    rejected_count: int
    avg_processing_days: Optional[float] = None


class CategoryBreakdown(BaseModel):
    category: str
    count: int
    amount: float
    percentage: float


class DepartmentBreakdown(BaseModel):
    department: str
    count: int
    amount: float
    percentage: float


class ProjectBreakdown(BaseModel):
    project: str
    count: int
    amount: float
    percentage: float


class MonthlyTrend(BaseModel):
    month: str
    count: int
    amount: float


class BudgetComparison(BaseModel):
    cost_center: str
    budget: float
    spent: float
    remaining: float
    utilization_pct: float


class ExpenseDashboardStats(BaseModel):
    stats: ExpenseStats
    category_breakdown: Optional[list] = []
    department_breakdown: Optional[list] = []
    monthly_trend: Optional[list] = []
    budget_comparison: Optional[list] = []


class ExpenseAnalyticsResponse(BaseModel):
    success: bool
    data: Optional[dict] = None


class ExpenseReportFilter(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    user_ids: Optional[list] = None
    project_ids: Optional[list] = None
    cost_center_ids: Optional[list] = None
    status: Optional[list] = None
    expense_types: Optional[list] = None


class ExpenseReportItem(BaseModel):
    id: str
    user_name: Optional[str] = None
    title: str
    total_amount: float
    currency: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None
    project_name: Optional[str] = None
    cost_center_name: Optional[str] = None


class ExpenseReportSummary(BaseModel):
    total_count: int
    total_amount: float
    average_amount: float
    by_status: Optional[dict] = None
    by_category: Optional[dict] = None


class ExpenseReportResponse(BaseModel):
    success: bool
    data: Optional[list] = None
    summary: Optional[ExpenseReportSummary] = None
    message: Optional[str] = None


class TaxReportItem(BaseModel):
    user_name: Optional[str] = None
    total_amount: float
    taxable_amount: float
    expense_type: Optional[str] = None


# ─── Holiday ─────────────────────────────────────────────────────────────────


class HolidayCreate(BaseModel):
    name: str
    date: date
    status: int = 1


class HolidayUpdate(BaseModel):
    name: Optional[str] = None
    date: Optional[date] = None
    status: Optional[int] = None


class HolidayResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str = ""
    date: date


# ─── Sprint ──────────────────────────────────────────────────────────────────


class SprintCreate(DateRangeValidationMixin):
    project_id: int
    milestone_id: Optional[int] = None
    name: str
    goal: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: int = 0  # 0=planned, 1=active, 2=completed


class SprintUpdate(DateRangeValidationMixin):
    project_id: Optional[int] = None
    milestone_id: Optional[int] = None
    name: Optional[str] = None
    goal: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[int] = None


class SprintResponse(TimestampedResponse):
    organization_id: int
    project_id: int
    name: str
    slug: str = ""
    milestone_id: Optional[int] = None
    goal: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: int = 0

    # Enriched
    project_name: Optional[str] = None
    milestone_name: Optional[str] = None


# ─── Epic (Managed) ──────────────────────────────────────────────────────────


class EpicCreate(DateRangeValidationMixin):
    project_id: int
    sprint_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    start_date: Optional[date] = None
    target_date: Optional[date] = None
    end_date: Optional[date] = None  # backward-compat alias for target_date
    color: Optional[str] = None
    priority: Optional[str] = "medium"
    status: Optional[str] = "open"


class EpicUpdate(DateRangeValidationMixin):
    project_id: Optional[int] = None
    sprint_id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    target_date: Optional[date] = None
    end_date: Optional[date] = None  # backward-compat alias
    color: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None


class EpicResponse(ORMModel):
    id: str  # UUID
    project_id: int
    sprint_id: Optional[int] = None
    name: str
    slug: Optional[str] = ""
    description: Optional[str] = None
    start_date: Optional[date] = None
    target_date: Optional[date] = None
    end_date: Optional[date] = None  # mirrors target_date for frontend compat
    color: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Enriched
    project_name: Optional[str] = None
    sprint_name: Optional[str] = None


# ─── Task Status Board ────────────────────────────────────────────────────────


class TaskStatusBoardCreate(BaseModel):
    name: str
    sequence: Optional[int] = None
    color: Optional[str] = None
    status: int = 1


class TaskStatusBoardUpdate(BaseModel):
    name: Optional[str] = None
    sequence: Optional[int] = None
    color: Optional[str] = None
    status: Optional[int] = None


class TaskStatusBoardResponse(TimestampedResponse):
    organization_id: int
    name: str
    slug: str = ""
    sequence: Optional[int] = None
    color: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None


# ─── Org Settings ────────────────────────────────────────────────────────────


class OrgSettingCreate(BaseModel):
    key: str
    value: str
    status: int = 1


class OrgSettingUpdate(BaseModel):
    key: Optional[str] = None
    value: Optional[str] = None
    status: Optional[int] = None


class OrgSettingResponse(TimestampedResponse):
    organization_id: int
    key: str
    slug: str = ""
    value: str
    period: Optional[str] = None
