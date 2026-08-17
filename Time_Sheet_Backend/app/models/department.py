"""Department model."""
from sqlalchemy import Column, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class DeptManager(TimesheetBase, Base):
    __tablename__ = "department_managers"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    department_id = Column(ID_COLUMN_TYPE, ForeignKey("departments.id"), nullable=False)
    manager_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False)

    department = relationship("Department", back_populates="managers_assoc")
    manager = relationship("User", foreign_keys=[manager_id])


class Department(TimesheetBase, Base):
    __tablename__ = "departments"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    dept_code = Column(String(20), nullable=True, index=True)
    name = Column(String(150), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    description = Column(Text, nullable=True)
    category_id = Column(ID_COLUMN_TYPE, ForeignKey("department_categories.id"), nullable=True)
    manager_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    parent_department_id = Column(ID_COLUMN_TYPE, ForeignKey("departments.id"), nullable=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_departments_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="departments")
    category = relationship("DepartmentCategory", back_populates="departments")
    managers_assoc = relationship("DeptManager", back_populates="department", cascade="all, delete-orphan")
    manager = relationship("User", foreign_keys=[manager_id])
    parent_department = relationship(
        "Department",
        remote_side=lambda: [Department.id],
        foreign_keys=[parent_department_id],
        backref="child_departments",
    )
    users = relationship("User", back_populates="department", foreign_keys="User.department_id")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
