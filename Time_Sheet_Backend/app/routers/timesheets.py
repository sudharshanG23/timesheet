from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape
from math import isfinite
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, exists
from sqlalchemy.orm import Session, joinedload, object_session

from app.config import get_settings
from app.database import get_db
from app.models import (
    Epic,
    Milestone,
    Project,
    ProjectUser,
    Role,
    Sprint,
    Task,
    TimeEntry,
    Timesheet,
    TimesheetApproval,
    TimesheetRowApproval,
    TimesheetDecision,
    TimesheetStatus,
    User,
)
from app.schemas import (
    TimesheetApprovalAction,
    TimesheetApprovalResponse,
    TimesheetCreate,
    TimesheetResponse,
    TimesheetRowApprovalAction,
    TimesheetRowCreate,
    TimesheetRowResponse,
    TimesheetSubmitAction,
    TimesheetUpdate,
)
from app.services.email_service import email_service
from app.services.notification_service import NotificationService
from app.services.project_reporting import effective_project_membership_role_key
from app.routers._common import log_activity
from app.utils import get_current_active_user
from app.utils.role_guards import (
    PROJECT_ADMIN_ROLES,
    is_manager,
    is_organization_admin,
    is_project_admin_role,
)

router = APIRouter()

MINIMUM_SUBMISSION_HOURS = 40.0
MAX_DAY_HOURS = 24.0
ALLOWED_EXPENDITURE_TYPES = {
    "billable": "Billable",
    "non-billable": "Non-Billable",
    "non billable": "Non-Billable",
    "no billable": "Non-Billable",
}
PENDING_STATUSES = {TimesheetStatus.PENDING_APPROVAL.value, TimesheetStatus.SUBMITTED.value}
EDITABLE_STATUSES = {
    TimesheetStatus.DRAFT.value,
    TimesheetStatus.DENIED.value,
    TimesheetStatus.REJECTED.value,
    TimesheetStatus.RETURNED.value,
}


def _week_days(week_starting: date) -> list[date]:
    return [week_starting + timedelta(days=offset) for offset in range(7)]


def _week_ending(week_starting: date) -> date:
    return week_starting + timedelta(days=6)


def _normalize_week_starting(day_value: date) -> date:
    return day_value - timedelta(days=((day_value.weekday() + 1) % 7))


def _normalize_status(status_value: str | None) -> str:
    if not status_value:
        return TimesheetStatus.DRAFT.value
    lowered = status_value.strip().lower()
    if lowered == TimesheetStatus.SUBMITTED.value:
        return TimesheetStatus.PENDING_APPROVAL.value
    if lowered == TimesheetStatus.REJECTED.value:
        return TimesheetStatus.DENIED.value
    return lowered


def _public_status(status_value: str | None) -> str:
    normalized = _normalize_status(status_value)
    if normalized == TimesheetStatus.DENIED.value:
        return TimesheetStatus.REJECTED.value
    return normalized


def _timesheet_query(db: Session):
    return (
        db.query(Timesheet)
        .options(
            joinedload(Timesheet.user),
            joinedload(Timesheet.approval_owner_user),
            joinedload(Timesheet.entries).joinedload(TimeEntry.project),
            joinedload(Timesheet.entries).joinedload(TimeEntry.task),
            joinedload(Timesheet.approvals).joinedload(TimesheetApproval.approver),
            joinedload(Timesheet.approvals).joinedload(TimesheetApproval.actor),
            joinedload(Timesheet.row_approvals).joinedload(TimesheetRowApproval.approver),
            joinedload(Timesheet.row_approvals).joinedload(TimesheetRowApproval.actor),
        )
    )


def _status_values_for_filter(status_value: str) -> list[str]:
    normalized = _normalize_status(status_value)
    if normalized == "all":
        return [
            TimesheetStatus.PENDING_APPROVAL.value,
            TimesheetStatus.SUBMITTED.value,
            TimesheetStatus.APPROVED.value,
            TimesheetStatus.DENIED.value,
            TimesheetStatus.REJECTED.value,
        ]
    if normalized == TimesheetStatus.PENDING_APPROVAL.value:
        return [TimesheetStatus.PENDING_APPROVAL.value, TimesheetStatus.SUBMITTED.value]
    if normalized == TimesheetStatus.DENIED.value:
        return [TimesheetStatus.DENIED.value, TimesheetStatus.REJECTED.value]
    return [normalized]


def _can_access_approval_queue(current_user: User, db: Session | None = None) -> bool:
    return True


def _ensure_timesheet_access(timesheet: Timesheet, current_user: User) -> None:
    normalized_status = _normalize_status(timesheet.status)
    allowed = (
        timesheet.user_id == current_user.id
        or timesheet.approval_owner_user_id == current_user.id
        or is_manager(current_user)
        or is_organization_admin(current_user)
    )
    if not allowed and normalized_status not in PENDING_STATUSES:
        allowed = False
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")


def _ensure_approval_read_access(timesheet: Timesheet, current_user: User, db: Session | None = None) -> None:
    if is_organization_admin(current_user):
        return
    if timesheet.approval_owner_user_id == current_user.id:
        return
    if db is not None:
        from app.models import TimesheetRowApproval
        has_row_approval = db.query(TimesheetRowApproval.id).filter(
            TimesheetRowApproval.timesheet_id == timesheet.id,
            TimesheetRowApproval.approver_user_id == current_user.id
        ).first()
        if has_row_approval:
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to review this timesheet")


def _serialize_approval_history(timesheet: Timesheet) -> list[TimesheetApprovalResponse]:
    history: list[TimesheetApprovalResponse] = []
    for item in sorted(
        timesheet.approvals,
        key=lambda approval: (
            approval.acted_at or approval.created_at or datetime.min,
            approval.created_at or datetime.min,
            approval.id,
        ),
    ):
        history.append(
            TimesheetApprovalResponse(
                id=item.id,
                timesheet_id=item.timesheet_id,
                approver_user_id=item.approver_user_id,
                actor_user_id=item.actor_user_id,
                decision=_public_status(item.decision),
                comment=item.comment,
                created_at=item.created_at,
                acted_at=item.acted_at,
                approver_name=item.approver.full_name if item.approver else None,
                actor_name=item.actor.full_name if item.actor else None,
            )
        )
    return history


def _default_row_approval_status(timesheet_status: str | None) -> str:
    normalized_status = _normalize_status(timesheet_status)
    if normalized_status == TimesheetStatus.APPROVED.value:
        return TimesheetDecision.APPROVED.value
    if normalized_status == TimesheetStatus.DENIED.value:
        return TimesheetDecision.DENIED.value
    return TimesheetDecision.PENDING.value


def _latest_row_approvals(timesheet: Timesheet) -> dict[str, TimesheetRowApproval]:
    latest: dict[str, TimesheetRowApproval] = {}
    for item in sorted(
        timesheet.row_approvals,
        key=lambda approval: (
            approval.acted_at or approval.created_at or datetime.min,
            approval.created_at or datetime.min,
            approval.id,
        ),
    ):
        latest[item.line_key] = item
    return latest


def _latest_row_rejections(timesheet: Timesheet) -> dict[str, TimesheetRowApproval]:
    latest: dict[str, TimesheetRowApproval] = {}
    for item in sorted(
        timesheet.row_approvals,
        key=lambda approval: (
            approval.acted_at or approval.created_at or datetime.min,
            approval.created_at or datetime.min,
            approval.id,
        ),
    ):
        if item.decision in {TimesheetDecision.DENIED.value, TimesheetStatus.REJECTED.value}:
            latest[item.line_key] = item
    return latest


def _latest_resolution_comment(timesheet: Timesheet) -> str | None:
    for item in reversed(
        sorted(
            timesheet.approvals,
            key=lambda approval: (
                approval.acted_at or approval.created_at or datetime.min,
                approval.created_at or datetime.min,
                approval.id,
            ),
        )
    ):
        if item.decision == TimesheetDecision.RESUBMITTED.value and (item.comment or "").strip():
            return item.comment.strip()
    return None


def _row_can_take_action(
    *,
    timesheet_status: str | None,
    row_status: str | None,
    approver_user_id: int | None,
    current_user: User | None,
) -> bool:
    if current_user is None:
        return False
    if _normalize_status(timesheet_status) not in PENDING_STATUSES:
        return False
    if (row_status or TimesheetDecision.PENDING.value) != TimesheetDecision.PENDING.value:
        return False
    if is_organization_admin(current_user):
        return True
    return approver_user_id == current_user.id


def _group_rows(timesheet: Timesheet, current_user: User | None = None) -> list[TimesheetRowResponse]:
    grouped: dict[str, dict] = {}
    days_index = {day_value: idx for idx, day_value in enumerate(_week_days(timesheet.week_starting))}
    latest_row_approvals = _latest_row_approvals(timesheet)
    latest_row_rejections = _latest_row_rejections(timesheet)

    sorted_entries = sorted(
        timesheet.entries,
        key=lambda entry: (
            entry.line_order or 0,
            entry.line_key or "",
            entry.day,
            entry.id,
        ),
    )

    def effective_hierarchy_ids(entry: TimeEntry) -> tuple[int | None, int | None, str | None]:
        if entry.milestone_id is not None:
            return int(entry.milestone_id), None, None
        if entry.sprint_id is not None:
            return None, int(entry.sprint_id), None
        if entry.epic_id:
            return None, None, str(entry.epic_id)
        if entry.task is None:
            return None, None, None
        if entry.task.milestone_id is not None:
            return int(entry.task.milestone_id), None, None
        if entry.task.sprint_id is not None:
            return None, int(entry.task.sprint_id), None
        if entry.task.epic_id:
            return None, None, str(entry.task.epic_id)
        return None, None, None

    effective_hierarchies = {
        entry.id: effective_hierarchy_ids(entry)
        for entry in sorted_entries
    }
    milestone_ids = {value[0] for value in effective_hierarchies.values() if value[0] is not None}
    sprint_ids = {value[1] for value in effective_hierarchies.values() if value[1] is not None}
    epic_ids = {value[2] for value in effective_hierarchies.values() if value[2] is not None}
    milestone_names: dict[int, str] = {}
    sprint_names: dict[int, str] = {}
    epic_names: dict[str, str] = {}
    db_session = object_session(timesheet)
    if db_session is not None:
        if milestone_ids:
            milestone_names = dict(
                db_session.query(Milestone.id, Milestone.name).filter(Milestone.id.in_(milestone_ids)).all()
            )
        if sprint_ids:
            sprint_names = dict(
                db_session.query(Sprint.id, Sprint.name).filter(Sprint.id.in_(sprint_ids)).all()
            )
        if epic_ids:
            epic_names = dict(
                db_session.query(Epic.id, Epic.name).filter(Epic.id.in_(epic_ids)).all()
            )

    for entry in sorted_entries:
        milestone_id, sprint_id, epic_id = effective_hierarchies[entry.id]
        if entry.line_key:
            row_key = entry.line_key
        else:
            row_key = (
                f"legacy-{entry.project_id or 'none'}-"
                f"{entry.task_id or 'none'}-"
                f"{milestone_id or 'none'}-{sprint_id or 'none'}-{epic_id or 'none'}-"
                f"{((entry.expenditure_type or '').strip().lower() or 'no-exp')}-"
                f"{hash((entry.notes or '').strip())}"
            )

        if row_key not in grouped:
            grouped[row_key] = {
                "line_key": row_key,
                "project_id": entry.project_id,
                "task_id": entry.task_id,
                "project_name": entry.project.name if entry.project else None,
                "task_name": entry.task_name or (entry.task.name if entry.task else None),
                "milestone_id": milestone_id,
                "milestone_name": milestone_names.get(milestone_id) if milestone_id is not None else None,
                "sprint_id": sprint_id,
                "sprint_name": sprint_names.get(sprint_id) if sprint_id is not None else None,
                "epic_id": epic_id,
                "epic_name": epic_names.get(epic_id) if epic_id is not None else None,
                "expenditure_type": entry.expenditure_type,
                "notes": entry.notes,
                "daily_hours": [0.0] * 7,
                "_line_order": entry.line_order or 0,
            }

        if entry.day in days_index:
            grouped[row_key]["daily_hours"][days_index[entry.day]] = float(entry.hours or 0.0)

    rows = [
        TimesheetRowResponse(
            line_key=value["line_key"],
            project_id=value["project_id"],
            task_id=value["task_id"],
            project_name=value["project_name"],
            task_name=value["task_name"],
            milestone_id=value["milestone_id"],
            milestone_name=value["milestone_name"],
            sprint_id=value["sprint_id"],
            sprint_name=value["sprint_name"],
            epic_id=value["epic_id"],
            epic_name=value["epic_name"],
            expenditure_type=value["expenditure_type"],
            notes=value["notes"],
            daily_hours=value["daily_hours"],
            row_total=round(sum(value["daily_hours"]), 2),
            approval_status=_public_status(
                latest_row_approvals[value["line_key"]].decision
                if value["line_key"] in latest_row_approvals
                else _default_row_approval_status(timesheet.status)
            ),
            approval_comment=latest_row_approvals[value["line_key"]].comment if value["line_key"] in latest_row_approvals else None,
            approver_user_id=(
                latest_row_approvals[value["line_key"]].approver_user_id
                if value["line_key"] in latest_row_approvals
                else timesheet.approval_owner_user_id
            ),
            approver_name=(
                latest_row_approvals[value["line_key"]].approver.full_name
                if value["line_key"] in latest_row_approvals and latest_row_approvals[value["line_key"]].approver
                else (timesheet.approval_owner_user.full_name if timesheet.approval_owner_user else None)
            ),
            approval_actor_user_id=latest_row_approvals[value["line_key"]].actor_user_id if value["line_key"] in latest_row_approvals else None,
            approval_actor_name=(
                latest_row_approvals[value["line_key"]].actor.full_name
                if value["line_key"] in latest_row_approvals and latest_row_approvals[value["line_key"]].actor
                else None
            ),
            approval_acted_at=latest_row_approvals[value["line_key"]].acted_at if value["line_key"] in latest_row_approvals else None,
            manager_feedback=(
                latest_row_rejections[value["line_key"]].comment
                if value["line_key"] in latest_row_rejections
                else None
            ),
            manager_feedback_by=(
                latest_row_rejections[value["line_key"]].actor.full_name
                if value["line_key"] in latest_row_rejections and latest_row_rejections[value["line_key"]].actor
                else None
            ),
            manager_feedback_at=(
                latest_row_rejections[value["line_key"]].acted_at
                if value["line_key"] in latest_row_rejections
                else None
            ),
            can_take_action=_row_can_take_action(
                timesheet_status=timesheet.status,
                row_status=(
                    latest_row_approvals[value["line_key"]].decision
                    if value["line_key"] in latest_row_approvals
                    else _default_row_approval_status(timesheet.status)
                ),
                approver_user_id=(
                    latest_row_approvals[value["line_key"]].approver_user_id
                    if value["line_key"] in latest_row_approvals
                    else timesheet.approval_owner_user_id
                ),
                current_user=current_user,
            ),
        )
        for _, value in sorted(grouped.items(), key=lambda item: (item[1]["_line_order"], item[0]))
    ]
    return rows


def _serialize_timesheet(timesheet: Timesheet, current_user: User) -> TimesheetResponse:
    normalized_status = _normalize_status(timesheet.status)
    rows = _group_rows(timesheet, current_user)
    return TimesheetResponse(
        id=timesheet.id,
        organization_id=timesheet.organization_id,
        user_id=int(timesheet.user_id),
        user_name=timesheet.user.full_name if timesheet.user else None,
        week_starting=timesheet.week_starting,
        week_ending=_week_ending(timesheet.week_starting),
        status=_public_status(normalized_status),
        total_hours=round(float(timesheet.total_hours or 0.0), 2),
        achievement=timesheet.achievement,
        decision_comment=timesheet.decision_comment,
        resolution_comment=_latest_resolution_comment(timesheet),
        created_at=timesheet.created_at,
        updated_at=timesheet.updated_at,
        submitted_at=timesheet.submitted_at,
        approved_at=timesheet.approved_at,
        denied_at=timesheet.denied_at,
        returned_at=timesheet.returned_at,
        last_resubmitted_at=timesheet.last_resubmitted_at,
        approval_owner_project_id=timesheet.approval_owner_project_id,
        approval_owner_user_id=timesheet.approval_owner_user_id,
        approval_owner_name=timesheet.approval_owner_user.full_name if timesheet.approval_owner_user else None,
        rows=rows,
        approval_history=_serialize_approval_history(timesheet),
        can_edit=timesheet.user_id == current_user.id and normalized_status in EDITABLE_STATUSES,
        can_take_action=any(row.can_take_action for row in rows),
    )


def _validate_row_hours(row: TimesheetRowCreate, row_index: int) -> list[float]:
    if len(row.daily_hours) != 7:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Row {row_index + 1} must include exactly 7 day values",
        )

    values: list[float] = []
    for day_index, raw_value in enumerate(row.daily_hours):
        try:
            numeric_value = round(float(raw_value or 0.0), 2)
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid hour value in row {row_index + 1}, day {day_index + 1}",
            ) from exc
        if not isfinite(numeric_value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid hour value in row {row_index + 1}, day {day_index + 1}",
            )
        if numeric_value < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Hours in row {row_index + 1}, day {day_index + 1} cannot be negative",
            )
        if numeric_value > MAX_DAY_HOURS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Hours in row {row_index + 1}, day {day_index + 1} cannot exceed {int(MAX_DAY_HOURS)}",
            )
        values.append(numeric_value)
    return values


def _normalize_expenditure_type(value: str | None, row_index: int, *, strict: bool) -> str | None:
    cleaned = (value or "").strip().lower()
    if not cleaned:
        if strict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Expenditure type is required for row {row_index + 1}",
            )
        return None

    normalized = ALLOWED_EXPENDITURE_TYPES.get(cleaned)
    if normalized is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Expenditure type in row {row_index + 1} must be Billable or Non-Billable",
        )
    return normalized


def _validate_project(db: Session, organization_id: int, project_id: int | None) -> Project | None:
    if project_id is None:
        return None
    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.organization_id == organization_id,
            Project.is_deleted == 0,
        )
        .first()
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")
    return project


def _validate_task(db: Session, organization_id: int, task_id: int | None, project_id: int | None) -> Task | None:
    if task_id is None:
        return None
    task = (
        db.query(Task)
        .filter(
            Task.id == task_id,
            Task.project_id == project_id,
            Task.is_deleted == 0,
        )
        .first()
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid task_id")
    return task


def _validate_hierarchy(
    db: Session,
    *,
    project_id: int | None,
    milestone_id: int | None,
    sprint_id: int | None,
    epic_id: str | None,
    row_index: int,
) -> None:
    selected_count = sum(value is not None for value in (milestone_id, sprint_id, epic_id))
    if selected_count > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Row {row_index + 1} can select only one milestone, sprint, or epic",
        )
    if selected_count == 0:
        return
    if project_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Milestone, sprint, or epic requires a project in row {row_index + 1}",
        )

    if milestone_id is not None:
        valid = (
            db.query(Milestone.id)
            .filter(
                Milestone.id == milestone_id,
                Milestone.project_id == project_id,
                Milestone.is_deleted == 0,
            )
            .first()
        )
        label = "milestone"
    elif sprint_id is not None:
        valid = (
            db.query(Sprint.id)
            .filter(
                Sprint.id == sprint_id,
                Sprint.project_id == project_id,
                Sprint.is_deleted == 0,
            )
            .first()
        )
        label = "sprint"
    else:
        valid = (
            db.query(Epic.id)
            .filter(
                Epic.id == epic_id,
                Epic.project_id == project_id,
                Epic.is_deleted == 0,
            )
            .first()
        )
        label = "epic"

    if valid is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}_id in row {row_index + 1}",
        )


def _normalize_task_name(value: str | None) -> str | None:
    return (value or "").strip() or None


def _task_identity_key(task_id: int | None, task_name: str | None) -> tuple[str, str | int] | None:
    normalized_name = _normalize_task_name(task_name)
    if normalized_name is not None:
        return ("name", normalized_name.lower())
    if task_id is not None:
        return ("id", task_id)
    return None


def _clean_rows(
    rows: list[TimesheetRowCreate],
    db: Session,
    current_user: User,
    *,
    strict: bool,
) -> list[dict]:
    cleaned_rows: list[dict] = []
    seen_keys: set[tuple[int | None, tuple[str, str | int] | None, str | None]] = set()

    for row_index, row in enumerate(rows):
        daily_hours = _validate_row_hours(row, row_index)
        total_hours = round(sum(daily_hours), 2)
        project_id = row.project_id
        task_id = row.task_id
        task_name = _normalize_task_name(row.task_name)
        milestone_id = row.milestone_id
        sprint_id = row.sprint_id
        epic_id = (row.epic_id or "").strip() or None
        expenditure_type = _normalize_expenditure_type(row.expenditure_type, row_index, strict=strict)
        notes = (row.notes or "").strip() or None
        has_any_identifier = any(
            [
                project_id is not None,
                task_id is not None,
                task_name is not None,
                milestone_id is not None,
                sprint_id is not None,
                epic_id is not None,
                expenditure_type is not None,
                notes is not None,
                total_hours > 0,
            ]
        )

        if not has_any_identifier:
            continue

        if strict and project_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Project is required for row {row_index + 1}",
            )
        if task_id is not None and project_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Task requires a project in row {row_index + 1}",
            )

        _validate_project(db, current_user.organization_id, project_id)
        task = _validate_task(db, current_user.organization_id, task_id, project_id)
        _validate_hierarchy(
            db,
            project_id=project_id,
            milestone_id=milestone_id,
            sprint_id=sprint_id,
            epic_id=epic_id,
            row_index=row_index,
        )
        if task is not None:
            task_name = task.name

        duplicate_key = (
            project_id,
            _task_identity_key(task_id, task_name),
            expenditure_type.lower() if expenditure_type else None,
        )
        if duplicate_key in seen_keys and all(value is not None for value in duplicate_key[:1]) and expenditure_type is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate project/task/expenditure combination in row {row_index + 1}",
            )
        seen_keys.add(duplicate_key)

        cleaned_rows.append(
            {
                "line_key": (row.line_key or "").strip() or str(uuid.uuid4()),
                "line_order": row_index,
                "project_id": project_id,
                "task_id": task_id,
                "task_name": task_name,
                "milestone_id": milestone_id,
                "sprint_id": sprint_id,
                "epic_id": epic_id,
                "expenditure_type": expenditure_type,
                "notes": notes,
                "daily_hours": daily_hours,
                "row_total": total_hours,
            }
        )

    return cleaned_rows


def _replace_entries(db: Session, timesheet: Timesheet, cleaned_rows: list[dict]) -> float:
    db.query(TimeEntry).filter(TimeEntry.timesheet_id == timesheet.id).delete()

    total_hours = 0.0
    for row in cleaned_rows:
        for day_index, day_value in enumerate(_week_days(timesheet.week_starting)):
            hours = row["daily_hours"][day_index]
            entry = TimeEntry(
                timesheet_id=timesheet.id,
                project_id=row["project_id"],
                task_id=row["task_id"],
                task_name=row["task_name"],
                milestone_id=row["milestone_id"],
                sprint_id=row["sprint_id"],
                epic_id=row["epic_id"],
                day=day_value,
                hours=hours,
                notes=row["notes"],
                expenditure_type=row["expenditure_type"],
                line_key=row["line_key"],
                line_order=row["line_order"],
            )
            db.add(entry)
            total_hours += hours

    timesheet.total_hours = round(total_hours, 2)
    timesheet.updated_at = datetime.utcnow()
    db.flush()
    return timesheet.total_hours


def _group_rows_from_payload(cleaned_rows: list[dict]) -> list[dict]:
    grouped_rows: list[dict] = []
    for row in cleaned_rows:
        grouped_rows.append(
            {
                "line_key": row["line_key"],
                "line_order": row["line_order"],
                "project_id": row["project_id"],
                "task_id": row["task_id"],
                "task_name": row["task_name"],
                "milestone_id": row["milestone_id"],
                "sprint_id": row["sprint_id"],
                "epic_id": row["epic_id"],
                "expenditure_type": row["expenditure_type"],
                "notes": row["notes"],
                "row_total": row["row_total"],
            }
        )
    return grouped_rows


def _resolve_reporting_to_approver(db: Session, project_id: int, submitter_id: int) -> int | None:
    """Resolve the timesheet approver for a given submitter on a given project.

    Priority order:
    1. The 'Reporting To' manager set for this user in the Project User module.
    2. The project's designated Project Manager (project.project_manager_id).
    3. Any ProjectUser member with a Project Manager role in the project.
    4. Any active org-level admin (last-resort fallback).
    """
    # --- Priority 1: reporting_to from ProjectUser record for this submitter ---
    membership = (
        db.query(ProjectUser)
        .filter(
            ProjectUser.project_id == project_id,
            ProjectUser.user_id == submitter_id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        )
        .first()
    )
    if membership and membership.reporting_to:
        reporting_user = (
            db.query(User)
            .filter(
                User.id == membership.reporting_to,
                User.is_deleted == 0,
                User.status == 1,
            )
            .first()
        )
        if reporting_user:
            return int(membership.reporting_to)

    # --- Priority 2: project-level project manager ---
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.is_deleted == 0)
        .first()
    )
    if project is None:
        return None

    if project.project_manager_id and project.project_manager_id != submitter_id:
        return int(project.project_manager_id)

    # --- Priority 3: any ProjectUser with a Project Manager role in this project ---
    admin_membership = (
        db.query(ProjectUser.user_id)
        .join(Role, Role.id == ProjectUser.role_id)
        .filter(
            ProjectUser.project_id == project_id,
            ProjectUser.user_id != submitter_id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
            Role.is_deleted == 0,
            Role.name.isnot(None),
        )
        .all()
    )
    for (user_id,) in admin_membership:
        role_row = (
            db.query(Role)
            .join(ProjectUser, ProjectUser.role_id == Role.id)
            .filter(
                ProjectUser.project_id == project_id,
                ProjectUser.user_id == user_id,
                ProjectUser.is_deleted == 0,
                ProjectUser.status == 1,
                Role.is_deleted == 0,
            )
            .first()
        )
        if role_row and effective_project_membership_role_key(role_row) in PROJECT_ADMIN_ROLES:
            return int(user_id)

    # --- Priority 4: any org-level admin (last-resort fallback) ---
    fallback_admins = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(
            User.organization_id == project.organization_id,
            User.id != submitter_id,
            User.is_deleted == 0,
            User.status == 1,
        )
        .order_by(User.id.asc())
        .all()
    )
    for fallback_admin in fallback_admins:
        if is_organization_admin(fallback_admin):
            return int(fallback_admin.id)
    return None


# Backward-compat alias so existing callers keep working during transition
_resolve_project_approver = _resolve_reporting_to_approver


def _resolve_row_approvers(cleaned_rows: list[dict], db: Session, current_user: User) -> tuple[list[dict], int | None, int | None]:
    approver_cache: dict[int, int] = {}
    project_totals: dict[int, tuple[float, int, int]] = {}
    resolved_rows: list[dict] = []

    for row in _group_rows_from_payload(cleaned_rows):
        project_id = row["project_id"]
        approver_id: int | None = None
        if project_id is not None:
            approver_id = approver_cache.get(project_id)
            if approver_id is None:
                # Use reporting_to-aware resolver (falls back to project manager then org admin)
                approver_id = _resolve_reporting_to_approver(db, project_id, current_user.id)
                if approver_id is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="No eligible approver found. Please ensure a Reporting To manager is assigned in the Project User module.",
                    )
                approver_cache[project_id] = approver_id
            current_total, current_order, current_approver = project_totals.get(
                project_id,
                (0.0, row["line_order"], approver_id),
            )
            project_totals[project_id] = (
                current_total + row["row_total"],
                min(current_order, row["line_order"]),
                current_approver,
            )

        resolved_rows.append(
            {
                **row,
                "approver_user_id": approver_id,
            }
        )

    if not project_totals:
        return resolved_rows, None, None

    primary_project_id, (_, _, primary_approver_id) = sorted(
        project_totals.items(),
        key=lambda item: (-item[1][0], item[1][1], item[0]),
    )[0]
    return resolved_rows, primary_project_id, primary_approver_id


def _resolve_approval_owner(cleaned_rows: list[dict], db: Session, current_user: User) -> tuple[int, int]:
    project_totals: dict[int, tuple[float, int]] = {}
    for row in _group_rows_from_payload(cleaned_rows):
        project_id = row["project_id"]
        if project_id is None:
            continue
        current_total, current_order = project_totals.get(project_id, (0.0, row["line_order"]))
        project_totals[project_id] = (current_total + row["row_total"], min(current_order, row["line_order"]))

    ordered_projects = sorted(
        project_totals.items(),
        key=lambda item: (-item[1][0], item[1][1], item[0]),
    )
    for project_id, _ in ordered_projects:
        # Use reporting_to-aware resolver
        approver_id = _resolve_reporting_to_approver(db, project_id, current_user.id)
        if approver_id is not None:
            return project_id, approver_id

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="No eligible approver found. Please ensure a Reporting To manager is assigned in the Project User module.",
    )


def _record_approval_event(
    db: Session,
    *,
    timesheet_id: str,
    approver_user_id: int | None,
    actor_user_id: int | None,
    decision: str,
    comment: str | None = None,
    acted_at: datetime | None = None,
) -> None:
    db.add(
        TimesheetApproval(
            id=str(uuid.uuid4()),
            timesheet_id=timesheet_id,
            approver_user_id=approver_user_id,
            actor_user_id=actor_user_id,
            decision=decision,
            comment=comment,
            acted_at=acted_at,
        )
    )


def _record_row_approval_event(
    db: Session,
    *,
    timesheet_id: str,
    line_key: str,
    approver_user_id: int | None,
    actor_user_id: int | None,
    decision: str,
    comment: str | None = None,
    acted_at: datetime | None = None,
) -> None:
    db.add(
        TimesheetRowApproval(
            id=str(uuid.uuid4()),
            timesheet_id=timesheet_id,
            line_key=line_key,
            approver_user_id=approver_user_id,
            actor_user_id=actor_user_id,
            decision=decision,
            comment=comment,
            acted_at=acted_at,
        )
    )


def _seed_row_approval_events(
    db: Session,
    *,
    timesheet: Timesheet,
    approver_user_id: int | None,
    actor_user_id: int | None,
    decision: str,
    comment: str | None,
    acted_at: datetime | None,
) -> None:
    for line_key in _row_keys_for_timesheet(timesheet):
        _record_row_approval_event(
            db,
            timesheet_id=timesheet.id,
            line_key=line_key,
            approver_user_id=approver_user_id,
            actor_user_id=actor_user_id,
            decision=decision,
            comment=comment,
            acted_at=acted_at,
        )


def _row_keys_for_timesheet(timesheet: Timesheet) -> list[str]:
    return [row.line_key for row in _group_rows(timesheet) if row.line_key]


def _actionable_pending_rows(timesheet: Timesheet, current_user: User) -> list[TimesheetRowResponse]:
    return [
        row
        for row in _group_rows(timesheet, current_user)
        if row.line_key and row.approval_status == TimesheetDecision.PENDING.value and row.can_take_action
    ]


def _roll_up_row_decisions(timesheet: Timesheet, db: Session, current_user: User, comment: str | None, now: datetime) -> None:
    rows = _group_rows(timesheet)
    if not rows:
        return

    decisions = [row.approval_status for row in rows]
    if any(decision == TimesheetDecision.PENDING.value for decision in decisions):
        timesheet.status = TimesheetStatus.PENDING_APPROVAL.value
        timesheet.updated_at = now
        return

    if any(
        decision in {TimesheetDecision.DENIED.value, TimesheetStatus.REJECTED.value}
        for decision in decisions
    ):
        timesheet.status = TimesheetStatus.DENIED.value
        timesheet.denied_at = now
        timesheet.approved_at = None
        timesheet.updated_at = now
        timesheet.decision_comment = comment or "One or more timesheet rows were rejected."
        _record_approval_event(
            db,
            timesheet_id=timesheet.id,
            approver_user_id=current_user.id,
            actor_user_id=current_user.id,
            decision=TimesheetDecision.DENIED.value,
            comment=timesheet.decision_comment,
            acted_at=now,
        )
        return

    timesheet.status = TimesheetStatus.APPROVED.value
    timesheet.approved_at = now
    timesheet.denied_at = None
    timesheet.updated_at = now
    timesheet.decision_comment = comment
    _record_approval_event(
        db,
        timesheet_id=timesheet.id,
        approver_user_id=current_user.id,
        actor_user_id=current_user.id,
        decision=TimesheetDecision.APPROVED.value,
        comment=comment,
        acted_at=now,
    )


def _apply_row_decisions(
    timesheet: Timesheet,
    db: Session,
    current_user: User,
    *,
    line_keys: list[str],
    decision: str,
    comment: str | None,
) -> Timesheet:
    _ensure_approval_read_access(timesheet, current_user, db)
    if _normalize_status(timesheet.status) not in PENDING_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending timesheets can be reviewed")

    rows_by_key = {
        row.line_key: row
        for row in _group_rows(timesheet, current_user)
        if row.line_key
    }
    valid_keys = set(rows_by_key)
    missing_keys = [line_key for line_key in line_keys if line_key not in valid_keys]
    if missing_keys:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet row not found")
    non_pending_keys = [line_key for line_key in line_keys if rows_by_key[line_key].approval_status != TimesheetDecision.PENDING.value]
    if non_pending_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending rows can be reviewed")
    blocked_keys = [line_key for line_key in line_keys if not rows_by_key[line_key].can_take_action]
    if blocked_keys:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to review one or more timesheet rows")

    now = datetime.utcnow()
    clean_comment = (comment or "").strip() or None
    for line_key in line_keys:
        _record_row_approval_event(
            db,
            timesheet_id=timesheet.id,
            line_key=line_key,
            approver_user_id=current_user.id,
            actor_user_id=current_user.id,
            decision=decision,
            comment=clean_comment,
            acted_at=now,
        )
    db.flush()
    db.expire(timesheet, ["row_approvals"])
    _roll_up_row_decisions(timesheet, db, current_user, clean_comment, now)
    db.commit()

    refreshed = _timesheet_query(db).filter(Timesheet.id == timesheet.id).first()
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found after row review")
    if decision == TimesheetDecision.DENIED.value:
        _notify_timesheet_rows_rejected(refreshed, current_user, line_keys, clean_comment)
    elif _normalize_status(refreshed.status) == TimesheetStatus.APPROVED.value:
        _notify_timesheet_decision(refreshed, _normalize_status(refreshed.status), refreshed.decision_comment)
    return refreshed


def _send_timesheet_email(to_user: User | None, subject: str, title: str, body_html: str) -> None:
    if to_user is None or not to_user.email or not email_service.is_configured():
        return
    try:
        html = f"""
        <div>
            <h2>{title}</h2>
            {body_html}
        </div>
        """
        email_service.send_email(to_user.email, subject, html)
    except Exception:
        return


def _notify_pending_approvals(
    timesheet: Timesheet,
    submitter: User,
    *,
    resolution_comment: str | None = None,
    approver_ids: set[int] | None = None,
) -> None:
    latest_row_approvals = _latest_row_approvals(timesheet)
    resolution_comment = (resolution_comment or "").strip() or _latest_resolution_comment(timesheet)
    session = timesheet._sa_instance_state.session
    if session is None:
        return

    approvers: dict[int, User | None] = {}
    if approver_ids is not None:
        for approver_id in approver_ids:
            approvers[approver_id] = session.query(User).filter(User.id == approver_id).first()
    else:
        for row in _group_rows(timesheet):
            if not row.line_key or row.approval_status != TimesheetDecision.PENDING.value:
                continue
            latest = latest_row_approvals.get(row.line_key)
            approver_id = row.approver_user_id
            if approver_id is not None and approver_id not in approvers:
                approvers[approver_id] = latest.approver if latest and latest.approver else None

    settings = get_settings()

    for approver_id, approver in approvers.items():
        message = (
            f"{submitter.full_name} submitted {timesheet.total_hours:.2f} hours "
            f"for the week of {timesheet.week_starting.isoformat()}"
        )
        if resolution_comment:
            message = f"{message}. Employee resolution: {resolution_comment}"
        NotificationService.create_notification(
            db=timesheet._sa_instance_state.session,
            user_id=approver_id,
            notification_type="timesheet_submitted",
            title="Timesheet Approval Needed",
            message=message,
            link=f"/timesheets/approvals?timesheetId={timesheet.id}",
            organization_id=timesheet.organization_id,
            entity_type="timesheet",
            entity_id=None,
            data={
                "timesheet_id": timesheet.id,
                "user_id": submitter.id,
                "total_hours": timesheet.total_hours,
                "resolution_comment": resolution_comment,
            },
        )
        _send_timesheet_email(
            approver,
            "Timesheet approval required",
            "Timesheet Approval Needed",
            (
                f"<p><strong>{escape(submitter.full_name)}</strong> submitted a weekly timesheet totaling "
                f"<strong>{timesheet.total_hours:.2f} hours</strong>.</p>"
                + (
                    f"<p><strong>Employee resolution:</strong> {escape(resolution_comment)}</p>"
                    if resolution_comment
                    else ""
                )
                + f"<p><a href=\"{settings.frontend_base_url.rstrip('/')}/timesheets/approvals?timesheetId={timesheet.id}\">Review timesheet</a></p>"
            ),
        )


def _notify_timesheet_rows_rejected(
    timesheet: Timesheet,
    actor: User,
    line_keys: list[str],
    comment: str | None,
) -> None:
    submitter = timesheet.user
    if submitter is None:
        return

    rows_by_key = {row.line_key: row for row in _group_rows(timesheet) if row.line_key}
    rejected_rows = [rows_by_key[line_key] for line_key in line_keys if line_key in rows_by_key]
    labels = []
    for row in rejected_rows:
        project_name = row.project_name or "Unassigned project"
        labels.append(f"{project_name} — {row.task_name}" if row.task_name else project_name)

    if len(labels) == 1:
        entry_summary = labels[0]
    elif labels:
        entry_summary = f"{len(labels)} timesheet entries"
    else:
        entry_summary = "a timesheet entry"

    clean_comment = (comment or "").strip() or None
    message = (
        f"{actor.full_name} rejected {entry_summary} for the week of "
        f"{timesheet.week_starting.isoformat()}."
    )
    if clean_comment:
        message = f"{message} Feedback: {clean_comment}"

    link = f"/timesheets/new?week_starting={timesheet.week_starting.isoformat()}"
    NotificationService.create_notification(
        db=timesheet._sa_instance_state.session,
        user_id=submitter.id,
        notification_type="timesheet_rejected",
        title="Timesheet Entry Rejected",
        message=message,
        link=link,
        organization_id=timesheet.organization_id,
        entity_type="timesheet",
        entity_id=None,
        data={
            "timesheet_id": timesheet.id,
            "line_keys": line_keys,
            "decision": "rejected",
            "reason": clean_comment,
        },
    )

    settings = get_settings()
    _send_timesheet_email(
        submitter,
        "Timesheet entry rejected",
        "Timesheet Entry Rejected",
        (
            f"<p>{escape(actor.full_name)} rejected <strong>{escape(entry_summary)}</strong> "
            f"for the week of {timesheet.week_starting.isoformat()}.</p>"
            + (f"<p><strong>Feedback:</strong> {escape(clean_comment)}</p>" if clean_comment else "")
            + f"<p><a href=\"{settings.frontend_base_url.rstrip('/')}{link}\">Open timesheet</a></p>"
        ),
    )


def _notify_timesheet_decision(timesheet: Timesheet, decision: str, comment: str | None = None) -> None:
    submitter = timesheet.user
    if submitter is None:
        return

    title = "Timesheet Approved" if decision == TimesheetDecision.APPROVED.value else "Timesheet Rejected"
    message = (
        f"Your timesheet for the week of {timesheet.week_starting.isoformat()} was approved."
        if decision == TimesheetDecision.APPROVED.value
        else f"Your timesheet for the week of {timesheet.week_starting.isoformat()} was rejected."
    )
    NotificationService.create_notification(
        db=timesheet._sa_instance_state.session,
        user_id=submitter.id,
        notification_type="timesheet_approved" if decision == TimesheetDecision.APPROVED.value else "timesheet_rejected",
        title=title,
        message=message if not comment else f"{message} Feedback: {comment}",
        link=f"/timesheets/new?week_starting={timesheet.week_starting.isoformat()}",
        organization_id=timesheet.organization_id,
        entity_type="timesheet",
        entity_id=None,
        data={"timesheet_id": timesheet.id, "decision": decision},
    )
    settings = get_settings()
    _send_timesheet_email(
        submitter,
        title,
        title,
        (
            f"<p>{message}</p>"
            + (f"<p><strong>Feedback:</strong> {escape(comment)}</p>" if comment else "")
            + f"<p><a href=\"{settings.frontend_base_url.rstrip('/')}/timesheets/new?week_starting={timesheet.week_starting.isoformat()}\">Open timesheet</a></p>"
        ),
    )


def _submit_timesheet_record(
    timesheet: Timesheet,
    db: Session,
    current_user: User,
    *,
    commit: bool = True,
    resolution_comment: str | None = None,
) -> Timesheet:
    if timesheet.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    normalized_status = _normalize_status(timesheet.status)
    if normalized_status not in EDITABLE_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft or rejected timesheets can be submitted")
    was_resubmission = normalized_status in {
        TimesheetStatus.DENIED.value,
        TimesheetStatus.RETURNED.value,
    }
    rows = _group_rows(timesheet)
    clean_resolution_comment = (resolution_comment or "").strip() or None
    if was_resubmission and clean_resolution_comment is None:
        rejected_rows = [
            row
            for row in rows
            if row.approval_status
            in {
                TimesheetDecision.DENIED.value,
                TimesheetStatus.REJECTED.value,
                TimesheetStatus.RETURNED.value,
            }
        ]
        missing_comment_rows = [row for row in rejected_rows if not (row.notes or "").strip()]
        if missing_comment_rows:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "A resolution comment is required before resubmitting a rejected timesheet; "
                    "an employee comment is required in the Comment column for every rejected row before resubmission"
                ),
            )
        row_comments = [
            f"{row.task_name or row.project_name or f'Row {index + 1}'}: {(row.notes or '').strip()}"
            for index, row in enumerate(rejected_rows)
            if (row.notes or "").strip()
        ]
        clean_resolution_comment = " | ".join(row_comments) or None
        if clean_resolution_comment is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "A resolution comment is required before resubmitting a rejected timesheet; "
                    "an employee comment is required before resubmitting a rejected timesheet"
                ),
            )

    cleaned_rows = _clean_rows(
        [
            TimesheetRowCreate(
                line_key=row.line_key,
                project_id=row.project_id,
                task_id=row.task_id,
                task_name=row.task_name,
                milestone_id=row.milestone_id,
                sprint_id=row.sprint_id,
                epic_id=row.epic_id,
                expenditure_type=row.expenditure_type,
                notes=row.notes,
                daily_hours=row.daily_hours,
            )
            for row in rows
        ],
        db,
        current_user,
        strict=True,
    )

    if not cleaned_rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Timesheet must contain at least one row before submission")

    total_hours = round(sum(row["row_total"] for row in cleaned_rows), 2)
    if total_hours < MINIMUM_SUBMISSION_HOURS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Timesheet must contain at least {MINIMUM_SUBMISSION_HOURS:.0f} total hours before submission",
        )

    now = datetime.utcnow()
    timesheet.submitted_at = now
    timesheet.updated_at = now
    if was_resubmission:
        timesheet.last_resubmitted_at = now
        _record_approval_event(
            db,
            timesheet_id=timesheet.id,
            approver_user_id=timesheet.approval_owner_user_id,
            actor_user_id=current_user.id,
            decision=TimesheetDecision.RESUBMITTED.value,
            comment=clean_resolution_comment,
            acted_at=now,
        )

    resolved_rows, approval_project_id, approval_owner_user_id = _resolve_row_approvers(cleaned_rows, db, current_user)
    timesheet.status = TimesheetStatus.PENDING_APPROVAL.value
    timesheet.total_hours = total_hours
    timesheet.approved_at = None
    timesheet.denied_at = None
    timesheet.decision_comment = None
    timesheet.approval_owner_project_id = approval_project_id
    timesheet.approval_owner_user_id = approval_owner_user_id
    pending_comment = (
        f"Employee resolution: {clean_resolution_comment}"
        if was_resubmission and clean_resolution_comment
        else f"Submitted for approval at {total_hours:.2f} hours"
    )
    _record_approval_event(
        db,
        timesheet_id=timesheet.id,
        approver_user_id=approval_owner_user_id,
        actor_user_id=current_user.id,
        decision=TimesheetDecision.PENDING.value,
        comment=pending_comment,
        acted_at=None,
    )
    for row in resolved_rows:
        _record_row_approval_event(
            db,
            timesheet_id=timesheet.id,
            line_key=row["line_key"],
            approver_user_id=row["approver_user_id"],
            actor_user_id=current_user.id,
            decision=TimesheetDecision.PENDING.value,
            comment=pending_comment,
            acted_at=None,
        )

    if commit:
        db.commit()
    else:
        db.flush()
    db.expire(timesheet, ["approvals", "row_approvals", "entries"])
    refreshed = _timesheet_query(db).filter(Timesheet.id == timesheet.id).first()
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found after submission")

    if commit and refreshed.status == TimesheetStatus.PENDING_APPROVAL.value:
        _notify_pending_approvals(
            refreshed,
            current_user,
            resolution_comment=clean_resolution_comment,
            approver_ids={
                int(row["approver_user_id"])
                for row in resolved_rows
                if row["approver_user_id"] is not None
            },
        )

    return refreshed


@router.get("/approvals", response_model=list[TimesheetResponse])
def list_timesheet_approvals(
    status_filter: str | None = Query(None),
    project_id: int | None = Query(None),
    user_id: int | None = Query(None),
    week_starting: date | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_access_approval_queue(current_user, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Approval access required")

    query = _timesheet_query(db).filter(Timesheet.organization_id == current_user.organization_id)
    status_filter_value = status_filter if isinstance(status_filter, str) else None
    project_filter_value = project_id if isinstance(project_id, int) else None
    user_filter_value = user_id if isinstance(user_id, int) else None
    week_filter_value = week_starting if isinstance(week_starting, date) else None

    normalized_filter = _normalize_status(status_filter_value) if status_filter_value else "all"
    status_values = _status_values_for_filter(normalized_filter)
    query = query.filter(Timesheet.status.in_(status_values))

    # Org admins can see all timesheets in the org.
    # Non-admin users see ONLY timesheets where they are designated as the approver ("Report to").
    if not is_organization_admin(current_user):
        from sqlalchemy import or_
        from app.models import TimesheetRowApproval

        query = query.filter(
            or_(
                Timesheet.approval_owner_user_id == current_user.id,
                exists().where(
                    and_(
                        TimesheetRowApproval.timesheet_id == Timesheet.id,
                        TimesheetRowApproval.approver_user_id == current_user.id
                    )
                )
            )
        )

    if user_filter_value is not None:
        query = query.filter(Timesheet.user_id == user_filter_value)

    if project_filter_value is not None:
        query = query.filter(
            exists().where(
                and_(
                    TimeEntry.timesheet_id == Timesheet.id,
                    TimeEntry.project_id == project_filter_value,
                )
            )
        )
    if week_filter_value is not None:
        query = query.filter(Timesheet.week_starting == _normalize_week_starting(week_filter_value))

    pending_rank = case(
        (Timesheet.status.in_([TimesheetStatus.PENDING_APPROVAL.value, TimesheetStatus.SUBMITTED.value]), 0),
        (Timesheet.status.in_([TimesheetStatus.DENIED.value, TimesheetStatus.REJECTED.value]), 1),
        else_=2,
    )
    timesheets = query.order_by(
        pending_rank.asc(),
        Timesheet.week_starting.desc(),
        Timesheet.updated_at.desc(),
        Timesheet.submitted_at.desc(),
        Timesheet.created_at.desc(),
    ).all()
    return [_serialize_timesheet(item, current_user) for item in timesheets]


@router.get("/approvals/{timesheet_id}", response_model=TimesheetResponse)
def get_timesheet_approval_detail(
    timesheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    
    _ensure_approval_read_access(timesheet, current_user, db)
    return _serialize_timesheet(timesheet, current_user)


@router.post("/approvals/{timesheet_id}/rows/{line_key}/approve", response_model=TimesheetResponse)
def approve_timesheet_row(
    timesheet_id: str,
    line_key: str,
    payload: TimesheetRowApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    return _serialize_timesheet(
        _apply_row_decisions(
            timesheet,
            db,
            current_user,
            line_keys=[line_key],
            decision=TimesheetDecision.APPROVED.value,
            comment=payload.comment,
        ),
        current_user,
    )


@router.post("/approvals/{timesheet_id}/rows/{line_key}/deny", response_model=TimesheetResponse)
def deny_timesheet_row(
    timesheet_id: str,
    line_key: str,
    payload: TimesheetRowApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    return _serialize_timesheet(
        _apply_row_decisions(
            timesheet,
            db,
            current_user,
            line_keys=[line_key],
            decision=TimesheetDecision.DENIED.value,
            comment=payload.comment,
        ),
        current_user,
    )


@router.post("/approvals/{timesheet_id}/rows/approve-all", response_model=TimesheetResponse)
def approve_all_timesheet_rows(
    timesheet_id: str,
    payload: TimesheetRowApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    actionable_keys = [row.line_key for row in _actionable_pending_rows(timesheet, current_user) if row.line_key]
    if not actionable_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No actionable pending timesheet rows")
    return _serialize_timesheet(
        _apply_row_decisions(
            timesheet,
            db,
            current_user,
            line_keys=actionable_keys,
            decision=TimesheetDecision.APPROVED.value,
            comment=payload.comment,
        ),
        current_user,
    )


@router.post("/approvals/{timesheet_id}/rows/deny-all", response_model=TimesheetResponse)
def deny_all_timesheet_rows(
    timesheet_id: str,
    payload: TimesheetRowApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    actionable_keys = [row.line_key for row in _actionable_pending_rows(timesheet, current_user) if row.line_key]
    if not actionable_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No actionable pending timesheet rows")
    return _serialize_timesheet(
        _apply_row_decisions(
            timesheet,
            db,
            current_user,
            line_keys=actionable_keys,
            decision=TimesheetDecision.DENIED.value,
            comment=payload.comment,
        ),
        current_user,
    )


@router.post("/approvals/{timesheet_id}/approve", response_model=TimesheetResponse)
def approve_timesheet(
    timesheet_id: str,
    payload: TimesheetApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    actionable_keys = [row.line_key for row in _actionable_pending_rows(timesheet, current_user) if row.line_key]
    if not actionable_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No actionable pending timesheet rows")
    refreshed_timesheet = _apply_row_decisions(
        timesheet,
        db,
        current_user,
        line_keys=actionable_keys,
        decision=TimesheetDecision.APPROVED.value,
        comment=payload.comment,
    )
    db.commit()
    from app.routers._common import log_activity
    log_activity(db, "Timesheet Approvals", "approved", current_user, {"timesheet_id": timesheet.id, "comment": payload.comment})
    return _serialize_timesheet(
        refreshed_timesheet,
        current_user,
    )


@router.post("/approvals/{timesheet_id}/deny", response_model=TimesheetResponse)
def deny_timesheet(
    timesheet_id: str,
    payload: TimesheetApprovalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    comment = (payload.comment or "").strip() or None

    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    actionable_keys = [row.line_key for row in _actionable_pending_rows(timesheet, current_user) if row.line_key]
    if not actionable_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No actionable pending timesheet rows")
    refreshed_timesheet = _apply_row_decisions(
        timesheet,
        db,
        current_user,
        line_keys=actionable_keys,
        decision=TimesheetDecision.DENIED.value,
        comment=comment,
    )
    db.commit()
    from app.routers._common import log_activity
    log_activity(db, "Timesheet Approvals", "rejected", current_user, {"timesheet_id": timesheet.id, "comment": comment})
    return _serialize_timesheet(
        refreshed_timesheet,
        current_user,
    )


@router.get("", response_model=list[TimesheetResponse])
def get_all_timesheets(
    week_starting: date | None = None,
    user_id: int | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = _timesheet_query(db).filter(Timesheet.organization_id == current_user.organization_id)
    
    if not is_organization_admin(current_user):
        from sqlalchemy import or_
        from app.models import ProjectUser, Role

        managed_projects_query = db.query(ProjectUser.project_id).filter(
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0
        )
        if not is_project_admin_role(current_user):
            managed_projects_query = managed_projects_query.join(Role, ProjectUser.role_id == Role.id).filter(
                Role.slug.in_(["project-manager", "project-admin"])
            )
        managed_project_ids = managed_projects_query.subquery()

        query = query.filter(
            or_(
                Timesheet.user_id == current_user.id,
                exists().where(
                    and_(
                        TimeEntry.timesheet_id == Timesheet.id,
                        TimeEntry.project_id.in_(managed_project_ids)
                    )
                )
            )
        )
        
    if user_id is not None:
        query = query.filter(Timesheet.user_id == user_id)

    if week_starting is not None:
        query = query.filter(Timesheet.week_starting == _normalize_week_starting(week_starting))
    if status_filter:
        query = query.filter(Timesheet.status.in_(_status_values_for_filter(status_filter)))

    records = query.order_by(Timesheet.week_starting.desc(), Timesheet.created_at.desc()).all()
    return [_serialize_timesheet(record, current_user) for record in records]


@router.get("/my", response_model=list[TimesheetResponse])
def get_my_timesheets(
    week_starting: date | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = _timesheet_query(db).filter(
        Timesheet.organization_id == current_user.organization_id,
        Timesheet.user_id == current_user.id,
    )
    if week_starting is not None:
        query = query.filter(Timesheet.week_starting == _normalize_week_starting(week_starting))
    if status_filter:
        query = query.filter(Timesheet.status.in_(_status_values_for_filter(status_filter)))
    records = query.order_by(Timesheet.week_starting.desc(), Timesheet.created_at.desc()).all()
    return [_serialize_timesheet(record, current_user) for record in records]


@router.post("", response_model=TimesheetResponse, status_code=status.HTTP_201_CREATED)
def create_timesheet(
    payload: TimesheetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    normalized_week_starting = _normalize_week_starting(payload.week_starting)
    existing = (
        _timesheet_query(db)
        .filter(
            Timesheet.organization_id == current_user.organization_id,
            Timesheet.user_id == current_user.id,
            Timesheet.week_starting == normalized_week_starting,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Timesheet already exists for this week")

    cleaned_rows = _clean_rows(payload.rows, db, current_user, strict=False)

    timesheet = Timesheet(
        id=str(uuid.uuid4()),
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        week_starting=normalized_week_starting,
        achievement=payload.achievement,
        status=TimesheetStatus.DRAFT.value,
        updated_at=datetime.utcnow(),
    )
    db.add(timesheet)
    db.flush()
    _replace_entries(db, timesheet, cleaned_rows)
    db.commit()
    refreshed = _timesheet_query(db).filter(Timesheet.id == timesheet.id).first()
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found after creation")
    from app.routers._common import log_activity
    log_activity(db, "My Timesheet", "create", current_user, {"timesheet_id": timesheet.id, "week_starting": str(normalized_week_starting)})
    return _serialize_timesheet(refreshed, current_user)


@router.post("/submit-new", response_model=TimesheetResponse, status_code=status.HTTP_201_CREATED)
def submit_new_timesheet(
    payload: TimesheetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create and submit a new weekly card in one transaction."""
    normalized_week_starting = _normalize_week_starting(payload.week_starting)
    existing = (
        db.query(Timesheet.id)
        .filter(
            Timesheet.organization_id == current_user.organization_id,
            Timesheet.user_id == current_user.id,
            Timesheet.week_starting == normalized_week_starting,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Timesheet already exists for this week")

    savepoint = db.begin_nested()
    try:
        cleaned_rows = _clean_rows(payload.rows, db, current_user, strict=True)
        timesheet = Timesheet(
            id=str(uuid.uuid4()),
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            week_starting=normalized_week_starting,
            achievement=payload.achievement,
            status=TimesheetStatus.DRAFT.value,
            updated_at=datetime.utcnow(),
        )
        db.add(timesheet)
        db.flush()
        _replace_entries(db, timesheet, cleaned_rows)
        db.flush()
        db.expire(timesheet, ["entries"])
        _submit_timesheet_record(timesheet, db, current_user, commit=False)
        savepoint.commit()
        db.commit()
    except Exception:
        if savepoint.is_active:
            savepoint.rollback()
        raise

    submitted = _timesheet_query(db).filter(Timesheet.id == timesheet.id).first()
    if submitted is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found after submission")
    _notify_pending_approvals(submitted, current_user)

    log_activity(
        db,
        "My Timesheet",
        "submitted",
        current_user,
        {"timesheet_id": submitted.id, "week_starting": str(normalized_week_starting)},
    )
    return _serialize_timesheet(submitted, current_user)


@router.get("/{timesheet_id}", response_model=TimesheetResponse)
def get_timesheet(
    timesheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    _ensure_timesheet_access(timesheet, current_user)
    return _serialize_timesheet(timesheet, current_user)


@router.put("/{timesheet_id}", response_model=TimesheetResponse)
def update_timesheet(
    timesheet_id: str,
    payload: TimesheetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")

    if payload.status and _normalize_status(payload.status) in PENDING_STATUSES:
        return _serialize_timesheet(_submit_timesheet_record(timesheet, db, current_user), current_user)

    if timesheet.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if _normalize_status(timesheet.status) not in EDITABLE_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft or rejected timesheets can be edited")

    normalized_week_starting = (
        _normalize_week_starting(payload.week_starting)
        if payload.week_starting is not None
        else None
    )

    if normalized_week_starting is not None and normalized_week_starting != timesheet.week_starting:
        existing = (
            db.query(Timesheet.id)
            .filter(
                Timesheet.organization_id == current_user.organization_id,
                Timesheet.user_id == current_user.id,
                Timesheet.week_starting == normalized_week_starting,
                Timesheet.id != timesheet.id,
            )
            .first()
        )
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Timesheet already exists for the selected week")
        timesheet.week_starting = normalized_week_starting

    update_data = payload.model_dump(exclude_unset=True)

    if "achievement" in update_data:
        timesheet.achievement = payload.achievement

    if payload.rows is not None:
        cleaned_rows = _clean_rows(payload.rows, db, current_user, strict=False)
        _replace_entries(db, timesheet, cleaned_rows)
    else:
        timesheet.updated_at = datetime.utcnow()

    db.commit()
    refreshed = _timesheet_query(db).filter(Timesheet.id == timesheet.id).first()
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found after update")
    from app.routers._common import log_activity
    log_activity(db, "My Timesheet", "update", current_user, {"timesheet_id": timesheet.id})
    return _serialize_timesheet(refreshed, current_user)


@router.post("/{timesheet_id}/submit", response_model=TimesheetResponse)
def submit_timesheet(
    timesheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    payload: TimesheetSubmitAction | None = Body(default=None),
):
    timesheet = (
        _timesheet_query(db)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")
    refreshed = _submit_timesheet_record(
        timesheet,
        db,
        current_user,
        resolution_comment=payload.resolution_comment if payload else None,
    )
    from app.routers._common import log_activity
    log_activity(db, "My Timesheet", "submitted", current_user, {"timesheet_id": timesheet.id})
    return _serialize_timesheet(refreshed, current_user)


@router.delete("/{timesheet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_timesheet(
    timesheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    timesheet = (
        db.query(Timesheet)
        .filter(Timesheet.id == timesheet_id, Timesheet.organization_id == current_user.organization_id)
        .first()
    )
    if timesheet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timesheet not found")

    if timesheet.user_id != current_user.id and not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if _normalize_status(timesheet.status) != TimesheetStatus.DRAFT.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft timesheets can be deleted")

    db.delete(timesheet)
    db.commit()
    from app.routers._common import log_activity
    log_activity(db, "My Timesheet", "delete", current_user, {"timesheet_id": timesheet_id})
    return None
