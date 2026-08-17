"""Organization CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization, User
from app.routers._common import apply_model_updates, apply_sort, get_record_or_404, paginate_query, set_create_timestamps
from app.schemas import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    PaginatedResponse,
)
from app.utils import get_current_active_user
from app.utils.soft_delete import active_query, soft_delete
from app.routers._common import log_activity
from app.services.permission_service import require_permission

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "organization"


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    return value[:_MAX_SLUG].strip("-")


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base = _slugify(name) or _SLUG_FALLBACK
    candidate = base
    suffix = 1
    while True:
        q = active_query(db, Organization).filter(Organization.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Organization.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    slug = _make_slug(name)
    query = active_query(db, Organization).filter(
        func.lower(func.trim(Organization.name)) == slug
    )
    if exclude_id is not None:
        query = query.filter(Organization.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'An organization named "{name.strip()}" already exists.',
        )


_ORG_SORT_FIELDS = {
    "name": Organization.name,
    "status": Organization.status,
    "created_at": Organization.created_at,
    "id": Organization.id,
}


@router.get("", response_model=PaginatedResponse[OrganizationResponse])
def list_organizations(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.view"),
):
    q = active_query(db, Organization)
    if search:
        q = q.filter(Organization.name.ilike(f"%{search}%"))
    q = apply_sort(q, sort_by, sort_order, _ORG_SORT_FIELDS)
    return paginate_query(q, page, page_size)


@router.get("/my", response_model=OrganizationResponse)
def get_my_organization(
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.view"),
):
    """Return the organization the current user belongs to."""
    return get_record_or_404(db, Organization, current_user.organization_id, org_scoped=False)


@router.get("/public")
def list_organizations_public(db: Session = Depends(get_db)):
    return [
        {"id": org.id, "name": org.name}
        for org in active_query(db, Organization).order_by(Organization.name.asc()).all()
    ]


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.view"),
):
    return get_record_or_404(db, Organization, organization_id, org_scoped=False)


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.edit"),
):
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)
    organization = Organization(**values)
    set_create_timestamps(organization)
    db.add(organization)
    db.commit()
    db.refresh(organization)
    log_activity(db, "Organization", "created", current_user, {"organization_id": organization.id, "name": organization.name})
    return organization


@router.put("/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    organization_id: int,
    payload: OrganizationUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.edit"),
):
    organization = get_record_or_404(db, Organization, organization_id, org_scoped=False)
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and values["name"] is not None:
        _assert_name_unique(db, values["name"], exclude_id=organization_id)
        values["slug"] = _generate_unique_slug(db, values["name"], exclude_id=organization_id)
    apply_model_updates(organization, values)
    db.commit()
    db.refresh(organization)
    log_activity(db, "Organization", "updated", current_user, {"organization_id": organization.id, "name": organization.name})
    return organization


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("organization.edit"),
):
    organization = get_record_or_404(db, Organization, organization_id, org_scoped=False)
    soft_delete(db, organization)
