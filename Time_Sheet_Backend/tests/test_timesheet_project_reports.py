"""Tests for the timesheet project report aggregation."""
from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models import (
    Client,
    Department,
    Organization,
    Project,
    ProjectType,
    ProjectUser,
    Role,
    Task,
    TimeEntry,
    TimeLog,
    Timesheet,
    TimesheetEntry,
    User,
)
from app.routers.reports import (
    TimesheetProjectExportRequest,
    TimesheetProjectReportRequest,
    _build_timesheet_project_report,
    _timesheet_project_export_rows,
    export_timesheet_project_report,
)


@pytest.fixture
def report_seed(db):
    org = Organization(name="Acme", slug="acme")
    db.add(org)
    db.flush()

    admin_role = Role(organization_id=org.id, name="System Admin", slug="system-admin", is_admin_role=1)
    employee_role = Role(organization_id=org.id, name="employee", slug="employee")
    db.add_all([admin_role, employee_role])
    db.flush()

    department = Department(organization_id=org.id, name="Engineering", slug="engineering")
    db.add(department)
    db.flush()

    admin = User(
        organization_id=org.id,
        name="Admin User",
        first_name="Admin",
        last_name="User",
        slug="admin-user",
        email="admin@example.com",
        password="secret",
        role_id=admin_role.id,
        user_roles=admin_role.id,
        department_id=department.id,
        designation="Administrator",
        employment_type="full_time",
        employee_id_display="ADMIN-1",
        is_admin=1,
    )
    alice = User(
        organization_id=org.id,
        name="Alice Smith",
        first_name="Alice",
        last_name="Smith",
        slug="alice-smith",
        email="alice@example.com",
        password="secret",
        role_id=employee_role.id,
        user_roles=employee_role.id,
        department_id=department.id,
        designation="Engineer",
        employment_type="full_time",
        employee_id_display="EMP-ALICE",
    )
    bob = User(
        organization_id=org.id,
        name="Bob Jones",
        first_name="Bob",
        last_name="Jones",
        slug="bob-jones",
        email="bob@example.com",
        password="secret",
        role_id=employee_role.id,
        user_roles=employee_role.id,
        department_id=department.id,
        designation="Engineer",
        employment_type="full_time",
        employee_id_display="EMP-BOB",
    )
    db.add_all([admin, alice, bob])
    db.flush()

    client = Client(organization_id=org.id, client_id="ACME-001", name="Acme Client", slug="acme-client")
    project_type = ProjectType(organization_id=org.id, name="Internal", slug="internal")
    db.add_all([client, project_type])
    db.flush()

    alpha = Project(
        organization_id=org.id,
        name="Alpha",
        slug="alpha",
        code="ALPHA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=admin.id,
    )
    beta = Project(
        organization_id=org.id,
        name="Beta",
        slug="beta",
        code="BETA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=admin.id,
    )
    db.add_all([alpha, beta])
    db.flush()

    db.add_all([
        ProjectUser(
            organization_id=org.id,
            project_id=alpha.id,
            user_id=alice.id,
            role_id=employee_role.id,
            status=1,
            is_deleted=0,
        ),
        ProjectUser(
            organization_id=org.id,
            project_id=beta.id,
            user_id=alice.id,
            role_id=employee_role.id,
            status=1,
            is_deleted=0,
        ),
    ])
    db.flush()

    support = Task(project_id=alpha.id, name="All-In-One Support")
    zero_hour = Task(
        project_id=alpha.id,
        name="Zero Hour Task",
        assigned_to=alice.id,
        due_date=date(2026, 3, 10),
    )
    research = Task(project_id=beta.id, name="Research")
    db.add_all([support, zero_hour, research])
    db.flush()

    db.add_all([
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=alpha.id,
            task_id=support.id,
            date=date(2026, 1, 1),
            hours_logged=Decimal("8.00"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=bob.id,
            project_id=alpha.id,
            task_id=support.id,
            date=date(2026, 1, 9),
            hours_logged=Decimal("4.00"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=alpha.id,
            task_id=support.id,
            date=date(2026, 2, 10),
            hours_logged=Decimal("7.50"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=alpha.id,
            task_id=support.id,
            date=date(2026, 3, 31),
            hours_logged=Decimal("1.25"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=alpha.id,
            task_id=support.id,
            date=date(2026, 4, 1),
            hours_logged=Decimal("99.00"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=beta.id,
            task_id=research.id,
            date=date(2026, 3, 15),
            hours_logged=Decimal("2.75"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=bob.id,
            project_id=beta.id,
            task_id=research.id,
            date=date(2026, 3, 20),
            hours_logged=Decimal("5.00"),
        ),
        TimesheetEntry(
            organization_id=org.id,
            user_id=alice.id,
            project_id=beta.id,
            task_id=research.id,
            date=date(2026, 3, 21),
            hours_logged=Decimal("0.00"),
        ),
    ])
    db.commit()

    admin.role = admin_role
    alice.role = employee_role
    bob.role = employee_role
    return {
        "admin": admin,
        "alice": alice,
        "bob": bob,
        "alpha": alpha,
        "beta": beta,
    }


def test_timesheet_project_report_filters_and_buckets(db, report_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[report_seed["alice"].id],
        project_ids=[],
    )

    report = _build_timesheet_project_report(request, db, report_seed["admin"])

    assert report["summary"] == {
        "total_projects": 2,
        "total_tasks": 3,
        "total_hours": 19.5,
    }
    assert [bucket["key"] for bucket in report["period"]["buckets"]] == ["2026-01", "2026-02", "2026-03"]

    alpha = next(project for project in report["projects"] if project["project_id"] == report_seed["alpha"].id)
    support = next(task for task in alpha["tasks"] if task["task_name"] == "All-In-One Support")
    assert support["buckets"] == {"2026-01": 8.0, "2026-02": 7.5, "2026-03": 1.25}
    assert support["total_hours"] == 16.75


def test_timesheet_project_report_includes_matching_zero_hour_tasks(db, report_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 31),
        user_ids=[report_seed["alice"].id],
        project_ids=[report_seed["alpha"].id],
    )

    report = _build_timesheet_project_report(request, db, report_seed["admin"])

    alpha = report["projects"][0]
    zero_hour = next(task for task in alpha["tasks"] if task["task_name"] == "Zero Hour Task")

    assert report["summary"] == {
        "total_projects": 1,
        "total_tasks": 2,
        "total_hours": 1.25,
    }
    assert zero_hour["buckets"] == {"2026-03": 0.0}
    assert zero_hour["total_hours"] == 0.0
    assert zero_hour["user_names"] == ["Alice Smith"]


def test_timesheet_project_report_project_filter(db, report_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[report_seed["alpha"].id],
    )

    report = _build_timesheet_project_report(request, db, report_seed["admin"])

    assert report["summary"]["total_projects"] == 1
    assert report["summary"]["total_hours"] == 20.75
    assert report["projects"][0]["project_name"] == "Alpha"
    assert report["projects"][0]["task_count"] == 2

    support = next(task for task in report["projects"][0]["tasks"] if task["task_name"] == "All-In-One Support")
    assert support["user_names"] == ["Alice Smith", "Bob Jones"]


def test_timesheet_project_report_non_manager_is_limited_to_self(db, report_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[report_seed["bob"].id],
        project_ids=[],
    )

    report = _build_timesheet_project_report(request, db, report_seed["alice"])

    assert report["summary"]["total_hours"] == 19.5
    for project in report["projects"]:
        for task in project["tasks"]:
            assert task["user_names"] == ["Alice Smith"]


def test_timesheet_project_report_includes_time_logs_and_legacy_time_entries(db, report_seed):
    alpha = report_seed["alpha"]
    alice = report_seed["alice"]

    legacy_timesheet = Timesheet(
        organization_id=alpha.organization_id,
        user_id=alice.id,
        week_starting=date(2026, 3, 2),
        status="submitted",
        total_hours=3.0,
    )
    db.add(legacy_timesheet)
    db.flush()

    db.add(
        TimeEntry(
            timesheet_id=legacy_timesheet.id,
            project_id=alpha.id,
            task_id=None,
            day=date(2026, 3, 5),
            hours=3.0,
            notes="Legacy weekly entry",
        )
    )
    db.add(
        TimeLog(
            organization_id=alpha.organization_id,
            user_id=alice.id,
            project_id=alpha.id,
            task_id=None,
            date=datetime(2026, 3, 7, 9, 0, 0),
            hours=2.0,
            notes="Manual timer log",
            is_billable=True,
        )
    )
    db.commit()

    request = TimesheetProjectReportRequest(
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 31),
        user_ids=[alice.id],
        project_ids=[alpha.id],
    )

    report = _build_timesheet_project_report(request, db, report_seed["admin"])

    assert report["summary"] == {
        "total_projects": 1,
        "total_tasks": 3,
        "total_hours": 6.25,
    }

    alpha_report = report["projects"][0]
    unassigned = next(task for task in alpha_report["tasks"] if task["task_key"] == "unassigned")
    assert unassigned["buckets"] == {"2026-03": 5.0}
    assert unassigned["total_hours"] == 5.0


def test_timesheet_project_export_rows_match_visible_project_data(db, report_seed):
    request = TimesheetProjectReportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[report_seed["alpha"].id],
    )

    report = _build_timesheet_project_report(request, db, report_seed["admin"])
    headers, rows = _timesheet_project_export_rows(report)

    assert headers == [
        "Project Name",
        "Task Key",
        "Task Name",
        "Users",
        "January 2026",
        "February 2026",
        "March 2026",
        "Total Hours",
    ]
    assert rows[0][0] == "Alpha"
    assert rows[0][2] == "All-In-One Support"
    assert rows[0][-1] == 20.75
    assert rows[1][2] == "Zero Hour Task"
    assert rows[1][-1] == 0.0
    assert rows[2][2] == "Project Total"


def test_timesheet_project_export_requires_selected_projects(db, report_seed):
    request = TimesheetProjectExportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[],
        selected_project_ids=[],
    )

    with pytest.raises(HTTPException) as exc:
        export_timesheet_project_report(request, "csv", db, report_seed["admin"])

    assert exc.value.status_code == 400


def test_timesheet_project_export_respects_project_filter(db, report_seed):
    request = TimesheetProjectExportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[report_seed["beta"].id],
        selected_project_ids=[report_seed["alpha"].id],
    )

    with pytest.raises(HTTPException) as exc:
        export_timesheet_project_report(request, "csv", db, report_seed["admin"])

    assert exc.value.status_code == 400


@pytest.mark.parametrize(
    ("export_format", "media_type"),
    [
        ("csv", "text/csv"),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ],
)
def test_timesheet_project_export_formats_return_file_response(db, report_seed, export_format, media_type):
    request = TimesheetProjectExportRequest(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        user_ids=[],
        project_ids=[],
        selected_project_ids=[report_seed["alpha"].id],
    )

    response = export_timesheet_project_report(request, export_format, db, report_seed["admin"])

    assert response.media_type == media_type
    assert "timesheet-project-report-2026-01-01-to-2026-03-31" in response.headers["content-disposition"]
