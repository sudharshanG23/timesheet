"""Project invitation router."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Organization, Project, ProjectInvite, ProjectUser, Role, User
from app.routers._common import log_activity
from app.schemas import PaginatedResponse
from app.services.project_reporting import (
    effective_project_membership_role_key,
    normalize_project_membership_role_key,
    validate_reporting_to_user,
)
from app.services.outlook_graph_mail_service import outlook_graph_mail_service
from app.services.project_invite_service import (
    build_project_invitation_url,
    generate_project_invitation_token,
    hash_project_invitation_code,
    mark_project_invite_expired,
    normalize_invite_email,
    project_invitation_expiry,
)
from app.utils import get_current_active_user, is_admin

router = APIRouter()


class ProjectInviteCreate(BaseModel):
    email: EmailStr
    project_id: int
    role_id: int | None = None
    role_key: str | None = None
    reporting_to: int | None = None


class ProjectInviteAcceptRequest(BaseModel):
    invitation_code: str


class ProjectInviteRead(BaseModel):
    id: int
    organization_id: int
    project_id: int
    project_name: Optional[str] = None
    email: str
    role_id: int
    reporting_to: Optional[int] = None
    reporting_to_name: Optional[str] = None
    role_name: Optional[str] = None
    status: str
    invite_date: datetime
    expire_date: datetime
    invited_by: Optional[int] = None
    invited_by_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    email_sent: Optional[bool] = None

    class Config:
        from_attributes = True


class ProjectInvitePublicRead(BaseModel):
    organization_id: int
    organization_name: Optional[str] = None
    project_id: int
    project_name: Optional[str] = None
    email: str
    role_id: int
    role_name: Optional[str] = None
    status: str
    invite_date: datetime
    expire_date: datetime
    invited_by_name: Optional[str] = None
    has_existing_account: bool = False


class ProjectInviteAcceptResponse(BaseModel):
    message: str
    invite_status: str
    project_user_id: int
    project_id: int


def _ensure_project_invite_admin(current_user: User) -> None:
    if not is_admin(current_user) and int(getattr(current_user, "is_admin", 0) or 0) != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )


def _invite_query(db: Session):
    return db.query(ProjectInvite).options(
        joinedload(ProjectInvite.project),
        joinedload(ProjectInvite.role),
        joinedload(ProjectInvite.organization),
        joinedload(ProjectInvite.inviter),
        joinedload(ProjectInvite.reporting_manager),
    )


def _expire_pending_invites(db: Session, *, organization_id: int | None = None) -> None:
    now = datetime.utcnow()
    query = db.query(ProjectInvite).filter(
        ProjectInvite.status == "pending",
        ProjectInvite.expire_date <= now,
    )
    if organization_id is not None:
        query = query.filter(ProjectInvite.organization_id == organization_id)
    query.update(
        {
            ProjectInvite.status: "expired",
            ProjectInvite.updated_at: now,
        },
        synchronize_session=False,
    )
    db.commit()


def _serialize_invite(invite: ProjectInvite, *, email_sent: bool | None = None) -> ProjectInviteRead:
    return ProjectInviteRead(
        id=invite.id,
        organization_id=invite.organization_id,
        project_id=invite.project_id,
        project_name=invite.project.name if invite.project else None,
        email=invite.email,
        role_id=invite.role_id,
        reporting_to=invite.reporting_to,
        reporting_to_name=invite.reporting_manager.full_name if invite.reporting_manager else None,
        role_name=invite.role.name if invite.role else None,
        status=invite.status,
        invite_date=invite.invite_date,
        expire_date=invite.expire_date,
        invited_by=invite.invited_by,
        invited_by_name=invite.inviter.full_name if invite.inviter else None,
        created_at=invite.created_at,
        updated_at=invite.updated_at,
        email_sent=email_sent,
    )


def _serialize_public_invite(invite: ProjectInvite, *, has_existing_account: bool = False) -> ProjectInvitePublicRead:
    return ProjectInvitePublicRead(
        organization_id=invite.organization_id,
        organization_name=invite.organization.name if invite.organization else None,
        project_id=invite.project_id,
        project_name=invite.project.name if invite.project else None,
        email=invite.email,
        role_id=invite.role_id,
        role_name=invite.role.name if invite.role else None,
        status=invite.status,
        invite_date=invite.invite_date,
        expire_date=invite.expire_date,
        invited_by_name=invite.inviter.full_name if invite.inviter else None,
        has_existing_account=has_existing_account,
    )


def _normalize_project_invite_role_key(value: str | None) -> str | None:
    return normalize_project_membership_role_key(value)


def _resolve_project_invite_role(
    db: Session,
    *,
    organization_id: int,
    role_id: int | None = None,
    role_key: str | None = None,
) -> Role:
    normalized_role_key = _normalize_project_invite_role_key(role_key)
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

    role = None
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
    if role is None and role_key:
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


def _get_invite_by_raw_code(db: Session, raw_code: str) -> ProjectInvite:
    invite = (
        _invite_query(db)
        .filter(ProjectInvite.invitation_code == hash_project_invitation_code(raw_code))
        .first()
    )
    if invite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    if mark_project_invite_expired(invite):
        db.commit()
        db.refresh(invite)
    return invite


@router.get("", response_model=PaginatedResponse[ProjectInviteRead])
def list_project_invites(
    project_id: int | None = None,
    status_filter: str | None = Query(None, alias="status"),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _ensure_project_invite_admin(current_user)
    _expire_pending_invites(db, organization_id=current_user.organization_id)

    query = _invite_query(db).filter(ProjectInvite.organization_id == current_user.organization_id)
    if project_id is not None:
        query = query.filter(ProjectInvite.project_id == project_id)
    if status_filter:
        query = query.filter(ProjectInvite.status == status_filter)
    if search:
        like_term = f"%{search.strip()}%"
        query = query.join(ProjectInvite.project).join(ProjectInvite.role).filter(
            or_(
                ProjectInvite.email.ilike(like_term),
                Project.name.ilike(like_term),
                Role.name.ilike(like_term),
            )
        )

    total = query.count()
    invites = (
        query.order_by(ProjectInvite.created_at.desc(), ProjectInvite.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [_serialize_invite(invite) for invite in invites],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=ProjectInviteRead, status_code=status.HTTP_201_CREATED)
def create_project_invite(
    payload: ProjectInviteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _ensure_project_invite_admin(current_user)
    normalized_email = normalize_invite_email(payload.email)
    now = datetime.utcnow()
    _expire_pending_invites(db, organization_id=current_user.organization_id)

    project = (
        db.query(Project)
        .filter(
            Project.id == payload.project_id,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
        )
        .first()
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    role = _resolve_project_invite_role(
        db,
        organization_id=current_user.organization_id,
        role_id=payload.role_id,
        role_key=payload.role_key,
    )
    reporting_to = validate_reporting_to_user(
        db,
        project_id=project.id,
        organization_id=current_user.organization_id,
        reporting_to=payload.reporting_to,
        project_role_key=effective_project_membership_role_key(role),
    )

    organization = (
        db.query(Organization)
        .filter(
            Organization.id == current_user.organization_id,
            Organization.is_deleted == 0,
        )
        .first()
    )
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    existing_user = db.query(User).filter(User.email == normalized_email, User.is_deleted == 0).first()
    if existing_user is not None and existing_user.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already belongs to another organization",
        )

    if existing_user is not None:
        existing_membership = (
            db.query(ProjectUser)
            .filter(
                ProjectUser.organization_id == current_user.organization_id,
                ProjectUser.project_id == payload.project_id,
                ProjectUser.user_id == existing_user.id,
                ProjectUser.is_deleted == 0,
            )
            .first()
        )
        if existing_membership is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already assigned to this project",
            )

    duplicate_pending = (
        db.query(ProjectInvite)
        .filter(
            ProjectInvite.organization_id == current_user.organization_id,
            ProjectInvite.project_id == payload.project_id,
            func.lower(ProjectInvite.email) == normalized_email,
            ProjectInvite.status == "pending",
        )
        .first()
    )
    if duplicate_pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending invitation already exists for this email and project",
        )

    raw_code, hashed_code = generate_project_invitation_token()
    invite = ProjectInvite(
        organization_id=current_user.organization_id,
        project_id=project.id,
        email=normalized_email,
        role_id=role.id,
        reporting_to=reporting_to,
        invitation_code=hashed_code,
        invite_date=now,
        expire_date=project_invitation_expiry(now),
        status="pending",
        invited_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(invite)
    db.commit()
    log_activity(db, "ProjectInvites", "create", current_user, {"project_id": project.id, "email": normalized_email, "role_id": role.id})
    db.refresh(invite)
    invite = _invite_query(db).filter(ProjectInvite.id == invite.id).first()

    email_sent = outlook_graph_mail_service.send_project_invite_email(
        recipient_email=normalized_email,
        recipient_name=existing_user.full_name if existing_user else None,
        inviter_name=current_user.full_name,
        project_name=project.name,
        role_name=role.name,
        invite_url=build_project_invitation_url(raw_code),
        expire_date=invite.expire_date,
    )
    return _serialize_invite(invite, email_sent=email_sent)


@router.post("/accept", response_model=ProjectInviteAcceptResponse)
def accept_project_invite(
    payload: ProjectInviteAcceptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    invite = _get_invite_by_raw_code(db, payload.invitation_code)
    normalized_email = normalize_invite_email(current_user.email)

    if normalized_email != invite.email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invitation email does not match the signed-in user",
        )
    if current_user.organization_id != invite.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invitation organization does not match the signed-in user",
        )
    if invite.status in {"expired", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invitation is {invite.status}",
        )

    membership = (
        db.query(ProjectUser)
        .filter(
            ProjectUser.organization_id == invite.organization_id,
            ProjectUser.project_id == invite.project_id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
        )
        .first()
    )
    now = datetime.utcnow()
    if membership is None:
        membership = ProjectUser(
            organization_id=invite.organization_id,
            project_id=invite.project_id,
            user_id=current_user.id,
            role_id=invite.role_id,
            reporting_to=invite.reporting_to,
            status=1,
            created_at=now,
            updated_at=now,
        )
        db.add(membership)
        db.flush()

    consumed_status = "accepted"
    db.delete(invite)
    db.commit()
    log_activity(db, "ProjectInvites", "accept", current_user, {"project_id": invite.project_id, "invite_id": invite.id})
    db.refresh(membership)
    return ProjectInviteAcceptResponse(
        message="Project invitation accepted",
        invite_status=consumed_status,
        project_user_id=membership.id,
        project_id=membership.project_id,
    )


@router.get("/{invitation_code}", response_model=ProjectInvitePublicRead)
def get_project_invite(invitation_code: str, db: Session = Depends(get_db)):
    invite = _get_invite_by_raw_code(db, invitation_code)
    existing_user = (
        db.query(User.id)
        .filter(
            func.lower(User.email) == invite.email,
            User.is_deleted == 0,
        )
        .first()
    )
    return _serialize_public_invite(invite, has_existing_account=existing_user is not None)


@router.post("/{invite_id}/resend", response_model=ProjectInviteRead)
def resend_project_invite(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _ensure_project_invite_admin(current_user)
    invite = (
        _invite_query(db)
        .filter(
            ProjectInvite.id == invite_id,
            ProjectInvite.organization_id == current_user.organization_id,
        )
        .first()
    )
    if invite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    if mark_project_invite_expired(invite):
        db.commit()
        db.refresh(invite)
    if invite.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending invitations can be resent",
        )

    raw_code, hashed_code = generate_project_invitation_token()
    now = datetime.utcnow()
    invite.invitation_code = hashed_code
    invite.invite_date = now
    invite.expire_date = project_invitation_expiry(now)
    invite.updated_at = now
    db.commit()
    log_activity(db, "ProjectInvites", "resend", current_user, {"invite_id": invite.id, "project_id": invite.project_id})
    db.refresh(invite)

    existing_user = db.query(User).filter(User.email == invite.email, User.is_deleted == 0).first()
    email_sent = outlook_graph_mail_service.send_project_invite_email(
        recipient_email=invite.email,
        recipient_name=existing_user.full_name if existing_user else None,
        inviter_name=current_user.full_name,
        project_name=invite.project.name if invite.project else f"Project {invite.project_id}",
        role_name=invite.role.name if invite.role else "Project Member",
        invite_url=build_project_invitation_url(raw_code),
        expire_date=invite.expire_date,
    )
    return _serialize_invite(invite, email_sent=email_sent)


@router.post("/{invite_id}/cancel", response_model=ProjectInviteRead)
def cancel_project_invite(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _ensure_project_invite_admin(current_user)
    invite = (
        _invite_query(db)
        .filter(
            ProjectInvite.id == invite_id,
            ProjectInvite.organization_id == current_user.organization_id,
        )
        .first()
    )
    if invite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    if mark_project_invite_expired(invite):
        db.commit()
        db.refresh(invite)
    if invite.status == "cancelled":
        return _serialize_invite(invite)
    if invite.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending invitations can be cancelled",
        )

    invite.status = "cancelled"
    invite.updated_at = datetime.utcnow()
    db.commit()
    log_activity(db, "ProjectInvites", "cancel", current_user, {"invite_id": invite.id, "project_id": invite.project_id})
    db.refresh(invite)
    return _serialize_invite(invite)


@router.delete("/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_invite(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _ensure_project_invite_admin(current_user)
    invite = (
        _invite_query(db)
        .filter(
            ProjectInvite.id == invite_id,
            ProjectInvite.organization_id == current_user.organization_id,
        )
        .first()
    )
    if invite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    db.delete(invite)
    db.commit()
    log_activity(db, "ProjectInvites", "delete", current_user, {"invite_id": invite.id, "project_id": invite.project_id, "email": invite.email})
