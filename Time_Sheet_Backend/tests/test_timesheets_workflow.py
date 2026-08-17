from datetime import date, timedelta

import pytest
from fastapi import HTTPException

from app.models import Client, Department, Milestone, Notification, Organization, Project, ProjectType, ProjectUser, Role, Task, TimeEntry, Timesheet, User
from app.routers.timesheets import (
    _submit_timesheet_record,
    approve_timesheet_row,
    create_timesheet,
    deny_timesheet,
    deny_timesheet_row,
    list_timesheet_approvals,
    submit_new_timesheet,
)
from app.schemas import TimesheetApprovalAction, TimesheetCreate, TimesheetRowCreate
from app.utils.current_org import reset_current_organization_id, set_current_organization_id


@pytest.fixture(autouse=True)
def _request_organization_context():
    token = set_current_organization_id(1)
    try:
        yield
    finally:
        reset_current_organization_id(token)


def _seed_timesheet_context(db):
    org = Organization(name="Acme", slug="acme")
    db.add(org)
    db.flush()

    admin_role = Role(organization_id=org.id, name="System Admin", slug="system-admin", is_admin_role=1)
    employee_role = Role(organization_id=org.id, name="Employee", slug="employee")
    manager_role = Role(organization_id=org.id, name="Project Manager", slug="project-manager")
    db.add_all([admin_role, employee_role, manager_role])
    db.flush()

    department = Department(organization_id=org.id, name="Engineering", slug="engineering")
    db.add(department)
    db.flush()

    admin = User(
        organization_id=org.id,
        name="Org Admin",
        first_name="Org",
        last_name="Admin",
        slug="org-admin",
        email="org-admin@example.com",
        password="secret",
        role_id=admin_role.id,
        user_roles=admin_role.id,
        department_id=department.id,
        designation="Admin",
        employment_type="full_time",
        employee_id_display="ADM-1",
        is_admin=1,
    )
    project_admin = User(
        organization_id=org.id,
        name="Project Admin",
        first_name="Project",
        last_name="Admin",
        slug="project-admin",
        email="project-admin@example.com",
        password="secret",
        role_id=manager_role.id,
        user_roles=manager_role.id,
        department_id=department.id,
        designation="Project Admin",
        employment_type="full_time",
        employee_id_display="PM-1",
    )
    beta_project_admin = User(
        organization_id=org.id,
        name="Beta Project Admin",
        first_name="Beta",
        last_name="Project Admin",
        slug="beta-project-admin",
        email="beta-project-admin@example.com",
        password="secret",
        role_id=manager_role.id,
        user_roles=manager_role.id,
        department_id=department.id,
        designation="Project Admin",
        employment_type="full_time",
        employee_id_display="PM-2",
    )
    employee = User(
        organization_id=org.id,
        name="Employee User",
        first_name="Employee",
        last_name="User",
        slug="employee-user",
        email="employee@example.com",
        password="secret",
        role_id=employee_role.id,
        user_roles=employee_role.id,
        department_id=department.id,
        designation="Engineer",
        employment_type="full_time",
        employee_id_display="EMP-1",
    )
    second_employee = User(
        organization_id=org.id,
        name="Second Employee",
        first_name="Second",
        last_name="Employee",
        slug="second-employee",
        email="employee-two@example.com",
        password="secret",
        role_id=employee_role.id,
        user_roles=employee_role.id,
        department_id=department.id,
        designation="Engineer",
        employment_type="full_time",
        employee_id_display="EMP-2",
    )
    db.add_all([admin, project_admin, beta_project_admin, employee, second_employee])
    db.flush()

    admin.role = admin_role
    project_admin.role = manager_role
    beta_project_admin.role = manager_role
    employee.role = employee_role
    second_employee.role = employee_role

    client = Client(organization_id=org.id, client_id="CLI-1", name="Acme Client", slug="acme-client")
    project_type = ProjectType(organization_id=org.id, name="Implementation", slug="implementation")
    db.add_all([client, project_type])
    db.flush()

    alpha = Project(
        organization_id=org.id,
        name="Alpha",
        slug="alpha",
        code="ALPHA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=project_admin.id,
    )
    beta = Project(
        organization_id=org.id,
        name="Beta",
        slug="beta",
        code="BETA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=beta_project_admin.id,
    )
    db.add_all([alpha, beta])
    db.flush()

    db.add_all(
        [
            ProjectUser(
                organization_id=org.id,
                project_id=alpha.id,
                user_id=project_admin.id,
                role_id=manager_role.id,
                status=1,
            ),
            ProjectUser(
                organization_id=org.id,
                project_id=beta.id,
                user_id=beta_project_admin.id,
                role_id=manager_role.id,
                status=1,
            ),
        ]
    )
    db.flush()

    alpha_task = Task(project_id=alpha.id, name="Alpha Task")
    beta_task = Task(project_id=beta.id, name="Beta Task")
    db.add_all([alpha_task, beta_task])
    db.flush()

    return {
        "org": org,
        "admin": admin,
        "project_admin": project_admin,
        "beta_project_admin": beta_project_admin,
        "employee": employee,
        "second_employee": second_employee,
        "alpha": alpha,
        "beta": beta,
        "alpha_task": alpha_task,
        "beta_task": beta_task,
    }


def _create_weekly_timesheet(
    db,
    seed,
    *,
    hours_by_project: list[tuple[int, int | None, list[float], str]],
    week_starting: date = date(2026, 6, 7),
    user_key: str = "employee",
):
    timesheet = Timesheet(
        organization_id=seed["org"].id,
        user_id=seed[user_key].id,
        week_starting=week_starting,
        status="draft",
        total_hours=0,
    )
    db.add(timesheet)
    db.flush()

    total_hours = 0.0
    for row_index, (project_id, task_id, daily_hours, expenditure_type) in enumerate(hours_by_project):
        for day_index, hours in enumerate(daily_hours):
            total_hours += hours
            db.add(
                TimeEntry(
                    timesheet_id=timesheet.id,
                    project_id=project_id,
                    task_id=task_id,
                    day=week_starting + timedelta(days=day_index),
                    hours=hours,
                    notes=None,
                    expenditure_type=expenditure_type,
                    line_key=f"row-{row_index + 1}",
                    line_order=row_index,
                )
            )
    timesheet.total_hours = total_hours
    db.commit()
    db.refresh(timesheet)
    return timesheet


def test_submit_under_40_hours_is_rejected_and_remains_draft(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 6, 0, 0], "Billable"),
        ],
    )

    with pytest.raises(HTTPException) as exc_info:
        _submit_timesheet_record(timesheet, db, seed["employee"])

    assert exc_info.value.status_code == 400
    assert "at least 40 total hours" in exc_info.value.detail.lower()
    db.refresh(timesheet)
    assert timesheet.status == "draft"
    assert timesheet.approvals == []


def test_submit_exactly_40_hours_routes_to_project_owner(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 8, 0, 0], "Billable"),
        ],
    )

    submitted = _submit_timesheet_record(timesheet, db, seed["employee"])

    assert submitted.status == "pending_approval"
    assert submitted.approval_owner_user_id == seed["project_admin"].id
    assert submitted.total_hours == 40.0
    assert all(item.decision != "auto_approved" for item in submitted.approvals)


def test_atomic_new_submission_rolls_back_when_total_is_under_40(db):
    seed = _seed_timesheet_context(db)
    payload = TimesheetCreate(
        week_starting=date(2026, 7, 5),
        rows=[
            TimesheetRowCreate(
                project_id=seed["alpha"].id,
                task_id=seed["alpha_task"].id,
                expenditure_type="Billable",
                daily_hours=[8, 8, 8, 8, 6, 0, 0],
            )
        ],
    )

    with pytest.raises(HTTPException) as exc_info:
        submit_new_timesheet(payload, db, seed["employee"])

    assert exc_info.value.status_code == 400
    assert "at least 40 total hours" in exc_info.value.detail.lower()
    assert (
        db.query(Timesheet)
        .filter(
            Timesheet.user_id == seed["employee"].id,
            Timesheet.week_starting == date(2026, 7, 5),
        )
        .count()
        == 0
    )


def test_timesheet_row_persists_and_serializes_selected_hierarchy(db):
    seed = _seed_timesheet_context(db)
    milestone = Milestone(project_id=seed["alpha"].id, name="Launch", slug="launch")
    db.add(milestone)
    db.commit()

    created = create_timesheet(
        TimesheetCreate(
            week_starting=date(2026, 7, 5),
            rows=[
                TimesheetRowCreate(
                    project_id=seed["alpha"].id,
                    task_id=seed["alpha_task"].id,
                    milestone_id=milestone.id,
                    expenditure_type="Billable",
                    daily_hours=[8, 8, 8, 8, 8, 0, 0],
                )
            ],
        ),
        db,
        seed["employee"],
    )

    assert created.rows[0].task_id == seed["alpha_task"].id
    assert created.rows[0].task_name == "Alpha Task"
    assert created.rows[0].milestone_id == milestone.id
    assert created.rows[0].milestone_name == "Launch"
    stored_entries = db.query(TimeEntry).filter(TimeEntry.timesheet_id == created.id).all()
    assert stored_entries
    assert all(entry.milestone_id == milestone.id for entry in stored_entries)


def test_timesheet_row_rejects_hierarchy_from_another_project(db):
    seed = _seed_timesheet_context(db)
    milestone = Milestone(project_id=seed["beta"].id, name="Beta Launch", slug="beta-launch")
    db.add(milestone)
    db.commit()

    with pytest.raises(HTTPException) as exc_info:
        create_timesheet(
            TimesheetCreate(
                week_starting=date(2026, 7, 5),
                rows=[
                    TimesheetRowCreate(
                        project_id=seed["alpha"].id,
                        task_id=seed["alpha_task"].id,
                        milestone_id=milestone.id,
                        expenditure_type="Billable",
                        daily_hours=[8, 8, 8, 8, 8, 0, 0],
                    )
                ],
            ),
            db,
            seed["employee"],
        )

    assert exc_info.value.status_code == 400
    assert "invalid milestone_id" in exc_info.value.detail.lower()


def test_submit_over_40_hours_routes_to_highest_hours_project_owner(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [5, 5, 5, 5, 5, 0, 0], "Billable"),
            (seed["beta"].id, seed["beta_task"].id, [6, 5, 5, 5, 0, 0, 0], "Non-Billable"),
        ],
    )

    submitted = _submit_timesheet_record(timesheet, db, seed["employee"])

    assert submitted.status == "pending_approval"
    assert submitted.total_hours == 46.0
    assert submitted.approval_owner_project_id == seed["alpha"].id
    assert submitted.approval_owner_user_id == seed["project_admin"].id
    assert any(item.decision == "pending" for item in submitted.approvals)


def test_reporting_to_manager_sees_routed_timesheet_and_employee_queue_stays_empty(db):
    seed = _seed_timesheet_context(db)
    employee_role_id = seed["employee"].role_id
    db.add(
        ProjectUser(
            organization_id=seed["org"].id,
            project_id=seed["alpha"].id,
            user_id=seed["employee"].id,
            role_id=employee_role_id,
            reporting_to=seed["project_admin"].id,
            status=1,
        )
    )
    db.commit()

    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 8, 3, 0], "Billable"),
        ],
    )

    submitted = _submit_timesheet_record(timesheet, db, seed["employee"])
    employee_queue = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        db=db,
        current_user=seed["employee"],
    )
    manager_queue = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        db=db,
        current_user=seed["project_admin"],
    )

    assert submitted.status == "pending_approval"
    assert submitted.approval_owner_user_id == seed["project_admin"].id
    assert employee_queue == []
    assert any(item.id == submitted.id for item in manager_queue)


def test_denied_timesheet_can_be_resubmitted(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 8, 3, 0], "Billable"),
        ],
    )

    pending = _submit_timesheet_record(timesheet, db, seed["employee"])
    denied_response = deny_timesheet(
        pending.id,
        TimesheetApprovalAction(comment="Please clarify weekend overtime."),
        db,
        seed["project_admin"],
    )
    db.refresh(timesheet)

    assert denied_response.status == "rejected"
    assert timesheet.status == "denied"
    assert timesheet.decision_comment == "Please clarify weekend overtime."
    assert denied_response.rows[0].manager_feedback == "Please clarify weekend overtime."

    rejection_notification = (
        db.query(Notification)
        .filter(
            Notification.user_id == seed["employee"].id,
            Notification.type == "timesheet_rejected",
        )
        .order_by(Notification.created_at.desc())
        .first()
    )
    assert rejection_notification is not None
    assert "Please clarify weekend overtime." in rejection_notification.message
    assert rejection_notification.link == f"/timesheets/new?week_starting={timesheet.week_starting.isoformat()}"
    assert rejection_notification.data["reason"] == "Please clarify weekend overtime."

    with pytest.raises(HTTPException) as exc_info:
        _submit_timesheet_record(timesheet, db, seed["employee"])
    assert exc_info.value.status_code == 400
    detail = exc_info.value.detail.lower()
    assert "resolution comment is required" in detail
    assert "employee comment is required" in detail

    resubmitted = _submit_timesheet_record(
        timesheet,
        db,
        seed["employee"],
        resolution_comment="Weekend overtime is now documented in the weekly notes.",
    )

    assert resubmitted.status == "pending_approval"
    assert resubmitted.last_resubmitted_at is not None
    decisions = [item.decision for item in resubmitted.approvals]
    assert "denied" in decisions
    assert "resubmitted" in decisions
    assert next(item.comment for item in reversed(resubmitted.approvals) if item.decision == "resubmitted") == (
        "Weekend overtime is now documented in the weekly notes."
    )

    manager_notifications = (
        db.query(Notification)
        .filter(
            Notification.user_id == seed["project_admin"].id,
            Notification.type == "timesheet_submitted",
        )
        .order_by(Notification.created_at.desc())
        .all()
    )
    assert any(
        "Weekend overtime is now documented" in notification.message
        for notification in manager_notifications
    )


def test_project_scoped_row_approvals_require_matching_approver(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [5, 5, 5, 5, 5, 0, 0], "Billable"),
            (seed["beta"].id, seed["beta_task"].id, [4, 4, 4, 4, 5, 0, 0], "Non-Billable"),
        ],
    )

    pending = _submit_timesheet_record(timesheet, db, seed["employee"])

    alpha_admin_queue = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        db=db,
        current_user=seed["project_admin"],
    )
    beta_admin_queue = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        db=db,
        current_user=seed["beta_project_admin"],
    )

    assert any(item.id == pending.id for item in alpha_admin_queue)
    assert any(item.id == pending.id for item in beta_admin_queue)

    pending_detail = next(item for item in alpha_admin_queue if item.id == pending.id)
    pending_row_approvers = {row.line_key: row.approver_user_id for row in pending_detail.rows}
    assert pending_row_approvers["row-1"] == seed["project_admin"].id
    assert pending_row_approvers["row-2"] == seed["beta_project_admin"].id

    with pytest.raises(HTTPException) as exc_info:
        approve_timesheet_row(
            pending.id,
            "row-2",
            TimesheetApprovalAction(comment="Wrong approver"),
            db,
            seed["project_admin"],
        )
    assert exc_info.value.status_code == 403

    after_alpha = approve_timesheet_row(
        pending.id,
        "row-1",
        TimesheetApprovalAction(comment="Alpha approved"),
        db,
        seed["project_admin"],
    )
    assert after_alpha.status == "pending_approval"
    assert {row.line_key: row.approval_status for row in after_alpha.rows}["row-1"] == "approved"
    assert {row.line_key: row.approval_status for row in after_alpha.rows}["row-2"] == "pending"

    final = approve_timesheet_row(
        pending.id,
        "row-2",
        TimesheetApprovalAction(comment="Beta approved"),
        db,
        seed["beta_project_admin"],
    )
    assert final.status == "approved"
    assert all(row.approval_status == "approved" for row in final.rows)


def test_org_admin_can_review_all_rows_and_denial_rolls_up_when_no_pending_rows(db):
    seed = _seed_timesheet_context(db)
    timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [5, 5, 5, 5, 5, 0, 0], "Billable"),
            (seed["beta"].id, seed["beta_task"].id, [4, 4, 4, 4, 5, 0, 0], "Non-Billable"),
        ],
        week_starting=date(2026, 6, 14),
    )

    pending = _submit_timesheet_record(timesheet, db, seed["employee"])
    after_approval = approve_timesheet_row(
        pending.id,
        "row-1",
        TimesheetApprovalAction(comment="Approved by org admin"),
        db,
        seed["admin"],
    )
    final = deny_timesheet_row(
        pending.id,
        "row-2",
        TimesheetApprovalAction(comment="Denied by org admin"),
        db,
        seed["admin"],
    )

    assert after_approval.status == "pending_approval"
    assert final.status == "rejected"
    assert final.decision_comment == "Denied by org admin"


def test_approval_filters_support_project_week_and_all_statuses(db):
    seed = _seed_timesheet_context(db)

    approved_timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 8, 0, 0], "Billable"),
        ],
        week_starting=date(2026, 6, 7),
    )
    submitted_for_approval = _submit_timesheet_record(approved_timesheet, db, seed["employee"])
    approve_timesheet_row(
        submitted_for_approval.id,
        "row-1",
        TimesheetApprovalAction(comment="Approved"),
        db,
        seed["project_admin"],
    )

    pending_timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [5, 5, 5, 5, 5, 0, 0], "Billable"),
            (seed["beta"].id, seed["beta_task"].id, [4, 4, 4, 4, 5, 0, 0], "Non-Billable"),
        ],
        week_starting=date(2026, 6, 14),
    )
    pending = _submit_timesheet_record(pending_timesheet, db, seed["employee"])

    denied_timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["beta"].id, seed["beta_task"].id, [7, 7, 7, 7, 7, 0, 0], "Non-Billable"),
            (seed["alpha"].id, seed["alpha_task"].id, [2, 2, 2, 2, 3, 0, 0], "Billable"),
        ],
        week_starting=date(2026, 6, 21),
    )
    denied = _submit_timesheet_record(denied_timesheet, db, seed["employee"])
    deny_timesheet_row(
        denied.id,
        "row-1",
        TimesheetApprovalAction(comment="Need changes"),
        db,
        seed["beta_project_admin"],
    )
    approve_timesheet_row(
        denied.id,
        "row-2",
        TimesheetApprovalAction(comment="Alpha okay"),
        db,
        seed["project_admin"],
    )

    all_items = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        db=db,
        current_user=seed["admin"],
    )
    all_statuses = [item.status for item in all_items]

    assert pending.id in [item.id for item in all_items]
    assert approved_timesheet.id in [item.id for item in all_items]
    assert denied.id in [item.id for item in all_items]
    assert all_statuses[0] == "pending_approval"

    alpha_items = list_timesheet_approvals(
        status_filter=None,
        project_id=seed["alpha"].id,
        week_starting=None,
        user_id=None,
        db=db,
        current_user=seed["admin"],
    )
    assert pending.id in [item.id for item in alpha_items]
    assert approved_timesheet.id in [item.id for item in alpha_items]

    week_items = list_timesheet_approvals(
        status_filter=None,
        week_starting=date(2026, 6, 17),
        project_id=None,
        user_id=None,
        db=db,
        current_user=seed["admin"],
    )
    assert [item.id for item in week_items] == [pending.id]

    second_user_timesheet = _create_weekly_timesheet(
        db,
        seed,
        hours_by_project=[
            (seed["alpha"].id, seed["alpha_task"].id, [8, 8, 8, 8, 8, 1, 0], "Billable"),
        ],
        week_starting=date(2026, 6, 28),
        user_key="second_employee",
    )
    second_pending = _submit_timesheet_record(second_user_timesheet, db, seed["second_employee"])

    second_user_items = list_timesheet_approvals(
        status_filter=None,
        project_id=None,
        week_starting=None,
        user_id=seed["second_employee"].id,
        db=db,
        current_user=seed["admin"],
    )
    assert [item.id for item in second_user_items] == [second_pending.id]
