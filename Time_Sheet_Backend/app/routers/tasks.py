"""Task CRUD router with pagination, sorting, and search."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, subqueryload

from app.constants import (
    ASSIGNMENT_ACCEPTED,
    ASSIGNMENT_ACTION_ACCEPTED,
    ASSIGNMENT_ACTION_DELEGATED,
    ASSIGNMENT_ACTION_REJECTED,
    ASSIGNMENT_PENDING,
    ASSIGNMENT_REJECTED,
    TASK_ACCEPTED,
    TASK_ASSIGNED,
    TASK_DELEGATED,
    TASK_REJECTED,
)
from app.database import get_db
from app.models import ActivityLog, ManagedEpic, Milestone, Project, ProjectUser, Sprint, Task, TaskAssignmentLog, TaskStatusBoard, TaskStatusLog, TimeLog, User
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_task,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import (
    PaginatedResponse,
    TaskAssignmentDelegateRequest,
    TaskAssignmentLogResponse,
    TaskAssignmentRemarksRequest,
    TaskCreate,
    TaskGroupedResponse,
    TaskResponse,
    TaskUpdate,
)
from app.services.notification_service import NotificationService
from app.services.email_service import send_task_assigned_email
from app.services.task_notification_mail_service import task_notification_mail_service
from app.services.metric_contract import COMPLETED_STATUS_SLUGS, normalize_metric_key
from app.utils import get_current_active_user
from app.utils.role_guards import assigned_project_condition, can_manage_project_setup, is_organization_admin, is_project_user_role, project_feature_enabled_condition, require_project_feature
from app.utils.soft_delete import active_query, soft_delete

router = APIRouter()


def _validate_task_dates(start_date, due_date) -> None:
    """Raise 400 if start_date is after due_date."""
    if start_date is None or due_date is None:
        return
    # Accept both datetime objects and ISO date strings.
    def _to_date(v):
        if isinstance(v, datetime):
            return v.date() if hasattr(v, "date") else v
        try:
            return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None
    sd = _to_date(start_date)
    dd = _to_date(due_date)
    if sd is not None and dd is not None and sd > dd:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after due_date",
        )


def _user_display_name(user: User | None) -> str:
    if user is None:
        return "Someone"
    return user.name or user.full_name or user.email or "Someone"


def _get_project_or_404(db: Session, project_id: int) -> Project:
    project = active_query(db, Project).filter(Project.id == project_id).first()
    if project is None or project.organization_id != current_org_id():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")
    return project


def _require_project_access(db: Session, project: Project, current_user: User) -> None:
    if is_organization_admin(current_user):
        return
    if project.project_manager_id == current_user.id:
        return
    membership = (
        db.query(ProjectUser.id)
        .filter(
            ProjectUser.project_id == project.id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.organization_id == project.organization_id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        )
        .first()
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this project")


def _get_milestone_if_valid(db: Session, milestone_id: int | None, project_id: int) -> None:
    if milestone_id is None:
        return
    milestone = active_query(db, Milestone).filter(Milestone.id == milestone_id).first()
    if milestone is None or milestone.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid milestone_id")


def _get_project_user_if_valid(
    db: Session,
    user_id: int | None,
    project_id: int | None,
    field_name: str,
    current_user: User | None = None,
) -> None:
    if user_id is None:
        return
    user = (
        active_query(db, User)
        .filter(User.id == user_id, User.organization_id == current_org_id())
        .first()
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid {field_name}")
    if current_user is not None and is_organization_admin(current_user):
        return
    if project_id is None:
        return
    project = _get_project_or_404(db, project_id)
    member_count = (
        db.query(ProjectUser.id)
        .filter(ProjectUser.project_id == project_id, ProjectUser.organization_id == current_org_id(), ProjectUser.is_deleted == 0)
        .count()
    )
    if member_count == 0:
        return
    membership = (
        db.query(ProjectUser.id)
        .filter(
            ProjectUser.project_id == project_id,
            ProjectUser.user_id == user_id,
            ProjectUser.organization_id == current_org_id(),
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        )
        .first()
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field_name} must belong to the selected project")


def _get_assignee_if_valid(
    db: Session,
    assigned_to: int | None,
    project_id: int | None = None,
    current_user: User | None = None,
) -> None:
    if assigned_to is None:
        return
    _get_project_user_if_valid(db, assigned_to, project_id, "assigned_to", current_user)


def _get_reporter_if_valid(
    db: Session,
    reporting_to: int | None,
    project_id: int | None = None,
    current_user: User | None = None,
) -> None:
    if reporting_to is None:
        return
    _get_project_user_if_valid(db, reporting_to, project_id, "reporting_to", current_user)


def _get_sprint_if_valid(db: Session, sprint_id: int | None, project_id: int) -> None:
    if sprint_id is None:
        return
    sprint = active_query(db, Sprint).filter(
        Sprint.id == sprint_id,
        Sprint.organization_id == current_org_id(),
    ).first()
    if sprint is None or sprint.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid sprint_id")


def _get_epic_if_valid(db: Session, epic_id: str | None, project_id: int) -> None:
    if epic_id is None:
        return
    epic = db.query(ManagedEpic).join(Project, ManagedEpic.project_id == Project.id).filter(
        ManagedEpic.id == epic_id,
        ManagedEpic.project_id == project_id,
        ManagedEpic.is_deleted == 0,
        Project.organization_id == current_org_id(),
    ).first()
    if epic is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid epic_id")


def _get_task_status_if_valid(db: Session, status_id: int | None) -> None:
    if status_id is None:
        return
    ts = active_query(db, TaskStatusBoard).filter(
        TaskStatusBoard.id == status_id,
        TaskStatusBoard.organization_id == current_org_id(),
    ).first()
    if ts is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid status_id")


def _get_default_task_status_id(db: Session) -> int | None:
    default_status = (
        active_query(db, TaskStatusBoard)
        .filter(TaskStatusBoard.organization_id == current_org_id())
        .order_by(TaskStatusBoard.sequence.asc(), TaskStatusBoard.id.asc())
        .first()
    )
    return default_status.id if default_status else None


def _task_query(db: Session, current_user: User | None = None):
    query = (
        active_query(db, Task)
        .join(Project, Task.project_id == Project.id)
        .filter(Project.organization_id == current_org_id(), Project.is_deleted == 0)
        .options(
            joinedload(Task.project),
            joinedload(Task.milestone),
            joinedload(Task.assignee),
            joinedload(Task.creator),
            joinedload(Task.reporter),
            joinedload(Task.parent_task),
            joinedload(Task.sprint),
            joinedload(Task.task_status_ref),
            # Use subqueryload for one-to-many collections to avoid Cartesian product
            subqueryload(Task.attachments),
            subqueryload(Task.timesheet_entries),
            subqueryload(Task.time_entries),
            subqueryload(Task.task_time_logs),
        )
    )
    if current_user is not None:
        if not is_organization_admin(current_user):
            # All non-admins are scoped to projects they belong to. Personal
            # task predicates (assigned_to / created_by / reporting_to) must be
            # AND'ed with the project scope — never OR'ed — otherwise a project
            # admin or project user could see tasks in projects they have no
            # access to, just because their user id happens to appear on the
            # task row (cross-project information leak).
            project_scope = assigned_project_condition(Project, current_user)
            if not is_project_user_role(current_user):
                project_scope = or_(project_scope, Project.project_manager_id == current_user.id)
            query = query.filter(project_feature_enabled_condition(Project, "task"))
            if is_project_user_role(current_user):
                # Project users see ONLY tasks within their assigned projects
                # AND directly involving them (assignee / creator / reporter).
                query = query.filter(
                    project_scope,
                    or_(
                        Task.assigned_to == current_user.id,
                        Task.created_by == current_user.id,
                        Task.reporting_to == current_user.id,
                    ),
                )
            else:
                # Project admins / managers see every task in projects they
                # manage or are members of. No personal-task escape hatch.
                query = query.filter(project_scope)
    return query


def _get_task_or_404(db: Session, task_id: int, current_user: User | None = None) -> Task:
    task = _task_query(db, current_user).filter(Task.id == task_id).first()
    if task is None:
        if _get_org_task(db, task_id) is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this task",
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


def _get_org_task(db: Session, task_id: int) -> Task | None:
    return (
        active_query(db, Task)
        .join(Project, Task.project_id == Project.id)
        .filter(
            Task.id == task_id,
            Project.organization_id == current_org_id(),
        )
        .first()
    )


def _next_activity_log_id(db: Session) -> int | None:
    if db.get_bind().dialect.name != "sqlite":
        return None
    return int(db.query(func.coalesce(func.max(ActivityLog.id), 0)).scalar() or 0) + 1


def _can_mutate_task(db: Session, task: Task, current_user: User) -> bool:
    if is_organization_admin(current_user):
        return True
    if task.project is not None and task.project.project_manager_id == current_user.id:
        return True
    if task.created_by == current_user.id or task.assigned_to == current_user.id:
        return True
    if task.project is not None and can_manage_project_setup(db, task.project, current_user):
        return True
    return False


def _require_task_mutation(db: Session, task: Task, current_user: User) -> None:
    if not _can_mutate_task(db, task, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to modify this task")


def _is_completed_status(db: Session, status_id: int | None) -> bool:
    if status_id is None:
        return False
    board_status = active_query(db, TaskStatusBoard).filter(
        TaskStatusBoard.id == status_id,
        TaskStatusBoard.organization_id == current_org_id(),
    ).first()
    if board_status is None:
        return False
    key = normalize_metric_key(board_status.slug or board_status.name)
    return key in COMPLETED_STATUS_SLUGS


def _sync_completed_at(db: Session, task: Task, *, status_changed: bool = True) -> None:
    if not status_changed:
        return
    if _is_completed_status(db, task.status_id):
        if task.completed_at is None:
            task.completed_at = datetime.utcnow()
    elif task.completed_at is not None:
        task.completed_at = None


def _record_status_transition(
    db: Session,
    task: Task,
    old_status_id: int | None,
    actor: User,
) -> None:
    if old_status_id == task.status_id:
        return
    now = datetime.utcnow()
    db.add(TaskStatusLog(
        task_id=task.id,
        from_status_id=old_status_id,
        to_status_id=task.status_id,
        changed_by=actor.id,
        changed_at=now,
        status=1,
        is_deleted=0,
        created_at=now,
        updated_at=now,
    ))


def _notify_task_assigned(db: Session, task: Task, actor: User, background_tasks: BackgroundTasks = None) -> None:
    if task.assigned_to is None:
        return
    actor_name = _user_display_name(actor)
    NotificationService.notify_task_assignment_event(
        db=db,
        user_id=task.assigned_to,
        notification_type=TASK_ASSIGNED,
        title="Task Assigned",
        message=f"{actor_name} assigned you '{task.name}'.",
        task=task,
        actor=actor,
        assignee_id=task.assigned_to,
        assignment_status=task.assignment_status,
    )
    
    if background_tasks and task.assignee and task.assignee.email:
        try:
                from app.config import get_settings
                settings = get_settings()
                base_url = settings.frontend_base_url.rstrip("/")
                background_tasks.add_task(
                    send_task_assigned_email,
                    task.assignee.email,
                    task.name,
                    actor_name,
                    str(task.due_date) if task.due_date else "No due date",
                    f"{base_url}/tasks?id={task.id}",
                )
        except Exception as e:
            pass


def _record_task_activity(db: Session, task: Task, action: str, actor: User, extra_meta: dict | None = None) -> None:
    meta = {
        "task_id": task.id,
        "task_name": task.name,
        "project_id": task.project_id,
        "project_name": task.project.name if task.project else None,
        "assigned_to": task.assigned_to,
        "assigned_to_name": task.assignee.name if task.assignee else None,
        "created_by": task.created_by,
        "created_by_name": task.creator.name if task.creator else None,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "priority": task.priority,
        "status_id": task.status_id,
        "status_name": task.task_status_ref.name if task.task_status_ref else None,
    }
    if extra_meta:
        meta.update(extra_meta)

    values = {
        "organization_id": current_org_id(),
        "module": "Task",
        "action": action,
        "user_id": actor.id,
        "meta_value": meta,
    }
    next_id = _next_activity_log_id(db)
    if next_id is not None:
        values["id"] = next_id
    db.add(ActivityLog(**values))


def _require_pending_assignee(task: Task, current_user: User) -> None:
    if task.assigned_to != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the current assignee can act on this assignment",
        )
    if task.assignment_status != ASSIGNMENT_PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assignment is not pending",
        )


def _require_current_assignee(task: Task, current_user: User) -> None:
    if task.assigned_to != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the current assignee can act on this assignment",
        )


def _add_assignment_log(
    db: Session,
    task: Task,
    from_user_id: int,
    to_user_id: int | None,
    action: int,
    remarks: str | None = None,
) -> TaskAssignmentLog:
    from datetime import datetime

    log = TaskAssignmentLog(
        organization_id=current_org_id(),
        task_id=task.id,
        from_user_id=from_user_id,
        to_user_id=to_user_id,
        action=action,
        remarks=remarks,
        created_at=datetime.utcnow(),
    )
    db.add(log)
    return log


def _enrich_assignment_log(log: TaskAssignmentLog) -> dict:
    data = log.__dict__.copy()
    data.pop("_sa_instance_state", None)
    data["from_user_name"] = log.from_user.name if log.from_user else None
    data["to_user_name"] = log.to_user.name if log.to_user else None
    return data


_TASK_SORT_FIELDS = {
    "name": Task.name,
    "priority": Task.priority,
    "start_date": Task.start_date,
    "due_date": Task.due_date,
    "created_at": Task.created_at,
    "id": Task.id,
}


def _apply_task_filters(
    q,
    *,
    search: str | None = None,
    project_id: int | None = None,
    milestone_id: int | None = None,
    sprint_id: int | None = None,
    assigned_to: int | None = None,
    epic_id: str | None = None,
    status_id: int | None = None,
    status_name: str | None = None,
    parent_task_id: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
):
    if search:
        q = q.filter(Task.name.ilike(f"%{search}%"))
    if project_id is not None:
        q = q.filter(Task.project_id == project_id)
    if milestone_id is not None:
        q = q.filter(Task.milestone_id == milestone_id)
    if sprint_id is not None:
        q = q.filter(Task.sprint_id == sprint_id)
    if assigned_to is not None:
        q = q.filter(Task.assigned_to == assigned_to)
    if epic_id is not None:
        q = q.filter(Task.epic_id == epic_id)
    if status_id is not None:
        q = q.filter(Task.status_id == status_id)
    if status_name:
        q = q.join(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(TaskStatusBoard.name.ilike(f"%{status_name}%"))
    if parent_task_id is not None:
        q = q.filter(Task.parent_task_id == parent_task_id)

    if start_date:
        from datetime import datetime
        try:
            q = q.filter(Task.due_date >= datetime.strptime(start_date, "%Y-%m-%d"))
        except ValueError:
            pass
    if end_date:
        from datetime import datetime
        try:
            q = q.filter(Task.due_date <= datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59))
        except ValueError:
            pass
    return q


def _epic_names_by_id(db: Session, epic_ids: set[str]) -> dict[str, str]:
    if not epic_ids:
        return {}
    rows = (
        db.query(ManagedEpic)
        .join(Project, ManagedEpic.project_id == Project.id)
        .filter(
            ManagedEpic.id.in_(epic_ids),
            ManagedEpic.is_deleted == 0,
            Project.organization_id == current_org_id(),
        )
        .all()
    )
    return {str(epic.id): epic.name for epic in rows}


def _enrich_tasks(db: Session, tasks: list[Task]) -> list[dict]:
    enriched_items = [enrich_task(task) for task in tasks]
    task_ids = [task.id for task in tasks]
    timer_hours_by_task = {}
    if task_ids:
        timer_hours_by_task = {
            int(task_id): float(hours or 0.0)
            for task_id, hours in (
                db.query(TimeLog.task_id, func.sum(TimeLog.hours))
                .filter(TimeLog.task_id.in_(task_ids))
                .group_by(TimeLog.task_id)
                .all()
            )
            if task_id is not None
        }
    epic_ids = {str(item["epic_id"]) for item in enriched_items if item.get("epic_id")}
    epic_names = _epic_names_by_id(db, epic_ids)
    for item in enriched_items:
        item["logged_hours"] = round(
            float(item.get("logged_hours") or 0.0) + timer_hours_by_task.get(int(item["id"]), 0.0),
            2,
        )
        epic_id = item.get("epic_id")
        item["epic_name"] = epic_names.get(str(epic_id)) if epic_id else None
    return enriched_items


def _enrich_task(db: Session, task: Task) -> dict:
    return _enrich_tasks(db, [task])[0]


@router.get("", response_model=PaginatedResponse[TaskResponse])
def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    project_id: int | None = Query(None),
    milestone_id: int | None = Query(None),
    sprint_id: int | None = Query(None),
    assigned_to: int | None = Query(None),
    epic_id: str | None = Query(None),
    status_id: int | None = Query(None),
    status_name: str | None = Query(None),
    parent_task_id: int | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = _apply_task_filters(
        _task_query(db, current_user),
        search=search,
        project_id=project_id,
        milestone_id=milestone_id,
        sprint_id=sprint_id,
        assigned_to=assigned_to,
        epic_id=epic_id,
        status_id=status_id,
        status_name=status_name,
        parent_task_id=parent_task_id,
        start_date=start_date,
        end_date=end_date,
    )
    q = apply_sort(q, sort_by, sort_order, _TASK_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = _enrich_tasks(db, result["items"])
    return result


@router.get("/my", response_model=PaginatedResponse[TaskResponse])
def get_my_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("due_date"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get tasks assigned to the current user with optional date range."""
    q = _task_query(db, current_user).filter(Task.assigned_to == current_user.id)
    if search:
        q = q.filter(Task.name.ilike(f"%{search}%"))
    if start_date:
        try:
            q = q.filter(Task.due_date >= datetime.strptime(start_date, "%Y-%m-%d"))
        except ValueError:
            pass
    if end_date:
        try:
            q = q.filter(Task.due_date <= datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59))
        except ValueError:
            pass
    q = apply_sort(q, sort_by, sort_order, _TASK_SORT_FIELDS)
    eff_page_size = min(limit, 500) if limit else page_size
    result = paginate_query(q, page, eff_page_size)
    result["items"] = _enrich_tasks(db, result["items"])
    return result


@router.get("/stats")
def get_task_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Compatibility stats endpoint used by automated tests and legacy clients."""

    base_query = _task_query(db, current_user)

    total = base_query.count()
    status_rows = (
        base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .with_entities(TaskStatusBoard.name, func.count(Task.id))
        .group_by(TaskStatusBoard.name)
        .all()
    )

    by_status: dict[str, int] = {}
    for status_name, count in status_rows:
        key = (status_name or "unassigned").strip().lower().replace(" ", "_")
        by_status[key] = int(count)

    return {"total": total, "by_status": by_status}


@router.get("/grouped", response_model=TaskGroupedResponse)
def list_grouped_tasks(
    group_by: str = Query(..., pattern="^(milestone|epic|sprint)$"),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    project_id: int | None = Query(None),
    assigned_to: int | None = Query(None),
    status_id: int | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = _apply_task_filters(
        _task_query(db, current_user),
        search=search,
        project_id=project_id,
        assigned_to=assigned_to,
        status_id=status_id,
        start_date=start_date,
        end_date=end_date,
    )
    q = apply_sort(q, sort_by, sort_order, _TASK_SORT_FIELDS)
    items = _enrich_tasks(db, q.all())

    id_key_by_group = {
        "milestone": "milestone_id",
        "epic": "epic_id",
        "sprint": "sprint_id",
    }
    label_key_by_group = {
        "milestone": "milestone_name",
        "epic": "epic_name",
        "sprint": "sprint_name",
    }

    id_key = id_key_by_group[group_by]
    label_key = label_key_by_group[group_by]
    grouped: dict[str, dict] = {}
    general_items: list[dict] = []

    for item in items:
        group_id = item.get(id_key)
        group_label = item.get(label_key)
        if not group_id or not group_label:
            general_items.append(item)
            continue

        key = str(group_id)
        if key not in grouped:
            grouped[key] = {
                "key": key,
                "label": str(group_label),
                "group_type": group_by,
                "items": [],
            }
        grouped[key]["items"].append(item)

    groups = sorted(grouped.values(), key=lambda group: group["label"].lower())
    if general_items:
        groups.append({
            "key": "general",
            "label": "General",
            "group_type": group_by,
            "items": general_items,
        })

    for group in groups:
        group["count"] = len(group["items"])

    return {"group_by": group_by, "total": len(items), "groups": groups}


@router.get("/project-task-options")
def list_project_task_options(
    project_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project = _get_project_or_404(db, project_id)
    _require_project_access(db, project, current_user)
    items = (
        active_query(db, Task)
        .filter(Task.project_id == project.id)
        .order_by(Task.name.asc(), Task.id.asc())
        .all()
    )
    return [
        {
            "id": task.id,
            "name": task.name,
            "milestone_id": task.milestone_id,
            "sprint_id": task.sprint_id,
            "epic_id": task.epic_id,
        }
        for task in items
    ]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return _enrich_task(db, _get_task_or_404(db, task_id, current_user))


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project = _get_project_or_404(db, payload.project_id)
    _require_project_access(db, project, current_user)
    require_project_feature(db, payload.project_id, "task", current_user)
    _validate_task_dates(payload.start_date, payload.due_date)
    _get_milestone_if_valid(db, payload.milestone_id, payload.project_id)
    _get_assignee_if_valid(db, payload.assigned_to, payload.project_id, current_user)
    _get_reporter_if_valid(db, payload.reporting_to, payload.project_id, current_user)
    _get_sprint_if_valid(db, payload.sprint_id, payload.project_id)
    _get_epic_if_valid(db, payload.epic_id, payload.project_id)
    _get_task_status_if_valid(db, payload.status_id)
    values = payload.model_dump()
    if values.get("status_id") is None:
        values["status_id"] = _get_default_task_status_id(db)
    if values.get("assigned_to") is not None:
        # If allow_delegate is 0 (default/unchecked), task is automatically accepted.
        # If 1 (checked), it starts as pending.
        values["assignment_status"] = ASSIGNMENT_PENDING if values.get("allow_delegate") == 1 else ASSIGNMENT_ACCEPTED
    if values.get("created_by") is None:
        values["created_by"] = current_user.id
    task = Task(**values)
    set_create_timestamps(task)
    _sync_completed_at(db, task)
    db.add(task)
    db.commit()
    db.refresh(task)
    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    _record_task_activity(db, task, "create", current_user)
    db.commit()
    db.refresh(task)
    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    _notify_task_assigned(db, task, current_user, background_tasks)
    return _enrich_task(db, task)


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _task_query(db, current_user).filter(Task.id == task_id).first()
    if task is None:
        if _get_org_task(db, task_id) is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to modify this task",
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _require_task_mutation(db, task, current_user)
    values = payload.model_dump(exclude_unset=True)
    old_assigned_to = task.assigned_to
    effective_project_id = values.get("project_id", task.project_id)
    project = _get_project_or_404(db, effective_project_id)
    _require_project_access(db, project, current_user)
    require_project_feature(db, effective_project_id, "task", current_user)
    # Resolve effective start/due dates (incoming value OR existing task value).
    effective_start = values.get("start_date", task.start_date)
    effective_due = values.get("due_date", task.due_date)
    _validate_task_dates(effective_start, effective_due)
    _get_milestone_if_valid(db, values.get("milestone_id", task.milestone_id), effective_project_id)
    _get_assignee_if_valid(db, values.get("assigned_to"), effective_project_id, current_user)
    _get_reporter_if_valid(db, values.get("reporting_to"), effective_project_id, current_user)
    _get_sprint_if_valid(db, values.get("sprint_id", task.sprint_id), effective_project_id)
    _get_epic_if_valid(db, values.get("epic_id", task.epic_id), effective_project_id)
    _get_task_status_if_valid(db, values.get("status_id"))
    old_status_id = task.status_id
    status_changed = "status_id" in values and values.get("status_id") != old_status_id
    assignment_changed = "assigned_to" in values and values.get("assigned_to") != old_assigned_to
    if assignment_changed and values.get("assigned_to") is not None:
        effective_allow_delegate = values.get("allow_delegate", task.allow_delegate)
        values["assignment_status"] = ASSIGNMENT_PENDING if effective_allow_delegate == 1 else ASSIGNMENT_ACCEPTED
    was_completed = task.completed_at is not None
    apply_model_updates(task, values)
    if status_changed:
        task.task_status_ref = active_query(db, TaskStatusBoard).filter(
            TaskStatusBoard.id == task.status_id,
            TaskStatusBoard.organization_id == current_org_id(),
        ).first()
    _sync_completed_at(db, task, status_changed=status_changed)
    if status_changed:
        _record_status_transition(db, task, old_status_id, current_user)
    is_completed = task.completed_at is not None
    if status_changed:
        action = "completed" if is_completed and not was_completed else "reopened" if was_completed and not is_completed else "status_changed"
        _record_task_activity(db, task, action, current_user)
    db.commit()
    db.refresh(task)
    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    if assignment_changed and task.assigned_to is not None:
        _notify_task_assigned(db, task, current_user, background_tasks)
    return _enrich_task(db, task)


@router.post("/{task_id}/assignment/accept", response_model=TaskResponse)
def accept_task_assignment(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _get_task_or_404(db, task_id, current_user)
    _require_pending_assignee(task, current_user)

    _add_assignment_log(
        db=db,
        task=task,
        from_user_id=current_user.id,
        to_user_id=task.reporting_to,
        action=ASSIGNMENT_ACTION_ACCEPTED,
    )
    task.assignment_status = ASSIGNMENT_ACCEPTED
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    if task.reporting_to:
        NotificationService.notify_task_assignment_event(
            db=db,
            user_id=task.reporting_to,
            notification_type=TASK_ACCEPTED,
            title="Task Accepted",
            message=f"{current_user.name} accepted '{task.name}' and started working.",
            task=task,
            actor=current_user,
            assignee_id=task.assigned_to,
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        task_notification_mail_service.send_assignment_status_email(
            db,
            recipient=task.reporter,
            task=task,
            actor_name=_user_display_name(current_user),
            event_type="accepted",
        )
    return _enrich_task(db, task)


@router.post("/{task_id}/assignment/reject", response_model=TaskResponse)
def reject_task_assignment(
    task_id: int,
    payload: TaskAssignmentRemarksRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    remarks = payload.remarks.strip()
    if not remarks:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Remarks are required")

    task = _get_task_or_404(db, task_id, current_user)
    _require_pending_assignee(task, current_user)

    _add_assignment_log(
        db=db,
        task=task,
        from_user_id=current_user.id,
        to_user_id=task.reporting_to,
        action=ASSIGNMENT_ACTION_REJECTED,
        remarks=remarks,
    )
    task.assignment_status = ASSIGNMENT_REJECTED
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    if task.reporting_to:
        NotificationService.notify_task_assignment_event(
            db=db,
            user_id=task.reporting_to,
            notification_type=TASK_REJECTED,
            title="Task Rejected",
            message=f"{current_user.name} rejected '{task.name}': {remarks}",
            task=task,
            actor=current_user,
            assignee_id=task.assigned_to,
            assignment_status=ASSIGNMENT_REJECTED,
            remarks=remarks,
        )
        task_notification_mail_service.send_assignment_status_email(
            db,
            recipient=task.reporter,
            task=task,
            actor_name=_user_display_name(current_user),
            event_type="rejected",
            remarks=remarks,
        )
    return _enrich_task(db, task)


@router.post("/{task_id}/assignment/delegate", response_model=TaskResponse)
def delegate_task_assignment(
    task_id: int,
    payload: TaskAssignmentDelegateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    remarks = payload.remarks.strip()
    if not remarks:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Remarks are required")
    if payload.to_user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Delegate to another user")

    task = _get_task_or_404(db, task_id, current_user)
    _require_current_assignee(task, current_user)
    _get_assignee_if_valid(db, payload.to_user_id, task.project_id, current_user)
    delegated_to = active_query(db, User).filter(
        User.id == payload.to_user_id,
        User.organization_id == current_org_id(),
    ).first()

    _add_assignment_log(
        db=db,
        task=task,
        from_user_id=current_user.id,
        to_user_id=payload.to_user_id,
        action=ASSIGNMENT_ACTION_DELEGATED,
        remarks=remarks,
    )
    task.assigned_to = payload.to_user_id
    task.assignment_status = ASSIGNMENT_PENDING
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    task = _task_query(db, current_user).filter(Task.id == task.id).first()
    if task is None:
        task = _get_task_or_404(db, task_id)
    delegated_to_name = delegated_to.name if delegated_to else "another user"
    if task.reporting_to:
        NotificationService.notify_task_assignment_event(
            db=db,
            user_id=task.reporting_to,
            notification_type=TASK_DELEGATED,
            title="Task Delegated",
            message=f"{current_user.name} delegated '{task.name}' to {delegated_to_name}: {remarks}",
            task=task,
            actor=current_user,
            assignee_id=payload.to_user_id,
            assignment_status=ASSIGNMENT_PENDING,
            remarks=remarks,
            delegated_to_id=payload.to_user_id,
            delegated_to_name=delegated_to_name,
        )
        task_notification_mail_service.send_assignment_status_email(
            db,
            recipient=task.reporter,
            task=task,
            actor_name=_user_display_name(current_user),
            event_type="delegated",
            remarks=remarks,
            delegated_to_name=delegated_to_name,
        )
    NotificationService.notify_task_assignment_event(
        db=db,
        user_id=payload.to_user_id,
        notification_type=TASK_ASSIGNED,
        title="Task Assigned",
        message=f"{current_user.name} delegated '{task.name}' to you.",
        task=task,
        actor=current_user,
        assignee_id=payload.to_user_id,
        assignment_status=ASSIGNMENT_PENDING,
        remarks=remarks,
    )
    if delegated_to and delegated_to.email:
        try:
            from app.config import get_settings
            settings = get_settings()
            base_url = settings.frontend_base_url.rstrip("/")
            background_tasks.add_task(
                send_task_assigned_email,
                delegated_to.email,
                task.name,
                current_user.name,
                str(task.due_date) if task.due_date else "No due date",
                f"{base_url}/tasks?id={task.id}",
            )
        except Exception:
            pass

    return _enrich_task(db, task)


@router.get("/{task_id}/assignment/logs", response_model=list[TaskAssignmentLogResponse])
def get_task_assignment_logs(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    _get_task_or_404(db, task_id, current_user)
    logs = (
        db.query(TaskAssignmentLog)
        .filter(TaskAssignmentLog.task_id == task_id)
        .options(
            joinedload(TaskAssignmentLog.from_user),
            joinedload(TaskAssignmentLog.to_user),
        )
        .order_by(TaskAssignmentLog.created_at.desc(), TaskAssignmentLog.id.desc())
        .all()
    )
    return [_enrich_assignment_log(log) for log in logs]


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _task_query(db, current_user).filter(Task.id == task_id).first()
    if task is None:
        if _get_org_task(db, task_id) is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to modify this task",
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _require_task_mutation(db, task, current_user)
    _record_task_activity(db, task, "delete", current_user)
    db.commit()
    soft_delete(db, task)
