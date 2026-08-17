"""Generic report catalog and builders for the Reports workspace."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, joinedload

from app.constants import ASSIGNMENT_ACTION_DELEGATED, ASSIGNMENT_ACTION_REJECTED
from app.models import (
    Client,
    Department,
    Epic,
    Expense,
    Invoice,
    Milestone,
    Project,
    ProjectUser,
    Sprint,
    Task,
    TaskAssignmentLog,
    TaskStatusBoard,
    TaskTimeLog,
    Team,
    TeamMember,
    TimeEntry,
    TimeLog,
    Timesheet,
    TimesheetEntry,
    User,
)
from app.services.metric_contract import (
    COMPLETED_STATUS_SLUGS,
    FINAL_STATUS_SLUGS,
    PENDING_TIMESHEET_STATUSES,
    is_record_billable,
    normalize_metric_key,
    organization_local_date,
    organization_today,
    round_hours,
    round_money,
    utc_naive_bounds_for_local_dates,
)
from app.utils.role_guards import apply_assigned_project_scope, get_assigned_project_ids, is_manager


INVOICE_STATUSES = ["draft", "sent", "paid", "overdue"]


class CatalogReportRequest(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    user_ids: list[int] = Field(default_factory=list)
    project_ids: list[int] = Field(default_factory=list)
    client_ids: list[int] = Field(default_factory=list)
    team_ids: list[str] = Field(default_factory=list)
    department_ids: list[int] = Field(default_factory=list)
    sprint_ids: list[int] = Field(default_factory=list)
    milestone_ids: list[int] = Field(default_factory=list)
    epic_ids: list[str] = Field(default_factory=list)
    statuses: list[str] = Field(default_factory=list)
    invoice_statuses: list[str] = Field(default_factory=list)
    billable: bool | None = None


def _report(
    *,
    report_id: str,
    title: str,
    filters: CatalogReportRequest,
    columns: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    summary: list[dict[str, Any]] | None = None,
    charts: list[dict[str, Any]] | None = None,
    groups: list[dict[str, Any]] | None = None,
    source_notes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "report_id": report_id,
        "title": title,
        "summary": summary or [],
        "columns": columns,
        "rows": rows,
        "groups": groups or [],
        "charts": charts or [],
        "generated_at": datetime.utcnow().isoformat(),
        "filters_applied": filters.model_dump(mode="json"),
        "source_notes": source_notes or [],
    }


def _summary(label: str, value: Any, tone: str | None = None) -> dict[str, Any]:
    return {"label": label, "value": value, "tone": tone or "default"}


def _column(key: str, label: str, kind: str = "text", align: str = "left") -> dict[str, Any]:
    return {"key": key, "label": label, "kind": kind, "align": align}


def _round(value: Any) -> float:
    if isinstance(value, str):
        value = value.replace(",", "")
    return round_hours(value)


def _money(value: Any) -> float:
    if isinstance(value, str):
        value = value.replace(",", "")
    return round_money(value)


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except (ValueError, TypeError):
            pass
    return None


def _date_range(filters: CatalogReportRequest, current_user: User | None = None) -> tuple[date, date]:
    today = organization_today(current_user) if current_user is not None else date.today()
    start = filters.start_date or date(today.year, today.month, 1)
    end = filters.end_date or today
    if start > end:
        raise HTTPException(status_code=400, detail="date-range validation error")
    return start, end


def _status_label(status_ref: Any) -> str:
    if status_ref is None:
        return "Unassigned"
    return getattr(status_ref, "name", None) or getattr(status_ref, "slug", None) or "Unassigned"


def _status_slug(task: Task) -> str:
    ref = getattr(task, "task_status_ref", None)
    value = getattr(ref, "slug", None) or getattr(ref, "name", None) or ""
    return normalize_metric_key(value) or "unassigned"


def _is_completed(task: Task) -> bool:
    return bool(task.completed_at) or _status_slug(task) in COMPLETED_STATUS_SLUGS


def _is_open(task: Task) -> bool:
    return _status_slug(task) not in FINAL_STATUS_SLUGS


def _user_name(user: User | None, fallback: Any = "") -> str:
    if user is None:
        return f"User {fallback}".strip()
    return user.full_name or user.name or user.email or f"User {user.id}"


def _visible_project_ids(db: Session, filters: CatalogReportRequest, current_user: User) -> list[int] | None:
    assigned = get_assigned_project_ids(db, current_user)
    requested = [int(value) for value in filters.project_ids if value is not None]
    if assigned is None:
        return requested or None
    assigned_set = set(assigned)
    if requested:
        return sorted(project_id for project_id in requested if project_id in assigned_set)
    return assigned


def _visible_user_ids(filters: CatalogReportRequest, current_user: User) -> list[int] | None:
    if not is_manager(current_user):
        return [int(current_user.id)]
    return [int(value) for value in filters.user_ids] or None


def _pending_timesheet_count_for_filters(
    db: Session,
    filters: CatalogReportRequest,
    current_user: User,
    project_ids: list[int],
) -> int:
    if not project_ids:
        return 0
    has_explicit_date_filter = filters.start_date is not None or filters.end_date is not None
    start, end = _date_range(filters, current_user)
    if has_explicit_date_filter:
        project_scope = or_(
            and_(
                TimeEntry.project_id.in_(project_ids),
                TimeEntry.day >= start,
                TimeEntry.day <= end,
            ),
            and_(
                Timesheet.approval_owner_project_id.in_(project_ids),
                Timesheet.week_starting <= end,
                Timesheet.week_starting >= start - timedelta(days=6),
            ),
        )
    else:
        project_scope = or_(
            TimeEntry.project_id.in_(project_ids),
            Timesheet.approval_owner_project_id.in_(project_ids),
        )
    query = (
        db.query(func.count(func.distinct(Timesheet.id)))
        .join(User, Timesheet.user_id == User.id)
        .outerjoin(TimeEntry, TimeEntry.timesheet_id == Timesheet.id)
        .filter(
            Timesheet.organization_id == current_user.organization_id,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            Timesheet.status.in_(PENDING_TIMESHEET_STATUSES),
            project_scope,
        )
    )
    visible_user_ids = _visible_user_ids(filters, current_user)
    if visible_user_ids is not None:
        query = query.filter(Timesheet.user_id.in_(visible_user_ids) if visible_user_ids else False)
    if filters.department_ids:
        query = query.filter(User.department_id.in_(filters.department_ids))
    if filters.team_ids:
        query = query.join(TeamMember, TeamMember.user_id == Timesheet.user_id).filter(
            TeamMember.team_id.in_(filters.team_ids),
            TeamMember.is_active == True,
        )
    return int(query.scalar() or 0)


def _project_query(db: Session, filters: CatalogReportRequest, current_user: User):
    query = (
        db.query(Project)
        .options(joinedload(Project.client), joinedload(Project.project_manager))
        .filter(Project.organization_id == current_user.organization_id, Project.is_deleted == 0)
    )
    query = apply_assigned_project_scope(query, Project, current_user)
    if filters.project_ids:
        query = query.filter(Project.id.in_(filters.project_ids))
    if filters.client_ids:
        query = query.filter(Project.client_id.in_(filters.client_ids))
    return query


def _task_query(db: Session, filters: CatalogReportRequest, current_user: User):
    query = (
        db.query(Task)
        .join(Project, Task.project_id == Project.id)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .options(
            joinedload(Task.project).joinedload(Project.client),
            joinedload(Task.assignee),
            joinedload(Task.creator),
            joinedload(Task.reporter),
            joinedload(Task.task_status_ref),
            joinedload(Task.sprint),
            joinedload(Task.milestone),
        )
        .filter(
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            Task.is_deleted == 0,
        )
    )
    query = apply_assigned_project_scope(query, Project, current_user)
    if filters.project_ids:
        query = query.filter(Task.project_id.in_(filters.project_ids))
    if filters.client_ids:
        query = query.filter(Project.client_id.in_(filters.client_ids))
    if filters.user_ids and is_manager(current_user):
        query = query.filter(Task.assigned_to.in_(filters.user_ids))
    elif not is_manager(current_user):
        query = query.filter(Task.assigned_to == current_user.id)
    if filters.sprint_ids:
        query = query.filter(Task.sprint_id.in_(filters.sprint_ids))
    if filters.milestone_ids:
        query = query.filter(Task.milestone_id.in_(filters.milestone_ids))
    if filters.epic_ids:
        query = query.filter(Task.epic_id.in_(filters.epic_ids))
    tasks = query.all()
    if filters.statuses:
        wanted = {status.strip().lower().replace(" ", "_").replace("-", "_") for status in filters.statuses}
        tasks = [task for task in tasks if _status_slug(task) in wanted]
    return tasks


def _records_match_common(record: dict[str, Any], filters: CatalogReportRequest) -> bool:
    if filters.client_ids and record.get("client_id") not in filters.client_ids:
        return False
    if filters.sprint_ids and record.get("sprint_id") not in filters.sprint_ids:
        return False
    if filters.milestone_ids and record.get("milestone_id") not in filters.milestone_ids:
        return False
    if filters.epic_ids and str(record.get("epic_id") or "") not in {str(v) for v in filters.epic_ids}:
        return False
    if filters.billable is not None and bool(record.get("billable")) != bool(filters.billable):
        return False
    return True


def _collect_time_records(db: Session, filters: CatalogReportRequest, current_user: User) -> list[dict[str, Any]]:
    start, end = _date_range(filters, current_user)
    start_dt, end_dt = utc_naive_bounds_for_local_dates(start, end, current_user)
    project_ids = _visible_project_ids(db, filters, current_user)
    if project_ids == []:
        return []
    user_ids = _visible_user_ids(filters, current_user)
    records: list[dict[str, Any]] = []

    def add_record(
        *,
        source: str,
        source_key: str,
        entry_id: Any,
        timesheet_id: Any = None,
        entry_date: date,
        hours: Any,
        user: User | None,
        user_id: int | None,
        project: Project | None,
        task: Task | None,
        billable: bool,
        notes: str | None,
        approval_status: str | None = None,
        task_name_fallback: str | None = None,
    ) -> None:
        if project is None:
            return
        if user is None or getattr(user, "is_deleted", 0) != 0:
            return
        if task is not None and getattr(task, "is_deleted", 0) != 0:
            return
        if project.organization_id != current_user.organization_id or project.is_deleted != 0:
            return
        if project_ids is not None and int(project.id) not in project_ids:
            return
        if user_ids is not None and user_id is not None and int(user_id) not in user_ids:
            return
        rounded_hours = _round(hours)
        if rounded_hours <= 0:
            return
        task_status = _status_slug(task) if task is not None else "unassigned"
        record = {
            "source": source,
            "source_key": source_key,
            "entry_id": str(entry_id) if entry_id is not None else "",
            "timesheet_id": str(timesheet_id) if timesheet_id is not None else None,
            "date": entry_date,
            "hours": rounded_hours,
            "user_id": int(user_id) if user_id is not None else None,
            "employee": _user_name(user, user_id),
            "project_id": int(project.id),
            "project": project.name or f"Project {project.id}",
            "client_id": int(project.client_id) if project.client_id is not None else None,
            "client": project.client.name if getattr(project, "client", None) else "",
            "task_id": int(task.id) if task is not None else None,
            "task": task.name if task is not None else (task_name_fallback or "Unassigned task"),
            "task_status": task_status,
            "sprint_id": int(task.sprint_id) if task is not None and task.sprint_id is not None else None,
            "milestone_id": int(task.milestone_id) if task is not None and task.milestone_id is not None else None,
            "epic_id": str(task.epic_id) if task is not None and task.epic_id else None,
            "billable": bool(billable),
            "notes": notes or "",
            "approval_status": approval_status or "pending",
            "hourly_rate": _round(getattr(user, "hourly_rate", 0) if user is not None else 0),
        }
        if _records_match_common(record, filters):
            records.append(record)

    entry_query = (
        db.query(TimesheetEntry)
        .join(Project, TimesheetEntry.project_id == Project.id)
        .join(User, TimesheetEntry.user_id == User.id)
        .outerjoin(Task, TimesheetEntry.task_id == Task.id)
        .options(
            joinedload(TimesheetEntry.user),
            joinedload(TimesheetEntry.project).joinedload(Project.client),
            joinedload(TimesheetEntry.task),
        )
        .filter(
            TimesheetEntry.organization_id == current_user.organization_id,
            TimesheetEntry.is_deleted == 0,
            TimesheetEntry.date >= start,
            TimesheetEntry.date <= end,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
    )
    if project_ids is not None:
        entry_query = entry_query.filter(TimesheetEntry.project_id.in_(project_ids))
    if user_ids is not None:
        entry_query = entry_query.filter(TimesheetEntry.user_id.in_(user_ids))
    if filters.client_ids:
        entry_query = entry_query.filter(Project.client_id.in_(filters.client_ids))
    for entry in entry_query.all():
        approval_status = "approved" if entry.approved_at or entry.approved_by else "pending"
        if entry.rejection_reason:
            approval_status = "rejected"
        add_record(
            source="Timesheet Entry",
            source_key="timesheet_entry",
            entry_id=entry.id,
            entry_date=entry.date,
            hours=entry.hours_logged,
            user=entry.user,
            user_id=entry.user_id,
            project=entry.project,
            task=entry.task,
            billable=is_record_billable(entry.project, bool(entry.billable)),
            notes=entry.description,
            approval_status=approval_status,
            task_name_fallback=getattr(entry, "task_name", None),
        )

    log_query = (
        db.query(TimeLog)
        .join(User, TimeLog.user_id == User.id)
        .options(
            joinedload(TimeLog.user),
            joinedload(TimeLog.project).joinedload(Project.client),
            joinedload(TimeLog.task).joinedload(Task.project).joinedload(Project.client),
        )
        .filter(
            TimeLog.date >= start_dt,
            TimeLog.date < end_dt,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
    )
    if user_ids is not None:
        log_query = log_query.filter(TimeLog.user_id.in_(user_ids))
    for log in log_query.all():
        project = log.project or (log.task.project if log.task is not None else None)
        add_record(
            source="Time Log",
            source_key="time_log",
            entry_id=log.id,
            entry_date=organization_local_date(log.date, current_user),
            hours=log.hours,
            user=log.user,
            user_id=log.user_id,
            project=project,
            task=log.task,
            billable=is_record_billable(project, bool(log.is_billable)),
            notes=log.notes,
            approval_status="approved",
            task_name_fallback=getattr(log.task, "name", None) if log.task else None,
        )

    task_log_query = (
        db.query(TaskTimeLog, Task, Project, User)
        .join(Task, TaskTimeLog.task_id == Task.id)
        .join(Project, Task.project_id == Project.id)
        .outerjoin(User, TaskTimeLog.user_id == User.id)
        .filter(
            TaskTimeLog.is_deleted == 0,
            Task.is_deleted == 0,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
        )
    )
    if project_ids is not None:
        task_log_query = task_log_query.filter(Project.id.in_(project_ids))
    if user_ids is not None:
        task_log_query = task_log_query.filter(TaskTimeLog.user_id.in_(user_ids))
    if filters.client_ids:
        task_log_query = task_log_query.filter(Project.client_id.in_(filters.client_ids))
    for log, task, project, user in task_log_query.all():
        stamp = log.start_time or log.created_at or log.updated_at
        entry_date = organization_local_date(stamp, current_user)
        if entry_date is None or entry_date < start or entry_date > end:
            continue
        add_record(
            source="Task Time Log",
            source_key="task_time_log",
            entry_id=log.id,
            entry_date=entry_date,
            hours=log.duration,
            user=user,
            user_id=log.user_id,
            project=project,
            task=task,
            billable=is_record_billable(project),
            notes=log.description,
            approval_status="approved",
            task_name_fallback=getattr(task, "name", None) if task else None,
        )

    legacy_query = (
        db.query(TimeEntry)
        .join(Timesheet, TimeEntry.timesheet_id == Timesheet.id)
        .join(User, Timesheet.user_id == User.id)
        .options(
            joinedload(TimeEntry.project).joinedload(Project.client),
            joinedload(TimeEntry.task).joinedload(Task.project).joinedload(Project.client),
            joinedload(TimeEntry.timesheet).joinedload(Timesheet.user),
        )
        .filter(
            TimeEntry.day >= start,
            TimeEntry.day <= end,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
    )
    if user_ids is not None:
        legacy_query = legacy_query.filter(Timesheet.user_id.in_(user_ids))
    for entry in legacy_query.all():
        user = entry.timesheet.user if entry.timesheet is not None else None
        project = entry.project or (entry.task.project if entry.task is not None else None)
        add_record(
            source="Weekly Timesheet",
            source_key="weekly_timesheet",
            entry_id=entry.id,
            timesheet_id=entry.timesheet_id,
            entry_date=entry.day,
            hours=entry.hours,
            user=user,
            user_id=entry.timesheet.user_id if entry.timesheet is not None else None,
            project=project,
            task=entry.task,
            billable=is_record_billable(project),
            notes=entry.notes,
            approval_status=entry.timesheet.status if entry.timesheet is not None else "pending",
            task_name_fallback=getattr(entry, "task_name", None),
        )

    return records


def _group_records(records: list[dict[str, Any]], keys: list[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], dict[str, Any]] = {}
    for record in records:
        group_key = tuple(record.get(key) for key in keys)
        row = grouped.setdefault(group_key, {key: record.get(key) for key in keys} | {"hours": 0.0, "billable_hours": 0.0, "non_billable_hours": 0.0, "amount": 0.0})
        row["hours"] = _round(row["hours"] + record["hours"])
        if record.get("billable"):
            row["billable_hours"] = _round(row["billable_hours"] + record["hours"])
            row["amount"] = _money(row["amount"] + record["hours"] * record.get("hourly_rate", 0))
        else:
            row["non_billable_hours"] = _round(row["non_billable_hours"] + record["hours"])
    return sorted(grouped.values(), key=lambda row: tuple(str(row.get(key) or "") for key in keys))


def _period_label(entry_date: date, period: str) -> str:
    if period == "week":
        iso = entry_date.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if period == "month":
        return entry_date.strftime("%B %Y")
    return entry_date.isoformat()


def _timesheet_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    total_hours = _round(sum(record["hours"] for record in records))
    total_billable = _round(sum(record["hours"] for record in records if record["billable"]))
    total_non_billable = _round(total_hours - total_billable)

    if report_id == "timesheet-employee":
        rows = _group_records(records, ["employee", "project", "task"])
        columns = [_column("employee", "Employee"), _column("project", "Project"), _column("task", "Task"), _column("hours", "Hours Logged", "number", "right")]
    elif report_id == "timesheet-daily":
        for record in records:
            record["day"] = record["date"].isoformat()
        rows = _group_records(records, ["employee", "day"])
        columns = [_column("employee", "Employee"), _column("day", "Date", "date"), _column("hours", "Total Hours", "number", "right")]
    elif report_id == "timesheet-weekly":
        for record in records:
            record["week"] = _period_label(record["date"], "week")
        rows = _group_records(records, ["employee", "week"])
        columns = [_column("employee", "Employee"), _column("week", "Week"), _column("hours", "Total Hours", "number", "right")]
    elif report_id == "timesheet-monthly":
        for record in records:
            record["month"] = _period_label(record["date"], "month")
        rows = _group_records(records, ["employee", "month"])
        columns = [_column("employee", "Employee"), _column("month", "Month"), _column("hours", "Total Hours", "number", "right")]
    elif report_id == "timesheet-missing":
        logged_user_ids = {record["user_id"] for record in records if record.get("user_id")}
        query = db.query(User).options(joinedload(User.department)).filter(
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
        visible_user_ids = _visible_user_ids(filters, current_user)
        if visible_user_ids is not None:
            query = query.filter(User.id.in_(visible_user_ids))
        if filters.department_ids:
            query = query.filter(User.department_id.in_(filters.department_ids))
        rows = [
            {
                "employee": _user_name(user),
                "department": user.department.name if user.department else "",
                "status": "Missing",
            }
            for user in query.order_by(User.name.asc()).all()
            if int(user.id) not in logged_user_ids
        ]
        columns = [_column("employee", "Employee"), _column("department", "Department"), _column("status", "Status")]
    elif report_id == "timesheet-approval":
        entry_rows = [
            {
                "employee": record["employee"],
                "date": record["date"].isoformat(),
                "source": record["source"],
                "status": record["approval_status"].title(),
                "hours": record["hours"],
            }
            for record in records
        ]
        weekly = db.query(Timesheet).join(User, Timesheet.user_id == User.id).filter(
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
        )
        visible_user_ids = _visible_user_ids(filters, current_user)
        if visible_user_ids is not None:
            weekly = weekly.filter(Timesheet.user_id.in_(visible_user_ids))
        start, end = _date_range(filters, current_user)
        weekly = weekly.filter(Timesheet.week_starting >= start - timedelta(days=7), Timesheet.week_starting <= end)
        entry_rows.extend(
            {
                "employee": _user_name(sheet.user, sheet.user_id),
                "date": sheet.week_starting.isoformat(),
                "source": "Weekly Timesheet",
                "status": (sheet.status or "draft").title(),
                "hours": _round(sheet.total_hours),
            }
            for sheet in weekly.options(joinedload(Timesheet.user)).all()
        )
        rows = sorted(entry_rows, key=lambda row: (row["status"], row["employee"], row["date"]))
        if filters.statuses:
            wanted = {status.strip().lower() for status in filters.statuses}
            rows = [row for row in rows if row["status"].strip().lower() in wanted]
        columns = [_column("employee", "Employee"), _column("source", "Source"), _column("date", "Date/Week", "date"), _column("status", "Status"), _column("hours", "Hours", "number", "right")]
    elif report_id == "timesheet-billable":
        billable_records = [record for record in records if record["billable"]]
        rows = _group_records(billable_records, ["employee", "project"])
        columns = [_column("employee", "Employee"), _column("project", "Project"), _column("hours", "Billable Hours", "number", "right"), _column("amount", "Amount", "currency", "right")]
    else:
        non_billable_records = [record for record in records if not record["billable"]]
        for record in non_billable_records:
            text_value = f"{record.get('notes', '')} {record.get('task', '')}".lower()
            if "training" in text_value:
                record["category"] = "Training"
            elif "meeting" in text_value:
                record["category"] = "Meetings"
            else:
                record["category"] = "Internal Work"
        rows = _group_records(non_billable_records, ["category", "employee", "project"])
        columns = [_column("category", "Category"), _column("employee", "Employee"), _column("project", "Project"), _column("hours", "Non-Billable Hours", "number", "right")]

    status_counts = defaultdict(float)
    for record in records:
        status_counts["Billable" if record["billable"] else "Non-Billable"] += record["hours"]
    return _report(
        report_id=report_id,
        title=title,
        filters=filters,
        columns=columns,
        rows=rows,
        summary=[
            _summary("Rows", len(rows)),
            _summary("Total Hours", total_hours),
            _summary("Billable", total_billable, "success"),
            _summary("Non-Billable", total_non_billable, "warning"),
        ],
        charts=[{"label": label, "value": _round(value)} for label, value in status_counts.items()],
        source_notes=["Hours are aggregated from timesheet entries, weekly time entries, manual time logs, and task time logs."],
    )


def _task_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    tasks = _task_query(db, filters, current_user)
    today = organization_today(current_user)
    total = len(tasks)
    completed = sum(1 for task in tasks if _is_completed(task))
    overdue = [task for task in tasks if task.due_date and _as_date(task.due_date) and _as_date(task.due_date) < today and _is_open(task)]

    if report_id == "task-status":
        rows = [
            {"status": label, "task_count": count}
            for label, count in sorted(defaultdict(int, {
                status: sum(1 for task in tasks if _status_label(task.task_status_ref) == status)
                for status in {_status_label(task.task_status_ref) for task in tasks}
            }).items())
        ]
        columns = [_column("status", "Status"), _column("task_count", "Tasks", "number", "right")]
    elif report_id == "task-assignment":
        rows = [
            {
                "task": task.name,
                "assignee": _user_name(task.assignee, task.assigned_to) if task.assigned_to else "Unassigned",
                "reporter": _user_name(task.reporter, task.reporting_to) if task.reporting_to else "",
                "project": task.project.name if task.project else "",
                "task_id": int(task.id),
            }
            for task in tasks
        ]
        columns = [_column("task", "Task"), _column("assignee", "Assignee"), _column("reporter", "Reporter"), _column("project", "Project")]
    elif report_id == "task-aging":
        rows = [
            {
                "task": task.name,
                "project": task.project.name if task.project else "",
                "status": _status_label(task.task_status_ref),
                "days_open": max(0, (today - task.created_at.date()).days) if task.created_at else 0,
                "assignee": _user_name(task.assignee, task.assigned_to) if task.assigned_to else "Unassigned",
                "task_id": int(task.id),
            }
            for task in tasks
            if _is_open(task)
        ]
        columns = [_column("task", "Open Tasks"), _column("project", "Project"), _column("status", "Status"), _column("days_open", "Days Open", "number", "right"), _column("assignee", "Assignee")]
    elif report_id == "task-overdue":
        rows = [
            {
                "task": task.name,
                "project": task.project.name if task.project else "",
                "due_date": _as_date(task.due_date).isoformat() if _as_date(task.due_date) else "",
                "days_overdue": max(0, (today - _as_date(task.due_date)).days) if _as_date(task.due_date) else 0,
                "assignee": _user_name(task.assignee, task.assigned_to) if task.assigned_to else "Unassigned",
                "task_id": int(task.id),
            }
            for task in overdue
        ]
        columns = [_column("task", "Task"), _column("project", "Project"), _column("due_date", "Due Date Passed", "date"), _column("days_overdue", "Days Overdue", "number", "right"), _column("assignee", "Assignee")]
    elif report_id == "task-completion":
        grouped: dict[str, dict[str, Any]] = {}
        for task in tasks:
            project = task.project.name if task.project else "No Project"
            row = grouped.setdefault(project, {"project": project, "total_tasks": 0, "completed_tasks": 0, "completion_percent": 0})
            row["total_tasks"] += 1
            if _is_completed(task):
                row["completed_tasks"] += 1
        rows = []
        for row in grouped.values():
            row["completion_percent"] = round(row["completed_tasks"] / row["total_tasks"] * 100, 1) if row["total_tasks"] else 0
            rows.append(row)
        columns = [_column("project", "Project"), _column("completed_tasks", "Completed Tasks", "number", "right"), _column("total_tasks", "Total Tasks", "number", "right"), _column("completion_percent", "Completion %", "percent", "right")]
    else:
        action = ASSIGNMENT_ACTION_DELEGATED if report_id == "task-delegation" else ASSIGNMENT_ACTION_REJECTED
        query = (
            db.query(TaskAssignmentLog)
            .options(
                joinedload(TaskAssignmentLog.task).joinedload(Task.project),
                joinedload(TaskAssignmentLog.from_user),
                joinedload(TaskAssignmentLog.to_user),
            )
            .filter(TaskAssignmentLog.organization_id == current_user.organization_id, TaskAssignmentLog.action == action)
        )
        start, end = _date_range(filters, current_user)
        query = query.filter(TaskAssignmentLog.created_at >= datetime.combine(start, time.min), TaskAssignmentLog.created_at < datetime.combine(end + timedelta(days=1), time.min))
        project_ids = _visible_project_ids(db, filters, current_user)
        if project_ids is not None:
            query = query.join(Task, TaskAssignmentLog.task_id == Task.id).filter(Task.project_id.in_(project_ids))
        rows = []
        for log in query.order_by(TaskAssignmentLog.created_at.desc()).all():
            task = log.task
            rows.append({
                "task": task.name if task else f"Task {log.task_id}",
                "project": task.project.name if task and task.project else "",
                "delegated_by" if action == ASSIGNMENT_ACTION_DELEGATED else "rejected_by": _user_name(log.from_user, log.from_user_id),
                "delegated_to" if action == ASSIGNMENT_ACTION_DELEGATED else "assignee": _user_name(log.to_user, log.to_user_id),
                "reason": log.remarks or "",
                "date": log.created_at.date().isoformat() if log.created_at else "",
                "task_id": int(log.task_id) if log.task_id else None,
            })
        columns = (
            [_column("task", "Delegated Tasks"), _column("delegated_by", "Delegated By"), _column("delegated_to", "Delegated To"), _column("reason", "Reason"), _column("date", "Date", "date")]
            if action == ASSIGNMENT_ACTION_DELEGATED
            else [_column("task", "Rejected Tasks"), _column("assignee", "Assignee"), _column("rejected_by", "Rejected By"), _column("reason", "Rejection Reason"), _column("date", "Date", "date")]
        )

    return _report(
        report_id=report_id,
        title=title,
        filters=filters,
        columns=columns,
        rows=rows,
        summary=[
            _summary("Total Tasks", total),
            _summary("Completed", completed, "success"),
            _summary("Overdue", len(overdue), "danger"),
            _summary("Completion", round(completed / total * 100, 1) if total else 0),
        ],
        charts=[{"label": label, "value": count} for label, count in sorted({status: sum(1 for task in tasks if _status_label(task.task_status_ref) == status) for status in {_status_label(task.task_status_ref) for task in tasks}}.items())],
    )


def _hours_by_project(records: list[dict[str, Any]]) -> dict[int, float]:
    totals: dict[int, float] = defaultdict(float)
    for record in records:
        if record.get("project_id"):
            totals[int(record["project_id"])] += record["hours"]
    return {project_id: _round(hours) for project_id, hours in totals.items()}


def _expense_by_project(db: Session, current_user: User, filters: CatalogReportRequest) -> dict[int, float]:
    start, end = _date_range(filters, current_user)
    query = db.query(Expense).filter(
        Expense.organization_id == current_user.organization_id,
        Expense.project_id.isnot(None),
        Expense.created_at >= datetime.combine(start, time.min),
        Expense.created_at < datetime.combine(end + timedelta(days=1), time.min),
    )
    project_ids = _visible_project_ids(db, filters, current_user)
    if project_ids is not None:
        query = query.filter(Expense.project_id.in_(project_ids))
    totals: dict[int, float] = defaultdict(float)
    for expense in query.all():
        totals[int(expense.project_id)] += _money(expense.total_amount)
    return dict(totals)


def _structure_report(kind: str, report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    project_ids = _visible_project_ids(db, filters, current_user)
    tasks = _task_query(db, filters, current_user)
    if kind == "sprint":
        entities = db.query(Sprint).join(Project, Sprint.project_id == Project.id).filter(Sprint.organization_id == current_user.organization_id, Sprint.is_deleted == 0)
        if filters.sprint_ids:
            entities = entities.filter(Sprint.id.in_(filters.sprint_ids))
        if project_ids is not None:
            entities = entities.filter(Sprint.project_id.in_(project_ids))
        id_getter = lambda item: int(item.id)
        name_key = "sprint"
        date_field = "end_date"
    elif kind == "milestone":
        entities = db.query(Milestone).join(Project, Milestone.project_id == Project.id).filter(Milestone.is_deleted == 0)
        if filters.milestone_ids:
            entities = entities.filter(Milestone.id.in_(filters.milestone_ids))
        if project_ids is not None:
            entities = entities.filter(Milestone.project_id.in_(project_ids))
        id_getter = lambda item: int(item.id)
        name_key = "milestone"
        date_field = "due_date"
    else:
        entities = db.query(Epic).join(Project, Epic.project_id == Project.id).filter(Epic.is_deleted == 0)
        if filters.epic_ids:
            entities = entities.filter(Epic.id.in_(filters.epic_ids))
        if project_ids is not None:
            entities = entities.filter(Epic.project_id.in_(project_ids))
        id_getter = lambda item: str(item.id)
        name_key = "epic"
        date_field = "target_date"
    if kind == "sprint":
        entities = apply_assigned_project_scope(entities, Project, current_user).options(joinedload(Sprint.project)).all()
    elif kind == "milestone":
        entities = apply_assigned_project_scope(entities, Project, current_user).options(joinedload(Milestone.project)).all()
    else:
        entities = apply_assigned_project_scope(entities, Project, current_user).options(joinedload(Epic.project)).all()

    rows = []
    for entity in entities:
        entity_id = id_getter(entity)
        entity_tasks = [task for task in tasks if getattr(task, f"{kind}_id", None) == entity_id]
        entity_records = [record for record in records if record.get(f"{kind}_id") == entity_id]
        total_tasks = len(entity_tasks)
        completed_tasks = sum(1 for task in entity_tasks if _is_completed(task))
        planned_hours = _round(sum(float(task.estimated_hours or 0) for task in entity_tasks))
        actual_hours = _round(sum(record["hours"] for record in entity_records))
        completion = round(completed_tasks / total_tasks * 100, 1) if total_tasks else 0
        due_value = getattr(entity, date_field, None)
        delayed = bool(due_value and _as_date(due_value) and _as_date(due_value) < organization_today(current_user) and completion < 100)
        rows.append({
            name_key: entity.name,
            "project": entity.project.name if getattr(entity, "project", None) else "",
            "duration": f"{getattr(entity, 'start_date', None) or ''} - {getattr(entity, date_field, None) or ''}",
            "status": getattr(entity, "status", None) or ("Active" if getattr(entity, "status", 1) == 1 else "Inactive"),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "remaining_tasks": max(0, total_tasks - completed_tasks),
            "completion_percent": completion,
            "planned_hours": planned_hours,
            "actual_hours": actual_hours,
            "members": len({task.assigned_to for task in entity_tasks if task.assigned_to}),
            "workload": planned_hours,
            "on_time": "Delayed" if delayed else "On Time",
            "success_rate": completion,
        })

    include_unassigned = (
        kind == "sprint" and not filters.sprint_ids
    ) or (
        kind == "epic" and not filters.epic_ids
    )
    if include_unassigned:
        unassigned_project_ids = sorted(
            {
                int(task.project_id)
                for task in tasks
                if getattr(task, f"{kind}_id", None) is None
            }
            | {
                int(record["project_id"])
                for record in records
                if record.get(f"{kind}_id") is None and record.get("project_id") is not None
            }
        )
        for unassigned_project_id in unassigned_project_ids:
            entity_tasks = [
                task
                for task in tasks
                if int(task.project_id) == unassigned_project_id
                and getattr(task, f"{kind}_id", None) is None
            ]
            entity_records = [
                record
                for record in records
                if record.get("project_id") == unassigned_project_id
                and record.get(f"{kind}_id") is None
            ]
            project_name = next(
                (task.project.name for task in entity_tasks if getattr(task, "project", None)),
                next((str(record.get("project") or "") for record in entity_records), ""),
            )
            total_tasks = len(entity_tasks)
            completed_tasks = sum(1 for task in entity_tasks if _is_completed(task))
            planned_hours = _round(sum(float(task.estimated_hours or 0) for task in entity_tasks))
            actual_hours = _round(sum(record["hours"] for record in entity_records))
            completion = round(completed_tasks / total_tasks * 100, 1) if total_tasks else 0.0
            rows.append({
                name_key: f"No {kind.title()}",
                "project": project_name,
                "duration": "",
                "status": "Unassigned",
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "remaining_tasks": max(0, total_tasks - completed_tasks),
                "completion_percent": completion,
                "planned_hours": planned_hours,
                "actual_hours": actual_hours,
                "members": len({task.assigned_to for task in entity_tasks if task.assigned_to}),
                "workload": planned_hours,
                "on_time": "N/A",
                "success_rate": completion,
            })

    if report_id.endswith("summary"):
        columns = [_column(name_key, f"{kind.title()} Details"), _column("project", "Project"), _column("duration", "Duration"), _column("status", "Status")]
    elif report_id.endswith("progress"):
        columns = [_column(name_key, kind.title()), _column("completed_tasks", "Completed Tasks", "number", "right"), _column("remaining_tasks", "Remaining Tasks", "number", "right"), _column("completion_percent", "Progress %", "percent", "right")]
    elif report_id.endswith("hours"):
        columns = [_column(name_key, kind.title()), _column("planned_hours", "Planned Hours", "number", "right"), _column("actual_hours", "Actual Hours", "number", "right")]
    elif report_id.endswith("team"):
        columns = [_column(name_key, kind.title()), _column("members", "Members", "number", "right"), _column("workload", "Workload", "number", "right")]
    else:
        columns = [_column(name_key, kind.title()), _column("success_rate" if kind == "sprint" else "completion_percent", "Sprint Success Rate" if kind == "sprint" else "Completed %", "percent", "right"), _column("on_time", "On Time / Delayed")]

    return _report(
        report_id=report_id,
        title=title,
        filters=filters,
        columns=columns,
        rows=rows,
        summary=[_summary(kind.title() + "s", len(rows)), _summary("Tasks", sum(row["total_tasks"] for row in rows)), _summary("Completed", sum(row["completed_tasks"] for row in rows), "success"), _summary("Actual Hours", _round(sum(row["actual_hours"] for row in rows)))],
        charts=[{"label": row[name_key], "value": row.get("completion_percent", 0)} for row in rows[:8]],
    )


def _project_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    projects = _project_query(db, filters, current_user).all()
    records = _collect_time_records(db, filters, current_user)
    tasks = _task_query(db, filters, current_user)
    hours_by_project = _hours_by_project(records)
    expense_by_project = _expense_by_project(db, current_user, filters)
    rows = []
    for project in projects:
        project_tasks = [task for task in tasks if task.project_id == project.id]
        total_tasks = len(project_tasks)
        completed = sum(1 for task in project_tasks if _is_completed(task))
        progress = round(completed / total_tasks * 100, 1) if total_tasks else 0
        planned = _round(project.budget_hours or sum(float(task.estimated_hours or 0) for task in project_tasks))
        logged = hours_by_project.get(int(project.id), 0.0)
        cost = _money(expense_by_project.get(int(project.id), 0.0))
        overdue_count = sum(1 for task in project_tasks if task.due_date and _as_date(task.due_date) and _as_date(task.due_date) < organization_today(current_user) and _is_open(task))
        health = "Green" if overdue_count == 0 and progress >= 70 else "Amber" if overdue_count <= 2 else "Red"
        rows.append({
            "project": project.name,
            "client": project.client.name if project.client else "",
            "project_details": project.description or project.code or "",
            "progress": progress,
            "team_members": len({task.assigned_to for task in project_tasks if task.assigned_to}),
            "planned_hours": planned,
            "logged_hours": logged,
            "remaining_hours": _round(max(0, planned - logged)),
            "budget_cost": _money(project.budget_cost),
            "actual_cost": cost,
            "total_tasks": total_tasks,
            "completed_tasks": completed,
            "roles": "Manager, Contributor" if project_tasks else "",
            "health": health,
        })

    column_map = {
        "project-summary": [_column("project", "Project Details"), _column("client", "Client"), _column("progress", "Progress", "percent", "right"), _column("team_members", "Team Members", "number", "right")],
        "project-hours": [_column("project", "Project"), _column("planned_hours", "Planned Hours", "number", "right"), _column("logged_hours", "Logged Hours", "number", "right"), _column("remaining_hours", "Remaining Hours", "number", "right")],
        "project-cost": [_column("project", "Project"), _column("budget_cost", "Budget Cost", "currency", "right"), _column("actual_cost", "Actual Cost", "currency", "right")],
        "project-progress": [_column("project", "Project"), _column("total_tasks", "Total Tasks", "number", "right"), _column("completed_tasks", "Completed Tasks", "number", "right"), _column("progress", "Progress %", "percent", "right")],
        "project-team": [_column("project", "Project"), _column("team_members", "Team Members", "number", "right"), _column("roles", "Roles")],
        "project-health": [_column("project", "Project"), _column("health", "Green / Amber / Red"), _column("progress", "Progress", "percent", "right"), _column("total_tasks", "Total Tasks", "number", "right")],
    }
    return _report(report_id=report_id, title=title, filters=filters, columns=column_map[report_id], rows=rows, summary=[_summary("Projects", len(rows)), _summary("Tasks", sum(r["total_tasks"] for r in rows)), _summary("Logged Hours", _round(sum(r["logged_hours"] for r in rows))), _summary("Actual Cost", _money(sum(r["actual_cost"] for r in rows)))], charts=[{"label": row["project"], "value": row["progress"]} for row in rows[:8]])


def _resource_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    tasks = _task_query(db, filters, current_user)
    start, end = _date_range(filters, current_user)
    weeks = max(1.0, ((end - start).days + 1) / 7)
    team_user_ids: set[int] | None = None
    if filters.team_ids:
        team_user_ids = {
            int(user_id)
            for (user_id,) in db.query(TeamMember.user_id)
            .join(Team, TeamMember.team_id == Team.id)
            .filter(
                Team.organization_id == current_user.organization_id,
                TeamMember.team_id.in_(filters.team_ids),
                TeamMember.is_active == True,
            )
            .all()
        }
        records = [record for record in records if record.get("user_id") in team_user_ids]
        tasks = [task for task in tasks if task.assigned_to in team_user_ids]
    users = db.query(User).options(joinedload(User.department)).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0)
    visible_user_ids = _visible_user_ids(filters, current_user)
    if visible_user_ids is not None:
        users = users.filter(User.id.in_(visible_user_ids))
    visible_project_ids = _visible_project_ids(db, filters, current_user)
    if visible_project_ids is not None:
        scoped_user_ids = {
            int(user_id)
            for (user_id,) in db.query(ProjectUser.user_id).filter(
                ProjectUser.organization_id == current_user.organization_id,
                ProjectUser.project_id.in_(visible_project_ids) if visible_project_ids else False,
                ProjectUser.is_deleted == 0,
                ProjectUser.status == 1,
            ).all()
        }
        scoped_user_ids.update(
            int(manager_id)
            for (manager_id,) in db.query(Project.project_manager_id).filter(
                Project.id.in_(visible_project_ids) if visible_project_ids else False,
                Project.project_manager_id.isnot(None),
            ).all()
        )
        scoped_user_ids.update(
            int(task.assigned_to)
            for task in tasks
            if task.assigned_to is not None
        )
        scoped_user_ids.update(
            int(record["user_id"])
            for record in records
            if record.get("user_id") is not None
        )
        users = users.filter(User.id.in_(scoped_user_ids) if scoped_user_ids else False)
    if filters.department_ids:
        users = users.filter(User.department_id.in_(filters.department_ids))
    if team_user_ids is not None:
        users = users.filter(User.id.in_(team_user_ids))
    users = users.order_by(User.name.asc()).all()
    logged_by_user: dict[int, float] = defaultdict(float)
    for record in records:
        if record.get("user_id"):
            logged_by_user[int(record["user_id"])] += record["hours"]
    rows = []
    for user in users:
        user_tasks = [task for task in tasks if task.assigned_to == user.id]
        completed = sum(1 for task in user_tasks if _is_completed(task))
        capacity = _round(40 * weeks)
        logged = _round(logged_by_user.get(int(user.id), 0.0))
        assigned_capacity = _round(sum(float(task.estimated_hours or 0) for task in user_tasks))
        rows.append({
            "employee": _user_name(user),
            "department": user.department.name if user.department else "",
            "available_hours": capacity,
            "logged_hours": logged,
            "utilization_percent": round(logged / capacity * 100, 1) if capacity else 0,
            "tasks_assigned": len(user_tasks),
            "tasks_completed": completed,
            "available_capacity": capacity,
            "assigned_capacity": assigned_capacity,
        })
    if report_id == "team-utilization":
        by_dept: dict[str, dict[str, Any]] = {}
        for row in rows:
            dept = row["department"] or "No Department"
            group = by_dept.setdefault(dept, {"department": dept, "available_hours": 0.0, "logged_hours": 0.0, "utilization_percent": 0.0})
            group["available_hours"] += row["available_hours"]
            group["logged_hours"] += row["logged_hours"]
        rows = list(by_dept.values())
        for row in rows:
            row["available_hours"] = _round(row["available_hours"])
            row["logged_hours"] = _round(row["logged_hours"])
            row["utilization_percent"] = round(row["logged_hours"] / row["available_hours"] * 100, 1) if row["available_hours"] else 0
        columns = [_column("department", "Department Utilization"), _column("available_hours", "Available Hours", "number", "right"), _column("logged_hours", "Logged Hours", "number", "right"), _column("utilization_percent", "Utilization %", "percent", "right")]
    elif report_id == "workload":
        columns = [_column("employee", "Employee"), _column("tasks_assigned", "Tasks Assigned", "number", "right"), _column("tasks_completed", "Tasks Completed", "number", "right")]
    elif report_id == "resource-capacity":
        columns = [_column("employee", "Employee"), _column("available_capacity", "Available Capacity", "number", "right"), _column("assigned_capacity", "Assigned Capacity", "number", "right")]
    elif report_id == "employee-productivity":
        columns = [_column("employee", "Employee"), _column("logged_hours", "Hours Logged", "number", "right"), _column("tasks_completed", "Tasks Completed", "number", "right")]
    else:
        columns = [_column("employee", "Employee"), _column("available_hours", "Available Hours", "number", "right"), _column("logged_hours", "Logged Hours", "number", "right"), _column("utilization_percent", "Utilization %", "percent", "right")]
    report_title = "Department Utilization Report" if report_id == "team-utilization" else title
    source_notes = ["Utilization is grouped by department."] if report_id == "team-utilization" else []
    return _report(report_id=report_id, title=report_title, filters=filters, columns=columns, rows=rows, summary=[_summary("Rows", len(rows)), _summary("Logged Hours", _round(sum(r.get("logged_hours", 0) for r in rows))), _summary("Assigned Tasks", sum(r.get("tasks_assigned", 0) for r in rows)), _summary("Completed Tasks", sum(r.get("tasks_completed", 0) for r in rows))], charts=[{"label": row.get("employee") or row.get("department"), "value": row.get("utilization_percent", 0)} for row in rows[:8]], source_notes=source_notes)


def _client_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    projects = _project_query(db, filters, current_user).all()
    clients = db.query(Client).filter(Client.organization_id == current_user.organization_id, Client.is_deleted == 0)
    visible_project_ids = _visible_project_ids(db, filters, current_user)
    if visible_project_ids is not None:
        visible_client_ids = {
            int(client_id)
            for (client_id,) in db.query(Project.client_id).filter(
                Project.id.in_(visible_project_ids) if visible_project_ids else False,
                Project.client_id.isnot(None),
            ).all()
        }
        clients = clients.filter(Client.id.in_(visible_client_ids) if visible_client_ids else False)
    if filters.client_ids:
        clients = clients.filter(Client.id.in_(filters.client_ids))
    client_rows = []
    for client in clients.order_by(Client.name.asc()).all():
        client_projects = [project for project in projects if project.client_id == client.id]
        client_records = [record for record in records if record.get("client_id") == client.id]
        hours = _round(sum(record["hours"] for record in client_records))
        billable_hours = _round(sum(record["hours"] for record in client_records if record["billable"]))
        amount = _money(sum(record["hours"] * record.get("hourly_rate", 0) for record in client_records if record["billable"]))
        client_rows.append({
            "client": client.name,
            "client_details": client.contact_person or client.email or client.client_id,
            "projects": len(client_projects),
            "projects_under_client": ", ".join(project.name for project in client_projects[:4]),
            "hours_consumed": hours,
            "billable_hours": billable_hours,
            "amount": amount,
        })
    column_map = {
        "client-summary": [_column("client", "Client Details"), _column("projects", "Projects", "number", "right"), _column("client_details", "Contact")],
        "client-project": [_column("client", "Client"), _column("projects_under_client", "Projects Under Client"), _column("projects", "Project Count", "number", "right")],
        "client-hours": [_column("client", "Client"), _column("hours_consumed", "Hours Consumed", "number", "right")],
        "client-billing": [_column("client", "Client"), _column("billable_hours", "Billable Hours", "number", "right"), _column("amount", "Amount", "currency", "right")],
    }
    return _report(report_id=report_id, title=title, filters=filters, columns=column_map[report_id], rows=client_rows, summary=[_summary("Clients", len(client_rows)), _summary("Projects", sum(r["projects"] for r in client_rows)), _summary("Hours", _round(sum(r["hours_consumed"] for r in client_rows))), _summary("Billable Amount", _money(sum(r["amount"] for r in client_rows)))], charts=[{"label": row["client"], "value": row.get("hours_consumed", 0)} for row in client_rows[:8]])


def _billing_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    start, end = _date_range(filters, current_user)
    start_dt, end_dt = utc_naive_bounds_for_local_dates(start, end, current_user)
    invoice_query = db.query(Invoice).options(joinedload(Invoice.client), joinedload(Invoice.project)).filter(
        Invoice.organization_id == current_user.organization_id,
        Invoice.is_deleted == 0,
    )
    if filters.invoice_statuses:
        invoice_query = invoice_query.filter(Invoice.invoice_status.in_(filters.invoice_statuses))
    if filters.client_ids:
        invoice_query = invoice_query.filter(Invoice.client_id.in_(filters.client_ids))
    visible_project_ids = _visible_project_ids(db, filters, current_user)
    if visible_project_ids is not None:
        invoice_query = invoice_query.filter(Invoice.project_id.in_(visible_project_ids) if visible_project_ids else False)
    if report_id == "revenue":
        invoice_query = invoice_query.filter(
            func.lower(func.trim(Invoice.invoice_status)) == "paid",
            or_(
                and_(Invoice.paid_at.isnot(None), Invoice.paid_at >= start_dt, Invoice.paid_at < end_dt),
                and_(Invoice.paid_at.is_(None), Invoice.issue_date >= start, Invoice.issue_date <= end),
            ),
        )
    else:
        invoice_query = invoice_query.filter(
            or_(Invoice.issue_date.is_(None), and_(Invoice.issue_date >= start, Invoice.issue_date <= end))
        )
    invoices = invoice_query.order_by(Invoice.issue_date.desc(), Invoice.id.desc()).all()

    if report_id == "invoice-summary":
        rows = [{"invoice_number": invoice.invoice_number, "client": invoice.client.name if invoice.client else "", "project": invoice.project.name if invoice.project else "", "amount": _money(invoice.total_amount), "status": (invoice.invoice_status or "draft").title(), "due_date": _as_date(invoice.due_date).isoformat() if _as_date(invoice.due_date) else ""} for invoice in invoices]
        columns = [_column("invoice_number", "Invoice Number"), _column("client", "Client"), _column("project", "Project"), _column("amount", "Amount", "currency", "right"), _column("status", "Status"), _column("due_date", "Due Date", "date")]
    elif report_id == "invoice-status":
        counts = {status: sum(1 for invoice in invoices if (invoice.invoice_status or "draft") == status) for status in INVOICE_STATUSES}
        rows = [{"status": status.title(), "count": count} for status, count in counts.items()]
        columns = [_column("status", "Draft / Sent / Paid / Overdue"), _column("count", "Invoices", "number", "right")]
    elif report_id == "billing-billable-hours":
        rows = _group_records([record for record in records if record["billable"]], ["client", "project"])
        columns = [_column("client", "Client Wise"), _column("project", "Project Wise"), _column("hours", "Billable Hours", "number", "right"), _column("amount", "Amount", "currency", "right")]
    elif report_id == "revenue":
        revenue_by_month: dict[tuple[int, int], float] = defaultdict(float)
        for invoice in invoices:
            key_date = organization_local_date(invoice.paid_at, current_user) or _as_date(invoice.issue_date)
            if key_date and start <= key_date <= end:
                revenue_by_month[(key_date.year, key_date.month)] += _money(invoice.total_amount)
        rows = [
            {
                "month": date(year, month, 1).strftime("%B %Y"),
                "monthly_revenue": _money(value),
            }
            for (year, month), value in sorted(revenue_by_month.items())
        ]
        columns = [
            _column("month", "Month"),
            _column("monthly_revenue", "Monthly Revenue", "currency", "right"),
        ]
    else:
        expense_by_project = _expense_by_project(db, current_user, filters)
        rows_by_project = _group_records([record for record in records if record["billable"]], ["project"])
        for row in rows_by_project:
            project = next((record for record in records if record.get("project") == row["project"]), None)
            project_id = project.get("project_id") if project else None
            revenue = _money(row.get("amount", 0))
            cost = _money(expense_by_project.get(int(project_id), 0.0) if project_id else 0)
            row["revenue"] = revenue
            row["cost"] = cost
            row["profit"] = _money(revenue - cost)
        rows = rows_by_project
        columns = [_column("project", "Project"), _column("revenue", "Revenue", "currency", "right"), _column("cost", "Cost", "currency", "right"), _column("profit", "Profit", "currency", "right")]

    if report_id == "revenue":
        revenue_total = _money(sum(row["monthly_revenue"] for row in rows))
        revenue_label = "Annual Revenue" if start.year == end.year else "Selected-period Revenue"
        summary = [
            _summary("Paid Invoices", len(invoices), "success"),
            _summary("Months", len(rows)),
            _summary(revenue_label, revenue_total, "success"),
        ]
        charts = [{"label": row["month"], "value": row["monthly_revenue"]} for row in rows]
    else:
        summary = [
            _summary("Invoices", len(invoices)),
            _summary("Rows", len(rows)),
            _summary("Amount", _money(sum(row.get("amount", row.get("revenue", 0)) for row in rows))),
            _summary("Paid", sum(1 for invoice in invoices if invoice.invoice_status == "paid"), "success"),
        ]
        charts = [
            {
                "label": row.get("status") or row.get("month") or row.get("project") or row.get("client"),
                "value": row.get("count", row.get("amount", row.get("revenue", 0))),
            }
            for row in rows[:8]
        ]
    return _report(
        report_id=report_id,
        title=title,
        filters=filters,
        columns=columns,
        rows=rows,
        summary=summary,
        charts=charts,
    )


def _management_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    records = _collect_time_records(db, filters, current_user)
    tasks = _task_query(db, filters, current_user)
    projects = _project_query(db, filters, current_user).all()
    active_projects = [project for project in projects if project.status == 1]
    users = db.query(User).filter(
        User.organization_id == current_user.organization_id,
        User.is_deleted == 0,
        User.status == 1,
    ).count()
    completed = sum(1 for task in tasks if _is_completed(task))
    total_hours = _round(sum(record["hours"] for record in records))
    recognized_revenue_report = _billing_report("revenue", "Revenue Report", filters, db, current_user)
    revenue = _money(sum(row.get("monthly_revenue", 0) for row in recognized_revenue_report["rows"]))

    if report_id == "dashboard-summary":
        pending_timesheets = _pending_timesheet_count_for_filters(
            db,
            filters,
            current_user,
            [int(project.id) for project in projects],
        )
        rows = [
            {"metric": "Active Projects", "value": len(active_projects)},
            {"metric": "Active Users", "value": users},
            {"metric": "Pending Timesheets", "value": pending_timesheets},
        ]
        columns = [_column("metric", "Metric"), _column("value", "Value", "number", "right")]
    elif report_id == "organization-performance":
        rows = [{"metric": "Total Projects", "value": len(projects)}, {"metric": "Total Hours", "value": total_hours}, {"metric": "Revenue", "value": revenue}]
        columns = [_column("metric", "Metric"), _column("value", "Value", "number", "right")]
    elif report_id == "department-performance":
        rows = _resource_report("team-utilization", title, filters, db, current_user)["rows"]
        columns = [_column("department", "Department"), _column("logged_hours", "Hours", "number", "right"), _column("utilization_percent", "Utilization", "percent", "right")]
    elif report_id == "manager-performance":
        grouped: dict[str, dict[str, Any]] = {}
        for project in projects:
            manager = _user_name(project.project_manager, project.project_manager_id)
            row = grouped.setdefault(manager, {"manager": manager, "projects_managed": 0, "team_utilization": 0.0})
            row["projects_managed"] += 1
        rows = list(grouped.values())
        columns = [_column("manager", "Manager"), _column("projects_managed", "Projects Managed", "number", "right"), _column("team_utilization", "Team Utilization", "percent", "right")]
    else:
        rows = [
            {"kpi": "High-Level KPIs", "value": f"{len(projects)} projects, {users} users"},
            {"kpi": "Trends", "value": f"{total_hours} hours logged"},
            {"kpi": "Risks", "value": f"{sum(1 for task in tasks if task.due_date and _as_date(task.due_date) and _as_date(task.due_date) < organization_today(current_user) and _is_open(task))} overdue tasks"},
        ]
        columns = [_column("kpi", "KPI"), _column("value", "Value")]

    return _report(report_id=report_id, title=title, filters=filters, columns=columns, rows=rows, summary=[_summary("Projects", len(projects)), _summary("Users", users), _summary("Hours", total_hours), _summary("Revenue", revenue)], charts=[{"label": "Completed Tasks", "value": completed}, {"label": "Open Tasks", "value": max(0, len(tasks) - completed)}])


def _dispatch_report(report_id: str, title: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    if report_id in {"invoice-summary", "invoice-status", "billing-billable-hours", "revenue", "project-profitability"}:
        return _billing_report(report_id, title, filters, db, current_user)
    if report_id.startswith("timesheet-"):
        return _timesheet_report(report_id, title, filters, db, current_user)
    if report_id.startswith("task-"):
        return _task_report(report_id, title, filters, db, current_user)
    if report_id.startswith("project-"):
        return _project_report(report_id, title, filters, db, current_user)
    if report_id.startswith("sprint-"):
        return _structure_report("sprint", report_id, title, filters, db, current_user)
    if report_id.startswith("milestone-"):
        return _structure_report("milestone", report_id, title, filters, db, current_user)
    if report_id.startswith("epic-"):
        return _structure_report("epic", report_id, title, filters, db, current_user)
    if report_id in {"user-utilization", "team-utilization", "workload", "resource-capacity", "employee-productivity"}:
        return _resource_report(report_id, title, filters, db, current_user)
    if report_id.startswith("client-"):
        return _client_report(report_id, title, filters, db, current_user)
    return _management_report(report_id, title, filters, db, current_user)


def _report_def(number: str, report_id: str, title: str, fields: list[str], description: str = "") -> dict[str, Any]:
    return {"number": number, "id": report_id, "title": title, "description": description or title, "filter_keys": fields}


REPORT_CATALOG: list[dict[str, Any]] = [
    {"id": "timesheet", "title": "Timesheet Reports", "description": "Hours, missing logs, approvals, and billability.", "reports": [
        _report_def("1.1", "timesheet-employee", "Employee Timesheet Report", ["date_range", "users", "projects"]),
        _report_def("1.2", "timesheet-daily", "Daily Timesheet Report", ["date_range", "users"]),
        _report_def("1.3", "timesheet-weekly", "Weekly Timesheet Report", ["date_range", "users"]),
        _report_def("1.4", "timesheet-monthly", "Monthly Timesheet Report", ["date_range", "users"]),
        _report_def("1.5", "timesheet-missing", "Missing Timesheet Report", ["date_range", "users", "departments"]),
        _report_def("1.6", "timesheet-approval", "Timesheet Approval Report", ["date_range", "users", "projects", "statuses"]),
        _report_def("1.7", "timesheet-billable", "Billable Hours Report", ["date_range", "users", "projects", "clients"]),
        _report_def("1.8", "timesheet-non-billable", "Non-Billable Hours Report", ["date_range", "users", "projects"]),
    ]},
    {"id": "task", "title": "Task Reports", "description": "Status, assignment, aging, overdue, completion, delegation, and rejection.", "reports": [
        _report_def("2.1", "task-status", "Task Status Report", ["projects", "users", "statuses"]),
        _report_def("2.2", "task-assignment", "Task Assignment Report", ["projects", "users"]),
        _report_def("2.3", "task-aging", "Task Aging Report", ["projects", "users", "statuses"]),
        _report_def("2.4", "task-overdue", "Overdue Tasks Report", ["projects", "users"]),
        _report_def("2.5", "task-completion", "Task Completion Report", ["projects", "users", "statuses"]),
        _report_def("2.6", "task-delegation", "Task Delegation Report", ["date_range", "projects", "users"]),
        _report_def("2.7", "task-rejection", "Task Rejection Report", ["date_range", "projects", "users"]),
    ]},
    {"id": "project", "title": "Project Reports", "description": "Project health, team, progress, hours, and cost.", "reports": [
        _report_def("3.1", "project-summary", "Project Summary Report", ["projects", "clients"]),
        _report_def("3.2", "project-hours", "Project Hours Report", ["date_range", "projects", "clients"]),
        _report_def("3.3", "project-cost", "Project Cost Report", ["date_range", "projects", "clients"]),
        _report_def("3.4", "project-progress", "Project Progress Report", ["projects", "clients"]),
        _report_def("3.5", "project-team", "Project Team Report", ["projects", "clients"]),
        _report_def("3.6", "project-health", "Project Health Report", ["projects", "clients"]),
    ]},
    {"id": "sprint", "title": "Sprint Reports", "description": "Sprint progress, hours, team workload, and completion.", "reports": [
        _report_def("4.1", "sprint-summary", "Sprint Summary Report", ["projects", "sprints"]),
        _report_def("4.2", "sprint-progress", "Sprint Progress Report", ["projects", "sprints"]),
        _report_def("4.3", "sprint-hours", "Sprint Hours Report", ["date_range", "projects", "sprints"]),
        _report_def("4.4", "sprint-team", "Sprint Team Report", ["projects", "sprints", "users"]),
        _report_def("4.5", "sprint-completion", "Sprint Completion Report", ["projects", "sprints"]),
    ]},
    {"id": "milestone", "title": "Milestone Reports", "description": "Milestone due dates, progress, hours, and delivery.", "reports": [
        _report_def("5.1", "milestone-summary", "Milestone Summary Report", ["projects", "milestones"]),
        _report_def("5.2", "milestone-progress", "Milestone Progress Report", ["projects", "milestones"]),
        _report_def("5.3", "milestone-hours", "Milestone Hours Report", ["date_range", "projects", "milestones"]),
        _report_def("5.4", "milestone-completion", "Milestone Completion Report", ["projects", "milestones"]),
    ]},
    {"id": "epic", "title": "Epic Reports", "description": "Epic status, progress, and hours.", "reports": [
        _report_def("6.1", "epic-summary", "Epic Summary Report", ["projects", "epics"]),
        _report_def("6.2", "epic-progress", "Epic Progress Report", ["projects", "epics"]),
        _report_def("6.3", "epic-hours", "Epic Hours Report", ["date_range", "projects", "epics"]),
    ]},
    {"id": "resource", "title": "Resource Reports", "description": "Utilization, workload, capacity, and productivity.", "reports": [
        _report_def("7.1", "user-utilization", "User Utilization Report", ["date_range", "users", "departments"]),
        _report_def("7.2", "team-utilization", "Department Utilization Report", ["date_range", "teams", "departments"], "Department-grouped utilization with optional team filters."),
        _report_def("7.3", "workload", "Workload Report", ["projects", "users", "departments"]),
        _report_def("7.4", "resource-capacity", "Resource Capacity Report", ["projects", "users", "departments"]),
        _report_def("7.5", "employee-productivity", "Employee Productivity Report", ["date_range", "users", "departments"]),
    ]},
    {"id": "client", "title": "Client Reports", "description": "Client projects, consumed hours, and billing.", "reports": [
        _report_def("8.1", "client-summary", "Client Summary Report", ["clients"]),
        _report_def("8.2", "client-project", "Client Project Report", ["clients", "projects"]),
        _report_def("8.3", "client-hours", "Client Hours Report", ["date_range", "clients", "projects"]),
        _report_def("8.4", "client-billing", "Client Billing Report", ["date_range", "clients", "projects"]),
    ]},
    {"id": "billing", "title": "Billing Reports", "description": "Invoices, billable hours, revenue, and profitability.", "reports": [
        _report_def("9.1", "invoice-summary", "Invoice Summary Report", ["date_range", "clients", "invoice_statuses"]),
        _report_def("9.2", "invoice-status", "Invoice Status Report", ["date_range", "clients", "invoice_statuses"]),
        _report_def("9.3", "billing-billable-hours", "Billable Hours Report", ["date_range", "clients", "projects"]),
        _report_def("9.4", "revenue", "Revenue Report", ["date_range", "clients", "invoice_statuses"]),
        _report_def("9.5", "project-profitability", "Project Profitability Report", ["date_range", "projects", "clients"]),
    ]},
    {"id": "management", "title": "Management Reports", "description": "Dashboard, organizational, departmental, manager, and executive KPIs.", "reports": [
        _report_def("10.1", "dashboard-summary", "Dashboard Summary Report", ["date_range"]),
        _report_def("10.2", "organization-performance", "Organization Performance Report", ["date_range"]),
        _report_def("10.3", "department-performance", "Department Performance Report", ["date_range", "departments"]),
        _report_def("10.4", "manager-performance", "Manager Performance Report", ["date_range", "users"]),
        _report_def("10.5", "executive-summary", "Executive Summary Report", ["date_range"]),
    ]},
]


REPORT_INDEX = {
    report["id"]: report
    for module in REPORT_CATALOG
    for report in module["reports"]
}


def get_catalog() -> list[dict[str, Any]]:
    return REPORT_CATALOG


def build_catalog_report(report_id: str, filters: CatalogReportRequest, db: Session, current_user: User) -> dict[str, Any]:
    report = REPORT_INDEX.get(report_id)
    if report is None:
        raise HTTPException(status_code=400, detail="Unknown report type")
    return _dispatch_report(report_id, report["title"], filters, db, current_user)


def report_export_table(report: dict[str, Any]) -> tuple[list[str], list[list[Any]]]:
    columns = report.get("columns") or []
    headers = [column.get("label", column.get("key", "")) for column in columns]
    rows = []
    for row in report.get("rows") or []:
        rows.append([row.get(column.get("key"), "") for column in columns])
    return headers, rows
