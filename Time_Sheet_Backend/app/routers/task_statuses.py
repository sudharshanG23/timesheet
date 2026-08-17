"""Task Status Board CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import TaskStatusBoard, User, Task
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
    enrich_task_status,
)
from app.schemas import (
    TaskStatusBoardCreate,
    TaskStatusBoardResponse,
    TaskStatusBoardUpdate,
    PaginatedResponse,
)
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "task-status"
DUPLICATE_MESSAGE = "task status with this name already exists"

def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    normalized = _make_slug(name)
    q = org_scoped_query(db, TaskStatusBoard).filter(
        func.lower(func.trim(TaskStatusBoard.name)) == normalized
    )
    if exclude_id is not None:
        q = q.filter(TaskStatusBoard.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE)


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base_slug = _slugify(name) or SLUG_FALLBACK
    candidate = base_slug
    suffix = 1
    while True:
        q = org_scoped_query(db, TaskStatusBoard).filter(TaskStatusBoard.slug == candidate)
        if exclude_id is not None:
            q = q.filter(TaskStatusBoard.id != exclude_id)
        if not q.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base_slug[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
        suffix += 1


_SORT_FIELDS = {
    "name": TaskStatusBoard.name,
    "sequence": TaskStatusBoard.sequence,
    "status": TaskStatusBoard.status,
    "created_at": TaskStatusBoard.created_at,
    "id": TaskStatusBoard.id,
}


def _status_query(db: Session):
    return org_scoped_query(db, TaskStatusBoard).options(
        joinedload(TaskStatusBoard.creator),
        joinedload(TaskStatusBoard.updater),
    )


@router.get("", response_model=PaginatedResponse[TaskStatusBoardResponse])
def list_task_statuses(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("sequence"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.view"),
):
    q = _status_query(db)
    if search:
        q = q.filter(TaskStatusBoard.name.ilike(f"%{search}%"))
    q = apply_sort(q, sort_by, sort_order, _SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_task_status(s) for s in result["items"]]
    return result


@router.post("/resequence", status_code=status.HTTP_200_OK)
def resequence_task_statuses(
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.edit"),
):
    """Re-number all task statuses 0, 1, 2, 3... in their current sequence order, removing gaps and duplicates."""
    records = (
        org_scoped_query(db, TaskStatusBoard)
        .order_by(TaskStatusBoard.sequence.asc().nullslast(), TaskStatusBoard.id.asc())
        .all()
    )
    for idx, record in enumerate(records):
        record.sequence = idx
    log_activity(db, "task_statuses", "resequence", current_user, {"count": len(records)})
    db.commit()
    return {"resequenced": len(records)}


@router.get("/{status_id}", response_model=TaskStatusBoardResponse)
def get_task_status(
    status_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.view"),
):
    status = _status_query(db).filter(TaskStatusBoard.id == status_id).first()
    if status is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task status not found")
    return enrich_task_status(status)


@router.post("", response_model=TaskStatusBoardResponse, status_code=status.HTTP_201_CREATED)
def create_task_status(
    payload: TaskStatusBoardCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.create"),
):
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)

    # Handle re-sequencing
    target_seq = values.get("sequence")
    if target_seq is not None:
        org_id = current_org_id()
        db.query(TaskStatusBoard).filter(
            TaskStatusBoard.organization_id == org_id,
            TaskStatusBoard.is_deleted == 0,
            TaskStatusBoard.sequence >= target_seq
        ).update({TaskStatusBoard.sequence: TaskStatusBoard.sequence + 1}, synchronize_session=False)
    else:
        # Default to max sequence + 1
        max_seq = db.query(func.max(TaskStatusBoard.sequence)).filter(
            TaskStatusBoard.organization_id == current_org_id()
        ).scalar()
        values["sequence"] = (max_seq + 1) if max_seq is not None else 0

    record = TaskStatusBoard(organization_id=current_org_id(), **values)
    set_create_timestamps(record, current_user)
    db.add(record)
    log_activity(db, "task_statuses", "create", current_user, {"name": record.name, "sequence": record.sequence})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(record)
    return enrich_task_status(record)


@router.put("/{status_id}", response_model=TaskStatusBoardResponse)
def update_task_status(
    status_id: int,
    payload: TaskStatusBoardUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.edit"),
):
    record = get_record_or_404(db, TaskStatusBoard, status_id)
    updates = payload.model_dump(exclude_unset=True)
    
    if payload.name is not None:
        _assert_name_unique(db, payload.name, exclude_id=status_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=status_id)
    
    # Handle sequence change with shifting
    new_seq = updates.get("sequence")
    if new_seq is not None and new_seq != record.sequence:
        org_id = current_org_id()
        # Shift others to make room
        db.query(TaskStatusBoard).filter(
            TaskStatusBoard.organization_id == org_id,
            TaskStatusBoard.is_deleted == 0,
            TaskStatusBoard.id != status_id,
            TaskStatusBoard.sequence >= new_seq
        ).update({TaskStatusBoard.sequence: TaskStatusBoard.sequence + 1}, synchronize_session=False)

    apply_model_updates(record, updates, current_user)
    log_activity(db, "task_statuses", "update", current_user, {"status_id": status_id, "name": record.name, "sequence": record.sequence})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(record)
    return enrich_task_status(record)


@router.delete("/{status_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_status(
    status_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("task_status.delete"),
):
    record = get_record_or_404(db, TaskStatusBoard, status_id)
    active_tasks = db.query(Task).filter(
        Task.status_id == status_id, Task.is_deleted == 0
    ).count()
    if active_tasks > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete status: {active_tasks} active task(s) use it. Reassign them first.",
        )
    deleted_seq = record.sequence
    org_id = record.organization_id

    # Soft delete the record
    log_activity(db, "task_statuses", "delete", current_user, {"status_id": status_id, "name": record.name, "sequence": deleted_seq})
    soft_delete(db, record)
    
    # Shift higher sequences down to fill the gap
    if deleted_seq is not None:
        db.query(TaskStatusBoard).filter(
            TaskStatusBoard.organization_id == org_id,
            TaskStatusBoard.is_deleted == 0,
            TaskStatusBoard.sequence > deleted_seq
        ).update({TaskStatusBoard.sequence: TaskStatusBoard.sequence - 1}, synchronize_session=False)
        db.commit()
