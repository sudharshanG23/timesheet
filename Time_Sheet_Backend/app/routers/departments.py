"""Department CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Department, DepartmentCategory, User
from app.models.department import DeptManager
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_department,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import DepartmentCreate, DepartmentResponse, DepartmentUpdate, PaginatedResponse
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "department"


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
        q = org_scoped_query(db, Department).filter(Department.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Department.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    slug = _make_slug(name)
    query = org_scoped_query(db, Department).filter(
        func.lower(func.trim(Department.name)) == slug
    )
    if exclude_id is not None:
        query = query.filter(Department.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A department named "{name.strip()}" already exists.',
        )


def _validate_category(db: Session, category_id: int | None) -> None:
    if category_id is None:
        return
    category = (
        org_scoped_query(db, DepartmentCategory)
        .filter(DepartmentCategory.id == category_id)
        .first()
    )
    if category is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category_id")


def _validate_parent_department(
    db: Session,
    parent_department_id: int | None,
    *,
    exclude_id: int | None = None,
) -> None:
    if parent_department_id is None:
        return
    if exclude_id is not None and parent_department_id == exclude_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A department cannot be its own parent")
    parent_department = (
        org_scoped_query(db, Department)
        .filter(Department.id == parent_department_id)
        .first()
    )
    if parent_department is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid parent_department_id")


def _validate_managers(db: Session, manager_ids: list[int] | None) -> None:
    if not manager_ids:
        return
    managers = org_scoped_query(db, User).filter(User.id.in_(manager_ids)).all()
    if len(managers) != len(set(manager_ids)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more invalid manager_ids")



def _renumber_dept_codes(db: Session) -> None:
    """Reassign dept_code so the newest department = DEP001, sorted desc by id."""
    active = (
        db.query(Department)
        .order_by(Department.id.desc())
        .all()
    )
    for idx, dept in enumerate(active, start=1):
        dept.dept_code = f"DEP{idx:03d}"


def _dept_query(db: Session):
    return org_scoped_query(db, Department).options(
        joinedload(Department.category),
        joinedload(Department.manager),
        joinedload(Department.parent_department),
        joinedload(Department.managers_assoc).joinedload(DeptManager.manager),
        joinedload(Department.creator),
        joinedload(Department.updater),
        joinedload(Department.users),
    )


_DEPT_SORT_FIELDS = {"name": Department.name, "status": Department.status, "created_at": Department.created_at, "id": Department.id, "category_name": DepartmentCategory.name}


@router.get("", response_model=PaginatedResponse[DepartmentResponse])
def list_departments(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    category_id: int | None = Query(None),
    manager_id: int | None = Query(None),
    status: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("department.view"),
):
    q = _dept_query(db)

    if category_id is not None:
        q = q.filter(Department.category_id == category_id)
    if manager_id is not None:
        q = q.filter(Department.manager_id == manager_id)
    if status is not None:
        q = q.filter(Department.status == status)

    if search:
        # Search by name, category_name, manager_name, or created_by_name, updated_by_name, deleted_by_name
        # We can just do a simple ilike on related fields instead of complex joins if we just join.
        # Actually SQLAlchemy needs explicit joins.
        from sqlalchemy import or_
        from sqlalchemy.orm import aliased

        CategoryAlias = aliased(DepartmentCategory)
        ManagerAlias = aliased(User)
        CreatorAlias = aliased(User)
        UpdaterAlias = aliased(User)

        q = q.outerjoin(CategoryAlias, Department.category_id == CategoryAlias.id)\
             .outerjoin(ManagerAlias, Department.manager_id == ManagerAlias.id)\
             .outerjoin(CreatorAlias, Department.created_by == CreatorAlias.id)\
             .outerjoin(UpdaterAlias, Department.updated_by == UpdaterAlias.id)

        q = q.filter(
            or_(
                Department.name.ilike(f"%{search}%"),
                CategoryAlias.name.ilike(f"%{search}%"),
                ManagerAlias.name.ilike(f"%{search}%"),
                CreatorAlias.name.ilike(f"%{search}%"),
            )
        )
    if sort_by == "category_name":
        q = q.outerjoin(DepartmentCategory, Department.category_id == DepartmentCategory.id)
    q = apply_sort(q, sort_by, sort_order, _DEPT_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_department(d) for d in result["items"]]
    return result


@router.get("/{department_id}", response_model=DepartmentResponse)
def get_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department.view"),
):
    dept = _dept_query(db).filter(Department.id == department_id).first()
    if dept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    return enrich_department(dept)


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department.create"),
):
    _assert_name_unique(db, payload.name)
    _validate_category(db, payload.category_id)
    _validate_parent_department(db, payload.parent_department_id)
    _validate_managers(db, payload.manager_ids)
    values = payload.model_dump(exclude={'manager_ids'})
    values["slug"] = _generate_unique_slug(db, payload.name)
    department = Department(
        organization_id=current_org_id(),
        **values
    )
    set_create_timestamps(department, current_user)
    db.add(department)
    db.commit()
    db.refresh(department)

    if payload.manager_ids:
        for mid in set(payload.manager_ids):
            db.add(DeptManager(organization_id=current_org_id(), department_id=department.id, manager_id=mid))
        db.commit()
    log_activity(db, "Department", "created", current_user, {
        "department_id": department.id,
        "department_name": department.name,
        "slug": department.slug,
    })
    db.commit()
    _renumber_dept_codes(db)
    db.commit()
    dept = _dept_query(db).filter(Department.id == department.id).first()
    return enrich_department(dept)


@router.put("/{department_id}", response_model=DepartmentResponse)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department.edit"),
):
    department = get_record_or_404(db, Department, department_id)
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and values["name"] is not None:
        _assert_name_unique(db, values["name"], exclude_id=department_id)
        values["slug"] = _generate_unique_slug(db, values["name"], exclude_id=department_id)
    _validate_category(db, values.get("category_id"))
    _validate_parent_department(
        db,
        values.get("parent_department_id", department.parent_department_id),
        exclude_id=department_id,
    )
    
    manager_ids = values.pop("manager_ids", None)
    if manager_ids is not None:
        _validate_managers(db, manager_ids)
    
    apply_model_updates(department, values, current_user)
    db.commit()
    db.refresh(department)

    if manager_ids is not None:
        # Diff-based update: only remove IDs no longer selected, only add new IDs
        existing = {dm.manager_id: dm for dm in db.query(DeptManager).filter(DeptManager.department_id == department.id).all()}
        new_set = set(manager_ids)
        to_remove = set(existing.keys()) - new_set
        to_add = new_set - set(existing.keys())
        for mid in to_remove:
            db.delete(existing[mid])
        for mid in to_add:
            db.add(DeptManager(organization_id=current_org_id(), department_id=department.id, manager_id=mid))
        db.commit()
    log_activity(db, "Department", "updated", current_user, {
        "department_id": department.id,
        "department_name": department.name,
        "slug": department.slug,
    })
    db.commit()
    _renumber_dept_codes(db)
    db.commit()
    dept = _dept_query(db).filter(Department.id == department.id).first()
    return enrich_department(dept)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("department.delete"),
):
    """Allow deletion only for admins and only when the department has no active users."""
    department = get_record_or_404(db, Department, department_id)
    active_user_count = db.query(User).filter(
        User.department_id == department_id,
        User.is_deleted == 0,
    ).count()
    if active_user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This department cannot be deleted because {active_user_count} user(s) are assigned to it.",
        )
    soft_delete(db, department)
    log_activity(db, "Department", "deleted", current_user, {
        "department_id": department.id,
        "department_name": department.name,
        "slug": department.slug,
    })
    db.commit()
    _renumber_dept_codes(db)
    db.commit()
