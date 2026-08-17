"""Models package - Export all Timesheet Application models."""

from app.database import Base

# Layer 1: No FK dependencies
from app.models.organization import Organization
from app.models.country import Country

# Layer 2: FK to organizations
from app.models.role import Role
from app.models.permission import Permission
from app.models.role_permission import RolePermission
from app.models.role_page_access import RolePageAccess
from app.models.department_category import DepartmentCategory
from app.models.client import Client, ProjectClient
from app.models.project_type import ProjectType
from app.models.holiday import Holiday
from app.models.task_status import TaskStatusBoard
from app.models.org_setting import OrgSetting

# Layer 3: FK to Layer 1+2
from app.models.department import Department
from app.models.user import User
from app.models.user_role_assignment import UserRoleAssignment

# Layer 4: FK to Layer 3
from app.models.project import Project
from app.models.project_invite import ProjectInvite
from app.models.project_setting import ProjectSetting

# Layer 5: FK to Layer 4
from app.models.milestone import Milestone
from app.models.sprint import Sprint
from app.models.epic import ManagedEpic
from app.models.task import Task

# Layer 6: FK to Layer 5
from app.models.timesheet_entry import TimesheetEntry
from app.models.team import Team, TeamMember
from app.models.project_user import ProjectUser

# Expense models
from app.models.expense_category import ExpenseCategory
from app.models.cost_center import CostCenter
from app.models.expense import Expense, ExpenseItem, ExpenseStatus, ExpenseType, PaymentMethod
from app.models.expense_approval import ExpenseApproval, ApprovalStatus
from app.models.expense_audit_log import ExpenseAuditLog

# Notification models
from app.models.notification import Notification, NotificationPreference, NotificationRule

# Support models
from app.models.support import SupportRequest, SupportStatus, SupportPriority

# Help center models
from app.models.help import HelpCategory, HelpArticle, HelpArticleAttachment

# Workspace/View models
from app.models.workspace import Workspace, WorkspaceMember
from app.models.saved_view import SavedView, ViewShare

# Project structure models (skip Milestone from here — milestone.py already defines it)
from app.models.project_structure import ProjectPhase, Epic, ProjectMilestone

# Task collaboration
from app.models.task_collaboration import TaskComment, TaskAttachment, TaskAssignee, TaskAuditLog

# Task dependency
from app.models.task_dependency import TaskDependency

# Time tracking
from app.models.time_tracking import TimeLog, ActiveTimer, Capacity

# Task status history
from app.models.task_status_log import TaskStatusLog

# Task time logs
from app.models.task_time_log import TaskTimeLog

# Task assignment workflow
from app.models.task_assignment_log import TaskAssignmentLog

# Timesheet
from app.models.timesheet import Timesheet, TimeEntry, TimesheetApproval, TimesheetRowApproval, TimesheetDecision

# Automation and Templates (both live in automation.py)
from app.models.automation import AutomationRule, AutomationLog, TaskTemplate, ProjectTemplate

# Extra advanced models (MFA, filters, reactions, invites, reports — all in templates.py)
from app.models.templates import MFASettings, SavedFilter, CommentReaction, UserInvite, ScheduledReport

# Rules and access
from app.models.approval_rule import ApprovalRule
from app.models.page_access import UserPageAccess

# Invoice model
from app.models.invoice import Invoice

# Integrations
from app.models.integration import Integration, Webhook, WebhookLog, CalendarEvent

# Custom fields (class is CustomFieldDefinition in code)
from app.models.custom_field import CustomFieldDefinition, CustomFieldValue

# Dropdown config
from app.models.dropdown_config import DropdownConfig

# Chat/Email
from app.models.chat_history import ChatHistory
from app.models.email_settings import EmailPreference, EmailLog, TaskReminder

# Auth — revoked token denylist
from app.models.revoked_token import RevokedToken

# Activity Log
from app.models.activity_log import ActivityLog

# Attendance models
from app.models.attendance import AttendanceShift, EmployeeShiftAssignment, AttendanceRecord, AttendanceRegularizationRequest

# Leave models
from app.models.leave import LeaveType, LeavePolicy, LeaveBalance, LeaveRequest, LeaveApproval

__all__ = [
    # Base
    "Base",
    # Core
    "Organization",
    "Country",
    "Role",
    "Permission",
    "RolePermission",
    "RolePageAccess",
    "DepartmentCategory",
    "Client",
    "ProjectClient",
    "ProjectType",
    "Department",
    "User",
    "UserRoleAssignment",
    "Project",
    "ProjectInvite",
    "ProjectSetting",
    "Milestone",
    "Sprint",
    "ManagedEpic",
    "Holiday",
    "TaskStatusBoard",
    "OrgSetting",
    "Task",
    "TimesheetEntry",
    "Team",
    "TeamMember",
    "ProjectUser",
    # Expense models
    "ExpenseCategory",
    "CostCenter",
    "Expense",
    "ExpenseItem",
    "ExpenseStatus",
    "ExpenseType",
    "PaymentMethod",
    "ExpenseApproval",
    "ApprovalStatus",
    "ExpenseAuditLog",
    # Notification models
    "Notification",
    "NotificationPreference",
    "NotificationRule",
    # Support models
    "SupportRequest",
    "SupportStatus",
    "SupportPriority",
    # Help center models
    "HelpCategory",
    "HelpArticle",
    "HelpArticleAttachment",
    # Workspace/View models
    "Workspace",
    "WorkspaceMember",
    "SavedView",
    "ViewShare",
    # Project structure
    "ProjectPhase",
    "Epic",
    "ProjectMilestone",
    # Task collaboration
    "TaskComment",
    "TaskAttachment",
    "TaskAssignee",
    "TaskAuditLog",
    "TaskDependency",
    # Time tracking
    "TimeLog",
    "ActiveTimer",
    "Capacity",
    # Task status log
    "TaskStatusLog",
    # Task time log
    "TaskTimeLog",
    "TaskAssignmentLog",
    # Timesheet
    "Timesheet",
    "TimeEntry",
    "TimesheetApproval",
    "TimesheetRowApproval",
    "TimesheetDecision",
    # Automation and Templates
    "AutomationRule",
    "AutomationLog",
    "TaskTemplate",
    "ProjectTemplate",
    # Advanced models
    "MFASettings",
    "SavedFilter",
    "CommentReaction",
    "UserInvite",
    "ScheduledReport",
    # Rules and access
    "ApprovalRule",
    "UserPageAccess",
    # Integrations
    "Integration",
    "Webhook",
    "WebhookLog",
    "CalendarEvent",
    # Invoice
    "Invoice",
    # Custom fields
    "CustomFieldDefinition",
    "CustomFieldValue",
    # Dropdown config
    "DropdownConfig",
    # Chat/Email
    "ChatHistory",
    "EmailPreference",
    "EmailLog",
    "TaskReminder",
    # Enums and aliases
    "TaskStatus",
    "TimesheetStatus",
    "ProjectManager",
    "ActivityLog",
    # Attendance
    "AttendanceShift",
    "EmployeeShiftAssignment",
    "AttendanceRecord",
    "AttendanceRegularizationRequest",
    # Leave
    "LeaveType",
    "LeavePolicy",
    "LeaveBalance",
    "LeaveRequest",
    "LeaveApproval",
]

# ─── Enums and Compat Aliases ─────────────────────────────────────────────────

from enum import Enum as PyEnum


class TaskStatus(str, PyEnum):
    """Task status enum used throughout the application."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    COMPLETED = "completed"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"
    DRAFT = "draft"
    BLOCKED = "blocked"


# TimesheetStatus is already defined in timesheet.py — re-export here for compat
from app.models.timesheet import TimesheetStatus

# ProjectManager is an alias for User with a project manager role
# The dashboard.py uses db.query(ProjectManager) — alias it to User
ProjectManager = User
