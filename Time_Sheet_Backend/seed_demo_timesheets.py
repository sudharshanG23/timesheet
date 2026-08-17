"""Seed realistic demo timesheets for local development.

Creates 40 weekly time cards across the last 10 weeks, multiple users,
projects, tasks, and mixed approval states. The script is idempotent for its
own demo data and only removes timesheets marked with the demo seed prefix.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

import app.models  # noqa: F401 - register model metadata
from app.constants import DEFAULT_USER_PASSWORD
from app.database import Base, SessionLocal, engine
from app.models import (
    Client,
    Department,
    Organization,
    Project,
    ProjectType,
    ProjectUser,
    Role,
    Task,
    Team,
    TeamMember,
    TimeEntry,
    Timesheet,
    TimesheetApproval,
    TimesheetDecision,
    TimesheetStatus,
    User,
)
from app.schema_repairs import ensure_timesheet_workflow_schema
from app.utils.security import get_password_hash
from seed import (
    ADMIN_EMAIL,
    get_or_create,
    seed_admin_user,
    seed_department,
    seed_organization,
    seed_role,
    slugify,
    utc_now,
)

DEMO_PREFIX = "[DemoSeed]"


def week_start(value: date) -> date:
    return value - timedelta(days=(value.weekday() + 1) % 7)


def week_days(start: date) -> list[date]:
    return [start + timedelta(days=offset) for offset in range(7)]


def split_name(name: str) -> tuple[str, str]:
    first, _, last = name.partition(" ")
    return first, last or first


def demo_timestamp(week: date, hour: int = 9) -> datetime:
    return datetime.combine(week + timedelta(days=6), datetime.min.time()).replace(hour=hour)


def ensure_role(db, org: Organization, name: str, *, is_admin_role: int = 0) -> Role:
    return get_or_create(
        db,
        Role,
        {"organization_id": org.id, "slug": slugify(name), "is_deleted": 0},
        update={
            "name": name,
            "accessible_pages": "[]",
            "is_admin_role": is_admin_role,
            "status": 1,
        },
        label="role",
    )


def ensure_user(db, org: Organization, department: Department, role: Role, name: str, email: str, designation: str) -> User:
    first_name, last_name = split_name(name)
    return get_or_create(
        db,
        User,
        {"email": email, "is_deleted": 0},
        update={
            "organization_id": org.id,
            "name": name,
            "first_name": first_name,
            "last_name": last_name,
            "slug": slugify(email.split("@")[0]),
            "password": get_password_hash(DEFAULT_USER_PASSWORD),
            "role_id": role.id,
            "user_roles": role.id,
            "department_id": department.id,
            "designation": designation,
            "employment_type": "full_time",
            "employee_id_display": f"DEMO-{slugify(first_name).upper()[:6]}",
            "hourly_rate": Decimal("85.00") if "Admin" in designation else Decimal("55.00"),
            "is_admin": 1 if getattr(role, "is_admin_role", 0) else 0,
            "status": 1,
        },
        label="user",
    )


def ensure_project_basics(db, org: Organization):
    client = get_or_create(
        db,
        Client,
        {"organization_id": org.id, "slug": "demo-client-nimbus", "is_deleted": 0},
        update={
            "client_id": "CLI-DEMO-001",
            "name": "Nimbus Advisory Group",
            "contact_person": "Jordan Mehta",
            "email": "jordan@nimbus.example",
            "country_name": "United States",
            "status": 1,
        },
        label="client",
    )
    project_type = get_or_create(
        db,
        ProjectType,
        {"organization_id": org.id, "slug": "demo-implementation", "is_deleted": 0},
        update={"name": "Implementation", "status": 1},
        label="project type",
    )
    return client, project_type


def ensure_project(db, org: Organization, client: Client, project_type: ProjectType, manager: User, name: str, code: str) -> Project:
    return get_or_create(
        db,
        Project,
        {"organization_id": org.id, "slug": slugify(name), "is_deleted": 0},
        update={
            "name": name,
            "code": code,
            "client_id": client.id,
            "project_type_id": project_type.id,
            "project_manager_id": manager.id,
            "description": f"{DEMO_PREFIX} Demo project for timesheet workflow testing.",
            "billing_type": "time_and_materials",
            "budget_hours": Decimal("1200.00"),
            "start_date": date(2026, 3, 1),
            "end_date": date(2026, 12, 31),
            "status": 1,
        },
        label="project",
    )


def ensure_task(db, project: Project, assignee: User, creator: User, name: str, index: int) -> Task:
    return get_or_create(
        db,
        Task,
        {"project_id": project.id, "name": name, "is_deleted": 0},
        update={
            "assigned_to": assignee.id,
            "created_by": creator.id,
            "reporting_to": creator.id,
            "description": f"{DEMO_PREFIX} Demo task used by seeded timesheets.",
            "estimated_hours": Decimal(str(24 + index * 6)),
            "priority": (index % 3) + 1,
            "start_date": date(2026, 3, 1) + timedelta(days=index * 3),
            "due_date": date(2026, 8, 31) + timedelta(days=index * 2),
            "status": 1,
        },
        label="task",
    )


def ensure_membership(db, org: Organization, project: Project, user: User, role: Role) -> None:
    get_or_create(
        db,
        ProjectUser,
        {"organization_id": org.id, "project_id": project.id, "user_id": user.id, "is_deleted": 0},
        update={"role_id": role.id, "status": 1},
        label="project membership",
    )


def ensure_team(db, org: Organization, department: Department, lead: User, name: str, description: str) -> Team:
    return get_or_create(
        db,
        Team,
        {"organization_id": org.id, "name": name},
        update={
            "description": description,
            "department_id": department.id,
            "lead_id": lead.id,
            "capacity_hours_week": 160.0,
            "is_active": True,
        },
        label="team",
    )


def ensure_team_member(db, team: Team, user: User, *, role: str = "member", allocation_percentage: float = 100.0) -> None:
    get_or_create(
        db,
        TeamMember,
        {"team_id": team.id, "user_id": user.id},
        update={
            "role": role,
            "allocation_percentage": allocation_percentage,
            "is_active": True,
        },
        label="team membership",
    )


def clear_demo_timesheets(db, org: Organization) -> int:
    demo_timesheets = (
        db.query(Timesheet)
        .filter(
            Timesheet.organization_id == org.id,
            Timesheet.achievement.like(f"{DEMO_PREFIX}%"),
        )
        .all()
    )
    count = len(demo_timesheets)
    for item in demo_timesheets:
        db.delete(item)
    db.flush()
    return count


def create_timesheet(
    db,
    *,
    org: Organization,
    user: User,
    week: date,
    status_value: str,
    rows: list[dict],
    approver: User | None,
    approval_project: Project | None,
    index: int,
) -> None:
    now = utc_now()
    submitted_at = demo_timestamp(week, 17)
    total_hours = round(sum(sum(row["daily_hours"]) for row in rows), 2)
    timesheet = Timesheet(
        id=str(uuid.uuid4()),
        organization_id=org.id,
        user_id=user.id,
        week_starting=week,
        status=status_value,
        total_hours=total_hours,
        achievement=f"{DEMO_PREFIX} Weekly delivery notes for {user.full_name} ({week.isoformat()}).",
        created_at=demo_timestamp(week, 8),
        updated_at=now,
        submitted_at=submitted_at if status_value != TimesheetStatus.DRAFT.value else None,
        approved_at=submitted_at + timedelta(hours=5) if status_value == TimesheetStatus.APPROVED.value else None,
        denied_at=submitted_at + timedelta(hours=6) if status_value == TimesheetStatus.DENIED.value else None,
        approval_owner_project_id=approval_project.id if approval_project else None,
        approval_owner_user_id=approver.id if approver else None,
        decision_comment="Demo denial: please rebalance overtime before resubmitting."
        if status_value == TimesheetStatus.DENIED.value
        else None,
    )
    db.add(timesheet)
    db.flush()

    for line_order, row in enumerate(rows):
        line_key = str(uuid.uuid4())
        for day_index, hours in enumerate(row["daily_hours"]):
            db.add(
                TimeEntry(
                    id=str(uuid.uuid4()),
                    timesheet_id=timesheet.id,
                    project_id=row["project"].id,
                    task_id=row["task"].id,
                    day=week + timedelta(days=day_index),
                    hours=hours,
                    notes=row["notes"],
                    expenditure_type=row["expenditure_type"],
                    line_key=line_key,
                    line_order=line_order,
                )
            )

    if status_value == TimesheetStatus.DRAFT.value:
        return

    if total_hours <= 40 and status_value == TimesheetStatus.APPROVED.value:
        db.add(
            TimesheetApproval(
                id=str(uuid.uuid4()),
                timesheet_id=timesheet.id,
                approver_user_id=None,
                actor_user_id=None,
                decision=TimesheetDecision.AUTO_APPROVED.value,
                comment="Auto-approved because total weekly hours are 40 or less.",
                acted_at=timesheet.approved_at,
            )
        )
        return

    db.add(
        TimesheetApproval(
            id=str(uuid.uuid4()),
            timesheet_id=timesheet.id,
            approver_user_id=approver.id if approver else None,
            actor_user_id=user.id,
            decision=TimesheetDecision.PENDING.value,
            comment="Submitted for overtime approval.",
            acted_at=None,
        )
    )

    if status_value in {TimesheetStatus.APPROVED.value, TimesheetStatus.DENIED.value}:
        db.add(
            TimesheetApproval(
                id=str(uuid.uuid4()),
                timesheet_id=timesheet.id,
                approver_user_id=approver.id if approver else None,
                actor_user_id=approver.id if approver else None,
                decision=TimesheetDecision.APPROVED.value
                if status_value == TimesheetStatus.APPROVED.value
                else TimesheetDecision.DENIED.value,
                comment="Demo approval after review."
                if status_value == TimesheetStatus.APPROVED.value
                else "Demo denial: overtime needs more detail.",
                acted_at=submitted_at + timedelta(hours=4 + (index % 3)),
            )
        )


def build_rows(projects: list[Project], tasks_by_project: dict[int, list[Task]], week_index: int, user_index: int, total_target: float) -> list[dict]:
    first_project = projects[(week_index + user_index) % len(projects)]
    second_project = projects[(week_index + user_index + 1) % len(projects)]
    third_project = projects[(week_index + user_index + 2) % len(projects)]
    daily_a = [2, 6, 6, 6, 6, 6, 0]
    daily_b = [0, 2, 2, 2, 2, 2, 0]
    daily_c = [0, 0, 0, 0, 0, 0, 0]

    current_total = sum(daily_a) + sum(daily_b)
    remaining = round(total_target - current_total, 2)
    if remaining > 0:
        daily_c = [0, 0, min(8, remaining), min(8, max(0, remaining - 8)), min(8, max(0, remaining - 16)), max(0, remaining - 24), 0]
    elif remaining < 0:
        daily_a[1] = max(0, daily_a[1] + remaining)

    return [
        {
            "project": first_project,
            "task": tasks_by_project[first_project.id][(week_index + user_index) % len(tasks_by_project[first_project.id])],
            "daily_hours": daily_a,
            "expenditure_type": "Billable",
            "notes": "Primary delivery work",
        },
        {
            "project": second_project,
            "task": tasks_by_project[second_project.id][(week_index + 1) % len(tasks_by_project[second_project.id])],
            "daily_hours": daily_b,
            "expenditure_type": "Non-Billable",
            "notes": "Planning, reviews, and coordination",
        },
        {
            "project": third_project,
            "task": tasks_by_project[third_project.id][(week_index + 2) % len(tasks_by_project[third_project.id])],
            "daily_hours": daily_c,
            "expenditure_type": "Billable",
            "notes": "Overtime support and release follow-up",
        },
    ]


def seed_demo_timesheets() -> dict[str, int]:
    Base.metadata.create_all(bind=engine)
    ensure_timesheet_workflow_schema(engine)

    db = SessionLocal()
    try:
        org = seed_organization(db)
        admin_role = seed_role(db, org)
        department = seed_department(db, org)
        admin_user = seed_admin_user(db, org, admin_role, department)
        project_admin_role = ensure_role(db, org, "Project Manager")
        project_user_role = ensure_role(db, org, "Employee")
        manager_role = ensure_role(db, org, "Project Manager")

        maya = ensure_user(db, org, department, project_admin_role, "Maya Rao", "maya.rao@lightidea.com", "Project Admin")
        ethan = ensure_user(db, org, department, manager_role, "Ethan Brooks", "ethan.brooks@lightidea.com", "Project Admin")
        priya = ensure_user(db, org, department, project_user_role, "Priya Shah", "priya.shah@lightidea.com", "Project Consultant")
        leo = ensure_user(db, org, department, project_user_role, "Leo Martin", "leo.martin@lightidea.com", "Project Analyst")

        client, project_type = ensure_project_basics(db, org)
        projects = [
            ensure_project(db, org, client, project_type, maya, "FCCS Copilot Controls", "FCCS-COP"),
            ensure_project(db, org, client, project_type, ethan, "Client Portal Modernization", "PORTAL"),
            ensure_project(db, org, client, project_type, maya, "Timesheet Workflow Automation", "TIME-AUTO"),
            ensure_project(db, org, client, project_type, ethan, "Utilization Reporting Suite", "UTIL-RPT"),
        ]

        users = [admin_user, maya, priya, leo]
        for project in projects:
            for user in users:
                ensure_membership(db, org, project, user, project_admin_role if user.id in {maya.id, ethan.id} else project_user_role)
            ensure_membership(db, org, project, ethan, project_admin_role)

        delivery_team = ensure_team(
            db,
            org,
            department,
            maya,
            "Delivery Excellence",
            f"{DEMO_PREFIX} Demo delivery team for reporting verification.",
        )
        advisory_team = ensure_team(
            db,
            org,
            department,
            ethan,
            "Advisory Ops",
            f"{DEMO_PREFIX} Demo advisory team for reporting verification.",
        )
        ensure_team_member(db, delivery_team, maya, role="lead")
        ensure_team_member(db, delivery_team, priya, allocation_percentage=100.0)
        ensure_team_member(db, delivery_team, leo, allocation_percentage=100.0)
        ensure_team_member(db, advisory_team, ethan, role="lead")
        ensure_team_member(db, advisory_team, admin_user, allocation_percentage=50.0)

        task_names = [
            "Add Copilot audit trail for analyst actions",
            "Add weekly utilization export for project managers",
            "Build timesheet approval escalation rules",
            "Configure expense policy rule builder",
            "Connect FCCS Copilot to Gemini routing",
            "Design compliance risk summary widgets",
            "Index FCCS evidence library for grounded answers",
            "Plan offline-friendly timesheet entry recovery",
            "Redesign client portal login and onboarding",
            "Wire holiday calendar into timesheet validation",
        ]
        tasks_by_project: dict[int, list[Task]] = {}
        for project_index, project in enumerate(projects):
            tasks_by_project[project.id] = [
                ensure_task(db, project, users[(task_index + project_index) % len(users)], project.project_manager, name, task_index)
                for task_index, name in enumerate(task_names)
            ]

        removed = clear_demo_timesheets(db, org)
        db.flush()

        current_week = week_start(date.today())
        status_cycle = [
            TimesheetStatus.APPROVED.value,
            TimesheetStatus.PENDING_APPROVAL.value,
            TimesheetStatus.APPROVED.value,
            TimesheetStatus.DENIED.value,
            TimesheetStatus.DRAFT.value,
        ]
        target_cycle = [38.0, 46.0, 42.0, 45.0, 32.0, 40.0, 48.0, 36.0]
        created = 0

        for week_index in range(10):
            week = current_week - timedelta(days=week_index * 7)
            for user_index, user in enumerate(users):
                status_value = status_cycle[(week_index + user_index) % len(status_cycle)]
                total_target = target_cycle[(week_index * len(users) + user_index) % len(target_cycle)]
                if status_value == TimesheetStatus.PENDING_APPROVAL.value and total_target <= 40:
                    total_target = 46.0
                if status_value == TimesheetStatus.DENIED.value and total_target <= 40:
                    total_target = 44.0
                rows = build_rows(projects, tasks_by_project, week_index, user_index, total_target)
                approval_project = max(rows, key=lambda row: sum(row["daily_hours"]))["project"]
                approver = approval_project.project_manager
                if approver and approver.id == user.id:
                    approver = ethan if ethan.id != user.id else maya
                create_timesheet(
                    db,
                    org=org,
                    user=user,
                    week=week,
                    status_value=status_value,
                    rows=rows,
                    approver=approver,
                    approval_project=approval_project,
                    index=created,
                )
                created += 1

        db.commit()
        return {"removed": removed, "created": created}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    summary = seed_demo_timesheets()
    print(f"Demo timesheets refreshed: removed={summary['removed']} created={summary['created']}")
