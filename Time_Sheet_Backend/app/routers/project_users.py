from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import aliased
from app.database import get_db
from app.models.project_user import ProjectUser
from app.models.project import Project
from app.models.user import User
from app.models.role import Role
from app.schemas import PaginatedResponse
from app.services.project_reporting import (
    effective_project_membership_role_key,
    list_reporting_manager_options,
    normalize_project_membership_role_key,
    validate_reporting_to_user,
)
from app.services.permission_catalog import resolve_legacy_frontend_access
from app.services.permission_service import require_permission
from app.utils.security import get_current_active_user
from app.utils.role_guards import has_project_access, is_organization_admin, is_project_admin_role
from pydantic import BaseModel
from datetime import datetime

router = APIRouter()


def _membership_is_admin(role: Role | None, current_user: User) -> int:
    if is_organization_admin(current_user):
        return 1
    if role is None:
        return 0
    role_slug = str(getattr(role, "slug", "") or "").strip().lower()
    role_name = str(getattr(role, "name", "") or "").strip().lower().replace(" ", "-")
    if getattr(role, "is_admin_role", 0) == 1:
        return 1
    if role_slug in {"project-manager", "project-admin", "manager", "team-lead", "lead"}:
        return 1
    if role_name in {"project-manager", "project-admin", "manager", "team-lead", "lead"}:
        return 1
    return 0


def _with_project_manager_dashboard(pages: list[str]) -> list[str]:
    merged = set(pages or [])
    merged.add("manager_dashboards")
    return sorted(merged)


def _require_organization_admin(current_user: User) -> None:
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")


class ProjectRoleResponse(BaseModel):
    project_id: int
    user_id: int
    role_name: Optional[str] = None
    role_slug: Optional[str] = None
    is_admin: int = 0
    accessible_pages: list[str] = []


@router.get("/my-role/{project_id}", response_model=ProjectRoleResponse)
def get_my_project_role(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Return the current user's role in a specific project.
    
    Project membership role takes priority over global is_admin flag.
    is_admin is only used as fallback when user has no explicit project assignment.
    """
    # Always check explicit project membership FIRST
    membership = db.query(ProjectUser).filter(
        ProjectUser.project_id == project_id,
        ProjectUser.user_id == current_user.id,
        ProjectUser.is_deleted == 0,
        ProjectUser.status == 1,
    ).first()

    if membership:
        # User has an explicit role in this project — use it, even if they are admin
        role = db.query(Role).filter(Role.id == membership.role_id).first() if membership.role_id else None
        from app.routers._common import _accessible_pages_from_role
        return {
            "project_id": project_id,
            "user_id": current_user.id,
            "role_name": role.name if role else "User",
            "role_slug": role.slug if role else None,
            "is_admin": _membership_is_admin(role, current_user),
            "accessible_pages": _accessible_pages_from_role(role)
        }

    project = db.query(Project).filter(
        Project.id == project_id,
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    ).first()

    # No explicit project membership — fall back to org-admin or designated PM access
    if is_organization_admin(current_user):
        return {
            "project_id": project_id,
            "user_id": current_user.id,
            "role_name": "System Admin",
            "role_slug": "system-admin",
            "is_admin": 1,
            "accessible_pages": resolve_legacy_frontend_access("System Admin", "system-admin")
        }

    if project is not None and project.project_manager_id == current_user.id:
        return {
            "project_id": project_id,
            "user_id": current_user.id,
            "role_name": "Project Manager",
            "role_slug": "project-manager",
            "is_admin": 1,
            "accessible_pages": _with_project_manager_dashboard(
                resolve_legacy_frontend_access("Project Manager", "project-manager")
            ),
        }

    if project is not None and is_project_admin_role(current_user) and has_project_access(db, project, current_user):
        role_name = getattr(current_user, "role_name", None)
        role_slug = None
        if not role_name and getattr(current_user, "role", None) is not None:
            role_name = current_user.role.name
            role_slug = getattr(current_user.role, "slug", None)
        elif getattr(current_user, "role", None) is not None:
            role_slug = getattr(current_user.role, "slug", None)
            
        from app.routers._common import _accessible_pages_from_role
        accessible_pages = _accessible_pages_from_role(current_user.role) if getattr(current_user, "role", None) else []
        
        return {
            "project_id": project_id,
            "user_id": current_user.id,
            "role_name": role_name or "Project Manager",
            "role_slug": role_slug,
            "is_admin": getattr(current_user, "is_admin", 0),
            "accessible_pages": accessible_pages
        }

    # Not in project and not admin — treat as basic user
    return {
        "project_id": project_id,
        "user_id": current_user.id,
        "role_name": "User",
        "role_slug": "user",
        "is_admin": 0,
        "accessible_pages": []
    }


class ProjectUserBase(BaseModel):
    project_id: int
    user_id: int
    role_id: Optional[int] = None
    reporting_to: Optional[int] = None
    status: int = 1

class ProjectUserCreate(ProjectUserBase):
    role_key: Optional[str] = None


class ProjectUserUpdate(BaseModel):
    project_id: Optional[int] = None
    user_id: Optional[int] = None
    role_id: Optional[int] = None
    reporting_to: Optional[int] = None
    role_key: Optional[str] = None
    status: Optional[int] = None

class ProjectUserRead(ProjectUserBase):
    id: int
    organization_id: int
    user_name: Optional[str] = None
    project_name: Optional[str] = None
    role_name: Optional[str] = None
    reporting_to_name: Optional[str] = None

    class Config:
        from_attributes = True


class ReportingOptionRead(BaseModel):
    id: int
    name: str
    role_name: Optional[str] = None


def _resolve_project_membership_role(
    db: Session,
    *,
    organization_id: int,
    role_id: int | None = None,
    role_key: str | None = None,
) -> Role | None:
    if role_id is not None:
        role = (
            db.query(Role)
            .filter(
                Role.id == role_id,
                Role.organization_id == organization_id,
                Role.is_deleted == 0,
            )
            .first()
        )
        if role is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
        return role

    normalized_role_key = normalize_project_membership_role_key(role_key)
    if normalized_role_key is not None:
        role = (
            db.query(Role)
            .filter(
                Role.organization_id == organization_id,
                Role.slug == normalized_role_key,
                Role.is_deleted == 0,
            )
            .order_by(Role.id.asc())
            .first()
        )
        if role is not None:
            return role

    if not role_key:
        return None

    role = (
        db.query(Role)
        .filter(
            Role.organization_id == organization_id,
            ((Role.slug == role_key) | (Role.name.ilike(role_key))),
            Role.is_deleted == 0,
        )
        .order_by(Role.id.asc())
        .first()
    )
    if role is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
    return role


def _effective_project_role_key(role: Role | None) -> str | None:
    if role is None:
        return None
    return effective_project_membership_role_key(role)


@router.get("/{project_id}/reporting-options", response_model=list[ReportingOptionRead])
def list_reporting_options(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_user.view"),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not is_organization_admin(current_user) and not has_project_access(db, project, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this project")
    return list_reporting_manager_options(
        db,
        project_id=project_id,
        organization_id=current_user.organization_id,
    )

@router.get("", response_model=PaginatedResponse[ProjectUserRead])
def list_project_users(
    project_id: Optional[int] = None,
    user_id: Optional[int] = None,
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_user.view"),
):
    reporting_user = aliased(User)
    query = (
        db.query(ProjectUser, User.name, Project.name, Role.name, reporting_user.name)
        .join(User, User.id == ProjectUser.user_id)
        .join(Project, Project.id == ProjectUser.project_id)
        .outerjoin(Role, Role.id == ProjectUser.role_id)
        .outerjoin(reporting_user, reporting_user.id == ProjectUser.reporting_to)
        .filter(
            ProjectUser.is_deleted == 0,
            User.is_deleted == 0,
            Project.is_deleted == 0,
            ProjectUser.organization_id == current_user.organization_id,
            User.organization_id == current_user.organization_id,
            Project.organization_id == current_user.organization_id,
        )
    )
    if project_id:
        query = query.filter(ProjectUser.project_id == project_id)
    if user_id:
        query = query.filter(ProjectUser.user_id == user_id)
    if search and search.strip():
        like_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.name.ilike(like_term),
                Project.name.ilike(like_term),
                Role.name.ilike(like_term),
                reporting_user.name.ilike(like_term),
            )
        )

    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for item, user_name, project_name, role_name, reporting_to_name in rows:
        item.user_name = user_name or "Unknown"
        item.project_name = project_name or "Unknown"
        item.role_name = role_name or "Employee"
        item.reporting_to_name = reporting_to_name or None
        items.append(item)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size
    }

@router.post("", response_model=ProjectUserRead)
def create_project_user(
    data: ProjectUserCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_user.create"),
):
    # Check if duplicate
    existing = db.query(ProjectUser).filter(
        ProjectUser.project_id == data.project_id,
        ProjectUser.user_id == data.user_id,
        ProjectUser.organization_id == current_user.organization_id,
        ProjectUser.is_deleted == 0
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already assigned to this project")
    
    # Get org_id from project
    project = db.query(Project).filter(
        Project.id == data.project_id,
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    user = db.query(User).filter(
        User.id == data.user_id,
        User.organization_id == current_user.organization_id,
        User.is_deleted == 0,
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.organization_id != project.organization_id:
        raise HTTPException(status_code=400, detail="User does not belong to this project's organization")

    role = _resolve_project_membership_role(
        db,
        organization_id=project.organization_id,
        role_id=data.role_id,
        role_key=data.role_key,
    )
    reporting_to = validate_reporting_to_user(
        db,
        project_id=data.project_id,
        organization_id=project.organization_id,
        reporting_to=data.reporting_to,
        project_role_key=_effective_project_role_key(role),
    )
        
    new_item = ProjectUser(
        project_id=data.project_id,
        user_id=data.user_id,
        role_id=role.id if role else None,
        reporting_to=reporting_to,
        status=data.status,
        organization_id=project.organization_id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    new_item.user_name = user.name if user else "Unknown"
    new_item.project_name = project.name
    new_item.role_name = role.name if role else "Employee"
    new_item.reporting_to_name = (
        db.query(User.name)
        .filter(
            User.id == new_item.reporting_to,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
        .scalar()
        if new_item.reporting_to
        else None
    )
    return new_item

@router.put("/{id}", response_model=ProjectUserRead)
def update_project_user(
    id: int,
    data: ProjectUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_user.edit"),
):
    item = db.query(ProjectUser).filter(
        ProjectUser.id == id,
        ProjectUser.organization_id == current_user.organization_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Not found")

    update_data = data.model_dump(exclude_unset=True)
    project = None
    if "project_id" in update_data and update_data["project_id"] is not None:
        project = db.query(Project).filter(
            Project.id == update_data["project_id"],
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        item.organization_id = project.organization_id

    if "user_id" in update_data and update_data["user_id"] is not None:
        user = db.query(User).filter(
            User.id == update_data["user_id"],
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        ).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        target_project = project or db.query(Project).filter(
            Project.id == item.project_id,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
        ).first()
        if target_project and user.organization_id != target_project.organization_id:
            raise HTTPException(status_code=400, detail="User does not belong to this project's organization")

    if "role_id" in update_data or "role_key" in update_data:
        target_project = project or db.query(Project).filter(
            Project.id == item.project_id,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
        ).first()
        role = _resolve_project_membership_role(
            db,
            organization_id=target_project.organization_id if target_project else item.organization_id,
            role_id=update_data.get("role_id"),
            role_key=update_data.get("role_key"),
        )
        update_data["role_id"] = role.id if role else None
    else:
        role = db.query(Role).filter(Role.id == item.role_id, Role.is_deleted == 0).first() if item.role_id else None

    target_project = project or db.query(Project).filter(
        Project.id == item.project_id,
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    ).first()
    update_data["reporting_to"] = validate_reporting_to_user(
        db,
        project_id=(target_project.id if target_project else item.project_id),
        organization_id=(target_project.organization_id if target_project else item.organization_id),
        reporting_to=update_data.get("reporting_to", item.reporting_to),
        project_role_key=_effective_project_role_key(role),
    )

    update_data.pop("role_key", None)

    for key, value in update_data.items():
        setattr(item, key, value)
    item.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(item)
    user = db.query(User).filter(User.id == item.user_id, User.organization_id == current_user.organization_id).first()
    project = project or db.query(Project).filter(
        Project.id == item.project_id,
        Project.organization_id == current_user.organization_id,
    ).first()
    role = db.query(Role).filter(Role.id == item.role_id).first() if item.role_id else None
    item.user_name = user.name if user else "Unknown"
    item.project_name = project.name if project else "Unknown"
    item.role_name = role.name if role else "Employee"
    item.reporting_to_name = (
        db.query(User.name)
        .filter(
            User.id == item.reporting_to,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
        .scalar()
        if item.reporting_to
        else None
    )
    return item

@router.delete("/{id}")
def delete_project_user(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_user.delete"),
):
    item = db.query(ProjectUser).filter(
        ProjectUser.id == id,
        ProjectUser.organization_id == current_user.organization_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(item)
    db.commit()
    return {"message": "Deleted"}
