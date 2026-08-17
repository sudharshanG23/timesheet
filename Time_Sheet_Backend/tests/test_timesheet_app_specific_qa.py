from datetime import date

import pytest
from fastapi import HTTPException

from app.models import Client, Department, Organization, Project, ProjectType, ProjectUser, Role, Task, User
from app.routers.timesheets import (
    approve_all_timesheet_rows,
    approve_timesheet_row,
    create_timesheet,
    deny_timesheet,
    deny_timesheet_row,
    get_all_timesheets,
    get_my_timesheets,
    submit_timesheet,
    update_timesheet,
)
from app.schemas import TimesheetApprovalAction, TimesheetCreate, TimesheetRowApprovalAction, TimesheetRowCreate, TimesheetSubmitAction, TimesheetUpdate
from app.utils.current_org import reset_current_organization_id, set_current_organization_id


@pytest.fixture(autouse=True)
def _request_organization_context():
    token = set_current_organization_id(1)
    try:
        yield
    finally:
        reset_current_organization_id(token)


def _create_user(
    db,
    *,
    org: Organization,
    role: Role,
    department: Department,
    name: str,
    email: str,
    is_admin: int = 0,
) -> User:
    first_name, _, last_name = name.partition(" ")
    user = User(
        organization_id=org.id,
        name=name,
        first_name=first_name,
        last_name=last_name or first_name,
        slug=email.split("@")[0].replace(".", "-"),
        email=email,
        password="secret",
        role_id=role.id,
        user_roles=role.id,
        department_id=department.id,
        designation=role.name,
        employment_type="full_time",
        employee_id_display=email.split("@")[0].upper()[:10],
        is_admin=is_admin,
    )
    db.add(user)
    db.flush()
    user.role = role
    return user


def _membership(
    db,
    *,
    org: Organization,
    project: Project,
    user: User,
    role: Role,
    reporting_to: int | None = None,
) -> None:
    db.add(
        ProjectUser(
            organization_id=org.id,
            project_id=project.id,
            user_id=user.id,
            role_id=role.id,
            reporting_to=reporting_to,
            status=1,
            is_deleted=0,
        )
    )
    db.flush()


def _row(
    *,
    project_id: int | None = None,
    task_id: int | None = None,
    task_name: str | None = None,
    expenditure_type: str | None = "Billable",
    daily_hours: list[float] | None = None,
    notes: str | None = None,
    line_key: str | None = None,
) -> TimesheetRowCreate:
    return TimesheetRowCreate(
        line_key=line_key,
        project_id=project_id,
        task_id=task_id,
        task_name=task_name,
        expenditure_type=expenditure_type,
        daily_hours=daily_hours or [8, 8, 8, 8, 8, 0, 0],
        notes=notes,
    )


def _create_draft(db, user: User, week_starting: date, rows: list[TimesheetRowCreate], achievement: str | None = None):
    return create_timesheet(
        TimesheetCreate(
            week_starting=week_starting,
            achievement=achievement,
            rows=rows,
        ),
        db,
        user,
    )


def _submit(db, user: User, timesheet_id: str, resolution_comment: str | None = None):
    return submit_timesheet(
        timesheet_id,
        db,
        user,
        TimesheetSubmitAction(resolution_comment=resolution_comment),
    )


@pytest.fixture
def qa_seed(db):
    org = Organization(name="Acme", slug="acme")
    db.add(org)
    db.flush()

    admin_role = Role(organization_id=org.id, name="System Admin", slug="system-admin", is_admin_role=1)
    manager_role = Role(organization_id=org.id, name="Project Manager", slug="project-manager")
    employee_role = Role(organization_id=org.id, name="Employee", slug="employee")
    db.add_all([admin_role, manager_role, employee_role])
    db.flush()

    department = Department(organization_id=org.id, name="Engineering", slug="engineering")
    db.add(department)
    db.flush()

    admin = _create_user(
        db,
        org=org,
        role=admin_role,
        department=department,
        name="Org Admin",
        email="org-admin@example.com",
        is_admin=1,
    )
    alpha_manager = _create_user(
        db,
        org=org,
        role=manager_role,
        department=department,
        name="Alpha Manager",
        email="alpha-manager@example.com",
    )
    beta_manager = _create_user(
        db,
        org=org,
        role=manager_role,
        department=department,
        name="Beta Manager",
        email="beta-manager@example.com",
    )
    employee = _create_user(
        db,
        org=org,
        role=employee_role,
        department=department,
        name="Employee User",
        email="employee@example.com",
    )
    second_employee = _create_user(
        db,
        org=org,
        role=employee_role,
        department=department,
        name="Second Employee",
        email="second@example.com",
    )
    outsider = _create_user(
        db,
        org=org,
        role=employee_role,
        department=department,
        name="Outsider User",
        email="outsider@example.com",
    )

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
        project_manager_id=admin.id,
    )
    beta = Project(
        organization_id=org.id,
        name="Beta",
        slug="beta",
        code="BETA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=beta_manager.id,
    )
    gamma = Project(
        organization_id=org.id,
        name="Gamma",
        slug="gamma",
        code="GAMMA",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=None,
    )
    db.add_all([alpha, beta, gamma])
    db.flush()

    alpha_task = Task(project_id=alpha.id, name="Alpha Task")
    beta_task = Task(project_id=beta.id, name="Beta Task")
    gamma_task = Task(project_id=gamma.id, name="Gamma Task")
    db.add_all([alpha_task, beta_task, gamma_task])
    db.flush()

    _membership(db, org=org, project=alpha, user=admin, role=admin_role)
    _membership(db, org=org, project=alpha, user=alpha_manager, role=manager_role)
    _membership(db, org=org, project=alpha, user=employee, role=employee_role, reporting_to=alpha_manager.id)
    _membership(db, org=org, project=alpha, user=second_employee, role=employee_role)

    _membership(db, org=org, project=beta, user=beta_manager, role=manager_role)
    _membership(db, org=org, project=beta, user=employee, role=employee_role)
    _membership(db, org=org, project=beta, user=second_employee, role=employee_role, reporting_to=beta_manager.id)

    _membership(db, org=org, project=gamma, user=employee, role=employee_role)

    db.commit()

    return {
        "org": org,
        "admin_role": admin_role,
        "manager_role": manager_role,
        "employee_role": employee_role,
        "department": department,
        "admin": admin,
        "alpha_manager": alpha_manager,
        "beta_manager": beta_manager,
        "employee": employee,
        "second_employee": second_employee,
        "outsider": outsider,
        "alpha": alpha,
        "beta": beta,
        "gamma": gamma,
        "alpha_task": alpha_task,
        "beta_task": beta_task,
        "gamma_task": gamma_task,
    }


def test_ts_app_001_create_weekly_draft_for_valid_sunday(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )

    assert created.status == "draft"
    assert created.week_starting == date(2026, 6, 28)
    assert len(created.rows) == 1


def test_ts_app_002_prevent_duplicate_timesheet_for_same_week(qa_seed, db):
    _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )

    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id)],
        )

    assert exc_info.value.status_code == 400
    assert "already exists" in exc_info.value.detail.lower()


def test_ts_app_003_normalize_midweek_date_to_sunday(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 7, 1),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )

    assert created.week_starting == date(2026, 6, 28)


def test_ts_app_004_add_row_with_project_task_and_billable_type(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 8, 8, 8, 8, 0, 0])],
    )

    assert created.rows[0].project_id == qa_seed["alpha"].id
    assert created.rows[0].task_id == qa_seed["alpha_task"].id
    assert created.rows[0].expenditure_type == "Billable"
    assert created.rows[0].row_total == 40.0


def test_ts_app_005_allow_free_text_task_name_without_task_id(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_name="Ad-hoc Meeting", task_id=None)],
    )

    assert created.rows[0].task_id is None
    assert created.rows[0].task_name == "Ad-hoc Meeting"


def test_ts_app_006_reject_row_without_exactly_seven_daily_values(qa_seed, db):
    with pytest.raises(Exception):
        TimesheetRowCreate(project_id=qa_seed["alpha"].id, daily_hours=[8, 8, 8, 8, 8])


def test_ts_app_007_reject_negative_hour_values(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[-1, 8, 8, 8, 8, 0, 0])],
        )

    assert exc_info.value.status_code == 400
    assert "cannot be negative" in exc_info.value.detail


def test_ts_app_008_reject_day_values_above_24_hours(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 25, 8, 8, 8, 0, 0])],
        )

    assert exc_info.value.status_code == 400
    assert "cannot exceed 24" in exc_info.value.detail


def test_ts_app_008a_reject_non_finite_hour_values(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [
                _row(
                    project_id=qa_seed["alpha"].id,
                    task_id=qa_seed["alpha_task"].id,
                    daily_hours=[float("nan"), 8, 8, 8, 8, 0, 0],
                )
            ],
        )

    assert exc_info.value.status_code == 400
    assert "invalid hour value" in exc_info.value.detail.lower()


def test_ts_app_009_normalize_supported_expenditure_aliases(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, expenditure_type="no billable")],
    )

    assert created.rows[0].expenditure_type == "Non-Billable"


def test_ts_app_010_reject_unsupported_expenditure_types(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, expenditure_type="Overtime")],
        )

    assert exc_info.value.status_code == 400
    assert "must be Billable or Non-Billable" in exc_info.value.detail


def test_ts_app_011_reject_duplicate_project_task_expenditure_combinations(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [
                _row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id),
                _row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id),
            ],
        )

    assert exc_info.value.status_code == 400
    assert "duplicate project/task/expenditure combination" in exc_info.value.detail.lower()


def test_ts_app_012_reject_task_id_when_project_id_missing(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=None, task_id=qa_seed["alpha_task"].id)],
        )

    assert exc_info.value.status_code == 400
    assert "task requires a project" in exc_info.value.detail.lower()


def test_ts_app_013_reject_task_that_does_not_belong_to_selected_project(qa_seed, db):
    with pytest.raises(HTTPException) as exc_info:
        _create_draft(
            db,
            qa_seed["employee"],
            date(2026, 6, 28),
            [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["beta_task"].id)],
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid task_id"


def test_ts_app_014_skip_completely_empty_rows_during_draft_save(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 0, 0, 0, 0, 0, 0]),
            _row(project_id=None, task_id=None, task_name=None, expenditure_type=None, daily_hours=[0, 0, 0, 0, 0, 0, 0]),
        ],
    )

    assert len(created.rows) == 1
    assert created.total_hours == 8.0


def test_ts_app_015_save_changes_without_changing_draft_status(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[1, 1, 1, 1, 1, 0, 0])],
    )

    updated = update_timesheet(
        created.id,
        TimesheetUpdate(
            rows=[_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[2, 2, 2, 2, 2, 0, 0])],
        ),
        db,
        qa_seed["employee"],
    )

    assert updated.status == "draft"
    assert updated.total_hours == 10.0


def test_ts_app_016_persist_weekly_achievement_text_on_draft(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )

    updated = update_timesheet(
        created.id,
        TimesheetUpdate(achievement="Completed sprint 5 deliverables"),
        db,
        qa_seed["employee"],
    )

    assert updated.achievement == "Completed sprint 5 deliverables"


def test_ts_app_016b_allow_clearing_weekly_achievement_and_rows_on_draft_reset(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[2, 2, 2, 2, 2, 0, 0])],
        achievement="Initial weekly summary",
    )

    updated = update_timesheet(
        created.id,
        TimesheetUpdate(achievement=None, rows=[]),
        db,
        qa_seed["employee"],
    )

    assert updated.achievement is None
    assert updated.rows == []
    assert updated.total_hours == 0.0
    assert updated.status == "draft"


def test_ts_app_017_prevent_editing_approved_timesheet(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 8, 8, 8, 8, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)
    approved = approve_all_timesheet_rows(
        pending.id,
        TimesheetRowApprovalAction(comment="Approved"),
        db,
        qa_seed["alpha_manager"],
    )

    with pytest.raises(HTTPException) as exc_info:
        update_timesheet(approved.id, TimesheetUpdate(achievement="Should fail"), db, qa_seed["employee"])

    assert exc_info.value.status_code == 400
    assert "only draft or rejected timesheets can be edited" in exc_info.value.detail.lower()


def test_ts_app_018_prevent_editing_pending_approval_timesheet(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    with pytest.raises(HTTPException) as exc_info:
        update_timesheet(pending.id, TimesheetUpdate(achievement="Should fail"), db, qa_seed["employee"])

    assert exc_info.value.status_code == 400
    assert "only draft or rejected timesheets can be edited" in exc_info.value.detail.lower()


def test_ts_app_019_route_exactly_40_hours_for_approval(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 8, 8, 8, 8, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    assert pending.status == "pending_approval"
    assert pending.approval_owner_user_id == qa_seed["alpha_manager"].id
    assert all(item.decision != "auto_approved" for item in pending.approval_history)


def test_ts_app_020_route_for_approval_when_total_hours_exceed_40(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    assert pending.status == "pending_approval"
    assert pending.approval_owner_user_id == qa_seed["alpha_manager"].id


def test_ts_app_021_block_submission_when_no_rows_exist(qa_seed, db):
    created = _create_draft(db, qa_seed["employee"], date(2026, 6, 28), [])

    with pytest.raises(HTTPException) as exc_info:
        _submit(db, qa_seed["employee"], created.id)

    assert exc_info.value.status_code == 400
    assert "at least one row" in exc_info.value.detail.lower()


def test_ts_app_022_block_submission_when_total_hours_are_zero(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, expenditure_type="Billable", daily_hours=[0, 0, 0, 0, 0, 0, 0])],
    )

    with pytest.raises(HTTPException) as exc_info:
        _submit(db, qa_seed["employee"], created.id)

    assert exc_info.value.status_code == 400
    assert "at least 40 total hours" in exc_info.value.detail.lower()


def test_ts_app_023_block_submission_of_another_users_timesheet(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["second_employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )

    with pytest.raises(HTTPException) as exc_info:
        _submit(db, qa_seed["employee"], created.id)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "Not authorized"


def test_ts_app_024_block_submission_when_no_eligible_approver_exists(db):
    org = Organization(name="No Approver Org", slug="no-approver-org")
    db.add(org)
    db.flush()

    employee_role = Role(organization_id=org.id, name="Employee", slug="employee")
    db.add(employee_role)
    db.flush()

    department = Department(organization_id=org.id, name="Ops", slug="ops")
    db.add(department)
    db.flush()

    employee = _create_user(
        db,
        org=org,
        role=employee_role,
        department=department,
        name="Solo Employee",
        email="solo@example.com",
    )
    client = Client(organization_id=org.id, client_id="CLI-2", name="Solo Client", slug="solo-client")
    project_type = ProjectType(organization_id=org.id, name="Internal", slug="internal")
    db.add_all([client, project_type])
    db.flush()

    project = Project(
        organization_id=org.id,
        name="Unmanaged",
        slug="unmanaged",
        code="UNMANAGED",
        client_id=client.id,
        project_type_id=project_type.id,
        project_manager_id=None,
    )
    db.add(project)
    db.flush()

    task = Task(project_id=project.id, name="Solo Task")
    db.add(task)
    db.flush()

    _membership(db, org=org, project=project, user=employee, role=employee_role)
    db.commit()

    created = _create_draft(
        db,
        employee,
        date(2026, 6, 28),
        [_row(project_id=project.id, task_id=task.id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )

    with pytest.raises(HTTPException) as exc_info:
        _submit(db, employee, created.id)

    assert exc_info.value.status_code == 400
    assert "no eligible approver found" in exc_info.value.detail.lower()


def test_ts_app_025_use_reporting_to_manager_as_first_approver_priority(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    assert pending.approval_owner_user_id == qa_seed["alpha_manager"].id


def test_ts_app_026_choose_highest_hours_project_for_multi_project_timesheet(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[6, 6, 6, 6, 6, 0, 0]),
            _row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, expenditure_type="Non-Billable", daily_hours=[3, 3, 3, 3, 3, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    assert pending.status == "pending_approval"
    assert pending.approval_owner_project_id == qa_seed["alpha"].id
    assert pending.approval_owner_user_id == qa_seed["alpha_manager"].id


def test_ts_app_027_allow_denied_timesheet_to_be_edited_and_resubmitted(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)
    denied = deny_timesheet(
        pending.id,
        TimesheetApprovalAction(comment="Please clarify overtime."),
        db,
        qa_seed["alpha_manager"],
    )
    updated = update_timesheet(
        denied.id,
        TimesheetUpdate(
            rows=[_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[8, 8, 8, 8, 8, 0, 0])],
        ),
        db,
        qa_seed["employee"],
    )
    with pytest.raises(HTTPException) as exc_info:
        _submit(db, qa_seed["employee"], updated.id)
    assert exc_info.value.status_code == 400
    detail = exc_info.value.detail.lower()
    assert "resolution comment is required" in detail
    assert "employee comment is required" in detail

    resubmitted = _submit(
        db,
        qa_seed["employee"],
        updated.id,
        "Adjusted the overtime hours and added the requested clarification.",
    )

    assert denied.status == "rejected"
    assert updated.status == "rejected"
    assert resubmitted.status == "pending_approval"
    assert resubmitted.approval_owner_user_id == qa_seed["alpha_manager"].id
    assert resubmitted.last_resubmitted_at is not None
    assert resubmitted.resolution_comment == "Adjusted the overtime hours and added the requested clarification."


def test_ts_app_028_approve_all_pending_rows_and_roll_to_approved(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[5, 5, 5, 5, 5, 0, 0]),
            _row(project_id=qa_seed["alpha"].id, task_name="Design Review", task_id=None, expenditure_type="Non-Billable", daily_hours=[4, 4, 4, 4, 4, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)
    approved = approve_all_timesheet_rows(
        pending.id,
        TimesheetRowApprovalAction(comment="Looks good"),
        db,
        qa_seed["alpha_manager"],
    )

    assert approved.status == "approved"
    assert all(row.approval_status == "approved" for row in approved.rows)


def test_ts_app_029_allow_optional_comment_when_rejecting_entire_timesheet(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[9, 9, 9, 9, 9, 0, 0])],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    rejected = deny_timesheet(
        pending.id,
        TimesheetApprovalAction(comment=""),
        db,
        qa_seed["alpha_manager"],
    )

    assert rejected.status == "rejected"
    assert rejected.rows[0].approval_status == "rejected"
    assert rejected.rows[0].manager_feedback is None


def test_ts_app_030_approve_one_pending_row_while_leaving_others_pending(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(line_key="alpha-row", project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[5, 5, 5, 5, 5, 0, 0]),
            _row(line_key="beta-row", project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, expenditure_type="Non-Billable", daily_hours=[4, 4, 4, 4, 5, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)
    after_alpha = approve_timesheet_row(
        pending.id,
        "alpha-row",
        TimesheetRowApprovalAction(comment="Alpha approved"),
        db,
        qa_seed["alpha_manager"],
    )

    row_states = {row.line_key: row.approval_status for row in after_alpha.rows}
    assert after_alpha.status == "pending_approval"
    assert row_states["alpha-row"] == "approved"
    assert row_states["beta-row"] == "pending"


def test_ts_app_031_allow_row_rejection_when_no_comment_is_provided(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(line_key="alpha-row", project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[5, 5, 5, 5, 5, 0, 0]),
            _row(line_key="beta-row", project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, expenditure_type="Non-Billable", daily_hours=[4, 4, 4, 4, 5, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    rejected = deny_timesheet_row(
        pending.id,
        "beta-row",
        TimesheetRowApprovalAction(comment=""),
        db,
        qa_seed["beta_manager"],
    )

    row_states = {row.line_key: row.approval_status for row in rejected.rows}
    assert rejected.status == "pending_approval"
    assert row_states["alpha-row"] == "pending"
    assert row_states["beta-row"] == "rejected"


def test_ts_app_032_roll_to_approved_after_final_pending_row_is_approved(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(line_key="alpha-row", project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[5, 5, 5, 5, 5, 0, 0]),
            _row(line_key="beta-row", project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, expenditure_type="Non-Billable", daily_hours=[4, 4, 4, 4, 5, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)
    approve_timesheet_row(
        pending.id,
        "alpha-row",
        TimesheetRowApprovalAction(comment="Alpha approved"),
        db,
        qa_seed["alpha_manager"],
    )
    final = approve_timesheet_row(
        pending.id,
        "beta-row",
        TimesheetRowApprovalAction(comment="Beta approved"),
        db,
        qa_seed["beta_manager"],
    )

    assert final.status == "approved"
    assert all(row.approval_status == "approved" for row in final.rows)


def test_ts_app_033_block_review_actions_by_non_designated_approver(qa_seed, db):
    created = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [
            _row(line_key="alpha-row", project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id, daily_hours=[5, 5, 5, 5, 5, 0, 0]),
            _row(line_key="beta-row", project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id, expenditure_type="Non-Billable", daily_hours=[4, 4, 4, 4, 5, 0, 0]),
        ],
    )
    pending = _submit(db, qa_seed["employee"], created.id)

    with pytest.raises(HTTPException) as exc_info:
        approve_timesheet_row(
            pending.id,
            "beta-row",
            TimesheetRowApprovalAction(comment="Wrong approver"),
            db,
            qa_seed["alpha_manager"],
        )

    assert exc_info.value.status_code == 403
    assert "not authorized" in exc_info.value.detail.lower()


def test_ts_app_034_show_only_current_users_timesheets_on_my_timesheets_view(qa_seed, db):
    first = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )
    _create_draft(
        db,
        qa_seed["second_employee"],
        date(2026, 6, 21),
        [_row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id)],
    )

    mine = get_my_timesheets(None, None, db, qa_seed["employee"])

    assert [item.id for item in mine] == [first.id]


def test_ts_app_035_allow_org_admin_to_view_all_organization_timesheets(qa_seed, db):
    first = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )
    second = _create_draft(
        db,
        qa_seed["second_employee"],
        date(2026, 6, 21),
        [_row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id)],
    )

    visible = get_all_timesheets(None, None, None, db, qa_seed["admin"])

    assert {item.id for item in visible} == {first.id, second.id}


def test_ts_app_036_restrict_project_manager_visibility_to_managed_projects(qa_seed, db):
    alpha_timesheet = _create_draft(
        db,
        qa_seed["employee"],
        date(2026, 6, 28),
        [_row(project_id=qa_seed["alpha"].id, task_id=qa_seed["alpha_task"].id)],
    )
    beta_timesheet = _create_draft(
        db,
        qa_seed["second_employee"],
        date(2026, 6, 21),
        [_row(project_id=qa_seed["beta"].id, task_id=qa_seed["beta_task"].id)],
    )

    visible = get_all_timesheets(None, None, None, db, qa_seed["alpha_manager"])

    assert alpha_timesheet.id in [item.id for item in visible]
    assert beta_timesheet.id not in [item.id for item in visible]
