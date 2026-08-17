"""ProjectClient CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ProjectClient, User
from app.models.project import Project
from app.routers._common import apply_model_updates, apply_sort, current_org_id, enrich_client, get_record_or_404, log_activity, org_scoped_query, paginate_query, set_create_timestamps
from app.schemas import ClientCreate, ClientResponse, ClientUpdate, PaginatedResponse
from app.utils import get_current_active_user
from app.utils.role_guards import is_organization_admin
from app.utils.soft_delete import soft_delete

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "client"


def _require_organization_admin(current_user: User) -> None:
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")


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
        q = org_scoped_query(db, ProjectClient).filter(ProjectClient.slug == candidate)
        if exclude_id is not None:
            q = q.filter(ProjectClient.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    trimmed = (name or "").strip()
    if not trimmed:
        return
    slug = _make_slug(trimmed)
    query = org_scoped_query(db, ProjectClient).filter(
        func.lower(func.trim(ProjectClient.name)) == slug,
        ProjectClient.is_deleted == 0,
    )
    if exclude_id is not None:
        query = query.filter(ProjectClient.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A client named "{trimmed}" already exists.',
        )


def _client_query(db: Session):
    return org_scoped_query(db, ProjectClient).options(
        joinedload(ProjectClient.country),
        joinedload(ProjectClient.creator),
        joinedload(ProjectClient.updater),
    )


def _require_country_id(country_id: int | None) -> int:
    if country_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="country_id is required")
    return int(country_id)


_CLIENT_SORT_FIELDS = {"name": ProjectClient.name, "status": ProjectClient.status, "created_at": ProjectClient.created_at, "id": ProjectClient.id}


@router.get("", response_model=PaginatedResponse[ClientResponse])
def list_clients(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    status: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = _client_query(db)
    if search:
        like_term = f"%{search}%"
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(CreatorAlias, ProjectClient.created_by == CreatorAlias.id)
        q = q.filter(
            (ProjectClient.name.ilike(like_term))
            | (ProjectClient.client_id.ilike(like_term))
            | (ProjectClient.short_name.ilike(like_term))
            | (ProjectClient.contact_person.ilike(like_term))
            | (ProjectClient.country_name.ilike(like_term))
            | (CreatorAlias.name.ilike(like_term))
        )
    if status is not None:
        q = q.filter(ProjectClient.status == status)
    q = apply_sort(q, sort_by, sort_order, _CLIENT_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_client(c) for c in result["items"]]
    return result


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(
    client_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    client = _client_query(db).filter(ProjectClient.id == client_id).first()
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return enrich_client(client)


def _renumber_client_ids(db: Session) -> None:
    active_clients = (
        db.query(ProjectClient)
        .order_by(ProjectClient.id.asc())
        .all()
    )
    for idx, client in enumerate(active_clients, start=1):
        client.client_id = f"CLT{idx:03d}"

def _generate_client_id(db: Session) -> str:
    # Not used, we'll just call renumber_client_ids
    return "PENDING"


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _require_organization_admin(current_user)
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["country_id"] = _require_country_id(values.get("country_id"))
    values["slug"] = _generate_unique_slug(db, payload.name)
    values["client_id"] = _generate_client_id(db)
    client = ProjectClient(organization_id=current_org_id(), **values)
    set_create_timestamps(client, current_user)
    db.add(client)
    db.commit()
    db.refresh(client)
    log_activity(db, "Client", "created", current_user, {
        "client_id": client.id,
        "client_name": client.name,
        "slug": client.slug,
    })
    db.commit()
    _renumber_client_ids(db)
    db.commit()
    db.refresh(client)
    return enrich_client(client)


@router.put("/{client_id}", response_model=ClientResponse)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _require_organization_admin(current_user)
    client = get_record_or_404(db, ProjectClient, client_id)
    updates = payload.model_dump(exclude_unset=True)
    updates["country_id"] = _require_country_id(updates.get("country_id", client.country_id))
    if payload.name is not None:
        _assert_name_unique(db, payload.name, exclude_id=client_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=client_id)
    apply_model_updates(client, updates, current_user)
    db.commit()
    db.refresh(client)
    log_activity(db, "Client", "updated", current_user, {
        "client_id": client.id,
        "client_name": client.name,
        "slug": client.slug,
    })
    db.commit()
    return enrich_client(client)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _require_organization_admin(current_user)
    client = get_record_or_404(db, ProjectClient, client_id)
    # Guard against orphaning active projects that still reference this client.
    active_projects = (
        db.query(Project)
        .filter(Project.client_id == client_id, Project.is_deleted == 0)
        .count()
    )
    if active_projects:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete client: {active_projects} active project(s) reference it.",
        )
    soft_delete(db, client)
    log_activity(db, "Client", "deleted", current_user, {
        "client_id": client.id,
        "client_name": client.name,
        "slug": client.slug,
    })
    db.commit()
    _renumber_client_ids(db)
    db.commit()


@router.post("/bulk-delete", status_code=status.HTTP_200_OK)
def bulk_delete_clients(
    client_ids: list[int],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _require_organization_admin(current_user)
    deleted_count = 0
    errors = []

    for client_id in client_ids:
        client = db.query(ProjectClient).filter(
            ProjectClient.id == client_id,
            ProjectClient.organization_id == current_org_id(),
            ProjectClient.is_deleted == 0,
        ).first()
        if not client:
            errors.append(f"Client with ID {client_id} not found")
            continue
        
        # Check for active projects
        active_projects = (
            db.query(Project)
            .filter(Project.client_id == client_id, Project.is_deleted == 0)
            .count()
        )
        if active_projects:
            errors.append(f"Cannot delete client {client_id}: {active_projects} active project(s) reference it")
            continue
        
        soft_delete(db, client)
        log_activity(db, "Client", "deleted", current_user, {
            "client_id": client.id,
            "client_name": client.name,
            "slug": client.slug,
        })
        deleted_count += 1
    
    db.commit()
    if deleted_count > 0:
        _renumber_client_ids(db)
        db.commit()
    
    return {
        "deleted_count": deleted_count,
        "errors": errors
    }
