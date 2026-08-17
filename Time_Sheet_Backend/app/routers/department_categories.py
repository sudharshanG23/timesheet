"""Department category CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import DepartmentCategory, User
from app.models.department import Department
from app.routers._common import apply_model_updates, apply_sort, current_org_id, enrich_department_category, get_record_or_404, org_scoped_query, paginate_query, set_create_timestamps
from app.schemas import (
    DepartmentCategoryCreate,
    DepartmentCategoryResponse,
    DepartmentCategoryUpdate,
    PaginatedResponse,
)
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "department-category"
DUPLICATE_CATEGORY_MESSAGE = "department category already exists"


def _make_slug(name: str) -> str:
    """Normalise a category name for uniqueness comparison."""
    return re.sub(r"\s+", " ", name.strip()).lower()


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    """Raise 409 if an active category with the same normalised name exists."""
    normalized_name = _make_slug(name)
    query = org_scoped_query(db, DepartmentCategory).filter(
        func.lower(func.trim(DepartmentCategory.name)) == normalized_name
    )
    if exclude_id is not None:
        query = query.filter(DepartmentCategory.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_CATEGORY_MESSAGE,
        )


def _slugify(value: str) -> str:
    """Build a URL-safe slug while preserving unicode letters where possible."""
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _build_slug_candidate(base_slug: str, suffix: int | None = None) -> str:
    if suffix is None:
        return base_slug
    suffix_text = f"-{suffix}"
    head = base_slug[: MAX_SLUG_LENGTH - len(suffix_text)].rstrip("-")
    if not head:
        head = SLUG_FALLBACK[: MAX_SLUG_LENGTH - len(suffix_text)].rstrip("-")
    return f"{head}{suffix_text}"


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base_slug = _slugify(name) or SLUG_FALLBACK
    candidate = _build_slug_candidate(base_slug)
    suffix = 1
    while True:
        query = org_scoped_query(db, DepartmentCategory).filter(DepartmentCategory.slug == candidate)
        if exclude_id is not None:
            query = query.filter(DepartmentCategory.id != exclude_id)
        if not query.first():
            return candidate
        candidate = _build_slug_candidate(base_slug, suffix)
        suffix += 1


_DC_SORT_FIELDS = {"name": DepartmentCategory.name, "status": DepartmentCategory.status, "created_at": DepartmentCategory.created_at, "id": DepartmentCategory.id}


def _category_query(db: Session):
    return org_scoped_query(db, DepartmentCategory).options(
        joinedload(DepartmentCategory.creator),
        joinedload(DepartmentCategory.updater),
    )


@router.get("", response_model=PaginatedResponse[DepartmentCategoryResponse])
def list_department_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("department_category.view"),
):
    q = _category_query(db)
    if search:
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(CreatorAlias, DepartmentCategory.created_by == CreatorAlias.id)
        q = q.filter(
            (DepartmentCategory.name.ilike(f"%{search}%")) |
            (CreatorAlias.name.ilike(f"%{search}%"))
        )
    q = apply_sort(q, sort_by, sort_order, _DC_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_department_category(c) for c in result["items"]]
    return result


@router.get("/{category_id}", response_model=DepartmentCategoryResponse)
def get_department_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department_category.view"),
):
    category = _category_query(db).filter(DepartmentCategory.id == category_id).first()
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department category not found")
    return enrich_department_category(category)


@router.post("", response_model=DepartmentCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_department_category(
    payload: DepartmentCategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department_category.create"),
):
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)
    category = DepartmentCategory(organization_id=current_org_id(), **values)
    set_create_timestamps(category, current_user)
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_CATEGORY_MESSAGE,
        ) from None
    db.refresh(category)
    return enrich_department_category(category)


@router.put("/{category_id}", response_model=DepartmentCategoryResponse)
def update_department_category(
    category_id: int,
    payload: DepartmentCategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department_category.edit"),
):
    category = get_record_or_404(db, DepartmentCategory, category_id)
    updates = payload.model_dump(exclude_unset=True)
    if payload.name is not None:
        _assert_name_unique(db, payload.name, exclude_id=category_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=category_id)
    apply_model_updates(category, updates, current_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_CATEGORY_MESSAGE,
        ) from None
    db.refresh(category)
    return enrich_department_category(category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department_category.delete"),
):
    category = get_record_or_404(db, DepartmentCategory, category_id)
    active_depts = (
        db.query(Department)
        .filter(Department.category_id == category_id, Department.is_deleted == 0)
        .count()
    )
    if active_depts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete category: {active_depts} active department(s) reference it.",
        )
    soft_delete(db, category)
