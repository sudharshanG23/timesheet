from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models import (
    Client,
    Department,
    Invoice,
    Organization,
    Project,
    ProjectType,
    ProjectUser,
    Role,
    Task,
    TaskComment,
    TaskStatusBoard,
    TaskStatusLog,
    TaskTimeLog,
    Team,
    TeamMember,
    TimeEntry,
    TimeLog,
    Timesheet,
    TimesheetEntry,
    User,
)
from app.routers.reports import (
    AccumulatedReportRequest,
    AccumulatedResultsRequest,
    CatalogReportRequest,
    TimesheetProjectExportRequest,
    TimesheetProjectReportRequest,
    ProjectReportRequest,
    _build_accumulated_report,
    _build_accumulated_results,
    _build_accumulated_project_detail,
    _build_accumulated_user_detail,
    _build_accumulated_entry_detail,
    _build_timesheet_project_report,
    export_accumulated_report,
    export_catalog,
    export_timesheet_project_report,
    get_catalog_reports,
    get_completion_trends,
    get_task_aging_report,
    get_team_velocity,
    get_project_variance_report,
    get_team_performance_report,
    get_analytics_summary,
    export_report_pdf,
    search_catalog,
    search_project_report,
)
from app.routers.dashboard import get_executive_project_summary
from app.routers.manager_dashboards import (
    QuickTaskUpdate,
    get_executive_dashboard,
    get_manager_dashboard,
    get_tasks_by_status,
    get_user_summary_for_manager,
    quick_update_task,
)
from app.routers.tasks import _enrich_task
from app.services.metric_contract import is_project_billable
from app.services.report_catalog import REPORT_INDEX
from app.services.report_service import ReportService
from app.utils.current_org import reset_current_organization_id, set_current_organization_id
from app.utils.security import create_access_token


def _headers_for(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id), "organization_id": user.organization_id})
    return {"Authorization": f"Bearer {token}"}


def _make_user(
    *,
    org: Organization,
    department: Department,
    role: Role,
    name: str,
    email: str,
    is_admin: int = 0,
) -> User:
    first, _, last = name.partition(" ")
    return User(
        organization_id=org.id,
        name=name,
        first_name=first,
        last_name=last or first,
        slug=email.split("@")[0].replace(".", "-"),
        email=email,
        password="secret",
        role_id=role.id,
        user_roles=role.id,
        department_id=department.id,
        designation=role.name,
        employment_type="full_time",
        employee_id_display=email.split("@")[0].upper(),
        is_admin=is_admin,
        status=1,
        is_deleted=0,
    )


@pytest.fixture
def report_qa_seed(db):
    now = datetime.utcnow().replace(microsecond=0)

    org = Organization(name="Report QA Org", slug=f"report-qa-{uuid.uuid4().hex[:8]}")
    db.add(org)
    db.flush()

    admin_role = Role(organization_id=org.id, name="System Admin", slug="system-admin", is_admin_role=1, status=1)
    manager_role = Role(organization_id=org.id, name="Project Manager", slug="project-manager", is_admin_role=0, status=1)
    employee_role = Role(organization_id=org.id, name="Employee", slug="employee", is_admin_role=0, status=1)
    db.add_all([admin_role, manager_role, employee_role])
    db.flush()

    department = Department(organization_id=org.id, name="Engineering", slug=f"eng-{uuid.uuid4().hex[:6]}")
    db.add(department)
    db.flush()

    admin = _make_user(org=org, department=department, role=admin_role, name="Report Admin", email=f"report-admin-{uuid.uuid4().hex[:6]}@example.com", is_admin=1)
    manager = _make_user(org=org, department=department, role=manager_role, name="Maya Manager", email=f"maya-manager-{uuid.uuid4().hex[:6]}@example.com")
    other_manager = _make_user(org=org, department=department, role=manager_role, name="Ethan Manager", email=f"ethan-manager-{uuid.uuid4().hex[:6]}@example.com")
    employee = _make_user(org=org, department=department, role=employee_role, name="Priya Employee", email=f"priya-employee-{uuid.uuid4().hex[:6]}@example.com")
    second_employee = _make_user(org=org, department=department, role=employee_role, name="Leo Employee", email=f"leo-employee-{uuid.uuid4().hex[:6]}@example.com")
    db.add_all([admin, manager, other_manager, employee, second_employee])
    db.flush()

    client = Client(organization_id=org.id, client_id=f"CLI-{uuid.uuid4().hex[:6]}", name="QA Client", slug=f"qa-client-{uuid.uuid4().hex[:6]}")
    project_type = ProjectType(organization_id=org.id, name="Implementation", slug=f"implementation-{uuid.uuid4().hex[:6]}")
    db.add_all([client, project_type])
    db.flush()

    alpha = Project(
        organization_id=org.id,
        name="Alpha Reports",
        slug=f"alpha-reports-{uuid.uuid4().hex[:6]}",
        code="ALPHA-R",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=manager.id,
        billing_type="hourly",
        budget_hours=Decimal("120.0"),
        budget_cost=Decimal("10000.0"),
        start_date=(now - timedelta(days=45)).date(),
        end_date=(now + timedelta(days=30)).date(),
        status=1,
        is_deleted=0,
    )
    beta = Project(
        organization_id=org.id,
        name="Beta Reports",
        slug=f"beta-reports-{uuid.uuid4().hex[:6]}",
        code="BETA-R",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=other_manager.id,
        billing_type="hourly",
        budget_hours=Decimal("80.0"),
        budget_cost=Decimal("5000.0"),
        start_date=(now - timedelta(days=30)).date(),
        end_date=(now + timedelta(days=45)).date(),
        status=1,
        is_deleted=0,
    )
    db.add_all([alpha, beta])
    db.flush()

    db.add_all([
        ProjectUser(organization_id=org.id, project_id=alpha.id, user_id=manager.id, role_id=manager_role.id, status=1, is_deleted=0),
        ProjectUser(organization_id=org.id, project_id=alpha.id, user_id=employee.id, role_id=employee_role.id, status=1, is_deleted=0),
        ProjectUser(organization_id=org.id, project_id=alpha.id, user_id=second_employee.id, role_id=employee_role.id, status=1, is_deleted=0),
        ProjectUser(organization_id=org.id, project_id=beta.id, user_id=other_manager.id, role_id=manager_role.id, status=1, is_deleted=0),
        ProjectUser(organization_id=org.id, project_id=beta.id, user_id=second_employee.id, role_id=employee_role.id, status=1, is_deleted=0),
    ])
    db.flush()

    todo = TaskStatusBoard(organization_id=org.id, name="To Do", slug="to-do", sequence=1, status=1, is_deleted=0)
    in_progress = TaskStatusBoard(organization_id=org.id, name="In Progress", slug="in-progress", sequence=2, status=1, is_deleted=0)
    blocked = TaskStatusBoard(organization_id=org.id, name="Blocked", slug="blocked", sequence=3, status=1, is_deleted=0)
    completed = TaskStatusBoard(organization_id=org.id, name="Completed", slug="completed", sequence=4, status=1, is_deleted=0)
    cancelled = TaskStatusBoard(organization_id=org.id, name="Cancelled", slug="cancelled", sequence=5, status=1, is_deleted=0)
    db.add_all([todo, in_progress, blocked, completed, cancelled])
    db.flush()

    def make_task(
        *,
        project: Project,
        name: str,
        assignee: User,
        created_days_ago: int,
        due_offset_days: int,
        status_ref: TaskStatusBoard,
        estimated_hours: str,
        priority: int,
        completed_days_ago: int | None = None,
    ) -> Task:
        completed_at = now - timedelta(days=completed_days_ago) if completed_days_ago is not None else None
        return Task(
            project_id=project.id,
            name=name,
            assigned_to=assignee.id,
            created_by=manager.id,
            reporting_to=manager.id,
            created_at=now - timedelta(days=created_days_ago),
            due_date=(now + timedelta(days=due_offset_days)).date(),
            completed_at=completed_at,
            estimated_hours=Decimal(estimated_hours),
            priority=priority,
            status_id=status_ref.id,
            status=1,
            is_deleted=0,
        )

    alpha_recent_open = make_task(project=alpha, name="Alpha Recent Open", assignee=employee, created_days_ago=5, due_offset_days=3, status_ref=todo, estimated_hours="8.0", priority=1)
    alpha_medium_open = make_task(project=alpha, name="Alpha Medium Open", assignee=employee, created_days_ago=10, due_offset_days=-2, status_ref=in_progress, estimated_hours="6.0", priority=2)
    alpha_older_open = make_task(project=alpha, name="Alpha Older Open", assignee=employee, created_days_ago=20, due_offset_days=-5, status_ref=in_progress, estimated_hours="10.0", priority=3)
    alpha_blocked = make_task(project=alpha, name="Alpha Blocked", assignee=manager, created_days_ago=45, due_offset_days=-1, status_ref=blocked, estimated_hours="12.0", priority=3)
    alpha_stale = make_task(project=alpha, name="Alpha Stale", assignee=second_employee, created_days_ago=75, due_offset_days=-10, status_ref=todo, estimated_hours="4.0", priority=2)
    alpha_completed_recent = make_task(project=alpha, name="Alpha Completed Recent", assignee=employee, created_days_ago=12, due_offset_days=1, status_ref=completed, estimated_hours="8.0", priority=2, completed_days_ago=2)
    alpha_created_recent = make_task(project=alpha, name="Alpha Created Recent", assignee=employee, created_days_ago=1, due_offset_days=7, status_ref=todo, estimated_hours="5.0", priority=1)
    alpha_cancelled = make_task(project=alpha, name="Alpha Cancelled", assignee=employee, created_days_ago=15, due_offset_days=-4, status_ref=cancelled, estimated_hours="3.0", priority=1)
    beta_open = make_task(project=beta, name="Beta Open", assignee=second_employee, created_days_ago=18, due_offset_days=4, status_ref=todo, estimated_hours="7.0", priority=2)
    beta_completed = make_task(project=beta, name="Beta Completed", assignee=second_employee, created_days_ago=8, due_offset_days=2, status_ref=completed, estimated_hours="6.0", priority=2, completed_days_ago=1)
    db.add_all([
        alpha_recent_open,
        alpha_medium_open,
        alpha_older_open,
        alpha_blocked,
        alpha_stale,
        alpha_completed_recent,
        alpha_created_recent,
        alpha_cancelled,
        beta_open,
        beta_completed,
    ])
    db.flush()

    db.add_all([
        TimesheetEntry(
            organization_id=org.id,
            user_id=employee.id,
            project_id=alpha.id,
            task_id=alpha_recent_open.id,
            date=date(2026, 1, 10),
            hours_logged=Decimal("4.0"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=second_employee.id,
            project_id=beta.id,
            task_id=beta_open.id,
            date=date(2026, 1, 12),
            hours_logged=Decimal("6.0"),
        ),
        TimeLog(
            organization_id=org.id,
            user_id=employee.id,
            project_id=alpha.id,
            task_id=alpha_recent_open.id,
            date=datetime(2026, 2, 15, 9, 0, 0),
            hours=3.0,
            notes="Manual log",
            is_billable=True,
        ),
        TaskTimeLog(
            task_id=alpha_completed_recent.id,
            user_id=employee.id,
            start_time=datetime(2026, 3, 5, 10, 0, 0),
            end_time=datetime(2026, 3, 5, 12, 30, 0),
            duration=Decimal("2.5"),
            description="Task timer",
            status=1,
            is_deleted=0,
            created_at=datetime(2026, 3, 5, 12, 30, 0),
        ),
    ])
    db.flush()

    legacy_timesheet = Timesheet(
        id=str(uuid.uuid4()),
        organization_id=org.id,
        user_id=employee.id,
        week_starting=date(2026, 3, 1),
        status="submitted",
        total_hours=1.5,
        created_at=now,
        updated_at=now,
    )
    db.add(legacy_timesheet)
    db.flush()

    db.add(TimeEntry(
        id=str(uuid.uuid4()),
        timesheet_id=legacy_timesheet.id,
        project_id=alpha.id,
        task_id=None,
        day=date(2026, 3, 6),
        hours=1.5,
        notes="Legacy entry",
        expenditure_type="Billable",
        line_key=str(uuid.uuid4()),
        line_order=0,
    ))
    db.flush()

    alpha_team = Team(
        organization_id=org.id,
        name="Alpha Delivery",
        description="Primary delivery team",
        department_id=department.id,
        lead_id=manager.id,
        capacity_hours_week=160.0,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    beta_team = Team(
        organization_id=org.id,
        name="Beta Advisory",
        description="Secondary delivery team",
        department_id=department.id,
        lead_id=other_manager.id,
        capacity_hours_week=120.0,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([alpha_team, beta_team])
    db.flush()

    db.add_all([
        TeamMember(team_id=alpha_team.id, user_id=manager.id, role="lead", allocation_percentage=100.0, is_active=True),
        TeamMember(team_id=alpha_team.id, user_id=employee.id, role="member", allocation_percentage=100.0, is_active=True),
        TeamMember(team_id=beta_team.id, user_id=other_manager.id, role="lead", allocation_percentage=100.0, is_active=True),
        TeamMember(team_id=beta_team.id, user_id=second_employee.id, role="member", allocation_percentage=100.0, is_active=True),
    ])

    db.commit()

    return {
        "now": now,
        "org": org,
        "client": client,
        "admin": admin,
        "manager": manager,
        "other_manager": other_manager,
        "employee": employee,
        "second_employee": second_employee,
        "alpha": alpha,
        "beta": beta,
        "alpha_team": alpha_team,
        "beta_team": beta_team,
        "statuses": {
            "todo": todo,
            "in_progress": in_progress,
            "blocked": blocked,
            "completed": completed,
            "cancelled": cancelled,
        },
        "alpha_tasks": {
            "recent_open": alpha_recent_open,
            "medium_open": alpha_medium_open,
            "older_open": alpha_older_open,
            "blocked": alpha_blocked,
            "stale": alpha_stale,
            "completed_recent": alpha_completed_recent,
            "created_recent": alpha_created_recent,
            "cancelled": alpha_cancelled,
        },
        "beta_tasks": {
            "open": beta_open,
            "completed": beta_completed,
        },
    }


def test_rp_app_001_block_report_access_for_non_manager_roles(client, report_qa_seed):
    response = client.get("/api/reports/catalog", headers=_headers_for(report_qa_seed["employee"]))
    assert response.status_code == 403


def test_rp_app_002_allow_project_manager_access_to_reporting_endpoints(client, report_qa_seed):
    response = client.get("/api/reports/catalog", headers=_headers_for(report_qa_seed["manager"]))
    assert response.status_code == 200
    assert response.json()["modules"]


def test_rp_app_007_aggregate_report_hours_from_all_supported_sources(db, report_qa_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[report_qa_seed["employee"].id],
        project_ids=[report_qa_seed["alpha"].id],
    )

    report = _build_timesheet_project_report(request, db, report_qa_seed["manager"])
    alpha = report["projects"][0]
    assert report["summary"]["total_hours"] == 11.0
    assert any(task["task_key"] == "unassigned" and task["total_hours"] == 1.5 for task in alpha["tasks"])


def test_rp_app_008_reject_report_request_when_start_date_is_after_end_date(db, report_qa_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 6, 30),
        end_date=date(2026, 1, 1),
        user_ids=[],
        project_ids=[],
    )

    with pytest.raises(HTTPException) as exc:
        _build_timesheet_project_report(request, db, report_qa_seed["manager"])

    assert exc.value.status_code == 400


def test_rp_app_013_restrict_export_to_callers_allowed_project_scope(db, report_qa_seed):
    request = TimesheetProjectExportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[],
        selected_project_ids=[report_qa_seed["beta"].id],
    )

    with pytest.raises(HTTPException) as exc:
        export_timesheet_project_report(request, "csv", db, report_qa_seed["manager"])

    assert exc.value.status_code == 400
    assert "assigned project scope" in exc.value.detail


def test_rp_app_014_return_default_task_aging_summary_for_open_tasks(db, report_qa_seed):
    report = get_task_aging_report(db=db, current_user=report_qa_seed["manager"])
    assert report.total_tasks == 6
    assert report.overdue_count == 4
    assert report.avg_age_days > 0
    assert report.items[0].age_days >= report.items[-1].age_days


def test_rp_app_015_filter_task_aging_by_project_id(db, report_qa_seed):
    report = get_task_aging_report(project_id=str(report_qa_seed["alpha"].id), db=db, current_user=report_qa_seed["manager"])
    assert all(item.project_name == "Alpha Reports" for item in report.items)


def test_rp_app_016_filter_task_aging_by_minimum_age_days(db, report_qa_seed):
    report = get_task_aging_report(min_age_days=30, db=db, current_user=report_qa_seed["manager"])
    assert {item.name for item in report.items} == {"Alpha Blocked", "Alpha Stale"}


def test_rp_app_017_exclude_completed_cancelled_and_archived_tasks_from_aging_results(db, report_qa_seed):
    report = get_task_aging_report(db=db, current_user=report_qa_seed["manager"])
    names = {item.name for item in report.items}
    assert "Alpha Completed Recent" not in names
    assert "Alpha Cancelled" not in names


def test_rp_app_018_calculate_overdue_count_and_age_brackets_correctly(db, report_qa_seed):
    report = get_task_aging_report(db=db, current_user=report_qa_seed["manager"])
    assert report.by_age_bracket == {
        "0-7": 2,
        "8-14": 1,
        "15-30": 1,
        "31-60": 1,
        "60+": 1,
    }
    assert report.overdue_count == 4


def test_rp_app_019_limit_aging_items_to_100_rows_while_keeping_total_count(db, report_qa_seed):
    base_now = report_qa_seed["now"]
    alpha = report_qa_seed["alpha"]
    employee = report_qa_seed["employee"]
    manager = report_qa_seed["manager"]
    todo_status_id = report_qa_seed["alpha_tasks"]["recent_open"].status_id

    for index in range(110):
        db.add(Task(
            project_id=alpha.id,
            name=f"Bulk Aging {index}",
            assigned_to=employee.id,
            created_by=manager.id,
            reporting_to=manager.id,
            created_at=base_now - timedelta(days=31 + index),
            due_date=(base_now - timedelta(days=1)).date(),
            estimated_hours=Decimal("1.0"),
            priority=1,
            status_id=todo_status_id,
            status=1,
            is_deleted=0,
        ))
    db.commit()

    report = get_task_aging_report(project_id=str(alpha.id), db=db, current_user=manager)
    assert report.total_tasks == 116
    assert len(report.items) == 100


def test_rp_app_020_generate_completion_trends_for_thirty_day_period(db, report_qa_seed):
    report = get_completion_trends(period="30d", db=db, current_user=report_qa_seed["manager"])
    assert report.period == "30d"
    assert len(report.items) == 31
    assert report.total_created >= 6
    assert report.total_completed >= 1


def test_rp_app_021_filter_completion_trends_by_project_id(db, report_qa_seed):
    report = get_completion_trends(period="30d", project_id=str(report_qa_seed["alpha"].id), db=db, current_user=report_qa_seed["manager"])
    assert report.total_created >= 5
    assert report.total_completed >= 1


def test_rp_app_022_generate_team_velocity_for_selected_weeks(db, report_qa_seed):
    report = get_team_velocity(weeks=4, db=db, current_user=report_qa_seed["manager"])
    alpha_team_item = next(item for item in report.teams if item.team_id == report_qa_seed["alpha_team"].id)
    assert alpha_team_item.tasks_completed >= 1
    assert alpha_team_item.throughput_per_week > 0


def test_rp_app_023_generate_project_variance_with_task_level_breakdown(db, report_qa_seed):
    result = asyncio.run(
        get_project_variance_report(
            project_id=str(report_qa_seed["alpha"].id),
            include_tasks=True,
            db=db,
            current_user=report_qa_seed["manager"],
        )
    )
    assert result["project_name"] == "Alpha Reports"
    assert result["hours_variance"]["estimated_hours"] > 0
    assert "task_variances" in result


def test_rp_app_024_block_project_variance_access_for_project_outside_scope(db, report_qa_seed):
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            get_project_variance_report(
                project_id=str(report_qa_seed["beta"].id),
                include_tasks=True,
                db=db,
                current_user=report_qa_seed["manager"],
            )
        )

    assert exc.value.status_code == 403


def test_rp_app_025_generate_team_performance_for_chosen_date_range(db, report_qa_seed):
    result = asyncio.run(
        get_team_performance_report(
            team_id=report_qa_seed["alpha_team"].id,
            start_date=datetime(2026, 1, 1, 0, 0, 0),
            end_date=datetime(2026, 3, 31, 23, 59, 59),
            db=db,
            current_user=report_qa_seed["manager"],
        )
    )
    assert result["team_name"] == "Alpha Delivery"
    assert result["total_members"] >= 2
    assert result["total_hours_logged"] > 0


def test_rp_app_026_return_report_catalog_definitions(client, report_qa_seed):
    response = client.get("/api/reports/catalog", headers=_headers_for(report_qa_seed["manager"]))
    assert response.status_code == 200
    payload = response.json()
    assert "modules" in payload
    assert any(module["id"] == "timesheet" for module in payload["modules"])


def test_catalog_export_returns_file_response(db, report_qa_seed):
    request = CatalogReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[report_qa_seed["alpha"].id],
    )
    response = export_catalog(
        report_id="task-aging",
        request=request,
        format="xlsx",
        db=db,
        current_user=report_qa_seed["manager"],
    )
    assert response.media_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "task-aging-report.xlsx" in response.headers["Content-Disposition"]


def test_accumulated_report_returns_company_and_employee_sections(db, report_qa_seed):
    request = AccumulatedReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[],
        user_ids=[],
    )

    report = _build_accumulated_report(request, db, report_qa_seed["admin"])

    assert report.period.previous_start_date == date(2025, 10, 3)
    assert report.period.previous_end_date == date(2025, 12, 31)
    assert report.company.kpis.total_projects == 2
    assert report.company.kpis.total_hours == 17.0
    assert report.employee.kpis.total_users == 2
    assert report.employee.kpis.billable_percent == pytest.approx(41.2, abs=0.1)
    assert [row.project_name for row in report.company.summary_rows] == ["Alpha Reports", "Beta Reports"]
    assert report.employee.top_users[0].user_name == "Priya Employee"


def test_accumulated_report_filters_by_project_and_user(db, report_qa_seed):
    request = AccumulatedReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[report_qa_seed["alpha"].id],
        user_ids=[report_qa_seed["employee"].id],
    )

    report = _build_accumulated_report(request, db, report_qa_seed["admin"])

    assert report.company.kpis.total_projects == 1
    assert report.company.kpis.total_hours == 11.0
    assert report.company.kpis.billable_hours == 7.0
    assert report.employee.kpis.total_users == 1
    assert report.employee.summary_rows[0].user_name == "Priya Employee"


def test_accumulated_report_rejects_invalid_date_range(db, report_qa_seed):
    request = AccumulatedReportRequest(
        start_date=date(2026, 3, 31),
        end_date=date(2026, 1, 1),
        project_ids=[],
        user_ids=[],
    )

    with pytest.raises(HTTPException) as exc:
        _build_accumulated_report(request, db, report_qa_seed["admin"])

    assert exc.value.status_code == 400
    assert exc.value.detail == "date-range validation error"


def test_accumulated_report_enforces_project_manager_scope(db, report_qa_seed):
    request = AccumulatedReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[],
        user_ids=[],
    )

    report = _build_accumulated_report(request, db, report_qa_seed["manager"])

    assert report.company.kpis.total_projects == 1
    assert report.company.kpis.total_hours == 11.0
    assert [row.project_name for row in report.company.summary_rows] == ["Alpha Reports"]


def test_accumulated_results_paginate_and_filter_entries(db, report_qa_seed):
    request = AccumulatedResultsRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[],
        user_ids=[],
        source_types=["time_log"],
        query="Manual",
        view="entries",
        page=1,
        page_size=2,
        sort_by="date",
        sort_order="desc",
    )

    result = _build_accumulated_results(request, db, report_qa_seed["admin"])

    assert result.summary.total_entries == 1
    assert result.entries.total == 1
    assert result.entries.items[0].source_key == "time_log"
    assert result.entries.items[0].notes == "Manual log"
    assert result.projects.items[0].project_name == "Alpha Reports"
    assert result.users.items[0].user_name == "Priya Employee"


def test_accumulated_project_detail_enforces_manager_scope(db, report_qa_seed):
    with pytest.raises(HTTPException) as exc:
        _build_accumulated_project_detail(
            report_qa_seed["beta"].id,
            date(2026, 1, 1),
            date(2026, 3, 31),
            db,
            report_qa_seed["manager"],
        )

    assert exc.value.status_code == 404


def test_accumulated_project_detail_includes_project_structure(db, report_qa_seed):
    detail = _build_accumulated_project_detail(
        report_qa_seed["alpha"].id,
        date(2026, 1, 1),
        date(2026, 3, 31),
        db,
        report_qa_seed["admin"],
    )

    assert detail.type == "project"
    assert "milestones" in detail.tables
    assert "sprints" in detail.tables
    assert "epics" in detail.tables
    assert detail.tables["milestones"][0]["total_tasks"] >= 1
    assert detail.tables["sprints"][0]["total_tasks"] >= 1
    assert detail.tables["epics"][0]["total_tasks"] >= 1
    assert "progress_percent" in detail.tables["milestones"][0]


def test_accumulated_user_detail_does_not_leak_outside_manager_scope(db, report_qa_seed):
    with pytest.raises(HTTPException) as exc:
        _build_accumulated_user_detail(
            report_qa_seed["employee"].id,
            date(2026, 1, 1),
            date(2026, 3, 31),
            db,
            report_qa_seed["other_manager"],
        )

    assert exc.value.status_code == 404


def test_accumulated_entry_detail_resolves_all_supported_sources(db, report_qa_seed):
    result = _build_accumulated_results(
        AccumulatedResultsRequest(
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
            project_ids=[],
            user_ids=[],
            view="entries",
            page=1,
            page_size=25,
            sort_by="date",
            sort_order="asc",
        ),
        db,
        report_qa_seed["admin"],
    )
    entries_by_source = {entry.source_key: entry for entry in result.entries.items}

    assert {"timesheet_entry", "time_log", "task_time_log", "weekly_timesheet"}.issubset(entries_by_source)

    for source_key, entry in entries_by_source.items():
        detail = _build_accumulated_entry_detail(
            source_key,
            entry.entry_id,
            date(2026, 1, 1),
            date(2026, 3, 31),
            db,
            report_qa_seed["admin"],
        )
        assert detail.type == "entry"
        assert detail.header["meta"]["source_key"] == source_key


@pytest.mark.parametrize(
    ("export_format", "media_type"),
    [
        ("csv", "text/csv"),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ],
)
def test_accumulated_report_export_formats_return_file_response(db, report_qa_seed, export_format, media_type):
    request = AccumulatedReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        project_ids=[report_qa_seed["alpha"].id],
        user_ids=[],
    )

    token = set_current_organization_id(report_qa_seed["admin"].organization_id)
    try:
        response = export_accumulated_report(request, export_format, db, report_qa_seed["admin"])
    finally:
        reset_current_organization_id(token)

    assert response.media_type == media_type
    assert "accumulated-report-2026-01-01-to-2026-03-31" in response.headers["Content-Disposition"]


def test_task_time_log_propagates_through_tasks_dashboards_and_reports(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    project = report_qa_seed["alpha"]
    task = report_qa_seed["alpha_tasks"]["recent_open"]
    today = date.today()

    log = TaskTimeLog(
        task_id=task.id,
        user_id=admin.id,
        start_time=datetime.utcnow(),
        duration=Decimal("1.25"),
        description="Propagation regression",
        status=1,
        is_deleted=0,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    org_token = set_current_organization_id(admin.organization_id)
    try:
        db.expire(task, ["task_time_logs"])
        assert _enrich_task(db, task)["logged_hours"] == 8.25

        executive = get_executive_dashboard(db, admin)
        assert executive.summary["hours_this_month"] == 1.25
        assert executive.summary["billable_hours"] == 1.25
        assert executive.summary["active_projects"] == 2

        manager = get_manager_dashboard(project_id=project.id, db=db, current_user=admin)
        assert manager.team_tasks_total == 8
        assert manager.team_tasks_pending == 6
        assert manager.team_utilization_avg == 0.8

        report_request = TimesheetProjectReportRequest(
            start_date=today,
            end_date=today,
            project_ids=[project.id],
            user_ids=[],
        )
        assert _build_timesheet_project_report(report_request, db, admin)["summary"]["total_hours"] == 1.25

        log.duration = Decimal("2.50")
        db.commit()
        assert get_executive_dashboard(db, admin).summary["hours_this_month"] == 2.5

        log.is_deleted = 1
        log.deleted_at = datetime.utcnow()
        db.commit()
        assert get_executive_dashboard(db, admin).summary["hours_this_month"] == 0.0
        assert _build_timesheet_project_report(report_request, db, admin)["summary"]["total_hours"] == 0.0
    finally:
        reset_current_organization_id(org_token)


def test_previously_failing_dashboard_and_report_routes_return_success(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    project = report_qa_seed["alpha"]
    org_token = set_current_organization_id(admin.organization_id)
    try:
        drill_down = get_executive_project_summary(str(project.id), db, admin)
        assert drill_down["project"]["id"] == str(project.id)

        analytics = get_analytics_summary(db, admin)
        assert analytics["active_projects"] == 2

        task_aging_pdf = export_report_pdf("task_aging", str(project.id), db, admin)
        assert task_aging_pdf.media_type in {"application/pdf", "text/csv"}

        profitability = search_catalog(
            "project-profitability",
            CatalogReportRequest(project_ids=[project.id]),
            db,
            admin,
        )
        assert profitability["report_id"] == "project-profitability"
    finally:
        reset_current_organization_id(org_token)


@pytest.mark.parametrize(
    "billing_type",
    [
        "fixed",
        "fixed-cost",
        "fixed-price",
        "hourly",
        "time-and-material",
        "time-and-materials",
        "retainer",
    ],
)
def test_metric_contract_recognizes_supported_billable_project_types(billing_type):
    assert is_project_billable(SimpleNamespace(billing_type=billing_type)) is True


@pytest.mark.parametrize("billing_type", ["internal", "", None, "unknown-plan"])
def test_metric_contract_rejects_non_billable_or_unknown_project_types(billing_type):
    assert is_project_billable(SimpleNamespace(billing_type=billing_type)) is False


def test_manager_user_summary_endpoint_returns_http_200(client, report_qa_seed):
    response = client.get(
        f"/api/dashboard/manager/user/{report_qa_seed['employee'].id}/summary",
        params={"project_id": report_qa_seed["alpha"].id},
        headers=_headers_for(report_qa_seed["admin"]),
    )
    assert response.status_code == 200
    assert all("actual_hours" in item for item in response.json()["tasks"])


def test_manager_drilldowns_and_quick_update_use_canonical_task_fields(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    project = report_qa_seed["alpha"]
    task = report_qa_seed["alpha_tasks"]["recent_open"]
    assignee = report_qa_seed["second_employee"]
    completed = report_qa_seed["statuses"]["completed"]
    todo = report_qa_seed["statuses"]["todo"]
    org_token = set_current_organization_id(admin.organization_id)
    try:
        summary = get_user_summary_for_manager(
            str(report_qa_seed["employee"].id),
            project_id=project.id,
            db=db,
            current_user=admin,
        )
        assert summary["total_active_tasks"] > 0
        assert all("actual_hours" in item for item in summary["tasks"])

        status_result = get_tasks_by_status(
            status="in-progress",
            project_id=project.id,
            db=db,
            current_user=admin,
        )
        assert status_result["total"] >= 1
        assert all(item["project_id"] == str(project.id) for item in status_result["tasks"])
        assert all("actual_hours" in item for item in status_result["tasks"])

        updated = quick_update_task(
            str(task.id),
            QuickTaskUpdate(
                status=completed.slug,
                assignee_id=str(assignee.id),
                priority="high",
                comment="Dashboard update regression",
            ),
            db,
            admin,
        )
        assert updated["status"] == "completed"
        assert updated["status_id"] == completed.id
        assert updated["priority"] == "high"
        assert updated["priority_value"] == 3
        assert updated["assignee_id"] == str(assignee.id)
        assert updated["comment_added"] is True
        assert db.query(TaskComment).filter(
            TaskComment.task_id == task.id,
            TaskComment.comment == "Dashboard update regression",
        ).count() == 1
        assert db.query(TaskStatusLog).filter(
            TaskStatusLog.task_id == task.id,
            TaskStatusLog.to_status_id == completed.id,
        ).count() == 1

        reopened = quick_update_task(
            str(task.id),
            QuickTaskUpdate(status=todo.slug),
            db,
            admin,
        )
        assert reopened["status"] == "to_do"
        db.refresh(task)
        assert task.completed_at is None

        with pytest.raises(HTTPException) as exc_info:
            quick_update_task(
                str(task.id),
                QuickTaskUpdate(priority="urgent"),
                db,
                admin,
            )
        assert exc_info.value.status_code == 422

        with pytest.raises(HTTPException) as exc_info:
            quick_update_task(
                str(task.id),
                QuickTaskUpdate(assignee_id=str(report_qa_seed["other_manager"].id)),
                db,
                admin,
            )
        assert exc_info.value.status_code == 422

        with pytest.raises(HTTPException) as exc_info:
            get_tasks_by_status(
                status="total",
                project_id=report_qa_seed["beta"].id,
                db=db,
                current_user=report_qa_seed["manager"],
            )
        assert exc_info.value.status_code == 404

        with pytest.raises(HTTPException) as exc_info:
            get_user_summary_for_manager(
                str(report_qa_seed["other_manager"].id),
                project_id=project.id,
                db=db,
                current_user=admin,
            )
        assert exc_info.value.status_code == 404
    finally:
        reset_current_organization_id(org_token)


def test_revenue_rows_summary_and_chart_use_paid_invoices_only(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    project = report_qa_seed["alpha"]
    client = report_qa_seed["client"]
    db.add_all([
        Invoice(
            id=1001,
            organization_id=admin.organization_id,
            invoice_number="PAID-JAN",
            client_id=client.id,
            project_id=project.id,
            issue_date=date(2026, 1, 10),
            paid_at=datetime(2026, 1, 20, 12, 0),
            total_amount=Decimal("123.45"),
            invoice_status="paid",
            is_deleted=0,
        ),
        Invoice(
            id=1002,
            organization_id=admin.organization_id,
            invoice_number="PAID-FEB-LEGACY",
            client_id=client.id,
            project_id=project.id,
            issue_date=date(2026, 2, 12),
            paid_at=None,
            total_amount=Decimal("76.55"),
            invoice_status="paid",
            is_deleted=0,
        ),
        Invoice(
            id=1003,
            organization_id=admin.organization_id,
            invoice_number="UNPAID",
            client_id=client.id,
            project_id=project.id,
            issue_date=date(2026, 2, 14),
            total_amount=Decimal("999.00"),
            invoice_status="sent",
            is_deleted=0,
        ),
    ])
    db.commit()

    report = search_catalog(
        "revenue",
        CatalogReportRequest(
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
            project_ids=[project.id],
        ),
        db,
        admin,
    )
    assert report["rows"] == [
        {"month": "January 2026", "monthly_revenue": 123.45},
        {"month": "February 2026", "monthly_revenue": 76.55},
    ]
    assert report["summary"][-1] == {"label": "Annual Revenue", "value": 200.0, "tone": "success"}
    assert sum(item["value"] for item in report["charts"]) == 200.0


def test_management_pending_and_unassigned_structure_reports_reconcile(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    unfiltered_management = search_catalog("dashboard-summary", CatalogReportRequest(), db, admin)
    unfiltered_pending_row = next(
        row for row in unfiltered_management["rows"] if row["metric"] == "Pending Timesheets"
    )
    assert unfiltered_pending_row["value"] == 1

    filters = CatalogReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
    )
    management = search_catalog("dashboard-summary", filters, db, admin)
    pending_row = next(row for row in management["rows"] if row["metric"] == "Pending Timesheets")
    assert pending_row["value"] == 1

    task_total = len(search_catalog("task-assignment", filters, db, admin)["rows"])
    hours_total = sum(row["hours"] for row in search_catalog("timesheet-employee", filters, db, admin)["rows"])
    for report_id, bucket_name in (("sprint-hours", "No Sprint"), ("epic-hours", "No Epic")):
        report = search_catalog(report_id, filters, db, admin)
        assert any(row.get("sprint") == bucket_name or row.get("epic") == bucket_name for row in report["rows"])
        summary = {item["label"]: item["value"] for item in report["summary"]}
        assert summary["Tasks"] == task_total
        assert summary["Actual Hours"] == hours_total


def test_project_forecast_ignores_future_days_in_velocity(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    project = report_qa_seed["alpha"]
    today = date.today()
    start = date(2026, 1, 1)
    current = search_project_report(
        ProjectReportRequest(start_date=start, end_date=today, project_ids=[project.id]),
        db,
        admin,
    )
    future = search_project_report(
        ProjectReportRequest(start_date=start, end_date=today + timedelta(days=120), project_ids=[project.id]),
        db,
        admin,
    )
    assert current.projects[0].avg_weekly_velocity == future.projects[0].avg_weekly_velocity


def test_unknown_catalog_report_type_returns_http_400(db, report_qa_seed):
    with pytest.raises(HTTPException) as exc_info:
        search_catalog("not-a-report", CatalogReportRequest(), db, report_qa_seed["admin"])
    assert exc_info.value.status_code == 400


def test_all_catalog_reports_search_and_export_in_every_format(db, report_qa_seed):
    admin = report_qa_seed["admin"]
    request = CatalogReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
    )
    assert len(REPORT_INDEX) == 52
    for report_id in REPORT_INDEX:
        report = search_catalog(report_id, request, db, admin)
        assert report["report_id"] == report_id
        for export_format, expected_media_type in (
            ("csv", "text/csv"),
            ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("pdf", "application/pdf"),
        ):
            response = export_catalog(report_id, request, export_format, db, admin)
            assert response.media_type == expected_media_type


def test_supported_scheduled_reports_generate_real_data(db, report_qa_seed):
    service = ReportService(db)
    admin = report_qa_seed["admin"]

    for report_type in ("task_aging", "completion_trends", "team_velocity", "workload"):
        payload = json.loads(asyncio.run(service.generate_report(report_type, str(admin.id))))
        assert "error" not in payload, report_type
