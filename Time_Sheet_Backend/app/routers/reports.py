"""Reports API router - Task aging, trends, and analytics reports."""
from typing import List, Optional
from datetime import datetime, date, timedelta, time
from fastapi import APIRouter, Depends, Query, HTTPException, BackgroundTasks

from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_, case, or_
from pydantic import BaseModel, Field
from io import BytesIO, StringIO
import json, csv
from app.database import get_db
from app.models import (
    Epic,
    Milestone,
    Project,
    ProjectUser,
    Sprint,
    Task,
    TaskDependency,
    TaskStatus,
    TaskStatusBoard,
    TaskTimeLog,
    Team,
    TeamMember,
    Capacity,
    TimeEntry,
    TimeLog,
    Timesheet,
    TimesheetEntry,
    User,
)
from app.services.report_catalog import (
    CatalogReportRequest,
    _as_date,
    _collect_time_records,
    build_catalog_report,
    get_catalog,
    report_export_table,
)
from app.services.metric_contract import (
    COMPLETED_STATUS_SLUGS,
    FINAL_STATUS_SLUGS,
    is_record_billable,
    normalize_metric_key,
    organization_local_date,
    organization_today,
    round_hours,
    utc_naive_bounds_for_local_dates,
)
from app.utils.role_guards import (
    apply_assigned_project_scope,
    get_assigned_project_ids,
    has_project_access,
    is_manager,
    is_organization_admin,
)
from app.routers._common import log_activity
from app.utils import get_current_active_user
from app.utils.current_org import reset_current_organization_id, set_current_organization_id


try:
    import openpyxl
    _has_openpyxl = True
except ImportError:
    _has_openpyxl = False

try:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    _has_reportlab = True
except ImportError:
    _has_reportlab = False

async def _require_report_access(current_user: User = Depends(get_current_active_user)) -> User:
    if not is_manager(current_user):
        raise HTTPException(status_code=403, detail="Reports are available only to System Admin and Project Manager")
    return current_user


router = APIRouter(dependencies=[Depends(_require_report_access)])
PDF_REPORT_TYPES = {"task_aging", "completion_trends", "team_velocity", "workload"}


def _log_report_activity(db: Session, action: str, current_user: User, details: dict) -> None:
    """Log report activity with an explicit tenant context for routes and direct jobs."""
    org_token = set_current_organization_id(current_user.organization_id)
    try:
        log_activity(db, "Reports", action, current_user, details)
    finally:
        reset_current_organization_id(org_token)


def _status_text():
    raw_status = func.lower(func.coalesce(TaskStatusBoard.slug, TaskStatusBoard.name, ""))
    return func.replace(func.replace(raw_status, "-", "_"), " ", "_")


def _open_status_filter():
    return or_(Task.status_id.is_(None), ~_status_text().in_(FINAL_STATUS_SLUGS))


def _completed_status_filter():
    return or_(Task.completed_at.isnot(None), _status_text().in_(COMPLETED_STATUS_SLUGS))


def _status_match_filter(status_value: str):
    normalized = (status_value or "").strip().lower().replace(" ", "_")
    return or_(
        func.lower(TaskStatusBoard.slug) == normalized,
        func.lower(func.replace(TaskStatusBoard.name, " ", "_")) == normalized,
    )


def _task_status_label(task: Task) -> str:
    status_ref = getattr(task, "task_status_ref", None)
    return (
        getattr(status_ref, "slug", None)
        or getattr(status_ref, "name", None)
        or "unassigned"
    )


def _visible_task_query(db: Session, current_user: User):
    query = (
        db.query(Task)
        .join(Project, Task.project_id == Project.id)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .filter(
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            Task.is_deleted == 0,
        )
    )
    return apply_assigned_project_scope(query, Project, current_user)


def _visible_project_query(db: Session, current_user: User):
    query = db.query(Project).filter(
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    )
    return apply_assigned_project_scope(query, Project, current_user)


# Schemas
class TaskAgingItem(BaseModel):
    id: str
    name: str
    status: str
    priority: str
    age_days: int
    created_at: datetime
    due_date: Optional[datetime] = None
    overdue_days: int = 0
    assignee_name: Optional[str] = None
    project_name: Optional[str] = None


class TaskAgingReport(BaseModel):
    total_tasks: int
    avg_age_days: float
    overdue_count: int
    by_age_bracket: dict  # {"0-7": 5, "8-14": 3, ...}
    by_priority: dict
    items: List[TaskAgingItem]


class CompletionTrendItem(BaseModel):
    date: str
    created: int
    completed: int
    net_change: int
    cumulative_open: int


class CompletionTrendReport(BaseModel):
    period: str
    items: List[CompletionTrendItem]
    total_created: int
    total_completed: int
    completion_rate: float


class TeamVelocityItem(BaseModel):
    team_id: str
    team_name: str
    tasks_completed: int
    story_points: int
    avg_cycle_time_days: float
    throughput_per_week: float


class TeamVelocityReport(BaseModel):
    period_start: date
    period_end: date
    teams: List[TeamVelocityItem]


def _round_hours(value: float | int | None) -> float:
    return round(float(value or 0.0), 2)


def _empty_bucket_totals(buckets: list[dict[str, str]]) -> dict[str, float]:
    return {bucket["key"]: 0.0 for bucket in buckets}


def _ensure_task_report_row(
    project: dict,
    task_id: Optional[int],
    task_key: str,
    task_name: str,
    buckets: list[dict[str, str]],
) -> dict:
    return project["tasks_map"].setdefault(
        task_key,
        {
            "task_id": task_id,
            "task_key": task_key,
            "task_name": task_name,
            "user_names": set(),
            "total_hours": 0.0,
            "buckets": _empty_bucket_totals(buckets),
        },
    )


def _ensure_project_report_group(
    project_map: dict[int, dict],
    project_id: int,
    project_name: str,
) -> dict:
    return project_map.setdefault(
        project_id,
        {
            "project_id": project_id,
            "project_name": project_name,
            "total_hours": 0.0,
            "user_names": set(),
            "tasks_map": {},
        },
    )


class TimesheetProjectReportRequest(BaseModel):
    start_date: date
    end_date: date
    user_ids: List[int] = Field(default_factory=list)
    project_ids: List[int] = Field(default_factory=list)


class TimesheetProjectExportRequest(TimesheetProjectReportRequest):
    selected_project_ids: List[int] = Field(default_factory=list)


class TimesheetProjectBucket(BaseModel):
    key: str
    label: str


class TimesheetProjectPeriod(BaseModel):
    start_date: date
    end_date: date
    bucket_type: str
    buckets: List[TimesheetProjectBucket]


class TimesheetProjectTaskRow(BaseModel):
    task_id: Optional[int] = None
    task_key: str
    task_name: str
    user_names: List[str]
    total_hours: float
    buckets: dict[str, float]


class TimesheetProjectRow(BaseModel):
    project_id: int
    project_name: str
    total_hours: float
    task_count: int
    user_count: int
    tasks: List[TimesheetProjectTaskRow]


class TimesheetProjectSummary(BaseModel):
    total_projects: int
    total_tasks: int
    total_hours: float


class TimesheetProjectReportResponse(BaseModel):
    period: TimesheetProjectPeriod
    summary: TimesheetProjectSummary
    projects: List[TimesheetProjectRow]

def _validate_timesheet_report_request(request: TimesheetProjectReportRequest) -> None:
    if request.start_date > request.end_date:
        raise HTTPException(status_code=400, detail="date-range validation error")


def _month_buckets(start_date: date, end_date: date) -> list[dict[str, str]]:
    buckets: list[dict[str, str]] = []
    current = date(start_date.year, start_date.month, 1)
    final_month = date(end_date.year, end_date.month, 1)

    while current <= final_month:
        buckets.append(
            {
                "key": f"{current.year}-{current.month:02d}",
                "label": current.strftime("%B %Y"),
            }
        )
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)

    return buckets


def _task_overlaps_report_period(task: Task, start_date: date, end_date: date) -> bool:
    candidate_dates: list[date] = []

    if getattr(task, "start_date", None):
        candidate_dates.append(task.start_date)
    if getattr(task, "due_date", None):
        candidate_dates.append(task.due_date)
    if getattr(task, "created_at", None):
        candidate_dates.append(task.created_at.date())
    if getattr(task, "completed_at", None):
        candidate_dates.append(task.completed_at.date())

    task_start = (
        getattr(task, "start_date", None)
        or (task.created_at.date() if getattr(task, "created_at", None) else None)
        or getattr(task, "due_date", None)
    )
    task_end = (
        (task.completed_at.date() if getattr(task, "completed_at", None) else None)
        or getattr(task, "due_date", None)
        or task_start
    )

    if task_start is not None and task_end is not None:
        if task_start > task_end:
            task_start, task_end = task_end, task_start
        if task_start <= end_date and task_end >= start_date:
            return True

    return any(start_date <= value <= end_date for value in candidate_dates)


def _add_timesheet_report_hours(
    project_map: dict[int, dict],
    buckets: list[dict[str, str]],
    *,
    project,
    task,
    entry_date: date,
    hours: float,
    user_name: str,
) -> None:
    if project is None:
        return

    rounded_hours = _round_hours(hours)
    if rounded_hours <= 0:
        return

    project_id = int(project.id)
    project_group = _ensure_project_report_group(
        project_map,
        project_id,
        project.name if getattr(project, "name", None) else f"Project {project_id}",
    )

    task_id = int(task.id) if task is not None else None
    task_key = str(task_id) if task_id is not None else "unassigned"
    task_name = (
        task.name
        if task is not None and getattr(task, "name", None)
        else ("Unassigned task" if task_id is None else f"Task {task_id}")
    )
    task_group = _ensure_task_report_row(
        project_group,
        task_id,
        task_key,
        task_name,
        buckets,
    )

    bucket_key = f"{entry_date.year}-{entry_date.month:02d}"
    task_group["buckets"][bucket_key] = _round_hours(task_group["buckets"].get(bucket_key, 0.0) + rounded_hours)
    task_group["total_hours"] = _round_hours(task_group["total_hours"] + rounded_hours)
    task_group["user_names"].add(user_name)

    project_group["total_hours"] = _round_hours(project_group["total_hours"] + rounded_hours)
    project_group["user_names"].add(user_name)


def _build_timesheet_project_report(
    request: TimesheetProjectReportRequest,
    db: Session,
    current_user: User,
) -> dict:
    """Build project/task monthly hours and include matching tasks with no logged time."""
    _validate_timesheet_report_request(request)

    buckets = _month_buckets(request.start_date, request.end_date)
    project_map: dict[int, dict] = {}
    org_id = current_user.organization_id
    assigned_project_ids = get_assigned_project_ids(db, current_user)
    effective_project_ids = request.project_ids
    if assigned_project_ids is not None:
        assigned_project_id_set = set(assigned_project_ids)
        if request.project_ids:
            effective_project_ids = [
                project_id for project_id in request.project_ids if project_id in assigned_project_id_set
            ]
        else:
            effective_project_ids = assigned_project_ids

        if not effective_project_ids:
            return {
                "period": {
                    "start_date": request.start_date,
                    "end_date": request.end_date,
                    "bucket_type": "month",
                    "buckets": buckets,
                },
                "summary": {
                    "total_projects": 0,
                    "total_tasks": 0,
                    "total_hours": 0,
                },
                "projects": [],
            }

    visible_user_ids = request.user_ids if is_manager(current_user) and request.user_ids else None
    if not is_manager(current_user):
        visible_user_ids = [current_user.id]

    report_start_dt = datetime.combine(request.start_date, time.min)
    report_end_dt = datetime.combine(request.end_date + timedelta(days=1), time.min)

    timesheet_entries_query = (
        db.query(TimesheetEntry)
        .join(Project, TimesheetEntry.project_id == Project.id)
        .join(User, TimesheetEntry.user_id == User.id)
        .outerjoin(Task, TimesheetEntry.task_id == Task.id)
        .options(
            joinedload(TimesheetEntry.project),
            joinedload(TimesheetEntry.task),
            joinedload(TimesheetEntry.user),
        )
        .filter(
            TimesheetEntry.organization_id == org_id,
            TimesheetEntry.is_deleted == 0,
            Project.organization_id == org_id,
            Project.is_deleted == 0,
            User.organization_id == org_id,
            User.is_deleted == 0,
            TimesheetEntry.date >= request.start_date,
            TimesheetEntry.date <= request.end_date,
            or_(TimesheetEntry.task_id.is_(None), Task.is_deleted == 0),
        )
    )
    if visible_user_ids:
        timesheet_entries_query = timesheet_entries_query.filter(TimesheetEntry.user_id.in_(visible_user_ids))
    if effective_project_ids:
        timesheet_entries_query = timesheet_entries_query.filter(TimesheetEntry.project_id.in_(effective_project_ids))

    for entry in timesheet_entries_query.all():
        _add_timesheet_report_hours(
            project_map,
            buckets,
            project=entry.project,
            task=entry.task if entry.task is not None and entry.task.is_deleted == 0 else None,
            entry_date=entry.date,
            hours=entry.hours_logged,
            user_name=entry.user.name if entry.user else f"User {entry.user_id}",
        )

    time_logs_query = (
        db.query(TimeLog)
        .join(User, TimeLog.user_id == User.id)
        .options(
            joinedload(TimeLog.project),
            joinedload(TimeLog.task).joinedload(Task.project),
            joinedload(TimeLog.user),
        )
        .filter(
            User.organization_id == org_id,
            User.is_deleted == 0,
            TimeLog.date >= report_start_dt,
            TimeLog.date < report_end_dt,
        )
    )
    if visible_user_ids:
        time_logs_query = time_logs_query.filter(TimeLog.user_id.in_(visible_user_ids))

    for log in time_logs_query.all():
        project = log.project or (log.task.project if log.task is not None else None)
        if project is None or project.organization_id != org_id or project.is_deleted != 0:
            continue
        if effective_project_ids and int(project.id) not in effective_project_ids:
            continue
        task = log.task if log.task is not None and log.task.is_deleted == 0 else None
        entry_date = log.date.date() if isinstance(log.date, datetime) else log.date
        _add_timesheet_report_hours(
            project_map,
            buckets,
            project=project,
            task=task,
            entry_date=entry_date,
            hours=log.hours,
            user_name=log.user.name if log.user else f"User {log.user_id}",
        )

    task_time_logs_query = (
        db.query(TaskTimeLog, Task, Project, User)
        .join(Task, TaskTimeLog.task_id == Task.id)
        .join(Project, Task.project_id == Project.id)
        .outerjoin(User, TaskTimeLog.user_id == User.id)
        .filter(
            TaskTimeLog.is_deleted == 0,
            Task.is_deleted == 0,
            Project.organization_id == org_id,
            Project.is_deleted == 0,
        )
    )
    if visible_user_ids:
        task_time_logs_query = task_time_logs_query.filter(TaskTimeLog.user_id.in_(visible_user_ids))
    if effective_project_ids:
        task_time_logs_query = task_time_logs_query.filter(Project.id.in_(effective_project_ids))

    for log, task_record, project, user in task_time_logs_query.all():
        log_timestamp = log.start_time or log.created_at or log.updated_at
        if log_timestamp is None:
            continue

        entry_date = log_timestamp.date() if isinstance(log_timestamp, datetime) else log_timestamp
        if entry_date < request.start_date or entry_date > request.end_date:
            continue

        _add_timesheet_report_hours(
            project_map,
            buckets,
            project=project,
            task=task_record,
            entry_date=entry_date,
            hours=log.duration,
            user_name=user.name if user else f"User {log.user_id}",
        )

    legacy_entries_query = (
        db.query(TimeEntry)
        .join(Timesheet, TimeEntry.timesheet_id == Timesheet.id)
        .join(User, Timesheet.user_id == User.id)
        .options(
            joinedload(TimeEntry.project),
            joinedload(TimeEntry.task).joinedload(Task.project),
            joinedload(TimeEntry.timesheet).joinedload(Timesheet.user),
        )
        .filter(
            User.organization_id == org_id,
            User.is_deleted == 0,
            TimeEntry.day >= request.start_date,
            TimeEntry.day <= request.end_date,
        )
    )
    if visible_user_ids:
        legacy_entries_query = legacy_entries_query.filter(Timesheet.user_id.in_(visible_user_ids))

    for entry in legacy_entries_query.all():
        project = entry.project or (entry.task.project if entry.task is not None else None)
        if project is None or project.organization_id != org_id or project.is_deleted != 0:
            continue
        if effective_project_ids and int(project.id) not in effective_project_ids:
            continue
        task = entry.task if entry.task is not None and entry.task.is_deleted == 0 else None
        user = entry.timesheet.user if entry.timesheet is not None else None
        _add_timesheet_report_hours(
            project_map,
            buckets,
            project=project,
            task=task,
            entry_date=entry.day,
            hours=entry.hours,
            user_name=user.name if user else f"User {entry.timesheet.user_id if entry.timesheet is not None else 'unknown'}",
        )

    task_query = (
        db.query(Task)
        .join(Project, Task.project_id == Project.id)
        .outerjoin(User, Task.assigned_to == User.id)
        .options(
            joinedload(Task.project),
            joinedload(Task.assignee),
        )
        .filter(
            Project.organization_id == org_id,
            Project.is_deleted == 0,
            Task.is_deleted == 0,
            or_(
                Task.assigned_to.is_(None),
                and_(User.organization_id == org_id, User.is_deleted == 0),
            ),
        )
    )

    if is_manager(current_user):
        if request.user_ids:
            task_query = task_query.filter(Task.assigned_to.in_(request.user_ids))
    else:
        task_query = task_query.filter(Task.assigned_to == current_user.id)

    if effective_project_ids:
        task_query = task_query.filter(Task.project_id.in_(effective_project_ids))

    matching_tasks = task_query.order_by(Project.name.asc(), Task.name.asc(), Task.id.asc()).all()
    for task_record in matching_tasks:
        if not _task_overlaps_report_period(task_record, request.start_date, request.end_date):
            continue

        project_id = int(task_record.project_id)
        project = _ensure_project_report_group(
            project_map,
            project_id,
            task_record.project.name if task_record.project else f"Project {project_id}",
        )
        task_id = int(task_record.id)
        task = _ensure_task_report_row(
            project,
            task_id,
            str(task_id),
            task_record.name or f"Task {task_id}",
            buckets,
        )

        if task_record.assignee:
            user_name = task_record.assignee.name or f"User {task_record.assigned_to}"
            task["user_names"].add(user_name)
            project["user_names"].add(user_name)

    projects: list[dict] = []
    for project in sorted(project_map.values(), key=lambda item: item["project_name"].lower()):
        tasks = []
        for task in sorted(project["tasks_map"].values(), key=lambda item: item["task_name"].lower()):
            tasks.append({
                "task_id": task["task_id"],
                "task_key": task["task_key"],
                "task_name": task["task_name"],
                "user_names": sorted(task["user_names"]),
                "total_hours": _round_hours(task["total_hours"]),
                "buckets": {key: _round_hours(value) for key, value in task["buckets"].items()},
            })

        projects.append({
            "project_id": project["project_id"],
            "project_name": project["project_name"],
            "total_hours": _round_hours(project["total_hours"]),
            "task_count": len(tasks),
            "user_count": len(project["user_names"]),
            "tasks": tasks,
        })

    return {
        "period": {
            "start_date": request.start_date,
            "end_date": request.end_date,
            "bucket_type": "month",
            "buckets": buckets,
        },
        "summary": {
            "total_projects": len(projects),
            "total_tasks": sum(project["task_count"] for project in projects),
            "total_hours": _round_hours(sum(project["total_hours"] for project in projects)),
        },
        "projects": projects,
    }


def _timesheet_project_export_rows(report: dict) -> tuple[list[str], list[list[object]]]:
    buckets = report["period"]["buckets"]
    headers = ["Project Name", "Task Key", "Task Name", "Users"]
    headers.extend(bucket["label"] for bucket in buckets)
    headers.append("Total Hours")

    rows: list[list[object]] = []
    for project in report["projects"]:
        for task in project["tasks"]:
            row: list[object] = [
                project["project_name"],
                task["task_key"],
                task["task_name"],
                ", ".join(task["user_names"]),
            ]
            row.extend(task["buckets"].get(bucket["key"], 0) for bucket in buckets)
            row.append(task["total_hours"])
            rows.append(row)

        total_row: list[object] = [project["project_name"], "", "Project Total", ""]
        total_row.extend(
            _round_hours(sum(task["buckets"].get(bucket["key"], 0) for task in project["tasks"]))
            for bucket in buckets
        )
        total_row.append(project["total_hours"])
        rows.append(total_row)

    return headers, rows


@router.post("/timesheet-projects/search", response_model=TimesheetProjectReportResponse)
def search_timesheet_project_report(
    request: TimesheetProjectReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    report_data = _build_timesheet_project_report(request, db, current_user)
    _log_report_activity(db, "view", current_user, {"report_id": "timesheet-projects"})
    db.commit()
    return report_data


@router.post("/timesheet-projects/export")
def export_timesheet_project_report(
    request: TimesheetProjectExportRequest,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not request.selected_project_ids:
        raise HTTPException(status_code=400, detail="Select at least one project to export")

    selected_project_ids = list(dict.fromkeys(request.selected_project_ids))
    assigned_project_ids = get_assigned_project_ids(db, current_user)
    if assigned_project_ids is not None:
        allowed_assigned_project_ids = set(assigned_project_ids)
        selected_project_ids = [
            project_id for project_id in selected_project_ids if project_id in allowed_assigned_project_ids
        ]
        if not selected_project_ids:
            raise HTTPException(status_code=400, detail="Selected projects are outside your assigned project scope")

    if request.project_ids:
        allowed_project_ids = set(request.project_ids)
        selected_project_ids = [project_id for project_id in selected_project_ids if project_id in allowed_project_ids]
        if not selected_project_ids:
            raise HTTPException(status_code=400, detail="Selected projects do not match the current project filter")

    report_request = TimesheetProjectReportRequest(
        start_date=request.start_date,
        end_date=request.end_date,
        user_ids=request.user_ids,
        project_ids=selected_project_ids,
    )
    report = _build_timesheet_project_report(report_request, db, current_user)
    headers, rows = _timesheet_project_export_rows(report)
    filename_prefix = f"timesheet-project-report-{request.start_date.isoformat()}-to-{request.end_date.isoformat()}"

    _log_report_activity(db, "export", current_user, {"report_id": "timesheet-projects", "format": format})
    db.commit()

    if format == "csv":
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.csv"},
        )

    if format == "xlsx":
        if not _has_openpyxl:
            raise HTTPException(status_code=501, detail="openpyxl is not installed")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Timesheet Report"
        ws.append(headers)
        for row in rows:
            ws.append(row)
        for column_cells in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in column_cells)
            ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 12), 34)
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.xlsx"},
        )

    if not _has_reportlab:
        raise HTTPException(status_code=501, detail="reportlab is not installed")

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("Timesheet Project Report", styles["Title"]),
        Paragraph(f"{request.start_date.isoformat()} to {request.end_date.isoformat()}", styles["Normal"]),
        Spacer(1, 12),
    ]
    table_data = [headers] + (rows if rows else [["No data"] + [""] * (len(headers) - 1)])
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(table)
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename_prefix}.pdf"},
    )


@router.get("/task-aging", response_model=TaskAgingReport)
def get_task_aging_report(
    project_id: Optional[str] = None,
    min_age_days: int = 0,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get task aging report showing stale/old tasks."""
    now = datetime.utcnow()
    today = now.date()
    
    query = _visible_task_query(db, current_user).options(
        joinedload(Task.assignee),
        joinedload(Task.project),
        joinedload(Task.task_status_ref),
    ).filter(_open_status_filter())
    
    if project_id:
        query = query.filter(Task.project_id == project_id)
    
    if status:
        query = query.filter(_status_match_filter(status))
    
    tasks = query.all()
    
    items = []
    by_age = {"0-7": 0, "8-14": 0, "15-30": 0, "31-60": 0, "60+": 0}
    by_priority = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    total_age = 0
    overdue_count = 0
    
    for task in tasks:
        age_days = (now - task.created_at).days
        if age_days < min_age_days:
            continue
        
        overdue_days = 0
        if task.due_date and task.due_date < today:
            overdue_days = (today - task.due_date).days
            overdue_count += 1
        
        # Categorize by age
        if age_days <= 7:
            by_age["0-7"] += 1
        elif age_days <= 14:
            by_age["8-14"] += 1
        elif age_days <= 30:
            by_age["15-30"] += 1
        elif age_days <= 60:
            by_age["31-60"] += 1
        else:
            by_age["60+"] += 1
        
        # By priority
        if task.priority in by_priority:
            by_priority[task.priority] += 1
        
        total_age += age_days
        
        items.append(TaskAgingItem(
            id=str(task.id),
            name=task.name,
            status=_task_status_label(task),
            priority=str(task.priority or ""),
            age_days=age_days,
            created_at=task.created_at,
            due_date=task.due_date,
            overdue_days=overdue_days,
            assignee_name=(task.assignee.full_name or task.assignee.name) if task.assignee else None,
            project_name=task.project.name if task.project else None
        ))
    
    # Sort by age descending
    items.sort(key=lambda x: x.age_days, reverse=True)
    
    return TaskAgingReport(
        total_tasks=len(items),
        avg_age_days=round(total_age / len(items), 1) if items else 0,
        overdue_count=overdue_count,
        by_age_bracket=by_age,
        by_priority=by_priority,
        items=items[:100]  # Limit to top 100
    )


def _stream_table_export(
    *,
    filename_prefix: str,
    headers: list[str],
    rows: list[list[object]],
    format: str,
    title: str,
) -> StreamingResponse:
    if format == "csv":
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.csv"},
        )

    if format == "xlsx":
        if not _has_openpyxl:
            raise HTTPException(status_code=501, detail="openpyxl is not installed")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = title[:31] if title else "Report"
        ws.append(headers)
        for row in rows:
            ws.append(row)
        for column_cells in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in column_cells)
            ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 12), 36)
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.xlsx"},
        )

    if not _has_reportlab:
        raise HTTPException(status_code=501, detail="reportlab is not installed")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=24,
        bottomMargin=24,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title or "Report", styles["Title"]),
        Spacer(1, 12),
    ]
    table_data = [headers] + (rows if rows else [["No data"] + [""] * (len(headers) - 1)])
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(table)
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename_prefix}.pdf"},
    )


class AccumulatedReportRequest(BaseModel):
    start_date: date
    end_date: date
    project_ids: List[int] = Field(default_factory=list)
    user_ids: List[int] = Field(default_factory=list)
    group_company_by: str = "project"
    group_employee_by: str = "user"


class AccumulatedReportPeriod(BaseModel):
    start_date: date
    end_date: date
    previous_start_date: date
    previous_end_date: date


class AccumulatedCompanyKpis(BaseModel):
    total_hours: float
    billable_hours: float
    utilization_percent: float
    total_projects: int


class AccumulatedCompanyDeltas(BaseModel):
    total_hours: float
    billable_hours: float
    utilization_percent: float
    total_projects: int


class AccumulatedEmployeeKpis(BaseModel):
    total_users: int
    total_hours: float
    avg_hours_per_user: float
    billable_percent: float


class AccumulatedEmployeeDeltas(BaseModel):
    total_users: int
    total_hours: float
    avg_hours_per_user: float
    billable_percent: float


class AccumulatedTrendBucket(BaseModel):
    key: str
    label: str
    total_hours: float
    billable_hours: float


class AccumulatedProjectBreakdown(BaseModel):
    project_id: int
    project_name: str
    total_hours: float
    billable_hours: float
    percent: float


class AccumulatedProjectSummaryRow(BaseModel):
    rank: int
    project_id: int
    project_name: str
    total_hours: float
    billable_hours: float
    utilization_percent: float
    users: int
    trend: List[float]


class AccumulatedTopUser(BaseModel):
    user_id: int
    user_name: str
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    percent: float


class AccumulatedUserSummaryRow(BaseModel):
    rank: int
    user_id: int
    user_name: str
    total_hours: float
    billable_hours: float
    utilization_percent: float
    projects: int
    trend: List[float]


class AccumulatedCompanySection(BaseModel):
    kpis: AccumulatedCompanyKpis
    deltas: AccumulatedCompanyDeltas
    project_breakdown: List[AccumulatedProjectBreakdown]
    summary_rows: List[AccumulatedProjectSummaryRow]
    trend_buckets: List[AccumulatedTrendBucket]


class AccumulatedEmployeeSection(BaseModel):
    kpis: AccumulatedEmployeeKpis
    deltas: AccumulatedEmployeeDeltas
    top_users: List[AccumulatedTopUser]
    summary_rows: List[AccumulatedUserSummaryRow]
    trend_buckets: List[AccumulatedTrendBucket]


class AccumulatedReportResponse(BaseModel):
    period: AccumulatedReportPeriod
    company: AccumulatedCompanySection
    employee: AccumulatedEmployeeSection


class AccumulatedResultsRequest(AccumulatedReportRequest):
    source_types: List[str] = Field(default_factory=list)
    approval_statuses: List[str] = Field(default_factory=list)
    billable: Optional[bool] = None
    query: str = ""
    view: str = "entries"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    sort_by: str = "total_hours"
    sort_order: str = "desc"


class AccumulatedProjectResultRow(BaseModel):
    rank: int
    project_id: int
    project_name: str
    total_hours: float
    billable_hours: float
    utilization_percent: float
    users: int
    entries: int
    trend: List[float]


class AccumulatedUserResultRow(BaseModel):
    rank: int
    user_id: int
    user_name: str
    total_hours: float
    billable_hours: float
    utilization_percent: float
    projects: int
    entries: int
    trend: List[float]


class AccumulatedEntryResultRow(BaseModel):
    source_key: str
    entry_id: str
    timesheet_id: Optional[str] = None
    date: date
    user_id: Optional[int] = None
    user_name: str
    project_id: int
    project_name: str
    task_id: Optional[int] = None
    task_name: str
    source: str
    hours: float
    billable: bool
    approval_status: str
    notes: str


class AccumulatedResultsSummary(BaseModel):
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    total_projects: int
    total_users: int
    total_entries: int


class AccumulatedProjectResultsPage(BaseModel):
    items: List[AccumulatedProjectResultRow]
    total: int
    page: int
    page_size: int


class AccumulatedUserResultsPage(BaseModel):
    items: List[AccumulatedUserResultRow]
    total: int
    page: int
    page_size: int


class AccumulatedEntryResultsPage(BaseModel):
    items: List[AccumulatedEntryResultRow]
    total: int
    page: int
    page_size: int


class AccumulatedResultsResponse(BaseModel):
    period: AccumulatedReportPeriod
    summary: AccumulatedResultsSummary
    projects: AccumulatedProjectResultsPage
    users: AccumulatedUserResultsPage
    entries: AccumulatedEntryResultsPage


class AccumulatedDetailKpi(BaseModel):
    label: str
    value: str | int | float
    kind: str = "number"
    tone: str = "default"


class AccumulatedDetailResponse(BaseModel):
    type: str
    header: dict
    kpis: List[AccumulatedDetailKpi]
    charts: dict
    tables: dict
    related: dict


def _validate_accumulated_report_request(request: AccumulatedReportRequest) -> None:
    if request.start_date > request.end_date:
        raise HTTPException(status_code=400, detail="date-range validation error")

    if (request.group_company_by or "project").strip().lower() != "project":
        raise HTTPException(status_code=400, detail="Company report can only be grouped by project")

    if (request.group_employee_by or "user").strip().lower() != "user":
        raise HTTPException(status_code=400, detail="Employee report can only be grouped by user")


def _previous_period(start_date: date, end_date: date) -> tuple[date, date]:
    days = (end_date - start_date).days + 1
    previous_end = start_date - timedelta(days=1)
    previous_start = previous_end - timedelta(days=days - 1)
    return previous_start, previous_end


def _accumulated_bucket_mode(start_date: date, end_date: date) -> str:
    days = (end_date - start_date).days + 1
    if days <= 45:
        return "day"
    if days <= 180:
        return "week"
    return "month"


def _accumulated_bucket_key(value: date, mode: str) -> str:
    if mode == "day":
        return value.isoformat()
    if mode == "week":
        iso = value.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return f"{value.year}-{value.month:02d}"


def _accumulated_bucket_label(value: date, mode: str) -> str:
    if mode == "day":
        return value.strftime("%b %d")
    if mode == "week":
        iso = value.isocalendar()
        return f"W{iso.week:02d} {iso.year}"
    return value.strftime("%b %Y")


def _accumulated_bucket_defs(start_date: date, end_date: date) -> list[dict[str, str]]:
    mode = _accumulated_bucket_mode(start_date, end_date)
    buckets: list[dict[str, str]] = []

    if mode == "day":
        current = start_date
        while current <= end_date:
            buckets.append({
                "key": _accumulated_bucket_key(current, mode),
                "label": _accumulated_bucket_label(current, mode),
            })
            current += timedelta(days=1)
        return buckets

    if mode == "week":
        current = start_date - timedelta(days=start_date.weekday())
        seen: set[str] = set()
        while current <= end_date:
            key = _accumulated_bucket_key(current, mode)
            if key not in seen:
                buckets.append({"key": key, "label": _accumulated_bucket_label(current, mode)})
                seen.add(key)
            current += timedelta(days=7)
        return buckets

    current = date(start_date.year, start_date.month, 1)
    while current <= end_date:
        buckets.append({
            "key": _accumulated_bucket_key(current, mode),
            "label": _accumulated_bucket_label(current, mode),
        })
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return buckets


def _percent_delta(current: float, previous: float) -> float:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100, 1)


def _point_delta(current: float, previous: float) -> float:
    return round(current - previous, 1)


def _capacity_hours_for_users(
    db: Session,
    org_id: int,
    user_ids: set[int],
    start_date: date,
    end_date: date,
) -> dict[int, float]:
    if not user_ids:
        return {}

    fallback_hours = round(40.0 * (((end_date - start_date).days + 1) / 7.0), 2)
    capacities: dict[int, float] = {user_id: fallback_hours for user_id in user_ids}
    capacity_start = datetime.combine(start_date - timedelta(days=6), time.min)
    capacity_end = datetime.combine(end_date, time.max)

    rows = (
        db.query(Capacity)
        .filter(
            Capacity.organization_id == org_id,
            Capacity.user_id.in_(user_ids),
            Capacity.week_starting >= capacity_start,
            Capacity.week_starting <= capacity_end,
        )
        .all()
    )

    explicit: dict[int, float] = {}
    for row in rows:
        if row.user_id is None:
            continue
        user_id = int(row.user_id)
        explicit[user_id] = round(explicit.get(user_id, 0.0) + float(row.available_hours or 0.0), 2)

    for user_id, hours in explicit.items():
        capacities[user_id] = hours if hours > 0 else fallback_hours
    return capacities


def _build_accumulated_sections(
    records: list[dict],
    start_date: date,
    end_date: date,
    db: Session,
    current_user: User,
    *,
    include_rows: bool,
) -> tuple[dict, dict]:
    bucket_defs = _accumulated_bucket_defs(start_date, end_date)
    bucket_keys = [bucket["key"] for bucket in bucket_defs]
    mode = _accumulated_bucket_mode(start_date, end_date)

    project_stats: dict[int, dict] = {}
    user_stats: dict[int, dict] = {}
    total_by_bucket = {key: {"total_hours": 0.0, "billable_hours": 0.0} for key in bucket_keys}
    company_user_ids: set[int] = set()

    for record in records:
        entry_date = record.get("date")
        if isinstance(entry_date, datetime):
            entry_date = entry_date.date()
        if not isinstance(entry_date, date):
            continue

        project_id_raw = record.get("project_id")
        user_id_raw = record.get("user_id")
        if project_id_raw is None:
            continue

        project_id = int(project_id_raw)
        user_id = int(user_id_raw) if user_id_raw is not None else None
        hours = _round_hours(record.get("hours"))
        if hours <= 0:
            continue
        billable_hours = hours if bool(record.get("billable")) else 0.0
        non_billable_hours = hours - billable_hours
        bucket_key = _accumulated_bucket_key(entry_date, mode)
        project_name = str(record.get("project") or f"Project {project_id}")

        project = project_stats.setdefault(
            project_id,
            {
                "project_id": project_id,
                "project_name": project_name,
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "user_ids": set(),
                "trend": {key: 0.0 for key in bucket_keys},
            },
        )
        project["total_hours"] = _round_hours(project["total_hours"] + hours)
        project["billable_hours"] = _round_hours(project["billable_hours"] + billable_hours)
        if bucket_key in project["trend"]:
            project["trend"][bucket_key] = _round_hours(project["trend"][bucket_key] + hours)
        if user_id is not None:
            project["user_ids"].add(user_id)
            company_user_ids.add(user_id)

        if user_id is not None:
            user = user_stats.setdefault(
                user_id,
                {
                    "user_id": user_id,
                    "user_name": str(record.get("employee") or f"User {user_id}"),
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "project_ids": set(),
                    "trend": {key: 0.0 for key in bucket_keys},
                },
            )
            user["total_hours"] = _round_hours(user["total_hours"] + hours)
            user["billable_hours"] = _round_hours(user["billable_hours"] + billable_hours)
            user["non_billable_hours"] = _round_hours(user["non_billable_hours"] + non_billable_hours)
            user["project_ids"].add(project_id)
            if bucket_key in user["trend"]:
                user["trend"][bucket_key] = _round_hours(user["trend"][bucket_key] + hours)

        if bucket_key in total_by_bucket:
            total_by_bucket[bucket_key]["total_hours"] = _round_hours(total_by_bucket[bucket_key]["total_hours"] + hours)
            total_by_bucket[bucket_key]["billable_hours"] = _round_hours(total_by_bucket[bucket_key]["billable_hours"] + billable_hours)

    user_capacities = _capacity_hours_for_users(db, current_user.organization_id, set(user_stats), start_date, end_date)
    company_capacity = sum(user_capacities.get(user_id, 0.0) for user_id in company_user_ids)
    company_total = _round_hours(sum(project["total_hours"] for project in project_stats.values()))
    company_billable = _round_hours(sum(project["billable_hours"] for project in project_stats.values()))
    company_utilization = round((company_total / company_capacity) * 100, 1) if company_capacity else 0.0

    employee_total_users = len(user_stats)
    employee_total = _round_hours(sum(user["total_hours"] for user in user_stats.values()))
    employee_billable = _round_hours(sum(user["billable_hours"] for user in user_stats.values()))
    employee_avg = round(employee_total / employee_total_users, 2) if employee_total_users else 0.0
    employee_billable_percent = round((employee_billable / employee_total) * 100, 1) if employee_total else 0.0

    trend_buckets = [
        {
            "key": bucket["key"],
            "label": bucket["label"],
            "total_hours": _round_hours(total_by_bucket[bucket["key"]]["total_hours"]),
            "billable_hours": _round_hours(total_by_bucket[bucket["key"]]["billable_hours"]),
        }
        for bucket in bucket_defs
    ]

    company = {
        "kpis": {
            "total_hours": company_total,
            "billable_hours": company_billable,
            "utilization_percent": company_utilization,
            "total_projects": len(project_stats),
        },
        "project_breakdown": [],
        "summary_rows": [],
        "trend_buckets": trend_buckets,
    }
    employee = {
        "kpis": {
            "total_users": employee_total_users,
            "total_hours": employee_total,
            "avg_hours_per_user": employee_avg,
            "billable_percent": employee_billable_percent,
        },
        "top_users": [],
        "summary_rows": [],
        "trend_buckets": trend_buckets,
    }

    if not include_rows:
        return company, employee

    sorted_projects = sorted(project_stats.values(), key=lambda row: (-row["total_hours"], row["project_name"].lower()))
    sorted_users = sorted(user_stats.values(), key=lambda row: (-row["total_hours"], row["user_name"].lower()))

    company["project_breakdown"] = [
        {
            "project_id": project["project_id"],
            "project_name": project["project_name"],
            "total_hours": project["total_hours"],
            "billable_hours": project["billable_hours"],
            "percent": round((project["total_hours"] / company_total) * 100, 1) if company_total else 0.0,
        }
        for project in sorted_projects
    ]
    company["summary_rows"] = [
        {
            "rank": index + 1,
            "project_id": project["project_id"],
            "project_name": project["project_name"],
            "total_hours": project["total_hours"],
            "billable_hours": project["billable_hours"],
            "utilization_percent": round(
                (project["total_hours"] / sum(user_capacities.get(user_id, 0.0) for user_id in project["user_ids"])) * 100,
                1,
            )
            if project["user_ids"] and sum(user_capacities.get(user_id, 0.0) for user_id in project["user_ids"])
            else 0.0,
            "users": len(project["user_ids"]),
            "trend": [project["trend"][key] for key in bucket_keys],
        }
        for index, project in enumerate(sorted_projects)
    ]

    employee["top_users"] = [
        {
            "user_id": user["user_id"],
            "user_name": user["user_name"],
            "total_hours": user["total_hours"],
            "billable_hours": user["billable_hours"],
            "non_billable_hours": user["non_billable_hours"],
            "percent": round((user["total_hours"] / employee_total) * 100, 1) if employee_total else 0.0,
        }
        for user in sorted_users
    ]
    employee["summary_rows"] = [
        {
            "rank": index + 1,
            "user_id": user["user_id"],
            "user_name": user["user_name"],
            "total_hours": user["total_hours"],
            "billable_hours": user["billable_hours"],
            "utilization_percent": round((user["total_hours"] / user_capacities.get(user["user_id"], 0.0)) * 100, 1)
            if user_capacities.get(user["user_id"], 0.0)
            else 0.0,
            "projects": len(user["project_ids"]),
            "trend": [user["trend"][key] for key in bucket_keys],
        }
        for index, user in enumerate(sorted_users)
    ]

    return company, employee


def _build_accumulated_report(
    request: AccumulatedReportRequest,
    db: Session,
    current_user: User,
) -> AccumulatedReportResponse:
    _validate_accumulated_report_request(request)
    previous_start, previous_end = _previous_period(request.start_date, request.end_date)

    current_filters = CatalogReportRequest(
        start_date=request.start_date,
        end_date=request.end_date,
        project_ids=request.project_ids,
        user_ids=request.user_ids,
    )
    previous_filters = CatalogReportRequest(
        start_date=previous_start,
        end_date=previous_end,
        project_ids=request.project_ids,
        user_ids=request.user_ids,
    )

    current_records = _collect_time_records(db, current_filters, current_user)
    previous_records = _collect_time_records(db, previous_filters, current_user)
    company, employee = _build_accumulated_sections(
        current_records,
        request.start_date,
        request.end_date,
        db,
        current_user,
        include_rows=True,
    )
    previous_company, previous_employee = _build_accumulated_sections(
        previous_records,
        previous_start,
        previous_end,
        db,
        current_user,
        include_rows=False,
    )

    company["deltas"] = {
        "total_hours": _percent_delta(company["kpis"]["total_hours"], previous_company["kpis"]["total_hours"]),
        "billable_hours": _percent_delta(company["kpis"]["billable_hours"], previous_company["kpis"]["billable_hours"]),
        "utilization_percent": _point_delta(company["kpis"]["utilization_percent"], previous_company["kpis"]["utilization_percent"]),
        "total_projects": company["kpis"]["total_projects"] - previous_company["kpis"]["total_projects"],
    }
    employee["deltas"] = {
        "total_users": employee["kpis"]["total_users"] - previous_employee["kpis"]["total_users"],
        "total_hours": _percent_delta(employee["kpis"]["total_hours"], previous_employee["kpis"]["total_hours"]),
        "avg_hours_per_user": _percent_delta(employee["kpis"]["avg_hours_per_user"], previous_employee["kpis"]["avg_hours_per_user"]),
        "billable_percent": _point_delta(employee["kpis"]["billable_percent"], previous_employee["kpis"]["billable_percent"]),
    }

    return AccumulatedReportResponse(
        period=AccumulatedReportPeriod(
            start_date=request.start_date,
            end_date=request.end_date,
            previous_start_date=previous_start,
            previous_end_date=previous_end,
        ),
        company=company,
        employee=employee,
    )


def _normalize_accumulated_token(value: object) -> str:
    return str(value or "").strip().lower().replace(" ", "_").replace("-", "_")


def _accumulated_detail_period(start_date: Optional[date], end_date: Optional[date]) -> tuple[date, date]:
    today = date.today()
    start = start_date or date(today.year, today.month, 1)
    end = end_date or today
    if start > end:
        raise HTTPException(status_code=400, detail="date-range validation error")
    return start, end


def _accumulated_catalog_request(
    *,
    start_date: date,
    end_date: date,
    project_ids: Optional[List[int]] = None,
    user_ids: Optional[List[int]] = None,
    billable: Optional[bool] = None,
) -> CatalogReportRequest:
    return CatalogReportRequest(
        start_date=start_date,
        end_date=end_date,
        project_ids=project_ids or [],
        user_ids=user_ids or [],
        billable=billable,
    )


def _filter_accumulated_records(records: list[dict], request: AccumulatedResultsRequest) -> list[dict]:
    source_types = {_normalize_accumulated_token(value) for value in request.source_types if str(value or "").strip()}
    approval_statuses = {_normalize_accumulated_token(value) for value in request.approval_statuses if str(value or "").strip()}
    query = (request.query or "").strip().lower()
    filtered: list[dict] = []

    for record in records:
        if source_types and _normalize_accumulated_token(record.get("source_key")) not in source_types:
            continue
        if approval_statuses and _normalize_accumulated_token(record.get("approval_status")) not in approval_statuses:
            continue
        if query:
            haystack = " ".join(
                str(record.get(key) or "")
                for key in ["employee", "project", "task", "source", "approval_status", "notes"]
            ).lower()
            if query not in haystack:
                continue
        filtered.append(record)

    return filtered


def _record_date(record: dict) -> Optional[date]:
    value = record.get("date")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _sort_accumulated_rows(rows: list[dict], sort_by: str, sort_order: str, text_key: str) -> list[dict]:
    key = sort_by or "total_hours"
    if key == "name":
        key = text_key
    if key == "total_hours" and rows and "total_hours" not in rows[0] and "hours" in rows[0]:
        key = "hours"
    if rows and key not in rows[0]:
        key = "total_hours" if "total_hours" in rows[0] else text_key

    def sort_value(row: dict):
        value = row.get(key)
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, str):
            return value.lower()
        if value is None:
            return "" if key == text_key else 0
        return value

    return sorted(rows, key=sort_value, reverse=(sort_order or "desc").lower() == "desc")


def _paginate_accumulated_rows(rows: list[dict], page: int, page_size: int) -> list[dict]:
    start = (page - 1) * page_size
    return rows[start:start + page_size]


def _accumulated_entry_rows(records: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for record in records:
        entry_date = _record_date(record)
        project_id = record.get("project_id")
        if entry_date is None or project_id is None:
            continue
        rows.append({
            "source_key": str(record.get("source_key") or ""),
            "entry_id": str(record.get("entry_id") or ""),
            "timesheet_id": record.get("timesheet_id"),
            "date": entry_date,
            "user_id": int(record["user_id"]) if record.get("user_id") is not None else None,
            "user_name": str(record.get("employee") or "Unknown User"),
            "project_id": int(project_id),
            "project_name": str(record.get("project") or f"Project {project_id}"),
            "task_id": int(record["task_id"]) if record.get("task_id") is not None else None,
            "task_name": str(record.get("task") or "Unassigned task"),
            "source": str(record.get("source") or ""),
            "hours": _round_hours(record.get("hours")),
            "billable": bool(record.get("billable")),
            "approval_status": str(record.get("approval_status") or "pending"),
            "notes": str(record.get("notes") or ""),
        })
    return rows


def _build_accumulated_results(
    request: AccumulatedResultsRequest,
    db: Session,
    current_user: User,
) -> AccumulatedResultsResponse:
    _validate_accumulated_report_request(request)
    previous_start, previous_end = _previous_period(request.start_date, request.end_date)
    records = _collect_time_records(
        db,
        _accumulated_catalog_request(
            start_date=request.start_date,
            end_date=request.end_date,
            project_ids=request.project_ids,
            user_ids=request.user_ids,
            billable=request.billable,
        ),
        current_user,
    )
    records = _filter_accumulated_records(records, request)

    bucket_defs = _accumulated_bucket_defs(request.start_date, request.end_date)
    bucket_keys = [bucket["key"] for bucket in bucket_defs]
    bucket_mode = _accumulated_bucket_mode(request.start_date, request.end_date)
    project_stats: dict[int, dict] = {}
    user_stats: dict[int, dict] = {}
    user_ids: set[int] = set()

    for record in records:
        entry_date = _record_date(record)
        project_id_raw = record.get("project_id")
        if entry_date is None or project_id_raw is None:
            continue
        project_id = int(project_id_raw)
        user_id = int(record["user_id"]) if record.get("user_id") is not None else None
        bucket_key = _accumulated_bucket_key(entry_date, bucket_mode)
        hours = _round_hours(record.get("hours"))
        billable_hours = hours if bool(record.get("billable")) else 0.0

        project = project_stats.setdefault(
            project_id,
            {
                "project_id": project_id,
                "project_name": str(record.get("project") or f"Project {project_id}"),
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "user_ids": set(),
                "entries": 0,
                "trend": {key: 0.0 for key in bucket_keys},
            },
        )
        project["total_hours"] = _round_hours(project["total_hours"] + hours)
        project["billable_hours"] = _round_hours(project["billable_hours"] + billable_hours)
        project["entries"] += 1
        if bucket_key in project["trend"]:
            project["trend"][bucket_key] = _round_hours(project["trend"][bucket_key] + hours)
        if user_id is not None:
            project["user_ids"].add(user_id)
            user_ids.add(user_id)

        if user_id is not None:
            user = user_stats.setdefault(
                user_id,
                {
                    "user_id": user_id,
                    "user_name": str(record.get("employee") or f"User {user_id}"),
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "project_ids": set(),
                    "entries": 0,
                    "trend": {key: 0.0 for key in bucket_keys},
                },
            )
            user["total_hours"] = _round_hours(user["total_hours"] + hours)
            user["billable_hours"] = _round_hours(user["billable_hours"] + billable_hours)
            user["entries"] += 1
            user["project_ids"].add(project_id)
            if bucket_key in user["trend"]:
                user["trend"][bucket_key] = _round_hours(user["trend"][bucket_key] + hours)

    capacities = _capacity_hours_for_users(db, current_user.organization_id, user_ids, request.start_date, request.end_date)

    project_rows = []
    for project in project_stats.values():
        capacity = sum(capacities.get(user_id, 0.0) for user_id in project["user_ids"])
        project_rows.append({
            "rank": 0,
            "project_id": project["project_id"],
            "project_name": project["project_name"],
            "total_hours": project["total_hours"],
            "billable_hours": project["billable_hours"],
            "utilization_percent": round((project["total_hours"] / capacity) * 100, 1) if capacity else 0.0,
            "users": len(project["user_ids"]),
            "entries": project["entries"],
            "trend": [project["trend"][key] for key in bucket_keys],
        })

    user_rows = []
    for user in user_stats.values():
        capacity = capacities.get(user["user_id"], 0.0)
        user_rows.append({
            "rank": 0,
            "user_id": user["user_id"],
            "user_name": user["user_name"],
            "total_hours": user["total_hours"],
            "billable_hours": user["billable_hours"],
            "utilization_percent": round((user["total_hours"] / capacity) * 100, 1) if capacity else 0.0,
            "projects": len(user["project_ids"]),
            "entries": user["entries"],
            "trend": [user["trend"][key] for key in bucket_keys],
        })

    project_rows = [
        {**row, "rank": index + 1}
        for index, row in enumerate(_sort_accumulated_rows(project_rows, request.sort_by, request.sort_order, "project_name"))
    ]
    user_rows = [
        {**row, "rank": index + 1}
        for index, row in enumerate(_sort_accumulated_rows(user_rows, request.sort_by, request.sort_order, "user_name"))
    ]
    entry_rows = _sort_accumulated_rows(_accumulated_entry_rows(records), request.sort_by, request.sort_order, "project_name")

    total_hours = _round_hours(sum(record.get("hours") or 0 for record in records))
    billable_hours = _round_hours(sum(record.get("hours") or 0 for record in records if record.get("billable")))

    return AccumulatedResultsResponse(
        period=AccumulatedReportPeriod(
            start_date=request.start_date,
            end_date=request.end_date,
            previous_start_date=previous_start,
            previous_end_date=previous_end,
        ),
        summary=AccumulatedResultsSummary(
            total_hours=total_hours,
            billable_hours=billable_hours,
            non_billable_hours=_round_hours(total_hours - billable_hours),
            total_projects=len(project_stats),
            total_users=len(user_stats),
            total_entries=len(entry_rows),
        ),
        projects=AccumulatedProjectResultsPage(
            items=_paginate_accumulated_rows(project_rows, request.page, request.page_size),
            total=len(project_rows),
            page=request.page,
            page_size=request.page_size,
        ),
        users=AccumulatedUserResultsPage(
            items=_paginate_accumulated_rows(user_rows, request.page, request.page_size),
            total=len(user_rows),
            page=request.page,
            page_size=request.page_size,
        ),
        entries=AccumulatedEntryResultsPage(
            items=_paginate_accumulated_rows(entry_rows, request.page, request.page_size),
            total=len(entry_rows),
            page=request.page,
            page_size=request.page_size,
        ),
    )


def _accumulated_trend_points(records: list[dict], start_date: date, end_date: date) -> list[dict]:
    bucket_defs = _accumulated_bucket_defs(start_date, end_date)
    mode = _accumulated_bucket_mode(start_date, end_date)
    totals = {bucket["key"]: 0.0 for bucket in bucket_defs}
    for record in records:
        entry_date = _record_date(record)
        if entry_date is None:
            continue
        key = _accumulated_bucket_key(entry_date, mode)
        if key in totals:
            totals[key] = _round_hours(totals[key] + _round_hours(record.get("hours")))
    return [{"key": bucket["key"], "label": bucket["label"], "total_hours": totals[bucket["key"]]} for bucket in bucket_defs]


def _recent_accumulated_entries(records: list[dict], limit: int = 10) -> list[dict]:
    rows = _accumulated_entry_rows(records)
    rows = _sort_accumulated_rows(rows, "date", "desc", "project_name")
    return rows[:limit]


def _build_accumulated_project_detail(
    project_id: int,
    start_date: Optional[date],
    end_date: Optional[date],
    db: Session,
    current_user: User,
) -> AccumulatedDetailResponse:
    start, end = _accumulated_detail_period(start_date, end_date)
    project = (
        _visible_project_query(db, current_user)
        .options(joinedload(Project.client), joinedload(Project.project_manager))
        .filter(Project.id == project_id)
        .first()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    records = _collect_time_records(
        db,
        _accumulated_catalog_request(start_date=start, end_date=end, project_ids=[project_id]),
        current_user,
    )
    company, employee = _build_accumulated_sections(records, start, end, db, current_user, include_rows=True)
    project_row = next((row for row in company["summary_rows"] if row["project_id"] == project_id), None)
    total_hours = _round_hours(project_row["total_hours"] if project_row else 0)
    billable_hours = _round_hours(project_row["billable_hours"] if project_row else 0)
    utilization = float(project_row["utilization_percent"] if project_row else 0.0)

    task_map: dict[str, dict] = {}
    task_hours_by_id: dict[int, dict] = {}
    user_map: dict[int, dict] = {}
    for record in records:
        hours = _round_hours(record.get("hours"))
        billable = hours if record.get("billable") else 0.0
        task_key = str(record.get("task_id") or record.get("task") or "unassigned")
        task = task_map.setdefault(task_key, {
            "task_id": record.get("task_id"),
            "task_name": record.get("task") or "Unassigned task",
            "task_status": record.get("task_status") or "unassigned",
            "total_hours": 0.0,
            "billable_hours": 0.0,
            "entries": 0,
        })
        task["total_hours"] = _round_hours(task["total_hours"] + hours)
        task["billable_hours"] = _round_hours(task["billable_hours"] + billable)
        task["entries"] += 1

        if record.get("task_id") is not None:
            task_id = int(record["task_id"])
            task_hours = task_hours_by_id.setdefault(task_id, {"total_hours": 0.0, "billable_hours": 0.0})
            task_hours["total_hours"] = _round_hours(task_hours["total_hours"] + hours)
            task_hours["billable_hours"] = _round_hours(task_hours["billable_hours"] + billable)

        if record.get("user_id") is not None:
            user_id = int(record["user_id"])
            user = user_map.setdefault(user_id, {
                "user_id": user_id,
                "user_name": record.get("employee") or f"User {user_id}",
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "entries": 0,
                "percent": 0.0,
            })
            user["total_hours"] = _round_hours(user["total_hours"] + hours)
            user["billable_hours"] = _round_hours(user["billable_hours"] + billable)
            user["entries"] += 1

    team_rows = sorted(user_map.values(), key=lambda row: (-row["total_hours"], row["user_name"].lower()))
    for row in team_rows:
        row["percent"] = round((row["total_hours"] / total_hours) * 100, 1) if total_hours else 0.0
    task_rows = sorted(task_map.values(), key=lambda row: (-row["total_hours"], str(row["task_name"]).lower()))

    project_tasks = (
        db.query(Task)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .options(joinedload(Task.task_status_ref))
        .filter(Task.project_id == project.id, Task.is_deleted == 0)
        .all()
    )
    milestones = db.query(Milestone).filter(Milestone.project_id == project.id, Milestone.is_deleted == 0).all()
    sprints = db.query(Sprint).filter(Sprint.project_id == project.id, Sprint.is_deleted == 0).all()
    epics = db.query(Epic).filter(Epic.project_id == project.id, Epic.is_deleted == 0).all()
    milestone_map = {milestone.id: milestone for milestone in milestones}
    sprint_map = {sprint.id: sprint for sprint in sprints}
    epic_map = {epic.id: epic for epic in epics}
    today = date.today()

    def normalize_project_status(value: str | None) -> str:
        return (value or "").strip().lower().replace(" ", "_").replace("-", "_")

    def project_task_completed(task: Task) -> bool:
        if task.completed_at is not None:
            return True
        status_key = normalize_project_status(
            getattr(task.task_status_ref, "slug", None) or getattr(task.task_status_ref, "name", None)
        )
        return status_key in COMPLETED_STATUS_SLUGS

    def empty_structure_row(
        row_id,
        name: str,
        status: str,
        start_value=None,
        end_value=None,
        extra: Optional[dict] = None,
    ) -> dict:
        row = {
            "id": row_id,
            "name": name,
            "status": status,
            "start_date": start_value,
            "end_date": end_value,
            "total_tasks": 0,
            "completed_tasks": 0,
            "overdue_tasks": 0,
            "progress_percent": 0.0,
            "total_hours": 0.0,
            "billable_hours": 0.0,
        }
        if extra:
            row.update(extra)
        return row

    milestone_rows: dict[int | None, dict] = {
        milestone.id: empty_structure_row(milestone.id, milestone.name, "Active", milestone.start_date, milestone.due_date)
        for milestone in milestones
    }
    sprint_rows: dict[int | None, dict] = {
        sprint.id: empty_structure_row(
            sprint.id,
            sprint.name,
            "Active",
            sprint.start_date,
            sprint.end_date,
            {"milestone_id": sprint.milestone_id, "milestone_name": milestone_map.get(sprint.milestone_id).name if sprint.milestone_id in milestone_map else "No Milestone"},
        )
        for sprint in sprints
    }
    epic_rows: dict[str | None, dict] = {
        epic.id: empty_structure_row(
            epic.id,
            epic.name,
            epic.status or "open",
            epic.start_date,
            epic.target_date,
            {"priority": epic.priority or "medium", "sprint_id": epic.sprint_id, "sprint_name": sprint_map.get(epic.sprint_id).name if epic.sprint_id in sprint_map else "No Sprint"},
        )
        for epic in epics
    }

    for task_item in project_tasks:
        is_completed = project_task_completed(task_item)
        is_overdue = bool(not is_completed and task_item.due_date and task_item.due_date < today)
        task_hours = task_hours_by_id.get(int(task_item.id), {"total_hours": 0.0, "billable_hours": 0.0})
        nodes: list[dict] = []

        milestone_id = int(task_item.milestone_id) if task_item.milestone_id is not None else None
        if milestone_id not in milestone_rows:
            milestone_rows[milestone_id] = empty_structure_row(
                milestone_id,
                milestone_map[milestone_id].name if milestone_id in milestone_map else "No Milestone",
                "Active",
                milestone_map[milestone_id].start_date if milestone_id in milestone_map else None,
                milestone_map[milestone_id].due_date if milestone_id in milestone_map else None,
            )
        nodes.append(milestone_rows[milestone_id])

        sprint_id = int(task_item.sprint_id) if task_item.sprint_id is not None else None
        if sprint_id not in sprint_rows:
            sprint_rows[sprint_id] = empty_structure_row(
                sprint_id,
                sprint_map[sprint_id].name if sprint_id in sprint_map else "No Sprint",
                "Active",
                sprint_map[sprint_id].start_date if sprint_id in sprint_map else None,
                sprint_map[sprint_id].end_date if sprint_id in sprint_map else None,
                {
                    "milestone_id": milestone_id,
                    "milestone_name": milestone_rows[milestone_id]["name"],
                },
            )
        nodes.append(sprint_rows[sprint_id])

        epic_id = str(task_item.epic_id) if task_item.epic_id else None
        if epic_id not in epic_rows:
            epic_rows[epic_id] = empty_structure_row(
                epic_id,
                epic_map[epic_id].name if epic_id in epic_map else "No Epic",
                epic_map[epic_id].status if epic_id in epic_map else "open",
                epic_map[epic_id].start_date if epic_id in epic_map else None,
                epic_map[epic_id].target_date if epic_id in epic_map else None,
                {
                    "priority": epic_map[epic_id].priority if epic_id in epic_map else "medium",
                    "sprint_id": sprint_id,
                    "sprint_name": sprint_rows[sprint_id]["name"],
                },
            )
        nodes.append(epic_rows[epic_id])

        for node in nodes:
            node["total_tasks"] += 1
            if is_completed:
                node["completed_tasks"] += 1
            if is_overdue:
                node["overdue_tasks"] += 1
            node["total_hours"] = _round_hours(node["total_hours"] + task_hours["total_hours"])
            node["billable_hours"] = _round_hours(node["billable_hours"] + task_hours["billable_hours"])

    for row in [*milestone_rows.values(), *sprint_rows.values(), *epic_rows.values()]:
        row["progress_percent"] = round((row["completed_tasks"] / row["total_tasks"]) * 100, 1) if row["total_tasks"] else 0.0

    def structure_sort_key(row: dict) -> tuple[bool, str]:
        return (str(row["name"]).startswith("No "), str(row["name"]).lower())

    milestone_table = sorted(milestone_rows.values(), key=structure_sort_key)
    sprint_table = sorted(sprint_rows.values(), key=structure_sort_key)
    epic_table = sorted(epic_rows.values(), key=structure_sort_key)

    return AccumulatedDetailResponse(
        type="project",
        header={
            "id": project.id,
            "title": project.name,
            "subtitle": getattr(project.client, "name", "") or "Project report",
            "status": "Active" if getattr(project, "status", 1) else "Inactive",
            "period": {"start_date": start, "end_date": end},
            "meta": {
                "code": project.code,
                "billing_type": project.billing_type or "",
                "budget_hours": _round_hours(project.budget_hours),
                "project_manager": project.project_manager.full_name if project.project_manager else "",
            },
        },
        kpis=[
            AccumulatedDetailKpi(label="Total Hours", value=total_hours, kind="hours", tone="default"),
            AccumulatedDetailKpi(label="Billable Hours", value=billable_hours, kind="hours", tone="success"),
            AccumulatedDetailKpi(label="Utilization", value=utilization, kind="percent", tone="warning"),
            AccumulatedDetailKpi(label="Team Members", value=employee["kpis"]["total_users"], kind="count", tone="default"),
        ],
        charts={
            "trend": _accumulated_trend_points(records, start, end),
            "tasks": task_rows[:8],
            "team": team_rows[:8],
        },
        tables={
            "recent_entries": _recent_accumulated_entries(records),
            "task_breakdown": task_rows,
            "team_members": team_rows,
            "milestones": milestone_table,
            "sprints": sprint_table,
            "epics": epic_table,
        },
        related={
            "project_id": project.id,
            "project_url": f"/projects?id={project.id}",
        },
    )


def _build_accumulated_user_detail(
    user_id: int,
    start_date: Optional[date],
    end_date: Optional[date],
    db: Session,
    current_user: User,
) -> AccumulatedDetailResponse:
    start, end = _accumulated_detail_period(start_date, end_date)
    if not is_manager(current_user) and int(current_user.id) != int(user_id):
        raise HTTPException(status_code=404, detail="User not found")

    user = db.query(User).filter(
        User.id == user_id,
        User.organization_id == current_user.organization_id,
        User.is_deleted == 0,
    ).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    records = _collect_time_records(
        db,
        _accumulated_catalog_request(start_date=start, end_date=end, user_ids=[user_id]),
        current_user,
    )
    assigned_project_ids = get_assigned_project_ids(db, current_user)
    if assigned_project_ids is not None and int(current_user.id) != int(user_id):
        membership_exists = bool(db.query(ProjectUser.id).filter(
            ProjectUser.organization_id == current_user.organization_id,
            ProjectUser.user_id == user_id,
            ProjectUser.project_id.in_(assigned_project_ids),
            ProjectUser.is_deleted == 0,
        ).first())
        if not membership_exists and not records:
            raise HTTPException(status_code=404, detail="User not found")

    _, employee = _build_accumulated_sections(records, start, end, db, current_user, include_rows=True)
    user_row = next((row for row in employee["summary_rows"] if row["user_id"] == user_id), None)
    total_hours = _round_hours(user_row["total_hours"] if user_row else 0)
    billable_hours = _round_hours(user_row["billable_hours"] if user_row else 0)
    utilization = float(user_row["utilization_percent"] if user_row else 0.0)

    project_map: dict[int, dict] = {}
    for record in records:
        project_id = record.get("project_id")
        if project_id is None:
            continue
        project_id = int(project_id)
        hours = _round_hours(record.get("hours"))
        billable = hours if record.get("billable") else 0.0
        project = project_map.setdefault(project_id, {
            "project_id": project_id,
            "project_name": record.get("project") or f"Project {project_id}",
            "total_hours": 0.0,
            "billable_hours": 0.0,
            "entries": 0,
            "percent": 0.0,
        })
        project["total_hours"] = _round_hours(project["total_hours"] + hours)
        project["billable_hours"] = _round_hours(project["billable_hours"] + billable)
        project["entries"] += 1

    project_rows = sorted(project_map.values(), key=lambda row: (-row["total_hours"], row["project_name"].lower()))
    for row in project_rows:
        row["percent"] = round((row["total_hours"] / total_hours) * 100, 1) if total_hours else 0.0

    return AccumulatedDetailResponse(
        type="user",
        header={
            "id": user.id,
            "title": user.full_name,
            "subtitle": user.designation or user.email,
            "status": "Active" if getattr(user, "status", 1) else "Inactive",
            "period": {"start_date": start, "end_date": end},
            "meta": {
                "email": user.email,
                "employee_id": user.employee_id_display,
                "employment_type": user.employment_type,
                "hourly_rate": _round_hours(user.hourly_rate),
            },
        },
        kpis=[
            AccumulatedDetailKpi(label="Total Hours", value=total_hours, kind="hours", tone="default"),
            AccumulatedDetailKpi(label="Billable Hours", value=billable_hours, kind="hours", tone="success"),
            AccumulatedDetailKpi(label="Utilization", value=utilization, kind="percent", tone="warning"),
            AccumulatedDetailKpi(label="Projects", value=len(project_rows), kind="count", tone="default"),
        ],
        charts={
            "trend": _accumulated_trend_points(records, start, end),
            "projects": project_rows[:8],
        },
        tables={
            "recent_entries": _recent_accumulated_entries(records),
            "project_breakdown": project_rows,
        },
        related={
            "user_id": user.id,
            "user_url": f"/employees?id={user.id}",
        },
    )


def _build_accumulated_entry_detail(
    source: str,
    entry_id: str,
    start_date: Optional[date],
    end_date: Optional[date],
    db: Session,
    current_user: User,
) -> AccumulatedDetailResponse:
    start, end = _accumulated_detail_period(start_date, end_date)
    source_key = _normalize_accumulated_token(source)
    records = _collect_time_records(
        db,
        _accumulated_catalog_request(start_date=start, end_date=end),
        current_user,
    )
    record = next(
        (
            item for item in records
            if _normalize_accumulated_token(item.get("source_key")) == source_key
            and str(item.get("entry_id") or "") == str(entry_id)
        ),
        None,
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Entry not found")

    entry_date = _record_date(record) or start
    hours = _round_hours(record.get("hours"))
    amount = round(hours * _round_hours(record.get("hourly_rate")), 2)
    row = _accumulated_entry_rows([record])[0]
    activity = [
        {
            "label": "Recorded",
            "description": f"{row['source']} captured for {row['user_name']}",
            "at": entry_date,
            "status": "complete",
        },
        {
            "label": str(row["approval_status"]).title(),
            "description": "Approval status from the source record",
            "at": entry_date,
            "status": row["approval_status"],
        },
    ]

    return AccumulatedDetailResponse(
        type="entry",
        header={
            "id": row["entry_id"],
            "title": f"{row['task_name']} - {row['user_name']}",
            "subtitle": f"{row['project_name']} on {entry_date.isoformat()}",
            "status": row["approval_status"],
            "period": {"start_date": start, "end_date": end},
            "meta": {
                "source": row["source"],
                "source_key": row["source_key"],
                "timesheet_id": row.get("timesheet_id"),
            },
        },
        kpis=[
            AccumulatedDetailKpi(label="Hours", value=hours, kind="hours", tone="default"),
            AccumulatedDetailKpi(label="Billable", value="Yes" if row["billable"] else "No", kind="text", tone="success" if row["billable"] else "warning"),
            AccumulatedDetailKpi(label="Hourly Rate", value=_round_hours(record.get("hourly_rate")), kind="currency", tone="default"),
            AccumulatedDetailKpi(label="Amount", value=amount, kind="currency", tone="default"),
        ],
        charts={},
        tables={
            "entry_information": row,
            "activity_log": activity,
        },
        related={
            "project_id": row["project_id"],
            "project_name": row["project_name"],
            "project_url": f"/reports/accumulated/project/{row['project_id']}",
            "user_id": row["user_id"],
            "user_name": row["user_name"],
            "user_url": f"/reports/accumulated/user/{row['user_id']}" if row["user_id"] else "",
            "task_id": row["task_id"],
            "task_url": f"/tasks?task={row['task_id']}" if row["task_id"] else "",
            "notes": row["notes"],
        },
    )


@router.post("/accumulated/search", response_model=AccumulatedReportResponse)
def search_accumulated_report(
    request: AccumulatedReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    report_data = _build_accumulated_report(request, db, current_user)
    _log_report_activity(db, "view", current_user, {"report_id": "accumulated"})
    db.commit()
    return report_data


@router.post("/accumulated/results", response_model=AccumulatedResultsResponse)
def search_accumulated_results(
    request: AccumulatedResultsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return _build_accumulated_results(request, db, current_user)


@router.get("/accumulated/project/{project_id}", response_model=AccumulatedDetailResponse)
def get_accumulated_project_detail(
    project_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return _build_accumulated_project_detail(project_id, start_date, end_date, db, current_user)


@router.get("/accumulated/user/{user_id}", response_model=AccumulatedDetailResponse)
def get_accumulated_user_detail(
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return _build_accumulated_user_detail(user_id, start_date, end_date, db, current_user)


@router.get("/accumulated/entry/{source}/{entry_id}", response_model=AccumulatedDetailResponse)
def get_accumulated_entry_detail(
    source: str,
    entry_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return _build_accumulated_entry_detail(source, entry_id, start_date, end_date, db, current_user)


def _accumulated_export_tables(report: AccumulatedReportResponse) -> tuple[list[str], list[list[object]], list[str], list[list[object]]]:
    company_headers = [
        "#",
        "Project Name",
        "Total Hours",
        "Billable Hours",
        "Utilization %",
        "Users",
    ]
    company_rows = [
        [
            row.rank,
            row.project_name,
            row.total_hours,
            row.billable_hours,
            row.utilization_percent,
            row.users,
        ]
        for row in report.company.summary_rows
    ]
    employee_headers = [
        "#",
        "User Name",
        "Total Hours",
        "Billable Hours",
        "Utilization %",
        "Projects",
    ]
    employee_rows = [
        [
            row.rank,
            row.user_name,
            row.total_hours,
            row.billable_hours,
            row.utilization_percent,
            row.projects,
        ]
        for row in report.employee.summary_rows
    ]
    return company_headers, company_rows, employee_headers, employee_rows


@router.post("/accumulated/export")
def export_accumulated_report(
    request: AccumulatedReportRequest,
    format: str = Query("xlsx", pattern="^(csv|xlsx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _log_report_activity(db, "export", current_user, {"report_id": "accumulated", "format": format})
    db.commit()
    report = _build_accumulated_report(request, db, current_user)
    company_headers, company_rows, employee_headers, employee_rows = _accumulated_export_tables(report)
    filename_prefix = f"accumulated-report-{request.start_date.isoformat()}-to-{request.end_date.isoformat()}"

    if format == "csv":
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["Accumulated Company Report"])
        writer.writerow(company_headers)
        writer.writerows(company_rows)
        writer.writerow([])
        writer.writerow(["Accumulated Employee Report"])
        writer.writerow(employee_headers)
        writer.writerows(employee_rows)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.csv"},
        )

    if format == "xlsx":
        if not _has_openpyxl:
            raise HTTPException(status_code=501, detail="openpyxl is not installed")
        wb = openpyxl.Workbook()
        company_ws = wb.active
        company_ws.title = "Company Summary"
        company_ws.append(company_headers)
        for row in company_rows:
            company_ws.append(row)
        employee_ws = wb.create_sheet("Employee Summary")
        employee_ws.append(employee_headers)
        for row in employee_rows:
            employee_ws.append(row)
        for ws in [company_ws, employee_ws]:
            for column_cells in ws.columns:
                max_len = max(len(str(cell.value or "")) for cell in column_cells)
                ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 12), 36)
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}.xlsx"},
        )

    if not _has_reportlab:
        raise HTTPException(status_code=501, detail="reportlab is not installed")

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()

    def export_table(headers: list[str], rows: list[list[object]]) -> Table:
        table_data = [headers] + (rows if rows else [["No data"] + [""] * (len(headers) - 1)])
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        return table

    elements = [
        Paragraph("Accumulated Reports", styles["Title"]),
        Paragraph(f"{request.start_date.isoformat()} to {request.end_date.isoformat()}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Company Report", styles["Heading2"]),
        export_table(company_headers, company_rows),
        Spacer(1, 16),
        Paragraph("Employee Report", styles["Heading2"]),
        export_table(employee_headers, employee_rows),
    ]
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename_prefix}.pdf"},
    )


@router.get("/task-aging-report")
def get_task_aging_report_compat(
    project_id: Optional[str] = None,
    min_age_days: int = 0,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Compat endpoint – returns task aging in ReportResult format (array in 'data' field)."""
    report = get_task_aging_report(project_id=project_id, min_age_days=min_age_days, status=status, db=db, current_user=current_user)
    from datetime import datetime as _dt
    data = [item.dict() for item in report.items]
    return {
        "report_type": "task_aging",
        "generated_at": _dt.utcnow().isoformat(),
        "filters_applied": {"project_id": project_id, "min_age_days": min_age_days, "status": status},
        "summary": {
            "total_tasks": report.total_tasks,
            "avg_age_days": report.avg_age_days,
            "overdue_count": report.overdue_count,
        },
        "data": data,
    }


@router.get("/completion-trends", response_model=CompletionTrendReport)
def get_completion_trends(
    period: str = Query("30d", description="Period: 7d, 30d, 90d, 1y"),
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get task creation vs completion trends."""
    now = datetime.utcnow()
    
    period_days = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}.get(period, 30)
    start_date = now - timedelta(days=period_days)
    
    # Get all tasks in period
    query = _visible_task_query(db, current_user)
    if project_id:
        query = query.filter(Task.project_id == project_id)
    
    tasks = query.filter(
        or_(Task.created_at >= start_date, Task.completed_at >= start_date)
    ).all()
    
    # Group by date
    daily_data = {}
    for i in range(period_days + 1):
        day = (start_date + timedelta(days=i)).date()
        daily_data[str(day)] = {"created": 0, "completed": 0}
    
    for task in tasks:
        created_date = str(task.created_at.date())
        if created_date in daily_data:
            daily_data[created_date]["created"] += 1
        
        if task.completed_at:
            completed_date = str(task.completed_at.date())
            if completed_date in daily_data:
                daily_data[completed_date]["completed"] += 1
    
    # Build trend items
    items = []
    cumulative = 0
    total_created = 0
    total_completed = 0
    
    for date_str in sorted(daily_data.keys()):
        data = daily_data[date_str]
        net = data["created"] - data["completed"]
        cumulative += net
        total_created += data["created"]
        total_completed += data["completed"]
        
        items.append(CompletionTrendItem(
            date=date_str,
            created=data["created"],
            completed=data["completed"],
            net_change=net,
            cumulative_open=cumulative
        ))
    
    completion_rate = (total_completed / total_created * 100) if total_created > 0 else 0
    
    return CompletionTrendReport(
        period=period,
        items=items,
        total_created=total_created,
        total_completed=total_completed,
        completion_rate=round(completion_rate, 1)
    )


@router.get("/team-velocity", response_model=TeamVelocityReport)
def get_team_velocity(
    weeks: int = Query(4, description="Number of weeks to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get team velocity report with throughput and cycle time."""
    now = datetime.utcnow()
    start_date = now - timedelta(weeks=weeks)
    
    teams = db.query(Team).filter(Team.organization_id == current_user.organization_id, Team.is_active == True).all()
    
    team_items = []
    for team in teams:
        # Get completed tasks for this team's members
        # (assuming task.assignee is a team member)
        member_ids = [
            row[0]
            for row in db.query(TeamMember.user_id)
            .filter(TeamMember.team_id == team.id, TeamMember.is_active == True)
            .all()
        ]
        completed_query = _visible_task_query(db, current_user).filter(
            _completed_status_filter(),
            Task.completed_at >= start_date,
            Task.completed_at <= now,
        )
        if member_ids:
            completed_query = completed_query.filter(Task.assigned_to.in_(member_ids))
        else:
            completed_query = completed_query.filter(Task.assigned_to.is_(None))
        completed_tasks = completed_query.all()
        
        # Filter by team members (simplified - would need team membership)
        tasks_count = len(completed_tasks)
        
        # Calculate average cycle time
        total_cycle_time = 0
        for task in completed_tasks:
            if task.completed_at and task.created_at:
                cycle_time = (task.completed_at - task.created_at).days
                total_cycle_time += cycle_time
        
        avg_cycle_time = (total_cycle_time / tasks_count) if tasks_count > 0 else 0
        throughput = tasks_count / weeks if weeks > 0 else 0
        
        team_items.append(TeamVelocityItem(
            team_id=str(team.id),
            team_name=team.name,
            tasks_completed=tasks_count,
            story_points=0,  # Would need story points field
            avg_cycle_time_days=round(avg_cycle_time, 1),
            throughput_per_week=round(throughput, 1)
        ))
    
    return TeamVelocityReport(
        period_start=start_date.date(),
        period_end=now.date(),
        teams=team_items
    )


# ==================== Project Variance Reports ====================

@router.get("/project/{project_id}/variance")
async def get_project_variance_report(
    project_id: str,
    include_tasks: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Get project variance report comparing planned vs actual.
    Includes hours, budget, and timeline variance analysis.
    """
    from app.services.report_service import ReportService
    from app.models import Project as _Project

    # Verify the caller has access to this project (org admin or member /
    # manager). Without this check, anyone authenticated could pull variance
    # data for any project in any org by guessing the id.
    project = (
        db.query(_Project)
        .filter(_Project.id == project_id, _Project.is_deleted == 0)
        .first()
    )
    if project is None or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Project not found")
    if not has_project_access(db, project, current_user):
        raise HTTPException(status_code=403, detail="You do not have access to this project")

    service = ReportService(db)
    result = service.get_project_variance_report(project_id, include_tasks=include_tasks)
    
    if 'error' in result:
        raise HTTPException(status_code=404, detail=result['error'])
    
    return result


@router.get("/team/{team_id}/performance")
async def get_team_performance_report(
    team_id: str,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Get team performance report.
    Shows task completion, hours logged, and member statistics.
    """
    from app.services.report_service import ReportService
    from app.models import Team as _Team

    # Verify the team belongs to the caller's organization. Managers see any
    # team in their org; non-managers only see their own teams.
    team = (
        db.query(_Team)
        .filter(_Team.id == team_id, _Team.organization_id == current_user.organization_id)
        .first()
    )
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    if not is_manager(current_user):
        raise HTTPException(
            status_code=403,
            detail="Only managers / admins can view team performance reports",
        )

    service = ReportService(db)
    result = service.get_team_performance_report(
        team_id,
        start_date=start_date,
        end_date=end_date
    )
    
    if 'error' in result:
        raise HTTPException(status_code=404, detail=result['error'])
    
    return result


# ==================== Scheduled Reports ====================

class ScheduleReportRequest(BaseModel):
    report_type: str  # project_variance, team_performance, etc.
    frequency: str  # daily, weekly, monthly
    params: Optional[dict] = None
    day_of_week: Optional[int] = None
    day_of_month: Optional[int] = None
    hour: int = 9
    minute: int = 0


SCHEDULED_REPORT_TYPES = {"task_aging", "completion_trends", "team_velocity", "workload"}


@router.post("/schedule")
async def schedule_report(
    request: ScheduleReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Schedule a recurring report."""
    if not is_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager or admin access required")
    if request.report_type not in SCHEDULED_REPORT_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported scheduled report type")
    if request.frequency not in {"daily", "weekly", "monthly"}:
        raise HTTPException(status_code=400, detail="Unsupported schedule frequency")
    if not 0 <= request.hour <= 23 or not 0 <= request.minute <= 59:
        raise HTTPException(status_code=400, detail="Invalid schedule time")
    if request.frequency == "weekly" and request.day_of_week is not None and not 0 <= request.day_of_week <= 6:
        raise HTTPException(status_code=400, detail="day_of_week must be between 0 and 6")
    if request.frequency == "monthly" and request.day_of_month is not None and not 1 <= request.day_of_month <= 31:
        raise HTTPException(status_code=400, detail="day_of_month must be between 1 and 31")
    from app.services.scheduler_service import scheduler_service
    import uuid
    
    report_id = str(uuid.uuid4())
    
    result = scheduler_service.schedule_report(
        report_id=report_id,
        report_type=request.report_type,
        user_id=str(current_user.id),
        frequency=request.frequency,
        day_of_week=request.day_of_week,
        day_of_month=request.day_of_month,
        hour=request.hour,
        minute=request.minute,
        params=request.params,
    )
    
    if result:
        _log_report_activity(
            db,
            "schedule",
            current_user,
            {
                "report_id": report_id,
                "report_type": request.report_type,
                "frequency": request.frequency,
            },
        )
        db.commit()
        return {
            "success": True,
            "report_id": report_id,
            "message": f"Report scheduled to run {request.frequency}"
        }
    else:
        raise HTTPException(status_code=500, detail="Failed to schedule report")


@router.get("/scheduled")
async def list_scheduled_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List scheduled reports for current user."""
    if not is_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager or admin access required")
    from app.services.scheduler_service import scheduler_service
    
    jobs = scheduler_service.list_jobs()
    
    # Filter to only show report jobs for this user
    user_reports = []
    
    for job in jobs:
        if not job['id'].startswith('report_'):
            continue
            
        args_str = str(job.get('args', []))
        # Ensure the job belongs to this user or contains their ID
        if str(current_user.id) not in args_str and job.get('user_id') != str(current_user.id):
            continue
            
        # Clean the ID so the frontend can use it directly without double prefixing
        clean_id = job['id'].replace('report_', '', 1)
        
        user_reports.append({
            'id': clean_id,
            'name': job.get('name', 'Scheduled Report'),
            'report_type': job.get('report_type', 'unknown'),
            'frequency': job.get('frequency', 'unknown'),
            'hour': job.get('hour'),
            'minute': job.get('minute'),
            'next_run': job.get('next_run'),
            'status': 'active'
        })
    
    return {"reports": user_reports}


@router.delete("/scheduled/{report_id}")
async def cancel_scheduled_report(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Cancel a scheduled report."""
    if not is_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager or admin access required")
    from app.services.scheduler_service import scheduler_service
    
    job_id = f"report_{report_id}"
    result = scheduler_service.remove_job(job_id)
    
    if result:
        _log_report_activity(db, "delete", current_user, {"report_id": report_id})
        db.commit()
        return {"success": True, "message": "Report cancelled"}
    else:
        raise HTTPException(status_code=404, detail="Report not found")


@router.post("/scheduled/{report_id}/run")
async def run_scheduled_report_now(
    report_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Run a scheduled report immediately without disrupting its schedule."""
    if not is_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager or admin access required")
    from app.services.scheduler_service import scheduler_service
    
    job_id = f"report_{report_id}"
    job_info = scheduler_service.get_job_info(job_id)
    
    if not job_info:
        raise HTTPException(status_code=404, detail="Report not found")
        
    report_type = job_info.get('report_type')
    if not report_type:
        args = job_info.get('args', [])
        report_type = args[1] if len(args) > 1 else 'unknown'
        
    # Run it in background task so UI doesn't hang
    background_tasks.add_task(
        scheduler_service._generate_and_send_report,
        report_id=report_id,
        report_type=report_type,
        user_id=str(current_user.id),
        params=job_info.get('params') or {},
    )
    _log_report_activity(db, "run", current_user, {"report_id": report_id, "report_type": report_type})
    db.commit()
    
    return {"success": True, "message": "Report is generating and will be emailed shortly"}


# ─── Report Export (CSV / Excel) ──────────────────────────────────────────────

@router.get("/export/{report_type}")
def export_report(
    report_type: str,
    format: str = Query("csv", enum=["csv", "xlsx"]),
    project_id: Optional[str] = None,
    team_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Export a report as CSV or Excel file."""
    # Build rows based on report type
    rows = []
    headers = []

    if report_type == "task-aging":
        headers = ["ID", "Title", "Status", "Priority", "Age (days)", "Due Date", "Assignee", "Project"]
        query = _visible_task_query(db, current_user).options(
            joinedload(Task.assignee),
            joinedload(Task.project),
            joinedload(Task.task_status_ref),
        )
        if project_id:
            query = query.filter(Task.project_id == project_id)
        tasks = query.all()
        now = datetime.utcnow()
        for t in tasks:
            age = (now - t.created_at).days if t.created_at else 0
            title = getattr(t, "title", None) or t.name
            rows.append([
                t.id, title,
                _task_status_label(t), t.priority, age,
                str(t.due_date) if t.due_date else "",
                (t.assignee.full_name or t.assignee.name) if t.assignee else "",
                t.project.name if t.project else "",
            ])

    elif report_type == "task-completion":
        headers = ["Date", "Created", "Completed", "Net Change"]
        today = datetime.utcnow().date()
        for i in range(30):
            from datetime import timedelta
            d = today - timedelta(days=29 - i)
            created = _visible_task_query(db, current_user).filter(func.date(Task.created_at) == d).count()
            completed = _visible_task_query(db, current_user).filter(
                func.date(Task.completed_at) == d
            ).count() if hasattr(Task, "completed_at") else 0
            rows.append([str(d), created, completed, completed - created])

    elif report_type == "workload":
        headers = ["User", "Active Tasks", "Completed Tasks", "Overdue Tasks"]
        users = db.query(User).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0).all()
        for u in users:
            active = _visible_task_query(db, current_user).filter(
                Task.assigned_to == u.id,
                _open_status_filter(),
            ).count()
            completed = _visible_task_query(db, current_user).filter(
                Task.assigned_to == u.id,
                _completed_status_filter(),
            ).count()
            overdue = _visible_task_query(db, current_user).filter(
                Task.assigned_to == u.id,
                Task.due_date < datetime.utcnow(),
                _open_status_filter(),
            ).count()
            rows.append([u.full_name or u.name, active, completed, overdue])
    else:
        raise HTTPException(status_code=400, detail="Unknown report type")

    if format == "csv":
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={report_type}-report.csv"}
        )
    else:
        # Excel via openpyxl
        if not _has_openpyxl:
            raise HTTPException(status_code=501, detail="openpyxl not installed; use CSV format")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = report_type.replace("-", "_")
        ws.append(headers)
        for row in rows:
            ws.append(row)
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={report_type}-report.xlsx"}
        )


# ─── Analytics Summary Dashboard ─────────────────────────────────────────────

@router.get("/analytics-summary")
def get_analytics_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get consolidated analytics summary for the reports dashboard."""
    from datetime import timedelta
    now = datetime.utcnow()
    today = now.date()
    thirty_days_ago = now - timedelta(days=30)

    # ── Task KPIs ──
    total_tasks = _visible_task_query(db, current_user).count()
    completed_tasks = _visible_task_query(db, current_user).filter(_completed_status_filter()).count()
    overdue_tasks = _visible_task_query(db, current_user).filter(
        Task.due_date < now,
        _open_status_filter(),
    ).count()

    # ── Active projects ──
    active_projects = _visible_project_query(db, current_user).filter(Project.status == 1).count()

    # ── Hours logged (last 30 days) ──
    time_records = _collect_time_records(
        db,
        CatalogReportRequest(start_date=thirty_days_ago.date(), end_date=today),
        current_user,
    )
    total_hours_logged = round_hours(sum(float(record.get("hours") or 0.0) for record in time_records))

    # ── Completion rate ──
    completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0.0

    # ── Average task age (open tasks) ──
    open_tasks = _visible_task_query(db, current_user).filter(_open_status_filter()).all()
    avg_age = 0.0
    if open_tasks:
        total_age = sum((now - t.created_at).days for t in open_tasks if t.created_at)
        avg_age = round(total_age / len(open_tasks), 1)

    # ── Tasks by status ──
    all_tasks_q = (
        _visible_task_query(db, current_user)
        .with_entities(TaskStatusBoard.slug, TaskStatusBoard.name, func.count(Task.id))
        .group_by(TaskStatusBoard.slug, TaskStatusBoard.name)
        .all()
    )
    tasks_by_status = {(slug or name or "unassigned"): count for slug, name, count in all_tasks_q}

    # ── Tasks by priority ──
    prio_q = _visible_task_query(db, current_user).with_entities(Task.priority, func.count(Task.id)).group_by(Task.priority).all()
    tasks_by_priority = {row[0]: row[1] for row in prio_q}

    # ── 30-day completion trend ──
    tasks_in_period = _visible_task_query(db, current_user).filter(
        or_(Task.created_at >= thirty_days_ago, Task.completed_at >= thirty_days_ago)
    ).all()
    daily = {}
    for i in range(30):
        day = (thirty_days_ago + timedelta(days=i)).date()
        daily[str(day)] = {"date": str(day), "created": 0, "completed": 0}
    for t in tasks_in_period:
        d = str(t.created_at.date())
        if d in daily:
            daily[d]["created"] += 1
        if t.completed_at:
            cd = str(t.completed_at.date())
            if cd in daily:
                daily[cd]["completed"] += 1
    completion_trend = list(daily.values())

    # ── Project summary ──
    projects = _visible_project_query(db, current_user).filter(Project.status == 1).limit(20).all()
    project_summary = []
    for p in projects:
        task_count = _visible_task_query(db, current_user).filter(Task.project_id == p.id).count()
        overdue_count = _visible_task_query(db, current_user).filter(
            Task.project_id == p.id,
            Task.due_date < now,
            _open_status_filter(),
        ).count()
        project_summary.append({
            "id": str(p.id),
            "name": p.name,
            "status": p.status if hasattr(p, "status") else "active",
            "progress": p.progress_percentage if hasattr(p, "progress_percentage") else 0,
            "task_count": task_count,
            "overdue_count": overdue_count,
        })

    # ── Top overdue tasks ──
    overdue_items = _visible_task_query(db, current_user).options(
        joinedload(Task.assignee),
        joinedload(Task.project),
    ).filter(
        Task.due_date < now,
        _open_status_filter(),
    ).order_by(Task.due_date.asc()).limit(10).all()
    top_overdue = []
    for t in overdue_items:
        top_overdue.append({
            "id": str(t.id),
            "name": t.name,
            "priority": t.priority,
            "overdue_days": (today - t.due_date).days if t.due_date else 0,
            "project_name": t.project.name if t.project else None,
            "assignee_name": (t.assignee.full_name or t.assignee.name) if t.assignee else None,
        })

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "overdue_tasks": overdue_tasks,
        "active_projects": active_projects,
        "total_hours_logged": total_hours_logged,
        "avg_task_age_days": avg_age,
        "completion_rate": completion_rate,
        "tasks_by_status": tasks_by_status,
        "tasks_by_priority": tasks_by_priority,
        "completion_trend": completion_trend,
        "project_summary": project_summary,
        "top_overdue_tasks": top_overdue,
    }


def _unregistered_workload_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get per-user workload distribution."""
    now = datetime.utcnow()
    from app.models import TimeEntry
    from datetime import timedelta
    thirty_ago = now - timedelta(days=30)

    users = db.query(User).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0).all()
    result = []
    for u in users:
        active = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            _open_status_filter(),
        ).count()
        completed = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            _completed_status_filter(),
        ).count()
        overdue = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            Task.due_date < now,
            _open_status_filter(),
        ).count()
        try:
            hours = db.query(func.sum(TimeEntry.hours)).filter(
                TimeEntry.user_id == u.id,
                TimeEntry.day >= thirty_ago.date()
            ).scalar() or 0
        except Exception:
            hours = 0
        if active > 0 or completed > 0:
            result.append({
                "user_id": str(u.id),
                "name": u.full_name or u.name,
                "active_tasks": active,
                "completed_tasks": completed,
                "overdue_tasks": overdue,
                "hours_logged_30d": round(float(hours), 1),
            })
    result.sort(key=lambda x: x["active_tasks"], reverse=True)
    return {"users": result[:20]}


# ─── Burn-Down / Burn-Up Charts ───────────────────────────────────────────────

@router.get("/burn-down")
def get_burn_down_chart(
    project_id: str,
    sprint_start: Optional[date] = None,
    sprint_end: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Burn-down chart: ideal remaining vs actual remaining tasks per day."""
    now = datetime.utcnow().date()
    start = sprint_start or (now - timedelta(days=14))
    end = sprint_end or (now + timedelta(days=14))
    total_tasks = _visible_task_query(db, current_user).filter(Task.project_id == project_id).count()
    if total_tasks == 0:
        return {"project_id": project_id, "total_tasks": 0, "data": []}
    sprint_days = max((end - start).days, 1)
    data = []
    current = start
    while current <= end:
        completed_by_date = _visible_task_query(db, current_user).filter(
            and_(
                Task.project_id == project_id,
                _completed_status_filter(),
                Task.completed_at <= datetime.combine(current, datetime.min.time()),
            )
        ).count()
        day_index = (current - start).days
        ideal = max(0, total_tasks - round(total_tasks * day_index / sprint_days))
        actual = total_tasks - completed_by_date
        data.append({"date": current.isoformat(), "ideal_remaining": ideal, "actual_remaining": actual})
        current += timedelta(days=1)
    return {"project_id": project_id, "total_tasks": total_tasks,
            "sprint_start": start.isoformat(), "sprint_end": end.isoformat(), "data": data}


def _unregistered_burn_up_chart(
    project_id: str,
    sprint_start: Optional[date] = None,
    sprint_end: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Burn-up chart: completed vs total scope per day."""
    now = datetime.utcnow().date()
    start = sprint_start or (now - timedelta(days=14))
    end = sprint_end or (now + timedelta(days=14))
    total_tasks = _visible_task_query(db, current_user).filter(Task.project_id == project_id).count()
    data = []
    current = start
    while current <= end:
        completed_by_date = _visible_task_query(db, current_user).filter(
            and_(
                Task.project_id == project_id,
                _completed_status_filter(),
                Task.completed_at <= datetime.combine(current, datetime.min.time()),
            )
        ).count()
        data.append({"date": current.isoformat(), "total_scope": total_tasks, "completed": completed_by_date})
        current += timedelta(days=1)
    return {"project_id": project_id, "total_tasks": total_tasks,
            "sprint_start": start.isoformat(), "sprint_end": end.isoformat(), "data": data}


# ─── PDF Export ───────────────────────────────────────────────────────────────

def _unregistered_export_report_pdf(
    report_type: str,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Export any report as PDF (requires reportlab). Falls back to CSV."""
    if report_type not in PDF_REPORT_TYPES:
        raise HTTPException(status_code=400, detail="Unknown report type")
    if not _has_reportlab:
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(["report_type", "project_id", "note"])
        writer.writerow([report_type, project_id or "", "Install reportlab for PDF support: pip install reportlab"])
        buf.seek(0)
        return StreamingResponse(iter([buf.read()]), media_type="text/csv",
                                 headers={"Content-Disposition": f"attachment; filename={report_type}.csv"})

    rows: list = []
    headers: list = []
    if report_type == "task_aging":
        query = _visible_task_query(db, current_user).options(joinedload(Task.task_status_ref)).filter(_open_status_filter())
        if project_id:
            query = query.filter(Task.project_id == project_id)
        tasks = query.limit(200).all()
        headers = ["Task", "Status", "Priority", "Age (days)", "Due Date"]
        for t in tasks:
            age = (datetime.utcnow() - t.created_at).days if t.created_at else 0
            rows.append([t.name or "", str(_task_status_label(t)), str(t.priority or ""),
                         str(age), str(_as_date(t.due_date) or "")])
    else:
        headers = ["Note"]
        rows = [[f"PDF export for '{report_type}' — no template configured yet."]]

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"{report_type.replace('_', ' ').title()} Report", styles["Title"]),
        Spacer(1, 12),
    ]
    table_data = [headers] + (rows if rows else [["No data"]])
    tbl = Table(table_data)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(tbl)
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f"attachment; filename={report_type}-report.pdf"})

# ─── Report Catalog (Dynamic Reports) ─────────────────────────────────────────

def _unregistered_get_catalog_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get the list of all available reports in the catalog."""
    return {"modules": get_catalog()}

def _unregistered_search_catalog(
    report_id: str,
    request: CatalogReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Run a specific report from the catalog."""
    report_data = build_catalog_report(report_id, request, db, current_user)
    _log_report_activity(db, "view", current_user, {"report_id": report_id})
    db.commit()
    return report_data

def _unregistered_export_catalog(
    report_id: str,
    request: CatalogReportRequest,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export a catalog report to CSV, Excel, or PDF."""
    report_data = build_catalog_report(report_id, request, db, current_user)
    _log_report_activity(db, "export", current_user, {"report_id": report_id, "format": format})
    db.commit()
    headers, rows = report_export_table(report_data)
    safe_report_id = report_data.get("report_id") or report_id
    safe_title = report_data.get("title") or f"{report_id} report"
    return _stream_table_export(
        filename_prefix=f"{safe_report_id}-report",
        headers=headers,
        rows=rows,
        format=format,
        title=safe_title,
    )


# ─── Employee Report (New Module) ─────────────────────────────────────────────

@router.get("/workload-distribution")
def get_workload_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get per-user workload distribution."""
    now = datetime.utcnow()
    thirty_ago = now - timedelta(days=30)

    records = _collect_time_records(
        db,
        CatalogReportRequest(start_date=thirty_ago.date(), end_date=now.date()),
        current_user,
    )
    hours_by_user: dict[int, float] = {}
    for record in records:
        user_id = record.get("user_id")
        if user_id is not None:
            hours_by_user[int(user_id)] = hours_by_user.get(int(user_id), 0.0) + float(record.get("hours") or 0.0)

    users = db.query(User).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0).all()
    result = []
    for u in users:
        active = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            _open_status_filter(),
        ).count()
        completed = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            _completed_status_filter(),
        ).count()
        overdue = _visible_task_query(db, current_user).filter(
            Task.assigned_to == u.id,
            Task.due_date < now,
            _open_status_filter(),
        ).count()
        hours = hours_by_user.get(int(u.id), 0.0)
        if active > 0 or completed > 0:
            result.append({
                "user_id": str(u.id),
                "name": u.full_name or u.name,
                "active_tasks": active,
                "completed_tasks": completed,
                "overdue_tasks": overdue,
                "hours_logged_30d": round(float(hours), 1),
            })
    result.sort(key=lambda x: x["active_tasks"], reverse=True)
    return {"users": result[:20]}

@router.get("/burn-up")
def get_burn_up_chart(
    project_id: str,
    sprint_start: Optional[date] = None,
    sprint_end: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Burn-up chart: completed vs total scope per day."""
    now = datetime.utcnow().date()
    start = sprint_start or (now - timedelta(days=14))
    end = sprint_end or (now + timedelta(days=14))
    total_tasks = _visible_task_query(db, current_user).filter(Task.project_id == project_id).count()
    data = []
    current = start
    while current <= end:
        completed_by_date = _visible_task_query(db, current_user).filter(
            and_(
                Task.project_id == project_id,
                _completed_status_filter(),
                Task.completed_at <= datetime.combine(current, datetime.min.time()),
            )
        ).count()
        data.append({"date": current.isoformat(), "total_scope": total_tasks, "completed": completed_by_date})
        current += timedelta(days=1)
    return {"project_id": project_id, "total_tasks": total_tasks,
            "sprint_start": start.isoformat(), "sprint_end": end.isoformat(), "data": data}


# ─── PDF Export ───────────────────────────────────────────────────────────────

@router.get("/export-pdf")
def export_report_pdf(
    report_type: str,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Export any report as PDF (requires reportlab). Falls back to CSV."""
    if report_type not in PDF_REPORT_TYPES:
        raise HTTPException(status_code=400, detail="Unknown report type")
    if not _has_reportlab:
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(["report_type", "project_id", "note"])
        writer.writerow([report_type, project_id or "", "Install reportlab for PDF support: pip install reportlab"])
        buf.seek(0)
        return StreamingResponse(iter([buf.read()]), media_type="text/csv",
                                 headers={"Content-Disposition": f"attachment; filename={report_type}.csv"})

    rows: list = []
    headers: list = []
    if report_type == "task_aging":
        query = _visible_task_query(db, current_user).options(joinedload(Task.task_status_ref)).filter(_open_status_filter())
        if project_id:
            query = query.filter(Task.project_id == project_id)
        tasks = query.limit(200).all()
        headers = ["Task", "Status", "Priority", "Age (days)", "Due Date"]
        for t in tasks:
            age = (datetime.utcnow() - t.created_at).days if t.created_at else 0
            rows.append([t.name or "", str(_task_status_label(t)), str(t.priority or ""),
                         str(age), str(_as_date(t.due_date) or "")])
    else:
        headers = ["Note"]
        rows = [[f"PDF export for '{report_type}' — no template configured yet."]]

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"{report_type.replace('_', ' ').title()} Report", styles["Title"]),
        Spacer(1, 12),
    ]
    table_data = [headers] + (rows if rows else [["No data"]])
    tbl = Table(table_data)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(tbl)
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f"attachment; filename={report_type}-report.pdf"})

# ─── Report Catalog (Dynamic Reports) ─────────────────────────────────────────

@router.get("/catalog")
def get_catalog_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get the list of all available reports in the catalog."""
    return {"modules": get_catalog()}

@router.post("/catalog/{report_id}/search")
def search_catalog(
    report_id: str,
    request: CatalogReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Run a specific report from the catalog."""
    report_data = build_catalog_report(report_id, request, db, current_user)
    _log_report_activity(db, "view", current_user, {"report_id": report_id})
    db.commit()
    return report_data

@router.post("/catalog/{report_id}/export")
def export_catalog(
    report_id: str,
    request: CatalogReportRequest,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export a catalog report to CSV, Excel, or PDF."""
    report_data = build_catalog_report(report_id, request, db, current_user)
    _log_report_activity(db, "export", current_user, {"report_id": report_id, "format": format})
    db.commit()
    headers, rows = report_export_table(report_data)
    safe_report_id = report_data.get("report_id") or report_id
    safe_title = report_data.get("title") or f"{report_id} report"
    return _stream_table_export(
        filename_prefix=f"{safe_report_id}-report",
        headers=headers,
        rows=rows,
        format=format,
        title=safe_title,
    )


# ─── Employee Report (New Module) ─────────────────────────────────────────────

class EmployeeReportUserHours(BaseModel):
    user_id: int
    user_name: str
    hours: float
    billable_hours: float
    non_billable_hours: float


class EmployeeReportTask(BaseModel):
    task_id: Optional[int] = None
    task_name: str
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    user_names: List[str]
    epic_id: Optional[str] = None
    epic_name: Optional[str] = None
    user_hours: List[EmployeeReportUserHours] = Field(default_factory=list)


class EmployeeReportSprint(BaseModel):
    sprint_id: Optional[int] = None
    sprint_name: str
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    tasks: List[EmployeeReportTask]


class EmployeeReportMilestone(BaseModel):
    milestone_id: Optional[int] = None
    milestone_name: str
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    sprints: List[EmployeeReportSprint]


class EmployeeReportProject(BaseModel):
    project_id: int
    project_name: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    total_hours: float
    billable_hours: float
    non_billable_hours: float
    total_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0
    status: str = "On Track"
    milestones: List[EmployeeReportMilestone]


class EmployeeReportResponse(BaseModel):
    projects: List[EmployeeReportProject]


class EmployeeReportRequest(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    user_ids: List[int] = Field(default_factory=list)
    project_ids: List[int] = Field(default_factory=list)


@router.post("/employee-report/search", response_model=EmployeeReportResponse)
def search_employee_report(
    request: EmployeeReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    org_id = current_user.organization_id
    project_query = db.query(Project).filter(
        Project.organization_id == org_id,
        Project.is_deleted == 0
    )
    if request.project_ids:
        project_query = project_query.filter(Project.id.in_(request.project_ids))
    
    projects = project_query.order_by(Project.name.asc()).all()

    # Fetch all active organization users beforehand
    all_users = db.query(User).filter(
        User.organization_id == org_id,
        User.is_deleted == 0
    ).all()
    user_map = {u.id: u for u in all_users}

    if request.user_ids:
        target_user_ids = [uid for uid in request.user_ids if uid in user_map]
    else:
        target_user_ids = list(user_map.keys())

    response_projects = []

    for project in projects:
        # Determine the date range
        start_limit = request.start_date or project.start_date or date(1970, 1, 1)
        end_limit = request.end_date or project.end_date or date.today()

        # If dates are out of order, swap them
        if start_limit > end_limit:
            start_limit, end_limit = end_limit, start_limit

        start_dt = datetime.combine(start_limit, time.min)
        end_dt = datetime.combine(end_limit + timedelta(days=1), time.min)

        # Pre-fetch tasks, milestones, sprints, epics
        tasks = (
            db.query(Task)
            .outerjoin(Milestone, Task.milestone_id == Milestone.id)
            .outerjoin(Sprint, Task.sprint_id == Sprint.id)
            .options(
                joinedload(Task.milestone),
                joinedload(Task.sprint),
                joinedload(Task.assignee),
                joinedload(Task.task_status_ref)
            )
            .filter(Task.project_id == project.id, Task.is_deleted == 0)
            .all()
        )
        task_map = {t.id: t for t in tasks}

        # Calculate task statistics and status
        now_date = datetime.utcnow().date()
        total_tasks = len(tasks)
        completed_tasks = 0
        overdue_tasks = 0

        for t in tasks:
            is_completed = False
            if t.completed_at is not None:
                is_completed = True
            else:
                status_slug = getattr(t.task_status_ref, "slug", "") or getattr(t.task_status_ref, "name", "")
                if status_slug and status_slug.lower() in COMPLETED_STATUS_SLUGS:
                    is_completed = True
            
            if is_completed:
                completed_tasks += 1
            else:
                if t.due_date and t.due_date < now_date:
                    overdue_tasks += 1

        # Project status logic
        if project.end_date and project.end_date < now_date and (total_tasks - completed_tasks) > 0:
            project_status = "Late"
        elif overdue_tasks > 0:
            project_status = "At Risk"
        else:
            project_status = "On Track"

        milestones = db.query(Milestone).filter(Milestone.project_id == project.id, Milestone.is_deleted == 0).all()
        milestone_map = {m.id: m for m in milestones}

        sprints = db.query(Sprint).filter(Sprint.project_id == project.id, Sprint.is_deleted == 0).all()
        sprint_map = {s.id: s for s in sprints}

        epics = db.query(Epic).filter(Epic.project_id == project.id, Epic.is_deleted == 0).all()
        epic_map = {e.id: e for e in epics}

        # Query time logs if target_user_ids is not empty
        if target_user_ids:
            # Query 1: TimesheetEntry
            entry_query = db.query(TimesheetEntry).filter(
                TimesheetEntry.project_id == project.id,
                TimesheetEntry.organization_id == org_id,
                TimesheetEntry.is_deleted == 0,
                TimesheetEntry.date >= start_limit,
                TimesheetEntry.date <= end_limit,
                TimesheetEntry.user_id.in_(target_user_ids)
            )
            entries = entry_query.all()

            # Query 2: TimeLog
            log_query = (
                db.query(TimeLog)
                .outerjoin(Task, TimeLog.task_id == Task.id)
                .filter(
                    TimeLog.user_id.in_(target_user_ids),
                    or_(TimeLog.project_id == project.id, Task.project_id == project.id),
                    TimeLog.date >= start_dt,
                    TimeLog.date < end_dt
                )
            )
            logs = log_query.all()

            # Query 3: TaskTimeLog
            task_log_query = (
                db.query(TaskTimeLog)
                .join(Task, TaskTimeLog.task_id == Task.id)
                .filter(
                    Task.project_id == project.id,
                    TaskTimeLog.user_id.in_(target_user_ids),
                    TaskTimeLog.is_deleted == 0,
                    Task.is_deleted == 0
                )
            )
            task_logs = task_log_query.all()

            # Query 4: TimeEntry
            legacy_query = (
                db.query(TimeEntry)
                .join(Timesheet, TimeEntry.timesheet_id == Timesheet.id)
                .outerjoin(Task, TimeEntry.task_id == Task.id)
                .options(joinedload(TimeEntry.timesheet))
                .filter(
                    Timesheet.user_id.in_(target_user_ids),
                    or_(TimeEntry.project_id == project.id, Task.project_id == project.id),
                    TimeEntry.day >= start_limit,
                    TimeEntry.day <= end_limit
                )
            )
            legacy_entries = legacy_query.all()
        else:
            entries = []
            logs = []
            task_logs = []
            legacy_entries = []

        records = []

        for entry in entries:
            user = user_map.get(entry.user_id)
            u_name = user.full_name or user.name or f"User {entry.user_id}" if user else f"User {entry.user_id}"
            records.append({
                "hours": float(entry.hours_logged or 0),
                "billable": bool(entry.billable),
                "task_id": entry.task_id,
                "user_id": entry.user_id,
                "user_name": u_name
            })

        for log in logs:
            user = user_map.get(log.user_id)
            u_name = user.full_name or user.name or f"User {log.user_id}" if user else f"User {log.user_id}"
            records.append({
                "hours": float(log.hours or 0),
                "billable": bool(log.is_billable),
                "task_id": log.task_id,
                "user_id": log.user_id,
                "user_name": u_name
            })

        for log in task_logs:
            user = user_map.get(log.user_id)
            u_name = user.full_name or user.name or f"User {log.user_id}" if user else f"User {log.user_id}"
            stamp = log.start_time or log.created_at or log.updated_at
            entry_date = stamp.date() if isinstance(stamp, datetime) else stamp
            if entry_date and start_limit <= entry_date <= end_limit:
                records.append({
                    "hours": float(log.duration or 0),
                    "billable": True,
                    "task_id": log.task_id,
                    "user_id": log.user_id,
                    "user_name": u_name
                })

        for entry in legacy_entries:
            timesheet_user_id = entry.timesheet.user_id if entry.timesheet else None
            user = user_map.get(timesheet_user_id) if timesheet_user_id else None
            u_name = user.full_name or user.name or f"User {timesheet_user_id}" if user else "Unknown User"
            records.append({
                "hours": float(entry.hours or 0),
                "billable": True,
                "task_id": entry.task_id,
                "user_id": timesheet_user_id,
                "user_name": u_name
            })

        # Pre-populate all project milestones, sprints, and tasks so they show up even with 0 hours
        milestones_data = {}

        # 1. Initialize "No Milestone" container
        milestones_data[None] = {
            "milestone_id": None,
            "milestone_name": "No Milestone",
            "total_hours": 0.0,
            "billable_hours": 0.0,
            "non_billable_hours": 0.0,
            "sprints": {
                None: {
                    "sprint_id": None,
                    "sprint_name": "No Sprint",
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "tasks": {}
                }
            }
        }

        # 2. Add all defined project milestones
        for m in milestones:
            milestones_data[m.id] = {
                "milestone_id": m.id,
                "milestone_name": m.name,
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "non_billable_hours": 0.0,
                "sprints": {
                    None: {
                        "sprint_id": None,
                        "sprint_name": "No Sprint",
                        "total_hours": 0.0,
                        "billable_hours": 0.0,
                        "non_billable_hours": 0.0,
                        "tasks": {}
                    }
                }
            }

        # 3. Add all defined project sprints under their respective milestones
        for s in sprints:
            m_id = s.milestone_id
            if m_id not in milestones_data:
                m_id = None
            
            m_data = milestones_data[m_id]
            if s.id not in m_data["sprints"]:
                m_data["sprints"][s.id] = {
                    "sprint_id": s.id,
                    "sprint_name": s.name,
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "tasks": {}
                }

        # 4. Add all active project tasks to their respective milestones and sprints
        for t in tasks:
            m_id = t.milestone_id
            if m_id not in milestones_data:
                m_id = None
            m_data = milestones_data[m_id]

            s_id = t.sprint_id
            if s_id not in m_data["sprints"]:
                s_parent_m_id = None
                if s_id in sprint_map:
                    s_parent_m_id = sprint_map[s_id].milestone_id
                
                if s_parent_m_id not in milestones_data:
                    s_parent_m_id = None
                
                s_m_data = milestones_data[s_parent_m_id]
                if s_id not in s_m_data["sprints"]:
                    s_m_data["sprints"][s_id] = {
                        "sprint_id": s_id,
                        "sprint_name": sprint_map[s_id].name if s_id in sprint_map else "No Sprint",
                        "total_hours": 0.0,
                        "billable_hours": 0.0,
                        "non_billable_hours": 0.0,
                        "tasks": {}
                    }
                s_data = s_m_data["sprints"][s_id]
            else:
                s_data = m_data["sprints"][s_id]

            epic_id = t.epic_id
            epic_name = epic_map[epic_id].name if epic_id in epic_map else "No Epic"

            if t.id not in s_data["tasks"]:
                s_data["tasks"][t.id] = {
                    "task_id": t.id,
                    "task_name": t.name,
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "user_names": set(),
                    "epic_id": epic_id,
                    "epic_name": epic_name or "No Epic",
                    "user_hours_map": {}
                }

        def get_or_create_milestone(m_id, m_name):
            if m_id not in milestones_data:
                milestones_data[m_id] = {
                    "milestone_id": m_id,
                    "milestone_name": m_name,
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "sprints": {}
                }
            return milestones_data[m_id]

        def get_or_create_sprint(m_data, s_id, s_name):
            if s_id not in m_data["sprints"]:
                m_data["sprints"][s_id] = {
                    "sprint_id": s_id,
                    "sprint_name": s_name,
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "tasks": {}
                }
            return m_data["sprints"][s_id]

        def get_or_create_task(s_data, t_id, t_name):
            if t_id not in s_data["tasks"]:
                epic_id = None
                epic_name = "No Epic"
                if t_id and t_id in task_map:
                    t = task_map[t_id]
                    epic_id = t.epic_id
                    epic_name = epic_map[epic_id].name if epic_id in epic_map else "No Epic"

                s_data["tasks"][t_id] = {
                    "task_id": t_id,
                    "task_name": t_name,
                    "total_hours": 0.0,
                    "billable_hours": 0.0,
                    "non_billable_hours": 0.0,
                    "user_names": set(),
                    "epic_id": epic_id,
                    "epic_name": epic_name or "No Epic",
                    "user_hours_map": {}
                }
            return s_data["tasks"][t_id]

        for r in records:
            h = r["hours"]
            b = r["billable"]
            t_id = r["task_id"]
            u_id = r["user_id"]
            u_name = r["user_name"]

            if t_id and t_id in task_map:
                t = task_map[t_id]
                m_id = t.milestone_id
                if m_id not in milestone_map:
                    m_id = None
                m_name = milestone_map[m_id].name if m_id else "No Milestone"
                
                s_id = t.sprint_id
                if s_id not in sprint_map:
                    s_id = None
                s_name = sprint_map[s_id].name if s_id else "No Sprint"
                t_name = t.name
            else:
                m_id = None
                m_name = "No Milestone"
                s_id = None
                s_name = "No Sprint"
                t_id = None
                t_name = "Unassigned task"

            m_data = get_or_create_milestone(m_id, m_name)
            s_data = get_or_create_sprint(m_data, s_id, s_name)
            t_data = get_or_create_task(s_data, t_id, t_name)

            t_data["total_hours"] += h
            if b:
                t_data["billable_hours"] += h
            else:
                t_data["non_billable_hours"] += h
            if u_name:
                t_data["user_names"].add(u_name)
                if u_id not in t_data["user_hours_map"]:
                    t_data["user_hours_map"][u_id] = {
                        "user_id": u_id,
                        "user_name": u_name,
                        "hours": 0.0,
                        "billable_hours": 0.0,
                        "non_billable_hours": 0.0
                    }
                u_hours = t_data["user_hours_map"][u_id]
                u_hours["hours"] += h
                if b:
                    u_hours["billable_hours"] += h
                else:
                    u_hours["non_billable_hours"] += h

            s_data["total_hours"] += h
            if b:
                s_data["billable_hours"] += h
            else:
                s_data["non_billable_hours"] += h

            m_data["total_hours"] += h
            if b:
                m_data["billable_hours"] += h
            else:
                m_data["non_billable_hours"] += h

        project_total_hours = 0.0
        project_billable_hours = 0.0
        project_non_billable_hours = 0.0
        milestones_list = []

        for m_id, m_val in milestones_data.items():
            sprints_list = []
            for s_id, s_val in m_val["sprints"].items():
                tasks_list = []
                for t_id, t_val in s_val["tasks"].items():
                    user_hours_list = []
                    for uh_val in t_val["user_hours_map"].values():
                        user_hours_list.append(EmployeeReportUserHours(
                            user_id=uh_val["user_id"],
                            user_name=uh_val["user_name"],
                            hours=round(uh_val["hours"], 2),
                            billable_hours=round(uh_val["billable_hours"], 2),
                            non_billable_hours=round(uh_val["non_billable_hours"], 2)
                        ))
                    tasks_list.append(EmployeeReportTask(
                        task_id=t_val["task_id"],
                        task_name=t_val["task_name"],
                        total_hours=round(t_val["total_hours"], 2),
                        billable_hours=round(t_val["billable_hours"], 2),
                        non_billable_hours=round(t_val["non_billable_hours"], 2),
                        user_names=sorted(list(t_val["user_names"])),
                        epic_id=t_val.get("epic_id"),
                        epic_name=t_val.get("epic_name"),
                        user_hours=user_hours_list
                    ))
                tasks_list.sort(key=lambda x: (x.task_name == "Unassigned task", x.task_name.lower()))

                sprints_list.append(EmployeeReportSprint(
                    sprint_id=s_val["sprint_id"],
                    sprint_name=s_val["sprint_name"],
                    total_hours=round(s_val["total_hours"], 2),
                    billable_hours=round(s_val["billable_hours"], 2),
                    non_billable_hours=round(s_val["non_billable_hours"], 2),
                    tasks=tasks_list
                ))
            sprints_list.sort(key=lambda x: (x.sprint_name == "No Sprint", x.sprint_name.lower()))

            milestones_list.append(EmployeeReportMilestone(
                milestone_id=m_val["milestone_id"],
                milestone_name=m_val["milestone_name"],
                total_hours=round(m_val["total_hours"], 2),
                billable_hours=round(m_val["billable_hours"], 2),
                non_billable_hours=round(m_val["non_billable_hours"], 2),
                sprints=sprints_list
            ))
            project_total_hours += m_val["total_hours"]
            project_billable_hours += m_val["billable_hours"]
            project_non_billable_hours += m_val["non_billable_hours"]

        milestones_list.sort(key=lambda x: (x.milestone_name == "No Milestone", x.milestone_name.lower()))

        response_projects.append(EmployeeReportProject(
            project_id=project.id,
            project_name=project.name,
            start_date=project.start_date,
            end_date=project.end_date,
            total_hours=round(project_total_hours, 2),
            billable_hours=round(project_billable_hours, 2),
            non_billable_hours=round(project_non_billable_hours, 2),
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            overdue_tasks=overdue_tasks,
            status=project_status,
            milestones=milestones_list
        ))

    _log_report_activity(db, "view", current_user, {"report_id": "employee-report"})
    db.commit()
    return EmployeeReportResponse(projects=response_projects)


@router.post("/employee-report/export")
def export_employee_report(
    request: EmployeeReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _log_report_activity(db, "export", current_user, {"report_id": "employee-report", "format": "xlsx"})
    db.commit()
    report = search_employee_report(request, db, current_user)
    
    headers = [
        "Project Name", 
        "Milestone", 
        "Sprint", 
        "Epic", 
        "Task Name", 
        "Employee Name", 
        "Billable Hours", 
        "Non-Billable Hours", 
        "Total Hours"
    ]
    
    rows = []
    
    for project in report.projects:
        for milestone in project.milestones:
            for sprint in milestone.sprints:
                for task in sprint.tasks:
                    if task.user_hours:
                        for uh in task.user_hours:
                            rows.append([
                                project.project_name,
                                milestone.milestone_name,
                                sprint.sprint_name,
                                task.epic_name or "No Epic",
                                task.task_name,
                                uh.user_name,
                                round(uh.billable_hours, 2),
                                round(uh.non_billable_hours, 2),
                                round(uh.hours, 2)
                            ])
                    else:
                        rows.append([
                            project.project_name,
                            milestone.milestone_name,
                            sprint.sprint_name,
                            task.epic_name or "No Epic",
                            task.task_name,
                            "-",
                            round(task.billable_hours, 2),
                            round(task.non_billable_hours, 2),
                            round(task.total_hours, 2)
                        ])

    if not _has_openpyxl:
        raise HTTPException(status_code=501, detail="openpyxl is not installed")
        
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Employee Report"
    
    ws.append(headers)
    for row in rows:
        ws.append(row)
        
    for column_cells in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 12), 34)
        
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    
    filename_prefix = f"employee-report-{date.today().isoformat()}"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename_prefix}.xlsx"},
    )


# Project Hierarchy Report Models
class ProjectReportEpic(BaseModel):
    epic_id: Optional[str] = None
    epic_name: str
    priority: str = "medium"
    status: str = "open"
    start_date: Optional[date] = None
    target_date: Optional[date] = None
    total_hours: float = 0.0
    billable_hours: float = 0.0
    non_billable_hours: float = 0.0
    progress_percent: float = 0.0
    total_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0


class ProjectReportSprint(BaseModel):
    sprint_id: Optional[int] = None
    sprint_name: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    total_hours: float = 0.0
    billable_hours: float = 0.0
    non_billable_hours: float = 0.0
    progress_percent: float = 0.0
    total_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0
    epics: List[ProjectReportEpic]


class ProjectReportMilestone(BaseModel):
    milestone_id: Optional[int] = None
    milestone_name: str
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    total_hours: float = 0.0
    billable_hours: float = 0.0
    non_billable_hours: float = 0.0
    progress_percent: float = 0.0
    total_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0
    sprints: List[ProjectReportSprint]


class ProjectReportProject(BaseModel):
    project_id: int
    project_name: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    total_hours: float = 0.0
    billable_hours: float = 0.0
    non_billable_hours: float = 0.0
    total_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0
    status: str = "On Track"
    progress_percent: float = 0.0
    budget_hours: float = 0.0
    remaining_hours: float = 0.0
    avg_weekly_velocity: float = 0.0
    estimated_completion_date: Optional[date] = None
    planned_task_hours: float = 0.0
    estimate_variance_hours: float = 0.0
    estimate_variance_percent: Optional[float] = None
    forecast_variance_days: Optional[int] = None
    delayed_milestones: int = 0
    blocked_tasks: int = 0
    dependency_blocked_tasks: int = 0
    stale_open_tasks: int = 0
    unassigned_open_tasks: int = 0
    unestimated_open_tasks: int = 0
    open_tasks_without_milestone: int = 0
    open_tasks_without_sprint: int = 0
    open_tasks_without_epic: int = 0
    open_tasks_count: int = 0
    remaining_estimated_open_hours: float = 0.0
    due_next_7_days: int = 0
    total_milestones_count: int = 0
    completed_milestones_count: int = 0
    active_open_assignees: int = 0
    tasks_completed_last_7_days: int = 0
    avg_cycle_time_days: Optional[float] = None
    health: str = "Green"
    milestones: List[ProjectReportMilestone]


class ProjectReportResponse(BaseModel):
    projects: List[ProjectReportProject]


class ProjectReportRequest(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    project_ids: List[int] = Field(default_factory=list)


@router.post("/project-report/search", response_model=ProjectReportResponse)
def search_project_report(
    request: ProjectReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    from collections import defaultdict

    blocked_status_keys = {"blocked", "waiting", "on_hold"}

    def normalize_status_key(value: str | None) -> str:
        return normalize_metric_key(value)

    def is_task_completed(task: Task) -> bool:
        if task.completed_at is not None:
            return True
        status_key = normalize_status_key(
            getattr(task.task_status_ref, "slug", None) or getattr(task.task_status_ref, "name", None)
        )
        return status_key in COMPLETED_STATUS_SLUGS

    org_id = current_user.organization_id
    project_query = db.query(Project).filter(
        Project.organization_id == org_id,
        Project.is_deleted == 0
    )
    project_query = apply_assigned_project_scope(project_query, Project, current_user)
    if request.project_ids:
        project_query = project_query.filter(Project.id.in_(request.project_ids))
    
    projects = project_query.order_by(Project.name.asc()).all()
    response_projects = []

    for project in projects:
        start_limit = request.start_date or project.start_date or date(1970, 1, 1)
        now_date = organization_today(current_user)
        end_limit = request.end_date or project.end_date or now_date

        if start_limit > end_limit:
            start_limit, end_limit = end_limit, start_limit

        start_dt, end_dt = utc_naive_bounds_for_local_dates(start_limit, end_limit, current_user)

        tasks = (
            db.query(Task)
            .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
            .options(
                joinedload(Task.task_status_ref)
            )
            .filter(Task.project_id == project.id, Task.is_deleted == 0)
            .all()
        )
        task_map = {t.id: t for t in tasks}
        task_ids = list(task_map.keys())

        project_total_tasks = len(tasks)
        project_completed_tasks = 0
        project_overdue_tasks = 0
        blocked_tasks = 0
        stale_open_tasks = 0
        unassigned_open_tasks = 0
        unestimated_open_tasks = 0
        open_tasks_without_milestone = 0
        open_tasks_without_sprint = 0
        open_tasks_without_epic = 0
        open_tasks_count = 0
        remaining_estimated_open_hours = 0.0
        due_next_7_days = 0
        active_open_assignee_ids: set[int] = set()
        tasks_completed_last_7_days = 0
        cycle_time_total_days = 0.0
        cycle_time_sample_count = 0

        milestones = db.query(Milestone).filter(Milestone.project_id == project.id, Milestone.is_deleted == 0).all()
        milestone_map = {m.id: m for m in milestones}

        sprints = db.query(Sprint).filter(Sprint.project_id == project.id, Sprint.is_deleted == 0).all()
        sprint_map = {s.id: s for s in sprints}

        epics = db.query(Epic).filter(Epic.project_id == project.id, Epic.is_deleted == 0).all()
        epic_map = {e.id: e for e in epics}

        dependency_blocked_task_ids: set[int] = set()
        if task_ids:
            dependency_rows = (
                db.query(TaskDependency.successor_id, TaskDependency.predecessor_id)
                .filter(
                    TaskDependency.is_blocking.is_(True),
                    TaskDependency.successor_id.in_(task_ids),
                )
                .all()
            )
            missing_predecessor_ids = sorted({int(predecessor_id) for _, predecessor_id in dependency_rows if predecessor_id not in task_map})
            predecessor_map: dict[int, Task] = {}
            if missing_predecessor_ids:
                predecessor_tasks = (
                    db.query(Task)
                    .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
                    .options(joinedload(Task.task_status_ref))
                    .filter(Task.id.in_(missing_predecessor_ids), Task.is_deleted == 0)
                    .all()
                )
                predecessor_map = {int(task.id): task for task in predecessor_tasks}

            for successor_id, predecessor_id in dependency_rows:
                successor_task = task_map.get(successor_id)
                predecessor_task = task_map.get(predecessor_id) or predecessor_map.get(int(predecessor_id))
                if successor_task is None or predecessor_task is None:
                    continue
                if not is_task_completed(successor_task) and not is_task_completed(predecessor_task):
                    dependency_blocked_task_ids.add(int(successor_id))

        # Retrieve logged hours
        entries = db.query(TimesheetEntry).join(User, TimesheetEntry.user_id == User.id).filter(
            TimesheetEntry.project_id == project.id,
            TimesheetEntry.organization_id == org_id,
            TimesheetEntry.is_deleted == 0,
            User.organization_id == org_id,
            User.is_deleted == 0,
            TimesheetEntry.date >= start_limit,
            TimesheetEntry.date <= end_limit
        ).all()

        logs = (
            db.query(TimeLog)
            .outerjoin(Task, TimeLog.task_id == Task.id)
            .join(User, TimeLog.user_id == User.id)
            .filter(
                or_(TimeLog.project_id == project.id, Task.project_id == project.id),
                User.organization_id == org_id,
                User.is_deleted == 0,
                TimeLog.date >= start_dt,
                TimeLog.date < end_dt
            )
        ).all()

        task_logs = (
            db.query(TaskTimeLog)
            .join(Task, TaskTimeLog.task_id == Task.id)
            .join(User, TaskTimeLog.user_id == User.id)
            .filter(
                Task.project_id == project.id,
                TaskTimeLog.is_deleted == 0,
                Task.is_deleted == 0,
                User.organization_id == org_id,
                User.is_deleted == 0,
            )
        ).all()

        legacy_entries = (
            db.query(TimeEntry)
            .join(Timesheet, TimeEntry.timesheet_id == Timesheet.id)
            .join(User, Timesheet.user_id == User.id)
            .outerjoin(Task, TimeEntry.task_id == Task.id)
            .filter(
                or_(TimeEntry.project_id == project.id, Task.project_id == project.id),
                Timesheet.organization_id == org_id,
                User.organization_id == org_id,
                User.is_deleted == 0,
                TimeEntry.day >= start_limit,
                TimeEntry.day <= end_limit
            )
        ).all()

        task_hours = defaultdict(lambda: [0.0, 0.0])
        unassigned_hours = [0.0, 0.0]

        for entry in entries:
            h = float(entry.hours_logged or 0)
            b = is_record_billable(project, bool(entry.billable))
            if entry.task_id:
                task_hours[entry.task_id][0 if b else 1] += h
            else:
                unassigned_hours[0 if b else 1] += h

        for log in logs:
            h = float(log.hours or 0)
            b = is_record_billable(project, bool(log.is_billable))
            if log.task_id:
                task_hours[log.task_id][0 if b else 1] += h
            else:
                unassigned_hours[0 if b else 1] += h

        for log in task_logs:
            stamp = log.start_time or log.created_at or log.updated_at
            entry_date = organization_local_date(stamp, current_user)
            if entry_date and start_limit <= entry_date <= end_limit:
                h = float(log.duration or 0)
                if log.task_id:
                    task_hours[log.task_id][0 if is_record_billable(project) else 1] += h
                else:
                    unassigned_hours[0 if is_record_billable(project) else 1] += h

        for entry in legacy_entries:
            h = float(entry.hours or 0)
            if entry.task_id:
                task_hours[entry.task_id][0 if is_record_billable(project) else 1] += h
            else:
                unassigned_hours[0 if is_record_billable(project) else 1] += h

        # Pre-populate milestones tree structure
        milestones_data = {}

        def get_empty_epic(e_id=None, e_name="No Epic", priority="medium", status="open", start_date=None, target_date=None):
            return {
                "epic_id": e_id,
                "epic_name": e_name,
                "priority": priority,
                "status": status,
                "start_date": start_date,
                "target_date": target_date,
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "non_billable_hours": 0.0,
                "total_tasks": 0,
                "completed_tasks": 0,
                "overdue_tasks": 0,
            }

        def get_empty_sprint(s_id=None, s_name="No Sprint", s_start=None, s_end=None):
            return {
                "sprint_id": s_id,
                "sprint_name": s_name,
                "start_date": s_start,
                "end_date": s_end,
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "non_billable_hours": 0.0,
                "total_tasks": 0,
                "completed_tasks": 0,
                "overdue_tasks": 0,
                "epics": {None: get_empty_epic()}
            }

        def get_empty_milestone(m_id=None, m_name="No Milestone", m_start=None, m_due=None):
            return {
                "milestone_id": m_id,
                "milestone_name": m_name,
                "start_date": m_start,
                "due_date": m_due,
                "total_hours": 0.0,
                "billable_hours": 0.0,
                "non_billable_hours": 0.0,
                "total_tasks": 0,
                "completed_tasks": 0,
                "overdue_tasks": 0,
                "sprints": {None: get_empty_sprint()}
            }

        milestones_data[None] = get_empty_milestone()

        for m in milestones:
            milestones_data[m.id] = get_empty_milestone(m.id, m.name, m.start_date, m.due_date)

        for s in sprints:
            m_id = s.milestone_id if s.milestone_id in milestones_data else None
            m_data = milestones_data[m_id]
            if s.id not in m_data["sprints"]:
                m_data["sprints"][s.id] = get_empty_sprint(s.id, s.name, s.start_date, s.end_date)

        for e in epics:
            s_id = e.sprint_id
            m_id = None
            if s_id in sprint_map:
                m_id = sprint_map[s_id].milestone_id
            if m_id not in milestones_data:
                m_id = None
            m_data = milestones_data[m_id]

            if s_id not in m_data["sprints"]:
                if s_id in sprint_map:
                    s_name = sprint_map[s_id].name
                    s_start = sprint_map[s_id].start_date
                    s_end = sprint_map[s_id].end_date
                else:
                    s_id = None
                    s_name = "No Sprint"
                    s_start = None
                    s_end = None
                if s_id not in m_data["sprints"]:
                    m_data["sprints"][s_id] = get_empty_sprint(s_id, s_name, s_start, s_end)

            s_data = m_data["sprints"][s_id]
            if e.id not in s_data["epics"]:
                s_data["epics"][e.id] = get_empty_epic(e.id, e.name, e.priority, e.status, e.start_date, e.target_date)

        # Aggregate task details into hierarchy
        project_billable_hours = 0.0
        project_non_billable_hours = 0.0
        planned_task_hours = float(sum(float(t.estimated_hours or 0) for t in tasks))

        for t in tasks:
            m_id = t.milestone_id if t.milestone_id in milestones_data else None
            m_data = milestones_data[m_id]

            s_id = t.sprint_id
            if s_id not in m_data["sprints"]:
                s_name = sprint_map[s_id].name if s_id in sprint_map else "No Sprint"
                s_start = sprint_map[s_id].start_date if s_id in sprint_map else None
                s_end = sprint_map[s_id].end_date if s_id in sprint_map else None
                m_data["sprints"][s_id] = get_empty_sprint(s_id, s_name, s_start, s_end)
            s_data = m_data["sprints"][s_id]

            e_id = t.epic_id
            if e_id not in s_data["epics"]:
                e_name = epic_map[e_id].name if e_id in epic_map else "No Epic"
                e_priority = epic_map[e_id].priority if e_id in epic_map else "medium"
                e_status = epic_map[e_id].status if e_id in epic_map else "open"
                e_start = epic_map[e_id].start_date if e_id in epic_map else None
                e_target = epic_map[e_id].target_date if e_id in epic_map else None
                s_data["epics"][e_id] = get_empty_epic(e_id, e_name, e_priority, e_status, e_start, e_target)
            e_data = s_data["epics"][e_id]

            is_completed = is_task_completed(t)
            status_key = normalize_status_key(
                getattr(t.task_status_ref, "slug", None) or getattr(t.task_status_ref, "name", None)
            )

            is_overdue = False
            if not is_completed and t.due_date and t.due_date < now_date:
                is_overdue = True

            if not is_completed:
                open_tasks_count += 1
                if status_key in blocked_status_keys:
                    blocked_tasks += 1
                activity_stamp = t.updated_at or t.created_at
                if activity_stamp is not None:
                    activity_date = activity_stamp.date() if isinstance(activity_stamp, datetime) else activity_stamp
                    if activity_date and (now_date - activity_date).days > 7:
                        stale_open_tasks += 1
                if t.assigned_to is None:
                    unassigned_open_tasks += 1
                else:
                    active_open_assignee_ids.add(int(t.assigned_to))
                if float(t.estimated_hours or 0) <= 0:
                    unestimated_open_tasks += 1
                remaining_estimated_open_hours += float(t.estimated_hours or 0)
                if t.milestone_id is None:
                    open_tasks_without_milestone += 1
                if t.sprint_id is None:
                    open_tasks_without_sprint += 1
                if not t.epic_id:
                    open_tasks_without_epic += 1
                if t.due_date and now_date <= t.due_date <= (now_date + timedelta(days=7)):
                    due_next_7_days += 1
            else:
                if t.completed_at is not None:
                    completed_date = t.completed_at.date()
                    if (now_date - timedelta(days=7)) <= completed_date <= now_date:
                        tasks_completed_last_7_days += 1
                if t.created_at is not None and t.completed_at is not None:
                    cycle_time_total_days += max(0.0, (t.completed_at - t.created_at).total_seconds() / 86400)
                    cycle_time_sample_count += 1

            # Increment tasks counts in hierarchy nodes
            for node in (e_data, s_data, m_data):
                node["total_tasks"] += 1
                if is_completed:
                    node["completed_tasks"] += 1
                if is_overdue:
                    node["overdue_tasks"] += 1

            if is_completed:
                project_completed_tasks += 1
            if is_overdue:
                project_overdue_tasks += 1

            # Logged hours
            bh, nbh = task_hours.get(t.id, [0.0, 0.0])
            tot = bh + nbh
            for node in (e_data, s_data, m_data):
                node["billable_hours"] += bh
                node["non_billable_hours"] += nbh
                node["total_hours"] += tot

            project_billable_hours += bh
            project_non_billable_hours += nbh

        # Add unassigned time entries
        ubh, unbh = unassigned_hours
        utot = ubh + unbh
        if utot > 0:
            m_data = milestones_data[None]
            s_data = m_data["sprints"][None]
            e_data = s_data["epics"][None]

            for node in (e_data, s_data, m_data):
                node["billable_hours"] += ubh
                node["non_billable_hours"] += unbh
                node["total_hours"] += utot

            project_billable_hours += ubh
            project_non_billable_hours += unbh

        # Project level metrics
        logged_hours = project_billable_hours + project_non_billable_hours
        budget_hours = float(project.budget_hours or 0)
        if budget_hours == 0:
            budget_hours = float(sum(float(t.estimated_hours or 0) for t in tasks))
        remaining_hours = max(0.0, budget_hours - logged_hours)

        forecast_end = min(end_limit, now_date)
        velocity_logged_hours = 0.0
        avg_weekly_velocity = 0.0
        if start_limit <= forecast_end:
            velocity_records = _collect_time_records(
                db,
                CatalogReportRequest(
                    start_date=start_limit,
                    end_date=forecast_end,
                    project_ids=[int(project.id)],
                ),
                current_user,
            )
            velocity_logged_hours = sum(float(record.get("hours") or 0.0) for record in velocity_records)
            elapsed_days = (forecast_end - start_limit).days + 1
            elapsed_weeks = max(1.0, float(elapsed_days) / 7.0)
            avg_weekly_velocity = round_hours(velocity_logged_hours / elapsed_weeks)

        est_comp_date = None
        if remaining_hours > 0 and avg_weekly_velocity > 0:
            days_needed = int((remaining_hours / avg_weekly_velocity) * 7)
            est_comp_date = now_date + timedelta(days=days_needed)
        elif remaining_hours == 0:
            est_comp_date = project.end_date

        estimate_variance_hours = logged_hours - planned_task_hours
        estimate_variance_percent = round((estimate_variance_hours / planned_task_hours) * 100, 1) if planned_task_hours > 0 else None
        forecast_variance_days = (est_comp_date - project.end_date).days if est_comp_date and project.end_date else None

        progress_val = round((project_completed_tasks / project_total_tasks) * 100, 1) if project_total_tasks else 0.0
        if project.end_date and project.end_date < now_date and (project_total_tasks - project_completed_tasks) > 0:
            health = "Red"
            project_status = "Late"
        elif project_overdue_tasks > 0:
            health = "Amber"
            project_status = "At Risk"
        else:
            health = "Green"
            project_status = "On Track"

        delayed_milestones = 0
        completed_milestones_count = 0
        for m_val in milestones_data.values():
            milestone_due_date = m_val["due_date"]
            milestone_progress = round((m_val["completed_tasks"] / m_val["total_tasks"]) * 100, 1) if m_val["total_tasks"] else 0.0
            if m_val["milestone_id"] is not None and milestone_progress >= 100:
                completed_milestones_count += 1
            if m_val["milestone_id"] is not None and milestone_due_date and milestone_due_date < now_date and milestone_progress < 100:
                delayed_milestones += 1

        avg_cycle_time_days = round(cycle_time_total_days / cycle_time_sample_count, 1) if cycle_time_sample_count > 0 else None

        # Construct response structure
        response_milestones = []
        for m_id, m_val in milestones_data.items():
            response_sprints = []
            for s_id, s_val in m_val["sprints"].items():
                response_epics = []
                for e_id, e_val in s_val["epics"].items():
                    e_tasks = e_val["total_tasks"]
                    e_comp = e_val["completed_tasks"]
                    e_prog = round((e_comp / e_tasks) * 100, 1) if e_tasks else 0.0

                    response_epics.append(ProjectReportEpic(
                        epic_id=e_val["epic_id"],
                        epic_name=e_val["epic_name"],
                        priority=e_val["priority"],
                        status=e_val["status"],
                        start_date=e_val["start_date"],
                        target_date=e_val["target_date"],
                        total_hours=round(e_val["total_hours"], 2),
                        billable_hours=round(e_val["billable_hours"], 2),
                        non_billable_hours=round(e_val["non_billable_hours"], 2),
                        progress_percent=e_prog,
                        total_tasks=e_tasks,
                        completed_tasks=e_comp,
                        overdue_tasks=e_val["overdue_tasks"]
                    ))
                response_epics.sort(key=lambda x: (x.epic_name == "No Epic", x.epic_name.lower()))

                s_tasks = s_val["total_tasks"]
                s_comp = s_val["completed_tasks"]
                s_prog = round((s_comp / s_tasks) * 100, 1) if s_tasks else 0.0

                response_sprints.append(ProjectReportSprint(
                    sprint_id=s_val["sprint_id"],
                    sprint_name=s_val["sprint_name"],
                    start_date=s_val["start_date"],
                    end_date=s_val["end_date"],
                    total_hours=round(s_val["total_hours"], 2),
                    billable_hours=round(s_val["billable_hours"], 2),
                    non_billable_hours=round(s_val["non_billable_hours"], 2),
                    progress_percent=s_prog,
                    total_tasks=s_tasks,
                    completed_tasks=s_comp,
                    overdue_tasks=s_val["overdue_tasks"],
                    epics=response_epics
                ))
            response_sprints.sort(key=lambda x: (x.sprint_name == "No Sprint", x.sprint_name.lower()))

            m_tasks = m_val["total_tasks"]
            m_comp = m_val["completed_tasks"]
            m_prog = round((m_comp / m_tasks) * 100, 1) if m_tasks else 0.0

            response_milestones.append(ProjectReportMilestone(
                milestone_id=m_val["milestone_id"],
                milestone_name=m_val["milestone_name"],
                start_date=m_val["start_date"],
                due_date=m_val["due_date"],
                total_hours=round(m_val["total_hours"], 2),
                billable_hours=round(m_val["billable_hours"], 2),
                non_billable_hours=round(m_val["non_billable_hours"], 2),
                progress_percent=m_prog,
                total_tasks=m_tasks,
                completed_tasks=m_comp,
                overdue_tasks=m_val["overdue_tasks"],
                sprints=response_sprints
            ))
        response_milestones.sort(key=lambda x: (x.milestone_name == "No Milestone", x.milestone_name.lower()))

        response_projects.append(ProjectReportProject(
            project_id=project.id,
            project_name=project.name,
            start_date=project.start_date,
            end_date=project.end_date,
            total_hours=round(logged_hours, 2),
            billable_hours=round(project_billable_hours, 2),
            non_billable_hours=round(project_non_billable_hours, 2),
            total_tasks=project_total_tasks,
            completed_tasks=project_completed_tasks,
            overdue_tasks=project_overdue_tasks,
            status=project_status,
            progress_percent=progress_val,
            budget_hours=round(budget_hours, 2),
            remaining_hours=round(remaining_hours, 2),
            avg_weekly_velocity=avg_weekly_velocity,
            estimated_completion_date=est_comp_date,
            planned_task_hours=round(planned_task_hours, 2),
            estimate_variance_hours=round(estimate_variance_hours, 2),
            estimate_variance_percent=estimate_variance_percent,
            forecast_variance_days=forecast_variance_days,
            delayed_milestones=delayed_milestones,
            blocked_tasks=blocked_tasks,
            dependency_blocked_tasks=len(dependency_blocked_task_ids),
            stale_open_tasks=stale_open_tasks,
            unassigned_open_tasks=unassigned_open_tasks,
            unestimated_open_tasks=unestimated_open_tasks,
            open_tasks_without_milestone=open_tasks_without_milestone,
            open_tasks_without_sprint=open_tasks_without_sprint,
            open_tasks_without_epic=open_tasks_without_epic,
            open_tasks_count=open_tasks_count,
            remaining_estimated_open_hours=round(remaining_estimated_open_hours, 2),
            due_next_7_days=due_next_7_days,
            total_milestones_count=len(milestones),
            completed_milestones_count=completed_milestones_count,
            active_open_assignees=len(active_open_assignee_ids),
            tasks_completed_last_7_days=tasks_completed_last_7_days,
            avg_cycle_time_days=avg_cycle_time_days,
            health=health,
            milestones=response_milestones
        ))

    _log_report_activity(db, "view", current_user, {"report_id": "project-report"})
    db.commit()
    return ProjectReportResponse(projects=response_projects)


@router.post("/project-report/export")
def export_project_report(
    request: ProjectReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    _log_report_activity(db, "export", current_user, {"report_id": "project-report", "format": "xlsx"})
    db.commit()
    report = search_project_report(request, db, current_user)
    
    headers = [
        "Project Name", 
        "Milestone", 
        "Sprint", 
        "Epic Name", 
        "Start Date", 
        "End/Due Date", 
        "Progress %", 
        "Billable Hours", 
        "Non-Billable Hours", 
        "Total Hours",
        "Planned Task Hours",
        "Estimate Variance Hours",
        "Estimate Variance %",
        "Forecast Variance Days",
        "Delayed Milestones",
        "Blocked Tasks",
        "Dependency Blocked Tasks",
        "Stale Open Tasks",
        "Unassigned Open Tasks",
        "Unestimated Open Tasks",
        "Open Tasks Without Milestone",
        "Open Tasks Without Sprint",
        "Open Tasks Without Epic",
        "Open Tasks Count",
        "Remaining Estimated Open Hours",
        "Due Next 7 Days",
        "Total Milestones",
        "Completed Milestones",
        "Active Open Assignees",
        "Tasks Completed Last 7 Days",
        "Average Cycle Time Days",
    ]
    
    rows = []
    for project in report.projects:
        for milestone in project.milestones:
            for sprint in milestone.sprints:
                for epic in sprint.epics:
                    rows.append([
                        project.project_name,
                        milestone.milestone_name,
                        sprint.sprint_name,
                        epic.epic_name,
                        epic.start_date.isoformat() if epic.start_date else "-",
                        epic.target_date.isoformat() if epic.target_date else "-",
                        f"{epic.progress_percent}%",
                        round(epic.billable_hours, 2),
                        round(epic.non_billable_hours, 2),
                        round(epic.total_hours, 2),
                        round(project.planned_task_hours, 2),
                        round(project.estimate_variance_hours, 2),
                        round(project.estimate_variance_percent, 1) if project.estimate_variance_percent is not None else "",
                        project.forecast_variance_days if project.forecast_variance_days is not None else "",
                        project.delayed_milestones,
                        project.blocked_tasks,
                        project.dependency_blocked_tasks,
                        project.stale_open_tasks,
                        project.unassigned_open_tasks,
                        project.unestimated_open_tasks,
                        project.open_tasks_without_milestone,
                        project.open_tasks_without_sprint,
                        project.open_tasks_without_epic,
                        project.open_tasks_count,
                        round(project.remaining_estimated_open_hours, 2),
                        project.due_next_7_days,
                        project.total_milestones_count,
                        project.completed_milestones_count,
                        project.active_open_assignees,
                        project.tasks_completed_last_7_days,
                        round(project.avg_cycle_time_days, 1) if project.avg_cycle_time_days is not None else "",
                    ])

    if not _has_openpyxl:
        raise HTTPException(status_code=501, detail="openpyxl is not installed")
        
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Project Report"
    
    ws.append(headers)
    for row in rows:
        ws.append(row)
        
    for column_cells in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 12), 34)
        
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    
    filename_prefix = f"project-report-{date.today().isoformat()}"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename_prefix}.xlsx"},
    )


