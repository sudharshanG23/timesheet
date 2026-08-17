"""Manager and Executive Dashboard API router."""
from typing import List, Optional
from datetime import datetime, date, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException, Body
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_, case, or_
from pydantic import BaseModel
from app.database import get_db
from app.models import Capacity, User, Task, Project, Team, TeamMember, Department, TaskComment, TimeEntry, TimeLog, Timesheet, TaskStatusBoard, ProjectUser
from app.services.metric_contract import (
    COMPLETED_STATUS_SLUGS,
    FINAL_STATUS_SLUGS,
    PENDING_TIMESHEET_STATUSES,
    normalize_metric_key,
    organization_now,
    organization_today,
    round_hours,
)
from app.services.report_catalog import CatalogReportRequest, _collect_time_records
from app.routers.tasks import (
    _get_assignee_if_valid,
    _record_status_transition,
    _record_task_activity,
    _require_task_mutation,
    _sync_completed_at,
    _task_query,
)
from app.utils import get_current_active_user
from app.utils.role_guards import is_organization_admin

router = APIRouter()


# Schemas
class TeamPerformance(BaseModel):
    team_id: str
    team_name: str
    total_tasks: int
    completed_tasks: int
    completion_rate: float
    overdue_tasks: int
    avg_completion_time_days: float


class BottleneckItem(BaseModel):
    type: str
    severity: str
    message: str
    related_id: Optional[str] = None
    related_name: Optional[str] = None

class SLABreachItem(BaseModel):
    task_id: str
    task_name: str
    breach_type: str
    breached_at: str

class WorkloadDistribution(BaseModel):
    user_id: str
    user_name: str
    avatar_url: Optional[str] = None
    task_count: int
    allocated_hours: float
    capacity_hours: float
    utilization: float

class ManagerDashboardResponse(BaseModel):
    team_tasks_total: int
    team_tasks_pending: int
    team_tasks_in_progress: int
    team_tasks_blocked: int
    team_tasks_completed_this_week: int
    team_velocity: int
    velocity_trend: str
    total_projects: int = 0
    sprint_progress: float = 0.0
    team_utilization_avg: float = 0.0
    pending_approvals: int = 0
    bottlenecks: List[BottleneckItem]
    sla_breaches: List[SLABreachItem]
    workload_distribution: List[WorkloadDistribution]
    workload_by_status: dict = {}
    status_colors: dict = {}
    tasks_by_assignee: list = []
    tasks_completed_this_week: list = []
    tasks_due_this_week_or_overdue: list = []


class ProjectHealth(BaseModel):
    project_id: str
    project_name: str
    status: str
    progress: float  # 0-100
    total_tasks: int
    completed_tasks: int
    overdue_tasks: int
    health_score: str  # healthy, at_risk, critical
    budget_utilization: Optional[float] = None


class DeliveryTrend(BaseModel):
    month: str
    on_time: int
    delayed: int
    cancelled: int


class ResourceUtilization(BaseModel):
    team_name: str
    utilization_percentage: float
    capacity_hours: float
    allocated_hours: float


class ExecutiveDashboardResponse(BaseModel):
    project_health: List[ProjectHealth]
    delivery_trends: List[DeliveryTrend]
    resource_utilization: List[ResourceUtilization]
    summary: dict
    workload_by_status: dict = {}
    status_colors: dict = {}
    tasks_by_assignee: list = []
    tasks_completed_this_week: list = []
    tasks_due_this_week_or_overdue: list = []


def _dashboard_time_records(
    db: Session,
    current_user: User,
    *,
    start_date: date,
    end_date: date,
    project_ids: list[int],
    user_ids: Optional[list[int]] = None,
) -> list[dict]:
    if not project_ids:
        return []
    return _collect_time_records(
        db,
        CatalogReportRequest(
            start_date=start_date,
            end_date=end_date,
            project_ids=project_ids,
            user_ids=user_ids or [],
        ),
        current_user,
    )


def _pending_timesheet_count(
    db: Session,
    organization_id: int,
    project_ids: list[int],
    user_ids: Optional[list[int]] = None,
) -> int:
    if not project_ids:
        return 0
    query = (
        db.query(func.count(func.distinct(Timesheet.id)))
        .outerjoin(TimeEntry, TimeEntry.timesheet_id == Timesheet.id)
        .filter(
            Timesheet.organization_id == organization_id,
            Timesheet.status.in_(PENDING_TIMESHEET_STATUSES),
            or_(
                Timesheet.approval_owner_project_id.in_(project_ids),
                TimeEntry.project_id.in_(project_ids),
            ),
        )
    )
    if user_ids is not None:
        if not user_ids:
            return 0
        query = query.filter(Timesheet.user_id.in_(user_ids))
    return int(query.scalar() or 0)


def _month_start(value: date, offset: int = 0) -> date:
    month_index = value.year * 12 + value.month - 1 + offset
    return date(month_index // 12, month_index % 12 + 1, 1)


def _status_key_expression():
    raw_status = func.lower(func.coalesce(TaskStatusBoard.slug, TaskStatusBoard.name, ""))
    return func.replace(func.replace(raw_status, "-", "_"), " ", "_")


def _completed_status_filter():
    return or_(Task.completed_at.isnot(None), _status_key_expression().in_(COMPLETED_STATUS_SLUGS))


def _active_status_filter():
    return and_(
        Task.completed_at.is_(None),
        or_(Task.status_id.is_(None), ~_status_key_expression().in_(FINAL_STATUS_SLUGS)),
    )


def _manager_project_ids(
    db: Session,
    current_user: User,
    project_id: Optional[int] = None,
) -> list[int]:
    query = db.query(Project.id).filter(
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
    )
    if project_id is not None:
        query = query.filter(Project.id == project_id)
    if not is_organization_admin(current_user):
        query = query.filter(or_(
            Project.project_manager_id == current_user.id,
            Project.id.in_(
                db.query(ProjectUser.project_id).filter(
                    ProjectUser.user_id == current_user.id,
                    ProjectUser.organization_id == current_user.organization_id,
                    ProjectUser.is_deleted == 0,
                    ProjectUser.status == 1,
                )
            ),
        ))
    project_ids = [int(value) for (value,) in query.all()]
    if project_id is not None and not project_ids:
        raise HTTPException(status_code=404, detail="Project not found or not accessible")
    return project_ids


def _team_member_ids(
    db: Session,
    current_user: User,
    team_id: Optional[str],
    *,
    today: Optional[date] = None,
) -> Optional[list[int]]:
    if not team_id:
        return None
    team = db.query(Team).filter(
        Team.id == team_id,
        Team.organization_id == current_user.organization_id,
        Team.is_active == True,
    ).first()
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found or not accessible")
    current_date = today or organization_today(current_user)
    return [
        int(user_id)
        for (user_id,) in db.query(TeamMember.user_id).join(
            User, User.id == TeamMember.user_id
        ).filter(
            TeamMember.team_id == team.id,
            TeamMember.is_active == True,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            User.status == 1,
            or_(TeamMember.start_date.is_(None), TeamMember.start_date <= current_date),
            or_(TeamMember.end_date.is_(None), TeamMember.end_date >= current_date),
        ).all()
    ]


def _manager_task_query(
    db: Session,
    current_user: User,
    *,
    project_ids: list[int],
    team_member_ids: Optional[list[int]] = None,
):
    query = db.query(Task).join(Project, Task.project_id == Project.id).filter(
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0,
        Task.is_deleted == 0,
        Task.project_id.in_(project_ids) if project_ids else False,
    )
    if team_member_ids is not None:
        query = query.filter(Task.assigned_to.in_(team_member_ids) if team_member_ids else False)
    return query


@router.get("/manager", response_model=ManagerDashboardResponse)
def get_manager_dashboard(
    team_id: Optional[str] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get manager dashboard with team performance and bottlenecks."""
    try:
        now = datetime.utcnow()
        today = organization_today(current_user)
        week_start_date = today - timedelta(days=today.weekday())
        week_start = datetime.combine(week_start_date, datetime.min.time())
        week_end_date = week_start_date + timedelta(days=6)

        project_ids = _manager_project_ids(db, current_user, project_id)
        team_member_ids = _team_member_ids(db, current_user, team_id, today=today)
        completed_status_filter = _completed_status_filter()
        active_status_filter = _active_status_filter()

        def apply_project_scope(query):
            query = query.join(Project, Task.project_id == Project.id).filter(
                Project.organization_id == current_user.organization_id,
                Project.is_deleted == 0,
                Task.is_deleted == 0,
            )
            if project_ids:
                query = query.filter(Task.project_id.in_(project_ids))
            else:
                query = query.filter(Task.id == None)
            if team_member_ids is not None:
                query = query.filter(Task.assigned_to.in_(team_member_ids) if team_member_ids else False)
            return query

        # Get teams (filter by team_id if provided)
        teams_query = db.query(Team).filter(
            Team.organization_id == current_user.organization_id,
            Team.is_active == True,
        )
        if team_id:
            teams_query = teams_query.filter(Team.id == team_id)
        teams = teams_query.all()
        
        team_performance = []
        for team in teams:
            # Get team members
            member_ids = [
                int(m.user_id)
                for m in db.query(TeamMember).join(User, User.id == TeamMember.user_id).filter(
                    TeamMember.team_id == team.id,
                    TeamMember.is_active == True,
                    User.organization_id == current_user.organization_id,
                    User.is_deleted == 0,
                    User.status == 1,
                    or_(TeamMember.start_date == None, TeamMember.start_date <= today),
                    or_(TeamMember.end_date == None, TeamMember.end_date >= today),
                ).all()
            ]
            
            if not member_ids:
                continue

            # Get tasks for team members
            team_tasks_q = apply_project_scope(db.query(Task)).filter(Task.assigned_to.in_(member_ids))
            total = team_tasks_q.count()
            completed = team_tasks_q.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
                completed_status_filter
            ).count()
            overdue = team_tasks_q.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
                active_status_filter,
                Task.due_date != None,
                Task.due_date < today,
            ).count()

            # Calculate avg completion time
            completed_tasks = team_tasks_q.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
                completed_status_filter,
                Task.completed_at != None
            ).all()
            
            avg_time = 0
            if completed_tasks:
                total_time = sum((t.completed_at - t.created_at).days for t in completed_tasks if t.created_at and t.completed_at)
                avg_time = total_time / len(completed_tasks)
            
            team_performance.append(TeamPerformance(
                team_id=str(team.id),
                team_name=team.name,
                total_tasks=total,
                completed_tasks=completed,
                completion_rate=round(completed / total * 100, 1) if total > 0 else 0,
                overdue_tasks=overdue,
                avg_completion_time_days=round(avg_time, 1)
            ))
        
        # Get bottlenecks (tasks blocked or stuck for too long)
        blocked_tasks_q = apply_project_scope(db.query(Task)).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).options(
            joinedload(Task.assignee),
            joinedload(Task.project)
        ).filter(
            or_(
                func.lower(TaskStatusBoard.slug).in_(["blocked", "waiting", "on_hold"]),
                func.lower(TaskStatusBoard.name).in_(["blocked", "waiting", "on hold"]),
            ),
            Task.updated_at < now - timedelta(days=3)
        )

        blocked_tasks = blocked_tasks_q.limit(10).all()
        
        bottlenecks = []
        for task in blocked_tasks:
            blocked_days = (now - task.updated_at).days if task.updated_at else 0
            bottlenecks.append(BottleneckItem(
                type="blocked_task",
                severity="high" if blocked_days > 7 else "medium",
                message=f"Task has been stuck for {blocked_days} days.",
                related_id=str(task.id),
                related_name=task.name
            ))
        
        # Get SLA breaches (overdue tasks)
        overdue_tasks_q = apply_project_scope(db.query(Task)).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).options(
            joinedload(Task.assignee)
        ).filter(
            active_status_filter,
            Task.due_date != None,
            Task.due_date < today,
        )

        overdue_tasks = overdue_tasks_q.order_by(Task.due_date).limit(10).all()
        
        sla_breaches = []
        for task in overdue_tasks:
            sla_breaches.append(SLABreachItem(
                task_id=str(task.id),
                task_name=task.name,
                breach_type="deadline_missed",
                breached_at=task.due_date.isoformat() if task.due_date else ""
            ))
        
        # Get workload distribution for users who actually belong to the
        # selected project scope. Utilization is based on logged hours in the
        # current calendar week, not an estimated four hours per open task.
        scoped_user_ids: set[int] = set()
        if project_ids:
            scoped_user_ids.update(
                user_id
                for (user_id,) in db.query(ProjectUser.user_id).filter(
                    ProjectUser.project_id.in_(project_ids),
                    ProjectUser.is_deleted == 0,
                    ProjectUser.status == 1,
                ).all()
                if user_id is not None
            )
            scoped_user_ids.update(
                manager_id
                for (manager_id,) in db.query(Project.project_manager_id).filter(
                    Project.id.in_(project_ids),
                    Project.project_manager_id != None,
                ).all()
                if manager_id is not None
            )
            scoped_user_ids.update(
                assignee_id
                for (assignee_id,) in db.query(Task.assigned_to).filter(
                    Task.project_id.in_(project_ids),
                    Task.is_deleted == 0,
                    Task.assigned_to != None,
                ).distinct().all()
                if assignee_id is not None
            )

        dashboard_records = _dashboard_time_records(
            db,
            current_user,
            start_date=week_start_date,
            end_date=today,
            project_ids=project_ids,
            user_ids=team_member_ids,
        )
        if not team_id:
            scoped_user_ids.update(
                int(record["user_id"])
                for record in dashboard_records
                if record.get("user_id") is not None
            )

        active_users_query = db.query(User).filter(
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            User.status == 1,
        )
        if scoped_user_ids:
            active_users_query = active_users_query.filter(User.id.in_(scoped_user_ids))
        elif project_ids:
            active_users_query = active_users_query.filter(User.id == None)
        if team_id:
            active_users_query = active_users_query.filter(
                User.id.in_(team_member_ids) if team_member_ids else False
            )
        active_users = active_users_query.order_by(User.name.asc()).limit(100).all()

        active_user_ids = {int(user.id) for user in active_users}
        logged_hours_by_user: dict[int, float] = {}
        for record in dashboard_records:
            user_id = record.get("user_id")
            if user_id is not None and int(user_id) in active_user_ids:
                logged_hours_by_user[int(user_id)] = logged_hours_by_user.get(int(user_id), 0.0) + float(record.get("hours") or 0.0)

        capacity_by_user = {
            int(user_id): float(available_hours or 0.0)
            for user_id, available_hours in db.query(Capacity.user_id, Capacity.available_hours).filter(
                Capacity.organization_id == current_user.organization_id,
                Capacity.user_id.in_([user.id for user in active_users]) if active_users else False,
                func.date(Capacity.week_starting) == week_start_date,
            ).all()
        }
        workload = []
        
        for user in active_users:
            active = apply_project_scope(db.query(Task)).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
                Task.assigned_to == user.id,
                active_status_filter,
            ).count()
            
            logged_h = round(logged_hours_by_user.get(int(user.id), 0.0), 2)
            cap_h = round(capacity_by_user.get(int(user.id), 40.0), 2)
            util = round(min((logged_h / cap_h) * 100, 150), 1) if cap_h else 0.0
            
            workload.append(WorkloadDistribution(
                user_id=str(user.id),
                user_name=user.full_name or "Unknown",
                avatar_url=None,
                task_count=active,
                allocated_hours=logged_h,
                capacity_hours=cap_h,
                utilization=util
            ))
        
        workload.sort(key=lambda x: x.utilization, reverse=True)
        
        # Summary Metrics
        # Project.status == 1 is Active
        total_projects_query = db.query(func.count(func.distinct(Project.id))).filter(
            Project.id.in_(project_ids) if project_ids else False,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            Project.status == 1,
        )
        if team_member_ids is not None:
            total_projects_query = total_projects_query.join(Task, Task.project_id == Project.id).filter(
                Task.is_deleted == 0,
                Task.assigned_to.in_(team_member_ids) if team_member_ids else False,
            )
        total_projects = int(total_projects_query.scalar() or 0)

        base_query = apply_project_scope(db.query(Task))
        total_tasks = base_query.count()
        
        # New Graphs data for Manager
        status_counts = (
            base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
            .with_entities(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color, func.count(Task.id))
            .group_by(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color)
            .all()
        )
        workload_by_status = {}
        status_colors = {}
        
        # Determine "done" vs "in_progress" using TaskStatusBoard
        completed_tasks_count = 0
        in_progress = 0
        blocked_count = 0
        for slug, name, color, c in status_counts:
            status_key = normalize_metric_key(slug or name) or "uncategorized"
            workload_by_status[status_key] = workload_by_status.get(status_key, 0) + int(c)
            if color and status_key not in status_colors:
                status_colors[status_key] = color
            normalized = status_key.replace("-", "_")
            readable = (name or "").strip().lower()
            if normalized in ["completed", "done"] or readable in ["completed", "done"]:
                completed_tasks_count += c
            elif normalized in ["in_progress", "on_going"] or readable in ["in progress", "on going"]:
                in_progress += c
            elif normalized in ["blocked", "on_hold", "waiting"] or readable in ["blocked", "on hold", "waiting"]:
                blocked_count += c

        pending_tasks_count = base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            active_status_filter
        ).count()
                
        sprint_progress = round((completed_tasks_count / total_tasks * 100), 1) if total_tasks > 0 else 0.0
        
        total_logged_hours = sum(w.allocated_hours for w in workload)
        total_capacity_hours = sum(w.capacity_hours for w in workload)
        team_utilization_avg = round(min((total_logged_hours / total_capacity_hours) * 100, 150), 1) if total_capacity_hours else 0.0

        pending_approvals = _pending_timesheet_count(
            db,
            current_user.organization_id,
            project_ids,
            user_ids=team_member_ids,
        )
        
        completed_week = base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            completed_status_filter,
            Task.completed_at >= week_start
        ).count()

        assignees_query = db.query(
            User.name,
            func.count(Task.id).label("total"),
            func.sum(case((active_status_filter, 1), else_=0)).label("open")
        ).select_from(User).join(Task, Task.assigned_to == User.id).join(Project, Task.project_id == Project.id).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            User.status == 1,
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            Task.is_deleted == 0,
            Task.project_id.in_(project_ids) if project_ids else Task.id == None,
        )
        if team_member_ids is not None:
            assignees_query = assignees_query.filter(
                Task.assigned_to.in_(team_member_ids) if team_member_ids else False
            )

        assignees_data = assignees_query.group_by(User.id).all()
        tasks_by_assignee = [
            {"assignee_name": a[0] or "Unknown", "total_tasks": a[1], "open_tasks": a[2]}
            for a in assignees_data if a[1] > 0
        ]

        recent_completed = base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).options(joinedload(Task.assignee), joinedload(Task.project)).filter(
            completed_status_filter,
            Task.completed_at >= week_start
        ).order_by(Task.completed_at.desc()).limit(10).all()

        tasks_completed_this_week = [
            {
                "id": str(t.id),
                "name": t.name,
                "project_name": t.project.name if t.project else "",
                "assignee_name": getattr(t.assignee, 'name', 'Unknown') if t.assignee else "Unknown"
            }
            for t in recent_completed
        ]
        
        due_this_week_or_overdue = base_query.outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).options(joinedload(Task.assignee), joinedload(Task.project)).filter(
            active_status_filter,
            Task.due_date != None,
            Task.due_date <= week_end_date,
        ).order_by(Task.due_date.asc()).limit(10).all()
        
        tasks_due_this_week_or_overdue = [
            {
                "id": str(t.id),
                "name": t.name,
                "project_name": t.project.name if t.project else "",
                "assignee_name": getattr(t.assignee, 'name', 'Unknown') if t.assignee else "Unknown",
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "is_overdue": True if t.due_date and t.due_date < today else False
            }
            for t in due_this_week_or_overdue
        ]

        return ManagerDashboardResponse(
            team_tasks_total=total_tasks,
            team_tasks_pending=pending_tasks_count,
            team_tasks_in_progress=in_progress,
            team_tasks_blocked=blocked_count,
            team_tasks_completed_this_week=completed_week,
            team_velocity=completed_week,
            velocity_trend="stable",
            total_projects=total_projects,
            sprint_progress=sprint_progress,
            team_utilization_avg=team_utilization_avg,
            pending_approvals=pending_approvals,
            bottlenecks=bottlenecks,
            sla_breaches=sla_breaches,
            workload_distribution=workload[:10],
            workload_by_status=workload_by_status,
            status_colors=status_colors,
            tasks_by_assignee=tasks_by_assignee,
            tasks_completed_this_week=tasks_completed_this_week,
            tasks_due_this_week_or_overdue=tasks_due_this_week_or_overdue
        )
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.error(f"Manager dashboard error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error logged")

@router.get("/executive", response_model=ExecutiveDashboardResponse)
def get_executive_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get executive dashboard with portfolio overview."""
    from app.models import TaskStatusBoard
    now = datetime.utcnow()
    today = organization_today(current_user)
    
    # Get all active projects for the organization
    project_q = db.query(Project).filter(
        Project.organization_id == current_user.organization_id,
        Project.is_deleted == 0
    )
    projects = project_q.all()
    project_ids = [p.id for p in projects]
    
    project_health = []
    for project in projects:
        # Get task counts
        total = db.query(Task).filter(Task.project_id == project.id, Task.is_deleted == 0).count()
        completed = db.query(Task).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            Task.project_id == project.id,
            Task.is_deleted == 0,
            _completed_status_filter(),
        ).count()
        overdue = db.query(Task).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            Task.project_id == project.id,
            Task.is_deleted == 0,
            Task.due_date != None,
            Task.due_date < today,
            _active_status_filter(),
        ).count()
        
        progress = (completed / total * 100) if total > 0 else 0
        
        # Determine health score
        if overdue == 0 and progress >= 50:
            health = "healthy"
        elif overdue <= 2 or progress >= 25:
            health = "at_risk"
        else:
            health = "critical"
        
        project_health.append(ProjectHealth(
            project_id=str(project.id),
            project_name=project.name,
            status=str(project.status),
            progress=round(progress, 1),
            total_tasks=total,
            completed_tasks=completed,
            overdue_tasks=overdue,
            health_score=health,
            budget_utilization=None
        ))
    
    # Sort by health (critical first)
    health_order = {"critical": 0, "at_risk": 1, "healthy": 2}
    project_health.sort(key=lambda x: health_order.get(x.health_score, 3))
    
    completed_status_filter = _completed_status_filter()
    active_status_filter = _active_status_filter()

    # Delivery trends (last 6 calendar months), derived from completed and
    # cancelled task events instead of returning placeholder zeroes.
    delivery_trends = []
    for i in range(5, -1, -1):
        trend_start = _month_start(today, -i)
        trend_end = _month_start(trend_start, 1)
        completed_in_month = (
            db.query(Task)
            .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
            .filter(
                Task.is_deleted == 0,
                Task.project_id.in_(project_ids) if project_ids else False,
                completed_status_filter,
                Task.completed_at >= datetime.combine(trend_start, datetime.min.time()),
                Task.completed_at < datetime.combine(trend_end, datetime.min.time()),
            )
            .all()
        )
        on_time = sum(
            1
            for task in completed_in_month
            if task.due_date is None or task.completed_at.date() <= task.due_date
        )
        delayed = len(completed_in_month) - on_time
        cancelled = (
            db.query(Task)
            .outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id)
            .filter(
                Task.is_deleted == 0,
                Task.project_id.in_(project_ids) if project_ids else False,
                or_(
                    func.lower(TaskStatusBoard.slug).in_(["cancelled", "archived"]),
                    func.lower(TaskStatusBoard.name).in_(["cancelled", "archived"]),
                ),
                Task.updated_at >= datetime.combine(trend_start, datetime.min.time()),
                Task.updated_at < datetime.combine(trend_end, datetime.min.time()),
            )
            .count()
        )
        delivery_trends.append(DeliveryTrend(
            month=trend_start.strftime("%Y-%m"),
            on_time=on_time,
            delayed=delayed,
            cancelled=cancelled,
        ))
    
    # Resource utilization by active team for the current calendar week.
    week_start_date = today - timedelta(days=today.weekday())
    week_end_date = week_start_date + timedelta(days=6)
    weekly_records = _dashboard_time_records(
        db,
        current_user,
        start_date=week_start_date,
        end_date=today,
        project_ids=project_ids,
    )
    weekly_hours_by_user: dict[int, float] = {}
    for record in weekly_records:
        user_id = record.get("user_id")
        if user_id is not None:
            weekly_hours_by_user[int(user_id)] = weekly_hours_by_user.get(int(user_id), 0.0) + float(record.get("hours") or 0.0)

    resource_util = []
    teams = db.query(Team).filter(
        Team.organization_id == current_user.organization_id,
        Team.is_active == True,
    ).order_by(Team.name.asc()).all()
    for team in teams:
        memberships = db.query(TeamMember).join(User, User.id == TeamMember.user_id).filter(
            TeamMember.team_id == team.id,
            TeamMember.is_active == True,
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            User.status == 1,
            or_(TeamMember.start_date == None, TeamMember.start_date <= today),
            or_(TeamMember.end_date == None, TeamMember.end_date >= today),
        ).all()
        if not memberships:
            continue
        capacity = sum(
            float(team.capacity_hours_week or 40.0) * float(member.allocation_percentage or 100.0) / 100.0
            for member in memberships
        )
        logged = sum(weekly_hours_by_user.get(int(member.user_id), 0.0) for member in memberships)
        resource_util.append(ResourceUtilization(
            team_name=team.name,
            utilization_percentage=round(min((logged / capacity) * 100, 150), 1) if capacity else 0.0,
            capacity_hours=round(capacity, 2),
            allocated_hours=round(logged, 2),
        ))
    
    # Summary
    healthy = len([p for p in project_health if p.health_score == "healthy"])
    at_risk = len([p for p in project_health if p.health_score == "at_risk"])
    critical = len([p for p in project_health if p.health_score == "critical"])
    
    total_users = db.query(User).filter(
        User.organization_id == current_user.organization_id,
        User.is_deleted == 0,
        User.status == 1,
    ).count()
    
    month_start = date(today.year, today.month, 1)
    month_records = _dashboard_time_records(
        db,
        current_user,
        start_date=month_start,
        end_date=today,
        project_ids=project_ids,
    )
    hours_logged = sum(float(record.get("hours") or 0.0) for record in month_records)
    billable_hours = sum(
        float(record.get("hours") or 0.0)
        for record in month_records
        if record.get("billable")
    )

    pending_timesheets = _pending_timesheet_count(db, current_user.organization_id, project_ids)
    active_projects = sum(1 for project in projects if project.status == 1)
    
    # Graphs data
    workload_by_status = {}
    status_colors = {}
    tasks_by_assignee = []
    tasks_completed_this_week = []
    tasks_due_this_week_or_overdue = []

    if project_ids:
        status_counts = db.query(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color, func.count(Task.id)).select_from(Task).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(Task.is_deleted == 0, Task.project_id.in_(project_ids)).group_by(TaskStatusBoard.slug, TaskStatusBoard.name, TaskStatusBoard.color).all()
        for slug, name, color, c in status_counts:
            s_key = normalize_metric_key(slug or name) or "unassigned"
            workload_by_status[s_key] = workload_by_status.get(s_key, 0) + c
            if color and s_key not in status_colors:
                status_colors[s_key] = color
            
        assignees_data = db.query(
            User.name,
            func.count(Task.id).label("total"),
            func.sum(case((active_status_filter, 1), else_=0)).label("open")
        ).select_from(Task).join(User, Task.assigned_to == User.id).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            Task.is_deleted == 0,
            Task.project_id.in_(project_ids),
            User.organization_id == current_user.organization_id,
            User.is_deleted == 0,
            User.status == 1,
        ).group_by(User.id).all()
        
        tasks_by_assignee = [
            {"assignee_name": a[0] or "Unknown", "total_tasks": a[1], "open_tasks": a[2]}
            for a in assignees_data if a[1] > 0
        ]

        recent_completed = db.query(Task).options(joinedload(Task.assignee), joinedload(Task.project)).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            Task.is_deleted == 0,
            Task.project_id.in_(project_ids),
            completed_status_filter,
            Task.completed_at >= datetime.combine(week_start_date, datetime.min.time())
        ).order_by(Task.completed_at.desc()).limit(10).all()

        tasks_completed_this_week = [
            {
                "id": str(t.id),
                "name": t.name,
                "project_name": t.project.name if t.project else "",
                "assignee_name": getattr(t.assignee, 'name', 'Unknown') if t.assignee else "Unknown"
            }
            for t in recent_completed
        ]
        
        due_this_week_or_overdue = db.query(Task).options(joinedload(Task.assignee), joinedload(Task.project)).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
            Task.is_deleted == 0,
            Task.project_id.in_(project_ids),
            active_status_filter,
            Task.due_date != None,
            Task.due_date <= week_end_date,
        ).order_by(Task.due_date.asc()).limit(10).all()

        tasks_due_this_week_or_overdue = [
            {
                "id": str(t.id),
                "name": t.name,
                "project_name": t.project.name if t.project else "",
                "assignee_name": getattr(t.assignee, 'name', 'Unknown') if t.assignee else "Unknown",
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "is_overdue": True if t.due_date and t.due_date < today else False
            }
            for t in due_this_week_or_overdue
        ]
        
    return ExecutiveDashboardResponse(
        project_health=project_health,
        delivery_trends=delivery_trends,
        resource_utilization=resource_util,
        summary={
            "total_projects": len(projects),
            "active_projects": active_projects,
            "healthy_projects": healthy,
            "at_risk_projects": at_risk,
            "critical_projects": critical,
            "avg_completion": round(sum(p.progress for p in project_health) / len(project_health), 1) if project_health else 0,
            "total_users": total_users,
            "hours_this_month": round_hours(hours_logged),
            "billable_hours": round_hours(billable_hours),
            "pending_timesheets": pending_timesheets
        },
        workload_by_status=workload_by_status,
        status_colors=status_colors,
        tasks_by_assignee=tasks_by_assignee,
        tasks_completed_this_week=tasks_completed_this_week,
        tasks_due_this_week_or_overdue=tasks_due_this_week_or_overdue
    )


# =============== Drill-down Endpoints ===============


_PRIORITY_TO_VALUE = {"low": 1, "medium": 2, "high": 3}
_PRIORITY_TO_LABEL = {value: label for label, value in _PRIORITY_TO_VALUE.items()}
_STATUS_ALIASES = {
    "todo": "to_do",
    "review": "in_review",
    "waiting": "on_hold",
}


def _task_status_slug(task: Task) -> str:
    status_ref = getattr(task, "task_status_ref", None)
    return normalize_metric_key(
        getattr(status_ref, "slug", None) or getattr(status_ref, "name", None)
    ) or "unassigned"


def _task_actual_hours(
    db: Session,
    current_user: User,
    project_ids: list[int],
    task_ids: list[int],
) -> dict[int, float]:
    if not project_ids or not task_ids:
        return {}
    records = _dashboard_time_records(
        db,
        current_user,
        start_date=date(1970, 1, 1),
        end_date=organization_today(current_user),
        project_ids=project_ids,
    )
    hours_by_task: dict[int, float] = {}
    wanted_task_ids = set(task_ids)
    for record in records:
        task_id = record.get("task_id")
        if task_id is not None and int(task_id) in wanted_task_ids:
            hours_by_task[int(task_id)] = hours_by_task.get(int(task_id), 0.0) + float(record.get("hours") or 0.0)
    return {task_id: round_hours(hours) for task_id, hours in hours_by_task.items()}


def _dashboard_task_item(task: Task, actual_hours: float = 0.0) -> dict:
    priority_value = int(task.priority) if task.priority is not None else None
    return {
        "id": str(task.id),
        "name": task.name,
        "status": _task_status_slug(task),
        "status_id": task.status_id,
        "priority": _PRIORITY_TO_LABEL.get(priority_value, "medium"),
        "priority_value": priority_value,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "assignee_name": task.assignee.full_name if task.assignee else None,
        "assignee_id": str(task.assigned_to) if task.assigned_to else None,
        "project_name": task.project.name if task.project else None,
        "project_id": str(task.project_id) if task.project_id else None,
        "estimated_hours": float(task.estimated_hours) if task.estimated_hours is not None else None,
        "actual_hours": round_hours(actual_hours),
    }


@router.get("/manager/user/{user_id}/summary")
def get_user_summary_for_manager(
    user_id: str,
    project_id: Optional[int] = None,
    team_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get a user's profile summary with tasks and hours for manager drill-down."""
    project_ids = _manager_project_ids(db, current_user, project_id)
    team_member_ids = _team_member_ids(db, current_user, team_id)
    user = db.query(User).options(joinedload(User.department), joinedload(User.role)).filter(
        User.id == user_id,
        User.organization_id == current_user.organization_id,
        User.is_deleted == 0,
        User.status == 1,
    ).first()
    if user is None or (team_member_ids is not None and int(user.id) not in team_member_ids):
        raise HTTPException(status_code=404, detail="User not found")

    scoped_membership = db.query(ProjectUser.id).filter(
        ProjectUser.organization_id == current_user.organization_id,
        ProjectUser.project_id.in_(project_ids) if project_ids else False,
        ProjectUser.user_id == user.id,
        ProjectUser.is_deleted == 0,
        ProjectUser.status == 1,
    ).first()
    managed_project = db.query(Project.id).filter(
        Project.id.in_(project_ids) if project_ids else False,
        Project.project_manager_id == user.id,
    ).first()
    assigned_task = _manager_task_query(db, current_user, project_ids=project_ids).filter(
        Task.assigned_to == user.id
    ).first()
    linked_to_scope = bool(scoped_membership or managed_project or assigned_task)
    if (project_id is not None and not linked_to_scope) or (
        not is_organization_admin(current_user) and not linked_to_scope
    ):
        raise HTTPException(status_code=404, detail="User not found")

    today = organization_today(current_user)
    week_start_date = today - timedelta(days=today.weekday())
    week_start = datetime.combine(week_start_date, datetime.min.time())
    base_query = _manager_task_query(
        db,
        current_user,
        project_ids=project_ids,
        team_member_ids=team_member_ids,
    ).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(Task.assigned_to == user.id)
    active_query = base_query.filter(_active_status_filter())
    total_active = active_query.count()
    active_tasks = active_query.options(
        joinedload(Task.project),
        joinedload(Task.assignee),
        joinedload(Task.task_status_ref),
    ).order_by(Task.due_date.asc().nullslast()).limit(20).all()
    completed_week = base_query.filter(
        _completed_status_filter(),
        Task.completed_at >= week_start,
    ).count()
    overdue_count = base_query.filter(
        _active_status_filter(),
        Task.due_date.isnot(None),
        Task.due_date < today,
    ).count()
    week_records = _dashboard_time_records(
        db,
        current_user,
        start_date=week_start_date,
        end_date=today,
        project_ids=project_ids,
        user_ids=[int(user.id)],
    )
    hours_week = round_hours(sum(float(record.get("hours") or 0.0) for record in week_records))
    actual_hours = _task_actual_hours(
        db,
        current_user,
        project_ids,
        [int(task.id) for task in active_tasks],
    )

    capacity_hours = db.query(func.sum(Capacity.available_hours)).filter(
        Capacity.organization_id == current_user.organization_id,
        Capacity.user_id == user.id,
        func.date(Capacity.week_starting) == week_start_date,
    ).scalar()

    dept = None
    if user.department:
        dept = {"id": str(user.department.id), "name": user.department.name}

    tasks_list = [_dashboard_task_item(task, actual_hours.get(int(task.id), 0.0)) for task in active_tasks]

    return {
        "user": {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role.name if user.role else None,
            "position": user.designation,
            "avatar_url": None,
            "department": dept,
            "capacity_hours_week": round_hours(capacity_hours or 40),
        },
        "tasks": tasks_list,
        "total_active_tasks": total_active,
        "completed_this_week": completed_week,
        "hours_this_week": hours_week,
        "overdue_count": overdue_count,
    }


@router.get("/manager/tasks-by-status")
def get_tasks_by_status(
    status: Optional[str] = None,
    team_id: Optional[str] = None,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get tasks filtered by status for manager drill-down when clicking stat cards."""
    project_ids = _manager_project_ids(db, current_user, project_id)
    team_member_ids = _team_member_ids(db, current_user, team_id)
    query = _manager_task_query(
        db,
        current_user,
        project_ids=project_ids,
        team_member_ids=team_member_ids,
    ).outerjoin(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).options(
        joinedload(Task.assignee),
        joinedload(Task.project),
        joinedload(Task.task_status_ref),
    )

    today = organization_today(current_user)
    status_key = normalize_metric_key(status)
    status_key = _STATUS_ALIASES.get(status_key, status_key)
    if status_key in {"", "total"}:
        pass
    elif status_key in {"pending", "open"}:
        query = query.filter(_active_status_filter())
    elif status_key == "in_progress":
        query = query.filter(_status_key_expression().in_({"in_progress", "on_going"}))
    elif status_key == "blocked":
        query = query.filter(_status_key_expression().in_({"blocked", "waiting", "on_hold"}))
    elif status_key == "completed_week":
        week_start_date = today - timedelta(days=today.weekday())
        query = query.filter(
            _completed_status_filter(),
            Task.completed_at >= datetime.combine(week_start_date, datetime.min.time()),
        )
    elif status_key == "overdue":
        query = query.filter(
            _active_status_filter(),
            Task.due_date.isnot(None),
            Task.due_date < today,
        )
    else:
        query = query.filter(_status_key_expression() == status_key)

    total = query.count()
    tasks = query.order_by(Task.due_date.asc().nullslast()).limit(50).all()
    actual_hours = _task_actual_hours(db, current_user, project_ids, [int(task.id) for task in tasks])
    result = [_dashboard_task_item(task, actual_hours.get(int(task.id), 0.0)) for task in tasks]
    return {"tasks": result, "total": total}


class QuickTaskUpdate(BaseModel):
    status: Optional[str] = None
    assignee_id: Optional[str] = None
    comment: Optional[str] = None
    priority: Optional[str] = None


@router.put("/manager/tasks/{task_id}/quick-update")
def quick_update_task(
    task_id: str,
    data: QuickTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Quick update a task from the manager dashboard (status, assignee, comment, priority)."""
    try:
        normalized_task_id = int(task_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid task id")
    task = _task_query(db, current_user).filter(Task.id == normalized_task_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found or not accessible")
    _require_task_mutation(db, task, current_user)

    changes = {}
    status_was_completed = task.completed_at is not None

    if data.status:
        requested_status = normalize_metric_key(data.status)
        requested_status = _STATUS_ALIASES.get(requested_status, requested_status)
        status_options = db.query(TaskStatusBoard).filter(
            TaskStatusBoard.organization_id == current_user.organization_id,
            TaskStatusBoard.is_deleted == 0,
            TaskStatusBoard.status == 1,
        ).all()
        new_status = next(
            (
                option
                for option in status_options
                if normalize_metric_key(option.slug or option.name) == requested_status
            ),
            None,
        )
        if new_status is None:
            raise HTTPException(status_code=422, detail="Unknown task workflow status")
        if task.status_id != new_status.id:
            old_status_id = task.status_id
            old_status_slug = _task_status_slug(task)
            task.status_id = new_status.id
            task.task_status_ref = new_status
            _sync_completed_at(db, task, status_changed=True)
            _record_status_transition(db, task, old_status_id, current_user)
            changes["status"] = {"old": old_status_slug, "new": normalize_metric_key(new_status.slug or new_status.name)}

    if data.assignee_id is not None:
        try:
            new_assignee_id = int(data.assignee_id)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="Invalid assignee id")
        if task.assigned_to != new_assignee_id:
            _get_assignee_if_valid(db, new_assignee_id, task.project_id, current_user)
            membership = db.query(ProjectUser.id).filter(
                ProjectUser.organization_id == current_user.organization_id,
                ProjectUser.project_id == task.project_id,
                ProjectUser.user_id == new_assignee_id,
                ProjectUser.is_deleted == 0,
                ProjectUser.status == 1,
            ).first()
            project_manager = db.query(Project.id).filter(
                Project.id == task.project_id,
                Project.project_manager_id == new_assignee_id,
            ).first()
            if membership is None and project_manager is None:
                raise HTTPException(status_code=422, detail="Assignee must belong to the task project")
            old_assignee_id = task.assigned_to
            task.assigned_to = new_assignee_id
            task.assignee = db.query(User).filter(
                User.id == new_assignee_id,
                User.organization_id == current_user.organization_id,
                User.is_deleted == 0,
                User.status == 1,
            ).first()
            changes["assignee"] = {"old": old_assignee_id, "new": new_assignee_id}

    if data.priority is not None:
        priority_key = normalize_metric_key(data.priority)
        priority_value = _PRIORITY_TO_VALUE.get(priority_key)
        if priority_value is None and priority_key in {"1", "2", "3"}:
            priority_value = int(priority_key)
        if priority_value not in _PRIORITY_TO_LABEL:
            raise HTTPException(status_code=422, detail="Priority must be low, medium, or high")
        if task.priority != priority_value:
            old_priority = task.priority
            task.priority = priority_value
            changes["priority"] = {"old": old_priority, "new": priority_value}

    task.updated_at = datetime.utcnow()

    comment_obj = None
    if data.comment and data.comment.strip():
        now = datetime.utcnow()
        comment_obj = TaskComment(
            task_id=task.id,
            user_id=current_user.id,
            comment=data.comment.strip(),
            status=1,
            is_deleted=0,
            created_at=now,
            updated_at=now,
        )
        db.add(comment_obj)

    status_is_completed = task.completed_at is not None
    if "status" in changes:
        _record_task_activity(
            db,
            task,
            "completed" if status_is_completed and not status_was_completed else "reopened" if status_was_completed and not status_is_completed else "status_changed",
            current_user,
            {"changes": changes},
        )
    elif changes:
        _record_task_activity(db, task, "update", current_user, {"changes": changes})

    db.commit()
    task = _task_query(db, current_user).filter(Task.id == normalized_task_id).first()
    actual_hours = _task_actual_hours(db, current_user, [int(task.project_id)], [int(task.id)])
    response = _dashboard_task_item(task, actual_hours.get(int(task.id), 0.0))
    response.update({"changes": changes, "comment_added": comment_obj is not None})
    return response

