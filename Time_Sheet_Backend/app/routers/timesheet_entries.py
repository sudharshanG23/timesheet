"""Timesheet entry CRUD router."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Project, Task, TimesheetEntry, User
from app.routers._common import (
    apply_model_updates,
    current_org_id,
    enrich_timesheet_entry,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    set_create_timestamps,
)
from app.schemas import (
    TimesheetEntryCreate,
    TimesheetEntryResponse,
    TimesheetEntryUpdate,
)
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()


def _validate_project(db: Session, project_id: int) -> None:
    project = org_scoped_query(db, Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")


def _validate_task(db: Session, task_id: int | None, project_id: int) -> None:
    if task_id is None:
        return
    task = (
        org_scoped_query(db, Task)
        .join(Project, Task.project_id == Project.id)
        .filter(Task.id == task_id, Task.project_id == project_id)
        .first()
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid task_id")


def _entry_query(db: Session):
    return org_scoped_query(db, TimesheetEntry).options(
        joinedload(TimesheetEntry.user),
        joinedload(TimesheetEntry.project),
        joinedload(TimesheetEntry.task),
    )


@router.get("", response_model=list[TimesheetEntryResponse])
def list_timesheet_entries(
    user_id: int | None = None,
    project_id: int | None = None,
    task_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = _entry_query(db)
    query = query.filter(TimesheetEntry.user_id == (user_id or current_user.id))
    if project_id is not None:
        query = query.filter(TimesheetEntry.project_id == project_id)
    if task_id is not None:
        query = query.filter(TimesheetEntry.task_id == task_id)
    entries = query.order_by(TimesheetEntry.date.desc(), TimesheetEntry.id.desc()).all()
    return [enrich_timesheet_entry(e) for e in entries]


@router.get("/{entry_id}", response_model=TimesheetEntryResponse)
def get_timesheet_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    entry = _entry_query(db).filter(TimesheetEntry.id == entry_id).first()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet entry not found")
    return enrich_timesheet_entry(entry)


@router.post("", response_model=TimesheetEntryResponse, status_code=status.HTTP_201_CREATED)
def create_timesheet_entry(
    payload: TimesheetEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _validate_project(db, payload.project_id)
    _validate_task(db, payload.task_id, payload.project_id)
    entry = TimesheetEntry(
        organization_id=current_org_id(),
        user_id=current_user.id,
        **payload.model_dump(),
    )
    set_create_timestamps(entry)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    log_activity(db, "timesheet_entries", "create", current_user, {"entry_id": entry.id})
    entry = _entry_query(db).filter(TimesheetEntry.id == entry.id).first()
    return enrich_timesheet_entry(entry)


@router.put("/{entry_id}", response_model=TimesheetEntryResponse)
def update_timesheet_entry(
    entry_id: int,
    payload: TimesheetEntryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    entry = get_record_or_404(db, TimesheetEntry, entry_id)
    values = payload.model_dump(exclude_unset=True)
    effective_project_id = values.get("project_id", entry.project_id)
    _validate_project(db, effective_project_id)
    _validate_task(db, values.get("task_id", entry.task_id), effective_project_id)
    apply_model_updates(entry, values)
    db.commit()
    db.refresh(entry)
    log_activity(db, "timesheet_entries", "update", current_user, {"entry_id": entry.id})
    entry = _entry_query(db).filter(TimesheetEntry.id == entry.id).first()
    return enrich_timesheet_entry(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_timesheet_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    entry = get_record_or_404(db, TimesheetEntry, entry_id)
    soft_delete(db, entry)
    log_activity(db, "timesheet_entries", "delete", current_user, {"entry_id": entry_id})
