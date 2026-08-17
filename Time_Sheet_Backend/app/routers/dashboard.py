"""
Dashboard Router
Personal, Manager, and Executive dashboards with real database data.
"""
from typing import List, Optional
from datetime import datetime, timedelta, date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload, aliased
from sqlalchemy import func, desc, and_, or_, exists
from pydantic import BaseModel
from app.constants import ASSIGNMENT_ACCEPTED, ASSIGNMENT_PENDING
from app.database import get_db
from app.models import Task, Timesheet, TimeEntry, User, Department, TaskStatus, Project, TimeLog, Role, TaskStatusBoard, ProjectUser
from app.utils import get_current_active_user
from app.utils.role_guards import is_organization_admin, is_project_admin_role

router = APIRouter()


# =============== Schemas ===============

class UpcomingDeadline(BaseModel):
    task_id: str
    task_name: str
    due_date: str
    priority: str
    project_name: Optional[str] = None
    project_id: Optional[int] = None


class RecentActivity(BaseModel):
    id: str
    type: str
    message: str
    timestamp: str
    link: Optional[str] = None


class DashboardTaskItem(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status_name: Optional[str] = None
    status_color: Optional[str] = None
    assignment_status: Optional[int] = None
    project_name: Optional[str] = None
    assignee_name: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[int] = None


class PersonalDashboardResponse(BaseModel):
    my_tasks_count: int
    today_tasks_count: int
    due_tasks_count: int
    overdue_tasks_count: int
    completed_today_count: int
    completed_tasks_count: int
    upcoming_deadlines: List[UpcomingDeadline]
    hours_logged_today: float
    hours_logged_this_week: float
    tasks_by_status: dict
    status_colors: dict = {}
    recent_activity: List[RecentActivity]
    ongoing_tasks: List[DashboardTaskItem] = []
    ongoing_tasks_count: int = 0
    pending_tasks: List[DashboardTaskItem] = []
    pending_tasks_count: int = 0
    tasks_by_assignee: List[dict] = []
    completed_this_week_tasks: List[DashboardTaskItem] = []
    
    class Config:
        from_attributes = True


class TodayStatsResponse(BaseModel):
    tasks_due_today: int
    tasks_completed_today: int
    hours_logged_today: float
    meetings_today: int
    unread_notifications: int


class WeeklySummaryResponse(BaseModel):
    week_starting: str
    tasks_completed: int
    tasks_created: int
    hours_logged: float
    productivity_score: float
    productivity_trend: str


# =============== Personal Dashboard ===============

@router.get("/personal", response_model=PersonalDashboardResponse)
def get_personal_dashboard(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    search: Optional[str] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get comprehensive personal dashboard data.
    
    Optional query parameters:
    - start_date: Filter tasks starting from this date (YYYY-MM-DD)
    - end_date: Filter tasks up to this date (YYYY-MM-DD). Defaults to start_date if not provided.
    """
    try:
        today = datetime.utcnow().date()
        now = datetime.utcnow()
        week_start = today - timedelta(days=today.weekday())

        # Resolve date window for filtering
        filter_start: Optional[datetime] = None
        filter_end: Optional[datetime] = None
        if start_date:
            effective_end = end_date if end_date else start_date
            filter_start = datetime.combine(start_date, datetime.min.time())
            filter_end = datetime.combine(effective_end, datetime.max.time())

        def apply_dashboard_window(query):
            if filter_start and filter_end:
                query = query.filter(
                    or_(
                        and_(Task.created_at >= filter_start, Task.created_at <= filter_end),
                        and_(Task.due_date >= filter_start, Task.due_date <= filter_end),
                        and_(Task.completed_at >= filter_start, Task.completed_at <= filter_end),
                    )
                )
            return query

        is_org_admin = is_organization_admin(current_user)
        is_project_scoped = not is_org_admin and is_project_admin_role(current_user)

        # Base task filter (Personal for regular users, Org-wide for Admins/Managers)
        if is_org_admin or is_project_scoped:
            # Org-wide tasks reachable via Project link
            base_q = db.query(Task).join(Project).filter(
                Project.organization_id == current_user.organization_id,
                Task.is_deleted == 0,
            )
            if is_project_scoped:
                base_q = base_q.filter(
                    or_(
                        Project.project_manager_id == current_user.id,
                        exists().where(
                            and_(
                                ProjectUser.project_id == Project.id,
                                ProjectUser.user_id == current_user.id,
                                ProjectUser.is_deleted == 0,
                            )
                        ),
                    )
                )
        else:
            # Personal assignments only for normal employees.
            base_q = db.query(Task).join(Project).filter(
                Project.organization_id == current_user.organization_id,
                Task.assigned_to == current_user.id,
                Task.is_deleted == 0,
            )

        if project_id:
            base_q = base_q.filter(Task.project_id == project_id)

        if search:
            search_term = f"%{search.lower()}%"
            base_q = base_q.filter(
                or_(
                    func.lower(Task.name).like(search_term),
                    func.lower(Task.description).like(search_term)
                )
            )

        def dashboard_task_query():
            assignee_alias = aliased(User)
            assignee_search_text = func.lower(func.trim(
                func.coalesce(assignee_alias.name, "")
                + " "
                + func.coalesce(assignee_alias.first_name, "")
                + " "
                + func.coalesce(assignee_alias.last_name, "")
                + " "
                + func.coalesce(assignee_alias.email, "")
            ))
            q = (
                db.query(Task)
                .join(Project, Task.project_id == Project.id)
                .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
                .outerjoin(assignee_alias, Task.assigned_to == assignee_alias.id)
                .options(
                    joinedload(Task.project),
                    joinedload(Task.assignee),
                    joinedload(Task.task_status_ref),
                )
                .filter(Project.organization_id == current_user.organization_id, Task.is_deleted == 0)
            )

            if is_project_scoped:
                q = q.filter(
                    or_(
                        Project.project_manager_id == current_user.id,
                        exists().where(
                            and_(
                                ProjectUser.project_id == Project.id,
                                ProjectUser.user_id == current_user.id,
                                ProjectUser.is_deleted == 0,
                            )
                        ),
                    )
                )
            elif not is_org_admin:
                q = q.filter(Task.assigned_to == current_user.id)

            if project_id:
                q = q.filter(Task.project_id == project_id)

            if search:
                search_term = f"%{search.lower()}%"
                search_words = [word for word in search.lower().split() if word]
                assignee_word_match = and_(
                    *[assignee_search_text.like(f"%{word}%") for word in search_words]
                ) if search_words else assignee_search_text.like(search_term)
                q = q.filter(
                    or_(
                        func.lower(Task.name).like(search_term),
                        func.lower(Task.description).like(search_term),
                        func.lower(TaskStatusBoard.name).like(search_term),
                        func.lower(TaskStatusBoard.slug).like(search_term),
                        func.lower(Project.name).like(search_term),
                        assignee_search_text.like(search_term),
                        assignee_word_match,
                    )
                )

            return apply_dashboard_window(q)

        # Helper to join status board once if needed
        def with_status(query):
            return query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)

        # Status groups (by slug)
        final_slugs = ["completed", "done", "cancelled", "archived"]
        active_task_filter = or_(
            Task.status_id == None,
            TaskStatusBoard.slug == None,
            ~func.lower(TaskStatusBoard.slug).in_(final_slugs),
        )

        def serialize_dashboard_task(task: Task) -> DashboardTaskItem:
            return DashboardTaskItem(
                id=str(task.id),
                name=task.name,
                description=task.description,
                status_name=task.task_status_ref.name if task.task_status_ref else None,
                status_color=task.task_status_ref.color if task.task_status_ref else None,
                assignment_status=task.assignment_status,
                project_name=task.project.name if task.project else None,
                assignee_name=task.assignee.name if task.assignee else None,
                due_date=task.due_date.isoformat() if task.due_date else None,
                priority=task.priority,
            )

        dashboard_q = dashboard_task_query()
        ongoing_q = dashboard_q.filter(
            active_task_filter,
            Task.assigned_to != None,
            or_(
                Task.assignment_status == ASSIGNMENT_ACCEPTED,
                Task.assignment_status == None,
            ),
        )
        pending_filter = and_(Task.assigned_to == current_user.id, Task.assignment_status == ASSIGNMENT_PENDING)
        if is_org_admin or is_project_scoped:
            pending_filter = or_(
                Task.assignment_status == ASSIGNMENT_PENDING,
                Task.assigned_to == None,
            )
        pending_q = dashboard_q.filter(active_task_filter, pending_filter)

        ongoing_tasks_count = ongoing_q.count()
        pending_tasks_count = pending_q.count()
        ongoing_tasks = [
            serialize_dashboard_task(task)
            for task in ongoing_q.order_by(Task.due_date.asc().nullslast(), Task.updated_at.desc()).limit(50).all()
        ]
        pending_tasks = [
            serialize_dashboard_task(task)
            for task in pending_q.order_by(Task.updated_at.desc(), Task.due_date.asc().nullslast()).limit(50).all()
        ]

        stats_q = apply_dashboard_window(base_q.filter(Task.is_deleted == 0))

        # My Tasks count in the current dashboard scope
        my_tasks_count = stats_q.count()

        # Tasks due today
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        today_tasks_count = db.query(Task).filter(
            Task.assigned_to == current_user.id,
            Task.due_date >= today_start,
            Task.due_date <= today_end,
            Task.is_deleted == 0,
        ).count()

        # Due tasks (Pending/Active statuses)
        # If no status_id, it's considered 'Active/Todo' by default
        due_tasks_count = with_status(stats_q).filter(
            Task.due_date != None,
            or_(
                Task.status_id == None,
                ~func.lower(TaskStatusBoard.slug).in_(final_slugs)
            )
        ).count()

        # Overdue tasks (Past due date + Active status)
        overdue_tasks_count = with_status(stats_q).filter(
            Task.due_date != None,
            Task.due_date < now.date(),
            or_(
                Task.status_id == None,
                ~func.lower(TaskStatusBoard.slug).in_(final_slugs)
            )
        ).count()

        # Completed tasks (Completed status or completed_at date)
        completed_tasks_count = with_status(stats_q).filter(
            or_(
                Task.completed_at != None,
                func.lower(TaskStatusBoard.slug).in_(["completed", "done"])
            )
        ).count()

        # Completed today (role-aware: admins see org-wide, others see personal)
        completed_today_q = apply_dashboard_window(
            base_q.filter(
                Task.completed_at != None,
                func.date(Task.completed_at) == today,
            )
        )
        completed_today_count = completed_today_q.count()

        # Upcoming deadlines (next 5 tasks due — show within 30 days by default)
        try:
            from sqlalchemy.orm import joinedload as _jl
            deadline_q = db.query(Task).options(_jl(Task.project)).filter(
                Task.assigned_to == current_user.id,
                Task.is_deleted == 0,
                Task.due_date != None,
            )
            if filter_start and filter_end:
                deadline_q = deadline_q.filter(
                    Task.due_date >= filter_start,
                    Task.due_date <= filter_end
                )
            else:
                # Widen window to 30 days to show more upcoming items
                look_back = now - timedelta(days=1)  # include today's tasks
                deadline_q = deadline_q.filter(
                    Task.due_date >= look_back,
                    Task.due_date <= now + timedelta(days=30)
                )
            upcoming_tasks = deadline_q.order_by(Task.due_date.asc()).limit(10).all()

            _priority_map = {1: "low", 2: "medium", 3: "high"}
            upcoming_deadlines = [
                UpcomingDeadline(
                    task_id=str(t.id),
                    task_name=t.name,
                    due_date=t.due_date.isoformat() if t.due_date else "",
                    priority=_priority_map.get(t.priority, "medium") if t.priority else "medium",
                    project_name=t.project.name if t.project else None,
                    project_id=t.project_id if t.project_id else None,
                )
                for t in upcoming_tasks
            ]
        except Exception as deadline_err:
            import logging
            logging.warning(f"Upcoming deadlines error: {deadline_err}")
            upcoming_deadlines = []

        # Hours logged today
        try:
            log_q = db.query(func.sum(TimeLog.hours)).filter(
                TimeLog.user_id == current_user.id,
                func.date(TimeLog.date) == today
            )
            if project_id:
                log_q = log_q.filter(TimeLog.project_id == project_id)
            hours_logged_today = log_q.scalar() or 0.0

            entry_q = db.query(func.sum(TimeEntry.hours)).join(Timesheet).filter(
                Timesheet.user_id == current_user.id,
                TimeEntry.day == today
            )
            if project_id:
                entry_q = entry_q.filter(Timesheet.project_id == project_id)
            timeentry_today = entry_q.scalar() or 0.0

            hours_logged_today = float(hours_logged_today) + float(timeentry_today)
        except Exception:
            hours_logged_today = 0.0

        # Hours logged this week
        try:
            log_week_q = db.query(func.sum(TimeLog.hours)).filter(
                TimeLog.user_id == current_user.id,
                func.date(TimeLog.date) >= week_start,
                func.date(TimeLog.date) <= today
            )
            if project_id:
                log_week_q = log_week_q.filter(TimeLog.project_id == project_id)
            hours_logged_this_week = log_week_q.scalar() or 0.0

            entry_week_q = db.query(func.sum(TimeEntry.hours)).join(Timesheet).filter(
                Timesheet.user_id == current_user.id,
                TimeEntry.day >= week_start,
                TimeEntry.day <= today
            )
            if project_id:
                entry_week_q = entry_week_q.filter(Timesheet.project_id == project_id)
            timeentry_week = entry_week_q.scalar() or 0.0

            hours_logged_this_week = float(hours_logged_this_week) + float(timeentry_week)
        except Exception:
            hours_logged_this_week = 0.0

        # Tasks by status
        status_counts = (
            dashboard_task_query()
            .with_entities(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color, func.count(Task.id))
            .group_by(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color)
            .all()
        )

            # Collect ALL statuses dynamically — don't restrict to a fixed list
        tasks_by_status: dict = {}
        status_colors: dict = {}
        for slug, name, color, count in status_counts:
            status_key = (slug or name or "unassigned").strip().lower().replace(" ", "_")
            tasks_by_status[status_key] = tasks_by_status.get(status_key, 0) + int(count)
            if color and status_key not in status_colors:
                status_colors[status_key] = color

            # Ensure at least canonical keys exist with 0 so the frontend doesn't break
        for key in ("todo", "in_progress", "review", "completed", "blocked"):
            tasks_by_status.setdefault(key, 0)

        # Recent activity
        try:
            completed_q2 = db.query(Task).filter(
                Task.assigned_to == current_user.id,
                Task.completed_at != None
            )
            created_q2 = db.query(Task).filter(
                Task.assigned_to == current_user.id
            )
            if filter_start and filter_end:
                completed_q2 = completed_q2.filter(
                    Task.completed_at >= filter_start,
                    Task.completed_at <= filter_end
                )
                created_q2 = created_q2.filter(
                    Task.created_at >= filter_start,
                    Task.created_at <= filter_end
                )

            recent_completed = completed_q2.order_by(Task.completed_at.desc()).limit(5).all()
            recent_created = created_q2.order_by(Task.created_at.desc()).limit(5).all()

            activities = []
            for task in recent_completed:
                activities.append(RecentActivity(
                    id=str(task.id),
                    type="task_completed",
                    message=f"Completed '{task.name}'",
                    timestamp=task.completed_at.isoformat() if task.completed_at else now.isoformat()
                ))

            for task in recent_created:
                activities.append(RecentActivity(
                    id=f"created_{task.id}",
                    type="task_created",
                    message=f"Created '{task.name}'",
                    timestamp=task.created_at.isoformat() if task.created_at else now.isoformat()
                ))

            activities.sort(key=lambda x: x.timestamp, reverse=True)
            recent_activity = activities[:5]
        except Exception:
            recent_activity = []

        # Tasks by assignee
        tasks_by_assignee = []
        try:
            assignee_alias2 = aliased(User)
            assignee_counts = (
                dashboard_task_query()
                .with_entities(assignee_alias2.name, func.count(Task.id))
                .outerjoin(assignee_alias2, Task.assigned_to == assignee_alias2.id)
                .group_by(assignee_alias2.name)
                .all()
            )
            
            open_assignee_counts = (
                dashboard_task_query()
                .filter(active_task_filter)
                .with_entities(assignee_alias2.name, func.count(Task.id))
                .outerjoin(assignee_alias2, Task.assigned_to == assignee_alias2.id)
                .group_by(assignee_alias2.name)
                .all()
            )
            
            open_map = {name or "Unassigned": count for name, count in open_assignee_counts}
            for name, count in assignee_counts:
                n = name or "Unassigned"
                tasks_by_assignee.append({
                    "assignee_name": n,
                    "total_tasks": count,
                    "open_tasks": open_map.get(n, 0)
                })
        except Exception as e:
            import logging
            logging.error(f"Error fetching tasks by assignee: {e}")

        # Completed this week tasks
        try:
            completed_this_week_q = dashboard_task_query().filter(
                or_(
                    Task.completed_at >= week_start,
                    and_(Task.completed_at == None, func.lower(TaskStatusBoard.slug).in_(["completed", "done"]))
                )
            )
            completed_this_week_tasks = [
                serialize_dashboard_task(t) 
                for t in completed_this_week_q.order_by(Task.completed_at.desc().nullslast(), Task.updated_at.desc()).limit(20).all()
            ]
        except Exception as e:
            import logging
            logging.error(f"Error fetching completed this week tasks: {e}")
            completed_this_week_tasks = []

        return PersonalDashboardResponse(
            my_tasks_count=my_tasks_count,
            today_tasks_count=today_tasks_count,
            due_tasks_count=due_tasks_count,
            overdue_tasks_count=overdue_tasks_count,
            completed_today_count=completed_today_count,
            completed_tasks_count=completed_tasks_count,
            upcoming_deadlines=upcoming_deadlines,
            hours_logged_today=round(hours_logged_today, 1),
            hours_logged_this_week=round(hours_logged_this_week, 1),
            tasks_by_status=tasks_by_status,
            status_colors=status_colors,
            recent_activity=recent_activity,
            ongoing_tasks=ongoing_tasks,
            ongoing_tasks_count=ongoing_tasks_count,
            pending_tasks=pending_tasks,
            pending_tasks_count=pending_tasks_count,
            tasks_by_assignee=tasks_by_assignee,
            completed_this_week_tasks=completed_this_week_tasks,
        )
    except Exception as e:
        import logging
        logging.error(f"Personal dashboard error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to load dashboard data")
@router.get("/today", response_model=TodayStatsResponse)
def get_today_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get today's quick stats."""
    today = datetime.utcnow().date()
    now = datetime.utcnow()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    # Tasks due today
    tasks_due_today = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.due_date >= today_start,
        Task.due_date <= today_end,
        Task.is_deleted == 0,

    ).count()
    
    # Tasks completed today
    tasks_completed_today = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.completed_at != None,
        func.date(Task.completed_at) == today
    ).count()
    
    # Hours logged today
    hours_logged = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == current_user.id,
        func.date(TimeLog.date) == today
    ).scalar() or 0.0
    
    return TodayStatsResponse(
        tasks_due_today=tasks_due_today,
        tasks_completed_today=tasks_completed_today,
        hours_logged_today=round(float(hours_logged), 1),
        meetings_today=0,  # TODO: Implement when calendar is integrated
        unread_notifications=0  # TODO: Get from notifications table
    )


@router.get("/weekly-summary", response_model=WeeklySummaryResponse)
def get_weekly_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get weekly summary stats."""
    today = datetime.utcnow().date()
    week_start = today - timedelta(days=today.weekday())
    last_week_start = week_start - timedelta(days=7)
    
    # Tasks completed this week
    tasks_completed = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.completed_at != None,
        func.date(Task.completed_at) >= week_start
    ).count()
    
    # Tasks created this week
    tasks_created = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        func.date(Task.created_at) >= week_start
    ).count()
    
    # Hours logged this week
    hours_logged = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == current_user.id,
        func.date(TimeLog.date) >= week_start
    ).scalar() or 0.0
    
    # Calculate productivity score (tasks completed / expected * 100)
    expected_hours = 40.0
    productivity_score = min((float(hours_logged) / expected_hours) * 100, 100) if expected_hours > 0 else 0
    
    # Calculate trend by comparing to last week
    last_week_completed = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.completed_at != None,
        func.date(Task.completed_at) >= last_week_start,
        func.date(Task.completed_at) < week_start
    ).count()
    
    if tasks_completed > last_week_completed:
        productivity_trend = "up"
    elif tasks_completed < last_week_completed:
        productivity_trend = "down"
    else:
        productivity_trend = "stable"
    
    return WeeklySummaryResponse(
        week_starting=week_start.isoformat(),
        tasks_completed=tasks_completed,
        tasks_created=tasks_created,
        hours_logged=round(float(hours_logged), 1),
        productivity_score=round(productivity_score, 1),
        productivity_trend=productivity_trend
    )


# =============== Charts Data ===============

@router.get("/charts/task-completion")
def get_task_completion_trends(
    days: int = 7,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get task completion trends for chart."""
    today = datetime.utcnow().date()
    start_date = today - timedelta(days=days-1)
    
    result = []
    for i in range(days):
        day_date = start_date + timedelta(days=i)
        
        created = db.query(Task).filter(
            Task.assigned_to == current_user.id,
            func.date(Task.created_at) == day_date
        ).count()
        
        completed = db.query(Task).filter(
            Task.assigned_to == current_user.id,
            func.date(Task.completed_at) == day_date
        ).count()
        
        result.append({
            "date": day_date.isoformat(),
            "created": created,
            "completed": completed
        })
    
    return result


@router.get("/charts/time-logged")
def get_time_logged_trends(
    days: int = 7,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get time logged trends for chart."""
    today = datetime.utcnow().date()
    start_date = today - timedelta(days=days-1)
    
    result = []
    for i in range(days):
        day_date = start_date + timedelta(days=i)
        
        hours = db.query(func.sum(TimeLog.hours)).filter(
            TimeLog.user_id == current_user.id,
            func.date(TimeLog.date) == day_date
        ).scalar() or 0.0
        
        result.append({
            "date": day_date.isoformat(),
            "hours": round(float(hours), 1)
        })
    
    return result


@router.get("/charts/priority-distribution")
def get_priority_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get tasks by priority distribution."""
    counts = db.query(
        Task.priority, func.count(Task.id)
    ).filter(
        Task.assigned_to == current_user.id,
        Task.is_deleted == 0
    ).group_by(Task.priority).all()
    
    return {priority or "medium": count for priority, count in counts}


@router.get("/charts/status-distribution")
def get_status_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get tasks by status distribution."""
    counts = (
        db.query(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color, func.count(Task.id))
        .select_from(Task)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .filter(Task.assigned_to == current_user.id, Task.is_deleted == 0)
        .group_by(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color)
        .all()
    )
    
    return {(slug or name or "todo"): count for slug, name, count in counts}


# =============== Legacy Stats Endpoint ===============

@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get dashboard statistics (legacy endpoint)."""
    today = datetime.utcnow().date()
    week_start = today - timedelta(days=today.weekday())
    
    # Task statistics
    total_tasks = db.query(Task).filter(Task.assigned_to == current_user.id).count()
    
    completed_today = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.completed_at != None,
        func.date(Task.completed_at) == today
    ).count()
    
    overdue_tasks = db.query(Task).filter(
        Task.assigned_to == current_user.id,
        Task.is_deleted == 0,
        Task.due_date < datetime.utcnow()
    ).count()
    
    # Calculate total hours this week
    total_hours_this_week = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == current_user.id,
        func.date(TimeLog.date) >= week_start
    ).scalar() or 0.0
    
    return {
        "total_tasks": total_tasks,
        "completed_today": completed_today,
        "overdue_tasks": overdue_tasks,
        "total_hours_this_week": round(float(total_hours_this_week), 1),
        "avg_daily_tasks": 0,
        "current_streak": 0,
        "managed_employees": 0,
        "total_assigned": 0,
        "avg_workload": 0,
        "departments": 0
    }


# =============== Executive Drill-down ===============


@router.get("/executive/project/{project_id}/summary")
def get_executive_project_summary(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get project summary with task breakdown, team members, and activity for executive drill-down."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    is_org_admin = is_organization_admin(current_user)
    if not is_org_admin and project.project_manager_id != current_user.id:
        membership = db.query(ProjectUser.id).filter(
            ProjectUser.project_id == project.id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        ).first()
        if membership is None:
            raise HTTPException(status_code=403, detail="You do not have access to this project")

    now = datetime.utcnow()

    # Task counts by status
    status_counts = (
        db.query(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color, func.count(Task.id))
        .select_from(Task)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .filter(Task.project_id == project_id, Task.is_deleted == 0)
        .group_by(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color)
        .all()
    )

    tasks_by_status = {}
    status_colors = {}
    total_tasks = 0
    completed_tasks = 0
    for slug, name, color, count in status_counts:
        status_key = (slug or name or "todo").strip().lower().replace(" ", "_")
        tasks_by_status[status_key] = count
        if color and status_key not in status_colors:
            status_colors[status_key] = color
        total_tasks += count
        if status_key in ["done", "completed"]:
            completed_tasks += count

    progress = round(completed_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0

    # Overdue tasks
    final_slugs = ["completed", "done", "cancelled", "archived"]
    overdue_count = (
        db.query(Task)
        .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
        .filter(
            Task.project_id == project_id,
            Task.is_deleted == 0,
            or_(Task.status_id == None, ~func.lower(TaskStatusBoard.slug).in_(final_slugs)),
            Task.due_date < now,
        )
        .count()
    )

    # Team members (managers + task assignees)
    manager_user_ids = [project.project_manager_id] if project.project_manager_id is not None else []

    assignee_ids = db.query(Task.assigned_to).filter(
        Task.project_id == project_id,
        Task.assigned_to != None
    ).distinct().all()
    assignee_ids = [a[0] for a in assignee_ids]

    all_member_ids = list(set(manager_user_ids + assignee_ids))
    members = db.query(User).filter(User.id.in_(all_member_ids)).all() if all_member_ids else []

    team_members = []
    for m in members:
        is_mgr = m.id in manager_user_ids
        task_count = db.query(Task).filter(
            Task.project_id == project_id,
            Task.assigned_to == m.id
        ).count()
        team_members.append({
            "id": str(m.id),
            "full_name": getattr(m, 'name', None),
            "email": m.email,
            "role": "Manager" if is_mgr else "Member",
            "avatar_url": None,
            "task_count": task_count,
        })

    # Recent tasks (latest 10 updated)
    recent_tasks = db.query(Task).options(joinedload(Task.task_status_ref)).filter(
        Task.project_id == project_id,
        Task.is_deleted == 0,
    ).order_by(Task.updated_at.desc()).limit(10).all()

    recent_list = [{
        "id": str(t.id),
        "name": t.name,
        "status": (t.task_status_ref.slug or t.task_status_ref.name) if t.task_status_ref else None,
        "priority": t.priority,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    } for t in recent_tasks]

    return {
        "project": {
            "id": str(project.id),
            "name": project.name,
            "code": project.code,
            "description": project.description,
            "status": getattr(project, 'status', None),
            "priority": None,
            "start_date": project.start_date.isoformat() if project.start_date else None,
            "end_date": project.end_date.isoformat() if project.end_date else None,
            "budget": None,
            "actual_cost": None,
            "progress": progress,
        },
        "tasks_by_status": tasks_by_status,
        "status_colors": status_colors,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "overdue_tasks": overdue_count,
        "team_members": team_members,
        "recent_tasks": recent_list,
    }
