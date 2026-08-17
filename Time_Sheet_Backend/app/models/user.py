"""User model."""
from sqlalchemy import Column, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class User(TimesheetBase, Base):
    __tablename__ = "users"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(150), nullable=False)
    first_name = Column(String(150), nullable=False)
    middle_name = Column(String(150), nullable=True)
    last_name = Column(String(150), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    email = Column(String(255), nullable=False)  # unique constraint is a partial index in __table_args__ (active records only)
    password = Column(Text, nullable=False)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False)
    # Legacy column kept for backward compatibility — maps the same FK as `role_id`.
    # New code should use `role_id`; `user_roles` will be removed in a future migration.
    user_roles = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False)
    department_id = Column(ID_COLUMN_TYPE, ForeignKey("departments.id"), nullable=False)
    designation = Column(String(150), nullable=False)
    hourly_rate = Column(Numeric(10, 2), nullable=True)
    cost = Column(Numeric(10, 2), nullable=True)
    country_code = Column(String(10), nullable=True)
    employment_type = Column(String(50), nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    is_admin = Column(SmallInteger, nullable=False, server_default=text("0"))
    is_sso_user = Column(SmallInteger, nullable=False, server_default=text("0"))
    force_password_reset = Column(SmallInteger, nullable=False, server_default=text("0"))
    token = Column(Text, nullable=True)
    password_reset_token = Column(Text, nullable=True)
    password_reset_token_expires = Column(DateTime, nullable=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    
    # Extended Profile
    phone = Column(String(20), nullable=True)
    avatar_url = Column(Text, nullable=True)
    bio = Column(Text, nullable=True)
    employee_id_display = Column(String(50), nullable=False)
    city = Column(String(100), nullable=True)
    pincode = Column(String(20), nullable=True)
    tax_address = Column(Text, nullable=True)
    emergency_contact_name = Column(String(150), nullable=True)
    emergency_contact_no = Column(String(20), nullable=True)

    __table_args__ = (
        Index(
            "uq_users_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "uq_users_email_active",
            "email",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="users")
    role = relationship("Role", back_populates="users", foreign_keys=[role_id])
    user_role_rel = relationship("Role", foreign_keys=[user_roles])
    role_assignments = relationship("UserRoleAssignment", back_populates="user", foreign_keys="[UserRoleAssignment.user_id]")
    department = relationship("Department", back_populates="users", foreign_keys=[department_id])
    report_to = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True) # Keeping nullable for top-level admins
    creator = relationship("User", remote_side="User.id", foreign_keys=[created_by])
    updater = relationship("User", remote_side="User.id", foreign_keys=[updated_by])

    timesheet_entries = relationship("TimesheetEntry", back_populates="user")
    expenses = relationship("Expense", back_populates="user")
    created_automation_rules = relationship("AutomationRule", back_populates="created_by", foreign_keys="[AutomationRule.created_by_id]")
    task_templates = relationship("TaskTemplate", back_populates="created_by", foreign_keys="[TaskTemplate.created_by_id]")
    project_templates = relationship("ProjectTemplate", back_populates="created_by", foreign_keys="[ProjectTemplate.created_by_id]")
    timesheets = relationship(
        "Timesheet",
        back_populates="user",
        foreign_keys="Timesheet.user_id",
    )
    time_logs = relationship("TimeLog", back_populates="user")
    active_timer = relationship("ActiveTimer", back_populates="user", uselist=False)
    capacities = relationship("Capacity", back_populates="user")
    saved_filters = relationship("SavedFilter", back_populates="user")
    comment_reactions = relationship("CommentReaction", back_populates="user")
    sent_invites = relationship("UserInvite", back_populates="invited_by")
    scheduled_reports = relationship("ScheduledReport", back_populates="created_by")
    mfa_settings = relationship("MFASettings", back_populates="user", uselist=False)
    support_requests = relationship("SupportRequest", back_populates="user")

    @property
    def full_name(self) -> str:
        """Compatibility accessor used across routers and services."""
        if self.name:
            return self.name
        parts = [part for part in [self.first_name, self.last_name] if part]
        return " ".join(parts)

    @full_name.setter
    def full_name(self, value: str) -> None:
        cleaned = " ".join((value or "").split()).strip()
        self.name = cleaned
        if not cleaned:
            self.first_name = ""
            self.last_name = ""
            return
        parts = cleaned.split(" ", 1)
        self.first_name = parts[0]
        self.last_name = parts[1] if len(parts) > 1 else parts[0]
