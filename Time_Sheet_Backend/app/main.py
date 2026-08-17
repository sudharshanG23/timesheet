"""FastAPI entrypoint for the Excel-spec Timesheet application."""
# Suppress the starlette 'Config file not found' UserWarning emitted by slowapi
# when config_filename='' is passed to avoid Windows non-ASCII encoding issues.
import asyncio
import sys
import warnings as _warnings
_warnings.filterwarnings(
    "ignore",
    message="Config file .* not found",
    category=UserWarning,
    module="starlette",
)
import logging
from pathlib import Path
from typing import Optional
from datetime import date, datetime

if sys.platform.startswith("win") and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    # Avoid noisy Proactor transport shutdown errors on Windows when clients
    # close HTTP/WebSocket connections abruptly.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware



from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.openapi_config import setup_custom_openapi
from app.utils.rate_limit import limiter
from app.routers import (
    auth,
    clients,
    department_categories,
    departments,
    epics,
    holidays,
    leave,
    milestones,
    org_settings,
    organizations,
    project_types,
    projects,
    roles,
    sprints,
    system_stats,
    task_statuses,
    teams,
    tasks,
    timesheet_entries,
    users,
    countries,
    project_users,
    permissions,
    project_invites,
)

# Import all additional routers
from app.routers import (
    advanced_features,
    ai_agent,
    ai_features,
    automation,
    calendar,
    chat_integrations,
    chatbot,
    cost_centers,
    dashboard,
    dropdown_config,
    email_notifications,
    expense_dashboard,
    expense_categories,
    expense_reports,
    expenses,
    gantt,
    gdpr,
    google_calendar,
    help_articles,
    help_categories,
    integrations,
    manager_dashboards,
    mfa,
    my_time,
    notifications,
    organization_chart,
    page_access,
    permissions,
    project_structure,
    project_invites,
    reports,
    search,
    settings as settings_router,
    support,
    task_detail,
    task_templates,
    time_tracking,
    timesheets,
    user_approvals,
    views,
    websocket_notifications,
    workload,
    workspaces,
    activity_logs,
    chat,
)

from app.schema_repairs import (
    ensure_comment_reactions_spec_schema,
    ensure_countries_table,
    ensure_clients_new_columns,
    enforce_user_not_null_constraints,
    ensure_department_categories_active_name_uniqueness,
    ensure_department_categories_slug,
    ensure_departments_tracking_columns,
    ensure_department_parent_column,
    ensure_default_task_statuses,
    ensure_default_leave_types,
    ensure_departments_slug,
    ensure_holidays_slug,
    ensure_leave_tables,
    ensure_managed_epics_slug,
    ensure_milestones_slug,
    ensure_org_settings_slug,
    ensure_permissions_columns,
    ensure_projects_mandatory_columns,
    ensure_project_invites_table,
    ensure_project_reporting_columns,
    ensure_roles_accessible_pages,
    ensure_roles_accessible_pages_text,
    ensure_roles_user_id_column,
    ensure_project_types_slug,
    ensure_roles_slug,
    ensure_sprints_slug,
    ensure_notifications_assignment_columns,
    ensure_task_assignment_logs_table,
    ensure_task_attachments_spec_schema,
    ensure_task_comments_spec_schema,
    ensure_task_statuses_slug,
    ensure_tasks_new_columns,
    ensure_task_time_logs_columns,
    ensure_timesheet_workflow_schema,
    ensure_users_slug,
    ensure_users_new_columns,
    ensure_user_profile_columns,
    ensure_user_admin_column,
    ensure_user_admin_flags,
    ensure_user_force_password_reset_column,
    ensure_users_email_partial_index,
    ensure_epics_soft_delete_columns,
    ensure_sprints_unique_constraint,
    ensure_task_statuses_unique_constraint,
    ensure_allow_delegate_column,
    ensure_help_articles_fts_index,
    ensure_help_models_partial_unique_index,
    # ensure_invoice_tables,  # Temporarily disabled for v1 prod deployment.
    ensure_password_reset_token_columns,
    ensure_rbac_assignment_tables,
    ensure_role_is_admin_role_column,
    ensure_role_page_access_table,
    fix_project_admin_is_admin_role_flag,
    ensure_activity_logs_schema,
    ensure_default_permissions,
    ensure_projects_short_name,
    ensure_projects_country_code,
    ensure_default_roles,
    drop_canonical_slug_triggers,
    ensure_expense_categories_schema,
)
from app.models.user import User
from app.utils.current_org import reset_current_organization_id, set_current_organization_id
from app.utils import get_current_active_user
from app.utils.error_handlers import register_error_handlers
from app.utils.security import decode_access_token

logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(
    title="LightIDEA Timesheet API",
    description="Excel-spec Timesheet and Project Management API",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

setup_custom_openapi(app)
register_error_handlers(app)


@app.on_event("startup")
def initialize_database() -> None:
    """Try to initialize the configured database, retrying if Neon is waking up."""
    import time

    max_attempts = 5
    delay = 2  # seconds between retries

    # For PostgreSQL multi-worker deployments: only one worker should run
    # initialization. Use a PostgreSQL advisory lock so other workers skip.
    is_postgres = "postgresql" in str(engine.url)
    if is_postgres:
        try:
            from sqlalchemy import text as _sa_text
            with engine.connect() as _conn:
                acquired = _conn.execute(_sa_text("SELECT pg_try_advisory_lock(202406)")).scalar()
                _conn.commit()
            if not acquired:
                logger.info("DB init skipped — another worker is handling initialization.")
                return
        except Exception as _lock_exc:
            logger.warning("Could not acquire advisory lock, proceeding anyway: %s", _lock_exc)
        finally:
            # Dispose the pool so the repair loop always gets a fresh connection.
            # Without this, Neon's compute wake-up can leave the advisory-lock
            # connection in a closed state and cause "This Connection is closed"
            # on the very first schema-repair call.
            engine.dispose()

    for attempt in range(1, max_attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            if ensure_department_categories_slug(engine):
                logger.info("Applied department_categories.slug schema repair.")
            ensure_department_categories_active_name_uniqueness(engine)
            if ensure_roles_slug(engine):
                logger.info("Applied roles.slug schema repair.")
            if ensure_users_slug(engine):
                logger.info("Applied users.slug schema repair.")
            if ensure_roles_accessible_pages(engine):
                logger.info("Applied roles.accessible_pages schema repair.")
            if ensure_roles_accessible_pages_text(engine):
                logger.info("Widened roles.accessible_pages to TEXT.")
            if ensure_roles_user_id_column(engine):
                logger.info("Applied roles.user_id compatibility schema repair.")
            if ensure_permissions_columns(engine):
                logger.info("Applied permissions column schema repair.")
            if ensure_rbac_assignment_tables(engine):
                logger.info("Applied RBAC assignment table schema repair.")
            if ensure_default_permissions(engine):
                logger.info("Seeded default permissions catalog.")
            if ensure_role_page_access_table(engine):
                logger.info("Applied role_page_access schema repair and backfill.")
            if ensure_project_types_slug(engine):
                logger.info("Applied project_types.slug schema repair.")
            if ensure_departments_slug(engine):
                logger.info("Applied departments.slug schema repair.")
            if ensure_departments_tracking_columns(engine):
                logger.info("Applied departments compatibility schema repair (dept_code/tracking columns).")
            if ensure_department_parent_column(engine):
                logger.info("Applied departments.parent_department_id schema repair.")
            if ensure_milestones_slug(engine):
                logger.info("Applied milestones.slug schema repair.")
            if ensure_holidays_slug(engine):
                logger.info("Applied holidays.slug schema repair.")
            if ensure_leave_tables(engine):
                logger.info("Applied leave management table schema repair.")
            if ensure_default_leave_types(engine):
                logger.info("Seeded default leave types and balances.")
            if ensure_sprints_slug(engine):
                logger.info("Applied sprints.slug schema repair.")
            if ensure_managed_epics_slug(engine):
                logger.info("Applied managed_epics.slug schema repair.")
            if ensure_task_statuses_slug(engine):
                logger.info("Applied task_statuses.slug schema repair.")
            if ensure_default_task_statuses(engine):
                logger.info("Applied default task statuses and assigned missing task status_id values.")
            if ensure_org_settings_slug(engine):
                logger.info("Applied org_settings.slug schema repair.")
            if ensure_tasks_new_columns(engine):
                logger.info("Applied tasks new columns schema repair (sprint_id, epic_id, status_id).")
            if ensure_task_assignment_logs_table(engine):
                logger.info("Applied task_assignment_logs table schema repair.")
            if ensure_notifications_assignment_columns(engine):
                logger.info("Applied notifications assignment columns schema repair.")
            if ensure_timesheet_workflow_schema(engine):
                logger.info("Applied timesheet workflow schema repair.")
            if ensure_task_time_logs_columns(engine):
                logger.info("Applied task_time_logs missing columns schema repair.")
            if ensure_task_comments_spec_schema(engine):
                logger.info("Applied task_comments schema repair to BIGSERIAL/comment layout.")
            if ensure_task_attachments_spec_schema(engine):
                logger.info("Applied task_attachments schema repair to BIGSERIAL/file_name layout.")
            if ensure_comment_reactions_spec_schema(engine):
                logger.info("Applied comment_reactions schema repair to point at task_comments.")
            if ensure_countries_table(engine):
                logger.info("Applied countries table schema repair.")
            if ensure_clients_new_columns(engine):
                logger.info("Applied clients new columns schema repair.")
            if ensure_projects_mandatory_columns(engine):
                logger.info("Applied projects mandatory columns schema repair.")
            if ensure_project_invites_table(engine):
                logger.info("Applied project_invites table schema repair.")
            if ensure_project_reporting_columns(engine):
                logger.info("Applied project membership reporting_to schema repair.")
            if ensure_user_profile_columns(engine):
                logger.info("Applied users profile columns schema repair.")
            if ensure_users_new_columns(engine):
                logger.info("Applied users middle_name/cost/country_code schema repair.")
            if ensure_user_admin_column(engine):
                logger.info("Applied users is_admin column schema repair.")
            if ensure_user_admin_flags(engine):
                logger.info("Aligned users.is_admin values with admin roles.")
            if ensure_user_force_password_reset_column(engine):
                logger.info("Applied users.force_password_reset column schema repair.")
            if ensure_users_email_partial_index(engine):
                logger.info("Applied users.email partial unique index schema repair.")
            if ensure_epics_soft_delete_columns(engine):
                logger.info("Applied epics soft-delete columns schema repair.")
            if ensure_sprints_unique_constraint(engine):
                logger.info("Applied sprints unique (org, slug) constraint schema repair.")
            if ensure_task_statuses_unique_constraint(engine):
                logger.info("Applied task_statuses unique (org, slug) constraint schema repair.")
            if ensure_allow_delegate_column(engine):
                logger.info("Applied tasks.allow_delegate column schema repair (rename from allow_deligate).")
            if ensure_help_articles_fts_index(engine):
                logger.info("Applied help_articles FTS index schema repair.")
            if ensure_help_models_partial_unique_index(engine):
                logger.info("Applied help_categories/help_articles partial unique index schema repair.")
            # if ensure_invoice_tables(engine):
            #     logger.info("Applied invoice table schema repair.")
            if ensure_password_reset_token_columns(engine):
                logger.info("Applied users password_reset_token columns schema repair.")
            # if ensure_activity_logs_table(engine):
            #     logger.info("Applied activity_logs table schema repair.")
            if enforce_user_not_null_constraints(engine):
                logger.info("Enforced NOT NULL constraints on mandatory user profile columns.")
            if ensure_role_is_admin_role_column(engine):
                logger.info("Applied roles.is_admin_role column schema repair.")
            if ensure_default_roles(engine):
                logger.info("Ensured default roles exist and normalized legacy role baselines.")
            if drop_canonical_slug_triggers(engine):
                logger.info("Removed canonical-slug triggers — custom roles are now allowed.")
            if ensure_activity_logs_schema(engine):
                logger.info("Applied activity_logs schema repair (module/action/meta_value/time columns).")
            if ensure_projects_short_name(engine):
                logger.info("Applied projects.short_name column schema repair.")
            if ensure_projects_country_code(engine):
                logger.info("Applied projects.country_code schema repair.")
            if ensure_expense_categories_schema(engine):
                logger.info("Applied expense_categories schema repair.")
            logger.info("Database initialized successfully.")
            return
        except Exception as exc:
            if attempt < max_attempts:
                logger.warning(
                    "Database not ready (attempt %d/%d), retrying in %ds: %s",
                    attempt, max_attempts, delay, exc,
                )
                engine.dispose()
                time.sleep(delay)
                delay *= 2
            else:
                logger.warning(
                    "Database initialization skipped after %d attempts: %s",
                    max_attempts, exc,
                )


limiter = limiter  # re-export for backwards compatibility
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply a baseline security header set to all responses."""

    async def dispatch(self, request: Request, call_next):
        auth_header = request.headers.get("Authorization", "")
        access_token = None
        if auth_header.startswith("Bearer "):
            access_token = auth_header[7:].strip()
        else:
            access_token = request.cookies.get("access_token")

        org_token = set_current_organization_id(None)
        try:
            if access_token:
                payload = decode_access_token(access_token)

                if payload and payload.get("force_password_reset"):
                    allowed_path = "/api/auth/force-reset-password"
                    if not request.url.path.rstrip("/").endswith(allowed_path.rstrip("/")):
                        from fastapi.responses import JSONResponse
                        return JSONResponse(
                            status_code=403,
                            content={"detail": "Password reset required. Please reset your password before continuing."},
                        )

                org_id = payload.get("organization_id") if payload else None
                if org_id is not None:
                    org_token = set_current_organization_id(int(org_id))

            response = await call_next(request)
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            response.headers["X-XSS-Protection"] = "1; mode=block"
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            if request.url.path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
                response.headers["Pragma"] = "no-cache"
            return response
        finally:
            reset_current_organization_id(org_token)


app.add_middleware(SecurityHeadersMiddleware)

uploads_dir = Path("uploads")
uploads_dir.mkdir(exist_ok=True)


# ── Authenticated File Serving ─────────────────────────────────────────────────
from fastapi.responses import FileResponse as _FileResponse


def _resolve_upload_path(file_path: str) -> Path:
    """Resolve an uploaded file path while blocking traversal outside uploads/."""
    import os

    safe_path = os.path.normpath(file_path)
    if safe_path.startswith("..") or os.path.isabs(safe_path):
        raise HTTPException(status_code=400, detail="Invalid file path")

    full_path = uploads_dir / safe_path
    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    try:
        full_path.resolve().relative_to(uploads_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid file path")

    return full_path


@app.get("/uploads/{file_path:path}")
@app.get("/api/uploads/{file_path:path}")
async def serve_upload(
    file_path: str,
    current_user: User = Depends(get_current_active_user),
):
    """Serve uploaded files only to authenticated users."""
    return _FileResponse(str(_resolve_upload_path(file_path)))


# ── Core Routers ───────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(organizations.router, prefix="/api/organizations", tags=["Organizations"])
app.include_router(roles.router, prefix="/api/roles", tags=["Roles"])
app.include_router(
    department_categories.router,
    prefix="/api/department-categories",
    tags=["Department Categories"],
)
app.include_router(departments.router, prefix="/api/departments", tags=["Departments"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(organization_chart.router, prefix="/api/organization-chart", tags=["Organization Chart"])
app.include_router(countries.router, prefix="/api/countries", tags=["Countries"])
app.include_router(clients.router, prefix="/api/clients", tags=["Clients"])
app.include_router(project_types.router, prefix="/api/project-types", tags=["Project Types"])
app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])
app.include_router(project_users.router, prefix="/api/project-users", tags=["Project Users"])

app.include_router(project_invites.router, prefix="/api/project-invites", tags=["Project Invites"])
app.include_router(permissions.router, prefix="/api/permissions", tags=["Permissions"])
app.include_router(milestones.router, prefix="/api/milestones", tags=["Milestones"])
app.include_router(teams.router, prefix="/api/teams", tags=["Teams"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["Tasks"])
app.include_router(task_detail.router, prefix="/api/tasks", tags=["Task Detail"])
app.include_router(holidays.router, prefix="/api/holidays", tags=["Holidays"])
app.include_router(leave.router, prefix="/api/leave", tags=["Leave Management"])
app.include_router(sprints.router, prefix="/api/sprints", tags=["Sprints"])
app.include_router(epics.router, prefix="/api/epics", tags=["Epics"])
app.include_router(task_statuses.router, prefix="/api/task-statuses", tags=["Task Statuses"])
app.include_router(org_settings.router, prefix="/api/org-settings", tags=["Org Settings"])
app.include_router(
    timesheet_entries.router,
    prefix="/api/timesheet-entries",
    tags=["Timesheet Entries"],
)
app.include_router(system_stats.router)

# ── Dashboard Routers ──────────────────────────────────────────────────────────
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(manager_dashboards.router, prefix="/api/dashboard", tags=["Manager & Executive Dashboard"])

# ── Feature Routers ────────────────────────────────────────────────────────────
app.include_router(my_time.router, prefix="/api/my-time", tags=["My Time"])
app.include_router(expenses.router, prefix="/api/expenses", tags=["Expenses"])
app.include_router(expense_dashboard.router, prefix="/api/expense-dashboard", tags=["Expense Dashboard"])
app.include_router(expense_categories.router, prefix="/api/expense-categories", tags=["Expense Categories"])
app.include_router(expense_reports.router, prefix="/api/expense-reports", tags=["Expense Reports"])
app.include_router(cost_centers.router, prefix="/api/cost-centers", tags=["Cost Centers"])
app.include_router(support.router, prefix="/api/support", tags=["Support"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])
app.include_router(timesheets.router, prefix="/api/timesheets", tags=["Timesheets"])
app.include_router(time_tracking.router, prefix="/api/time-tracking", tags=["Time Tracking"])
app.include_router(workspaces.router, prefix="/api/workspaces", tags=["Workspaces"])
app.include_router(views.router, prefix="/api/views", tags=["Views"])
app.include_router(search.router, prefix="/api/search", tags=["Search"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["Settings"])
app.include_router(automation.router, prefix="/api/automation", tags=["Automation"])
app.include_router(page_access.router, prefix="/api/page-access", tags=["Page Access"])
app.include_router(user_approvals.router, prefix="/api/user-approvals", tags=["User Approvals"])
app.include_router(task_templates.router, prefix="/api/task-templates", tags=["Task Templates"])
app.include_router(project_structure.router, prefix="/api/project-structure", tags=["Project Structure"])
app.include_router(workload.router, prefix="/api/workload", tags=["Workload"])
app.include_router(gantt.router, prefix="/api/gantt", tags=["Gantt"])
app.include_router(calendar.router, prefix="/api/calendar", tags=["Calendar"])
app.include_router(google_calendar.router, prefix="/api/google-calendar", tags=["Google Calendar"])
app.include_router(help_categories.router, prefix="/api/help-categories", tags=["Help Categories"])
app.include_router(help_articles.router, prefix="/api/help-articles", tags=["Help Articles"])
app.include_router(integrations.router, prefix="/api/integrations", tags=["Integrations"])
app.include_router(chat_integrations.router, prefix="/api/chat-integrations", tags=["Chat Integrations"])
app.include_router(email_notifications.router, prefix="/api/email-notifications", tags=["Email Notifications"])
app.include_router(ai_features.router, prefix="/api/ai", tags=["AI Features"])
app.include_router(ai_agent.router, prefix="/api/ai-agent", tags=["AI Agent"])
app.include_router(chatbot.router, prefix="/api/chatbot", tags=["Chatbot"])
app.include_router(advanced_features.router, prefix="/api/advanced", tags=["Advanced Features"])
app.include_router(dropdown_config.router, prefix="/api/dropdown-config", tags=["Dropdown Config"])
app.include_router(mfa.router, prefix="/api/mfa", tags=["MFA"])
app.include_router(gdpr.router, prefix="/api/gdpr", tags=["GDPR"])
app.include_router(websocket_notifications.router, prefix="/api/ws-notifications", tags=["WebSocket Notifications"])
app.include_router(activity_logs.router, prefix="/api/activity-logs", tags=["Activity Logs"])
app.include_router(chat.router, prefix="/api/v1/chat", tags=["Text-to-SQL Chat"])


# ── WebSocket ──────────────────────────────────────────────────────────────────

@app.websocket("/ws/notifications")
async def websocket_notifications(websocket: WebSocket, token: str = Query(default="")):
    """WebSocket stub for real-time notifications."""
    from app.utils.security import decode_access_token as _decode_token
    from app.models import Notification
    from sqlalchemy import or_ as _or_

    await websocket.accept()

    # Validate token
    if not token:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    payload = _decode_token(token)
    if not payload or not payload.get("sub"):
        await websocket.close(code=4001, reason="Unauthorized")
        return
    user_id = int(payload["sub"])

    def _unread_count() -> int:
        db = SessionLocal()
        try:
            return db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.is_read == False,
                _or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
                Notification.deleted_at.is_(None),
            ).count()
        finally:
            db.close()

    def _mark_read(notification_id: str | None = None) -> int:
        db = SessionLocal()
        try:
            query = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.is_read == False,
                _or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
                Notification.deleted_at.is_(None),
            )
            if notification_id:
                query = query.filter(Notification.id == notification_id)
            query.update({"is_read": True, "read_at": datetime.utcnow(), "updated_at": datetime.utcnow()})
            db.commit()
        finally:
            db.close()
        return _unread_count()

    # Connected — just keep the connection alive and respond to pings
    try:
        import json as _json
        # Send initial connection confirmation
        await websocket.send_json({"type": "connected", "unread_count": _unread_count()})
        while True:
            data = await websocket.receive_text()
            try:
                msg = _json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                elif msg.get("type") == "get_unread_count":
                    await websocket.send_json({"type": "unread_count", "count": _unread_count()})
                elif msg.get("type") == "mark_read":
                    await websocket.send_json({"type": "unread_count", "count": _mark_read(msg.get("notification_id"))})
                elif msg.get("type") == "mark_all_read":
                    await websocket.send_json({"type": "unread_count", "count": _mark_read()})
            except _json.JSONDecodeError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        pass


# ── Health & Root ──────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "message": "TimeSheet Application API",
        "version": "1.0.0",
        "modules": [
            "Organizations", "Roles", "Department Categories", "Departments",
            "Users", "Clients", "Project Types", "Projects", "Milestones",
            "Tasks", "Timesheet Entries", "My Time", "Expenses", "Support",
            "Notifications", "Dashboard", "Reports", "Workspaces", "Teams",
        ],
    }


@app.get("/health")
def health_check():
    try:
        from sqlalchemy import text

        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {"status": "healthy", "database": "connected"}
    except Exception:
        return {"status": "degraded", "database": "disconnected"}


@app.get("/healthz")
def healthz():
    """Liveness probe — no I/O, always 200 if the process is up.

    Kubernetes-style endpoint. Use this for liveness checks so transient DB
    blips don't restart the pod; pair with ``/readyz`` for readiness.
    """
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    """Readiness probe — confirms the process can serve traffic (DB reachable)."""
    from sqlalchemy import text
    from fastapi import Response

    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        return Response(
            content=f'{{"status":"not_ready","database":"disconnected","error":"{type(exc).__name__}"}}',
            status_code=503,
            media_type="application/json",
        )
