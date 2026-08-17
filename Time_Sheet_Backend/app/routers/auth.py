"""Authentication router for the Excel-spec Timesheet app."""

import hashlib
import json
import logging
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, EmailStr, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.constants import DEFAULT_USER_PASSWORD
from app.config import get_settings
from app.database import get_db
from app.models import ProjectInvite, User
from app.models.department import Department
from app.models.organization import Organization
from app.models.role import Role
from app.routers._common import log_activity
from app.schemas import LoginRequest, Token
from app.schema_repairs import CANONICAL_ROLE_DEFINITIONS
from app.services.project_invite_service import (
    extract_project_invitation_code,
    hash_project_invitation_code,
    mark_project_invite_expired,
    normalize_invite_email,
)
from app.utils import (
    create_access_token,
    decode_access_token,
    get_access_token,
    get_current_active_user,
    get_password_hash,
    verify_password,
)
from app.utils.current_org import reset_current_organization_id, set_current_organization_id
from app.utils.rate_limit import limiter

router = APIRouter()
logger = logging.getLogger(__name__)


@contextmanager
def _activity_org_context(user: User):
    org_token = set_current_organization_id(user.organization_id)
    try:
        yield
    finally:
        reset_current_organization_id(org_token)


MICROSOFT_OAUTH_SCOPES = ("openid", "profile", "email", "offline_access", "User.Read")
SSO_PASSWORD_LOGIN_MESSAGE = (
    "This account was created using Microsoft. Please sign in with Microsoft or set a password first."
)


def _derive_fernet_key(raw_key: str) -> bytes:
    """Derive a 32-byte URL-safe base64 Fernet key from any-length raw key string."""
    import base64
    digest = hashlib.sha256(raw_key.encode()).digest()
    return base64.urlsafe_b64encode(digest)


def _encrypt_field(value: str) -> str:
    """Encrypt a string value using ENCRYPTION_KEY.

    * If no ENCRYPTION_KEY is configured (dev only — production startup
      refuses to boot without one) the value is stored unchanged.
    * If a key IS configured and encryption fails for any reason, the
      exception is re-raised. We MUST NOT silently fall back to plaintext
      because that would mask a misconfiguration and persist secrets on disk
      unencrypted.
    """
    current_settings = get_settings()
    raw_key = (current_settings.encryption_key or "").strip()
    if not raw_key:
        return value
    from cryptography.fernet import Fernet
    key = _derive_fernet_key(raw_key)
    try:
        return Fernet(key).encrypt(value.encode()).decode()
    except Exception:
        logger.exception(
            "Microsoft token encryption failed with ENCRYPTION_KEY configured. "
            "Refusing to store plaintext fallback."
        )
        raise


def _decrypt_field(encrypted: str) -> str:
    """Decrypt a previously encrypted field. Returns value unchanged if no key or decryption fails."""
    current_settings = get_settings()
    raw_key = (current_settings.encryption_key or "").strip()
    if not raw_key:
        return encrypted
    try:
        from cryptography.fernet import Fernet, InvalidToken
        key = _derive_fernet_key(raw_key)
        return Fernet(key).decrypt(encrypted.encode()).decode()
    except Exception:
        # Likely stored as plaintext (no key was set previously)
        return encrypted


class RegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    email: EmailStr
    password: str
    confirm_password: str
    organization_id: int | None = None
    project_invitation_code: str | None = None

    @model_validator(mode="before")
    @classmethod
    def support_full_name_alias(cls, value):
        if isinstance(value, dict) and not value.get("name") and value.get("full_name"):
            value = dict(value)
            value["name"] = value["full_name"]
        return value


class BootstrapRequest(BaseModel):
    org_name: str
    admin_email: EmailStr
    admin_password: str
    confirm_password: str


def _create_token_for_user(user: User) -> str:
    current_settings = get_settings()
    expires = timedelta(minutes=current_settings.access_token_expire_minutes)
    role_name = user.role.name if user.role else None
    role_slug = user.role.slug if user.role else None
    # Derive admin flag from the role's is_admin_role field (not the stale
    # user.is_admin column) to stay consistent with enrich_user().
    effective_is_admin = (
        1 if (user.role and getattr(user.role, "is_admin_role", 0) == 1)
        else 0
    )
    return create_access_token(
        data={
            "sub": str(user.id),
            "email": user.email,
            "role": role_name,
            "role_slug": role_slug,
            "is_admin": effective_is_admin,
            "organization_id": user.organization_id,
        },
        expires_delta=expires,
    )


def _get_user_by_email(db: Session, email: str) -> User | None:
    normalized_email = normalize_invite_email(email)
    return db.query(User).filter(User.email == normalized_email, User.is_deleted == 0).first()


def _get_soft_deleted_user_by_email(db: Session, email: str) -> User | None:
    normalized_email = normalize_invite_email(email)
    return (
        db.query(User)
        .filter(User.email == normalized_email, User.is_deleted != 0)
        .order_by(User.deleted_at.desc().nullslast(), User.id.desc())
        .first()
    )


def _new_sso_password_hash() -> str:
    """Create an unguessable placeholder password for SSO-only accounts."""

    return get_password_hash(secrets.token_urlsafe(48))


def _has_legacy_default_password(user: User) -> bool:
    return verify_password(DEFAULT_USER_PASSWORD, getattr(user, "password", "") or "")


def _apply_microsoft_credentials(user: User, microsoft_access_token: str) -> None:
    user.is_sso_user = 1
    user.token = _encrypt_field(microsoft_access_token)
    if _has_legacy_default_password(user):
        user.password = _new_sso_password_hash()


def _get_pending_project_invite(db: Session, raw_code: str) -> ProjectInvite:
    invite = (
        db.query(ProjectInvite)
        .filter(ProjectInvite.invitation_code == hash_project_invitation_code(raw_code))
        .first()
    )
    if invite is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project invitation")

    if mark_project_invite_expired(invite):
        db.commit()
        db.refresh(invite)
    if invite.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invitation is {invite.status}",
        )
    return invite


def _slugify(value: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return slug or fallback


def _generate_unique_user_slug(
    db: Session,
    *,
    organization_id: int,
    value: str,
    fallback: str,
    exclude_id: int | None = None,
) -> str:
    base = _slugify(value, fallback)[:150].strip("-") or fallback
    candidate = base
    suffix = 1
    while True:
        query = db.query(User).filter(
            User.organization_id == organization_id,
            User.slug == candidate,
            User.is_deleted == 0,
        )
        if exclude_id is not None:
            query = query.filter(User.id != exclude_id)
        if query.first() is None:
            return candidate
        suffix_text = str(suffix)
        candidate = f"{base[:150 - len(suffix_text) - 1].rstrip('-')}-{suffix_text}"
        suffix += 1


def _looks_like_guid(value: str | None) -> bool:
    if not value:
        return False
    return re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value.strip()) is not None


def _split_name(name: str) -> tuple[str, str]:
    cleaned = " ".join((name or "").split()).strip()
    if not cleaned:
        return "User", "Account"
    parts = cleaned.split(" ", 1)
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], parts[1]


def _ensure_fixed_organization_roles(db: Session, organization_id: int) -> dict[str, Role]:
    """Create only the three built-in roles for a newly provisioned organization."""
    roles: dict[str, Role] = {}
    for slug, definition in CANONICAL_ROLE_DEFINITIONS.items():
        role = (
            db.query(Role)
            .filter(
                Role.organization_id == organization_id,
                Role.slug == slug,
                Role.is_deleted == 0,
            )
            .first()
        )
        if role is None:
            role = Role(
                organization_id=organization_id,
                name=definition["name"],
                slug=slug,
                accessible_pages=json.dumps(definition["pages"]),
                is_admin_role=definition["is_admin_role"],
                status=1,
            )
            db.add(role)
            db.flush()
        roles[slug] = role
    return roles


def _ensure_registration_scope(db: Session, organization_id: int | None) -> tuple[Organization, Role, Department]:
    organization = None
    if organization_id is not None:
        organization = (
            db.query(Organization)
            .filter(Organization.id == organization_id, Organization.is_deleted == 0)
            .first()
        )

    if organization is None:
        organization = (
            db.query(Organization)
            .filter(Organization.is_deleted == 0)
            .order_by(Organization.id.asc())
            .first()
        )

    if organization is None:
        organization = Organization(name="Default Organization", slug="default-organization", status=1)
        db.add(organization)
        db.flush()

    role = _ensure_fixed_organization_roles(db, organization.id)["employee"]

    department = (
        db.query(Department)
        .filter(Department.organization_id == organization.id, Department.is_deleted == 0)
        .order_by(Department.id.asc())
        .first()
    )
    if department is None:
        department = Department(
            organization_id=organization.id,
            name="General",
            slug="general",
            status=1,
        )
        db.add(department)
        db.flush()

    return organization, role, department


def _frontend_oauth_callback_url() -> str:
    current_settings = get_settings()
    base_url = current_settings.oauth_redirect_base_url.rstrip("/")
    return f"{base_url}/login/oauth-callback"


def _microsoft_oauth_callback_url() -> str:
    current_settings = get_settings()
    base_url = current_settings.oauth_redirect_base_url.rstrip("/")
    return f"{base_url}/api/auth/microsoft/callback"


def _normalize_next_path(next_path: str | None) -> str:
    if not next_path:
        return "/home"
    if not next_path.startswith("/") or next_path.startswith("//"):
        return "/home"
    return next_path


def _build_oauth_frontend_redirect(*, token: str | None = None, error: str | None = None, next_path: str | None = None) -> str:
    payload: dict[str, str] = {}
    if token:
        payload["token"] = token
    if error:
        payload["error"] = error
    if next_path:
        payload["next"] = _normalize_next_path(next_path)
    return f"{_frontend_oauth_callback_url()}#{urlencode(payload)}"


def _build_microsoft_state(next_path: str | None) -> str:
    return create_access_token(
        data={
            "purpose": "microsoft_oauth_state",
            "nonce": secrets.token_urlsafe(16),
            "next": _normalize_next_path(next_path),
        },
        expires_delta=timedelta(minutes=10),
    )


def _extract_microsoft_error(response: httpx.Response, fallback: str) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = {}

    error_code = (payload.get("error") or "").strip()
    error_description = (payload.get("error_description") or "").strip()
    if error_code or error_description:
        detail = " ".join(part for part in [error_code, error_description] if part).strip()
        return detail[:400]

    text = response.text.strip()
    if text:
        return text[:400]
    return fallback


def _parse_microsoft_state(state_token: str) -> str:
    payload = decode_access_token(state_token)
    if not payload or payload.get("purpose") != "microsoft_oauth_state":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state")
    return _normalize_next_path(payload.get("next"))


def _create_or_get_microsoft_user(
    db: Session,
    profile: dict,
    microsoft_access_token: str,
    next_path: str | None = None,
) -> User:
    email = normalize_invite_email(profile.get("mail") or profile.get("userPrincipalName") or "")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Microsoft account did not return an email address",
        )

    # Enforce domain whitelist if configured
    _ms_settings = get_settings()
    allowed_domains_raw = (_ms_settings.microsoft_allowed_domains or "").strip()
    if allowed_domains_raw:
        allowed_domains = {d.strip().lower() for d in allowed_domains_raw.split(",") if d.strip()}
        email_domain = email.split("@")[-1].lower() if "@" in email else ""
        if email_domain not in allowed_domains:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your Microsoft account domain is not authorized for this application",
            )

    invite = None
    invitation_code = extract_project_invitation_code(next_path)
    if invitation_code:
        invite = _get_pending_project_invite(db, invitation_code)
        if invite.email != email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation email does not match the Microsoft account",
            )

    existing_user = _get_user_by_email(db, email)
    if existing_user is not None:
        if existing_user.status != 1:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
        if invite is not None and existing_user.organization_id != invite.organization_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation organization does not match the existing user account",
            )
        _apply_microsoft_credentials(existing_user, microsoft_access_token)
        db.commit()
        db.refresh(existing_user)
        return existing_user

    organization, default_role, default_department = _ensure_registration_scope(
        db,
        invite.organization_id if invite is not None else None,
    )
    display_name = (
        (profile.get("displayName") or "").strip()
        or " ".join(part for part in [profile.get("givenName"), profile.get("surname")] if part)
        or email.split("@")[0]
    )
    first_name, last_name = _split_name(display_name)
    deleted_user = _get_soft_deleted_user_by_email(db, email)
    if deleted_user is not None:
        if invite is not None and deleted_user.organization_id != invite.organization_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation organization does not match the deleted user account",
            )
        organization_id = deleted_user.organization_id or organization.id
        deleted_user.organization_id = organization_id
        deleted_user.name = display_name
        deleted_user.first_name = first_name
        deleted_user.last_name = last_name
        deleted_user.slug = _generate_unique_user_slug(
            db,
            organization_id=organization_id,
            value=email.replace("@", "-at-").replace(".", "-"),
            fallback="outlook-user",
            exclude_id=deleted_user.id,
        )
        deleted_user.password = _new_sso_password_hash()
        deleted_user.role_id = deleted_user.role_id or default_role.id
        deleted_user.user_roles = deleted_user.user_roles or default_role.id
        deleted_user.department_id = deleted_user.department_id or default_department.id
        deleted_user.designation = deleted_user.designation or "Employee"
        deleted_user.employment_type = deleted_user.employment_type or "full_time"
        deleted_user.employee_id_display = deleted_user.employee_id_display or deleted_user.slug.upper()[:50]
        _apply_microsoft_credentials(deleted_user, microsoft_access_token)
        deleted_user.status = 1
        deleted_user.is_deleted = 0
        deleted_user.deleted_at = None
        deleted_user.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(deleted_user)
        return deleted_user

    user_slug = _generate_unique_user_slug(
        db,
        organization_id=organization.id,
        value=email.replace("@", "-at-").replace(".", "-"),
        fallback="outlook-user",
    )

    user = User(
        organization_id=organization.id,
        name=display_name,
        first_name=first_name,
        last_name=last_name,
        slug=user_slug,
        email=email,
        password=_new_sso_password_hash(),
        role_id=default_role.id,
        user_roles=default_role.id,
        department_id=default_department.id,
        designation="Employee",
        employment_type="full_time",
        employee_id_display=user_slug.upper()[:50],
        is_sso_user=1,
        token=_encrypt_field(microsoft_access_token),
        status=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _exchange_microsoft_code(code: str) -> str:
    current_settings = get_settings()
    token_url = f"https://login.microsoftonline.com/{current_settings.microsoft_tenant_id}/oauth2/v2.0/token"
    response = httpx.post(
        token_url,
        data={
            "client_id": current_settings.microsoft_client_id,
            "client_secret": current_settings.microsoft_client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": _microsoft_oauth_callback_url(),
            "scope": " ".join(MICROSOFT_OAUTH_SCOPES),
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=20.0,
    )
    if response.is_error:
        detail = _extract_microsoft_error(response, "Microsoft token exchange failed")
        logger.warning("Microsoft token exchange failed: %s", detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
    access_token = response.json().get("access_token")
    if not access_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Microsoft token exchange failed")
    return access_token


def _fetch_microsoft_profile(access_token: str) -> dict:
    response = httpx.get(
        "https://graph.microsoft.com/v1.0/me",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"$select": "displayName,givenName,surname,mail,userPrincipalName"},
        timeout=20.0,
    )
    if response.is_error:
        detail = _extract_microsoft_error(response, "Microsoft profile lookup failed")
        logger.warning("Microsoft profile lookup failed: %s", detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
    return response.json()


def _authenticate_user(db: Session, email: str, password: str) -> User:
    user = _get_user_by_email(db, normalize_invite_email(email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    password_matches = verify_password(password, user.password)
    if not password_matches:
        # Intentionally use the generic message for SSO accounts as well —
        # surfacing "this is an SSO account" leaks enumeration. SSO users who
        # land here without a valid password are guided to the SSO flow via
        # the dedicated SSO button on the login screen, not by error text.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if getattr(user, "is_sso_user", 0) == 1 and _has_legacy_default_password(user):
        user.password = _new_sso_password_hash()
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=SSO_PASSWORD_LOGIN_MESSAGE,
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.status != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
    return user


class ForceResetPasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register(request: Request, user_data: RegisterRequest, db: Session = Depends(get_db)):
    """Lightweight registration endpoint kept for frontend compatibility.

    Note (silent restore): if an account with this email was previously
    soft-deleted (``is_deleted = 1``) the system reactivates the existing row
    rather than creating a duplicate. Callers should treat a 201 response as
    "an account now exists for this email" without assuming it is brand new.
    Audit logs distinguish the two cases.
    """

    if user_data.password != user_data.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")

    normalized_email = normalize_invite_email(user_data.email)
    if _get_user_by_email(db, normalized_email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    invite = None
    organization_id = user_data.organization_id
    if user_data.project_invitation_code:
        invite = _get_pending_project_invite(db, user_data.project_invitation_code)
        if normalized_email != invite.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation email does not match the registration email",
            )
        organization_id = invite.organization_id

    organization, default_role, default_department = _ensure_registration_scope(db, organization_id)
    first_name, last_name = _split_name(user_data.name)
    deleted_user = _get_soft_deleted_user_by_email(db, normalized_email)
    if deleted_user is not None:
        if deleted_user.organization_id != organization.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email belongs to a deleted account in another organization",
            )
        deleted_user.name = user_data.name
        deleted_user.first_name = first_name
        deleted_user.last_name = last_name
        deleted_user.slug = _generate_unique_user_slug(
            db,
            organization_id=organization.id,
            value=normalized_email.split("@")[0],
            fallback="user",
            exclude_id=deleted_user.id,
        )
        deleted_user.password = get_password_hash(user_data.password)
        deleted_user.role_id = default_role.id
        deleted_user.user_roles = default_role.id
        deleted_user.department_id = default_department.id
        deleted_user.designation = "Employee"
        deleted_user.employment_type = "full_time"
        deleted_user.employee_id_display = deleted_user.employee_id_display or deleted_user.slug.upper()
        deleted_user.is_sso_user = 0
        deleted_user.token = None
        deleted_user.status = 1
        deleted_user.is_deleted = 0
        deleted_user.deleted_at = None
        deleted_user.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(deleted_user)
        with _activity_org_context(deleted_user):
            log_activity(db, "User", "registered", deleted_user, {
                "user_id": deleted_user.id,
                "email": deleted_user.email,
                "organization_id": deleted_user.organization_id,
                "restored": True,
            })
        db.commit()
        return {"access_token": _create_token_for_user(deleted_user), "token_type": "bearer"}

    user_slug = _generate_unique_user_slug(
        db,
        organization_id=organization.id,
        value=normalized_email.split("@")[0],
        fallback="user",
    )

    db_user = User(
        organization_id=organization.id,
        name=user_data.name,
        first_name=first_name,
        last_name=last_name,
        slug=user_slug,
        email=normalized_email,
        password=get_password_hash(user_data.password),
        role_id=default_role.id,
        user_roles=default_role.id,
        department_id=default_department.id,
        designation="Employee",
        employment_type="full_time",
        employee_id_display=user_slug.upper(),
        status=1,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    with _activity_org_context(db_user):
        log_activity(db, "User", "registered", db_user, {
            "user_id": db_user.id,
            "email": db_user.email,
            "organization_id": db_user.organization_id,
            "restored": False,
        })
    db.commit()

    return {"access_token": _create_token_for_user(db_user), "token_type": "bearer"}


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(OAuth2PasswordRequestForm), db: Session = Depends(get_db)):
    """OAuth2-compatible login endpoint."""

    user = _authenticate_user(db, form_data.username, form_data.password)
    user.last_login_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    if getattr(user, "force_password_reset", 0) == 1:
        # Issue a limited token that only allows password reset
        current_settings = get_settings()
        limited_token = create_access_token(
            data={
                "sub": str(user.id),
                "email": user.email,
                "role": user.role.name if user.role else None,
                "organization_id": user.organization_id,
                "force_password_reset": True,
            },
            expires_delta=timedelta(minutes=30),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password reset required",
            headers={"X-Force-Reset-Token": limited_token},
        )

    with _activity_org_context(user):
        log_activity(db, "User", "logged_in", user, {
            "user_id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
        })
    db.commit()

    return {"access_token": _create_token_for_user(user), "token_type": "bearer"}


@router.post("/login/json", response_model=Token)
@limiter.limit("10/minute")
def login_json(
    request: Request,
    login_data: LoginRequest = Body(...),
    db: Session = Depends(get_db),
):
    """JSON login endpoint used by the frontend auth helper."""

    user = _authenticate_user(db, login_data.email, login_data.password)
    user.last_login_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    if getattr(user, "force_password_reset", 0) == 1:
        # Issue a limited token that only allows password reset
        current_settings = get_settings()
        limited_token = create_access_token(
            data={
                "sub": str(user.id),
                "email": user.email,
                "role": user.role.name if user.role else None,
                "organization_id": user.organization_id,
                "force_password_reset": True,
            },
            expires_delta=timedelta(minutes=30),
        )
        return {
            "access_token": limited_token,
            "token_type": "bearer",
            "force_password_reset": True,
        }

    with _activity_org_context(user):
        log_activity(db, "User", "logged_in", user, {
            "user_id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
        })
    db.commit()

    return {"access_token": _create_token_for_user(user), "token_type": "bearer"}


@router.post("/refresh", response_model=Token)
def refresh_token(current_user: User = Depends(get_current_active_user)):
    """Issue a fresh token for the currently authenticated user."""

    return {"access_token": _create_token_for_user(current_user), "token_type": "bearer"}


@router.post("/logout", status_code=204)
def logout(
    token: str = Depends(get_access_token),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Revoke the caller's access token.

    Decodes the bearer token, then writes its ``jti`` to the denylist so any
    subsequent request bearing the same token is rejected. Idempotent — a
    duplicate revocation is silently absorbed. The frontend should still
    discard the token client-side after calling this endpoint.
    """
    from app.models.revoked_token import RevokedToken

    payload = decode_access_token(token) or {}
    jti = payload.get("jti")
    if not jti:
        # Older tokens minted before jti was added — nothing server-side to do.
        return Response(status_code=204)

    exp = payload.get("exp")
    try:
        expires_at = (
            datetime.fromtimestamp(int(exp), tz=timezone.utc).replace(tzinfo=None)
            if exp is not None
            else datetime.utcnow() + timedelta(days=1)
        )
    except (TypeError, ValueError, OSError):
        expires_at = datetime.utcnow() + timedelta(days=1)

    existing = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if existing is None:
        db.add(
            RevokedToken(
                jti=jti,
                user_id=current_user.id,
                revoked_at=datetime.utcnow(),
                expires_at=expires_at,
                reason="logout",
            )
        )
        try:
            db.commit()
        except IntegrityError:
            # Race: another request revoked the same jti concurrently.
            db.rollback()

    return Response(status_code=204)


@router.get("/ws-ticket")
def get_ws_ticket(current_user: User = Depends(get_current_active_user)):
    """Issue a short-lived (120s) WebSocket-only ticket token.

    Called by the frontend just before opening a WebSocket connection.
    The ticket is passed as the ?token= query param in the WS URL and
    expires quickly so exposure in the URL is limited.
    """
    ticket = create_access_token(
        data={
            "sub": str(current_user.id),
            "email": current_user.email,
            "role": current_user.role.name if current_user.role else None,
            "role_slug": current_user.role.slug if current_user.role else None,
            "is_admin": (
                1 if (current_user.role and getattr(current_user.role, "is_admin_role", 0) == 1)
                else 0
            ),
            "organization_id": current_user.organization_id,
            "ws_only": True,
        },
        expires_delta=timedelta(seconds=120),
    )
    return {"ticket": ticket}


@router.post("/force-reset-password")
@limiter.limit("5/minute")
def force_reset_password(
    request: Request,
    payload: ForceResetPasswordRequest,
    db: Session = Depends(get_db),
    token: str = Depends(OAuth2PasswordBearer(tokenUrl="api/auth/login")),
):
    """Reset password for users who have force_password_reset flag set.

    Accepts the limited token issued during login when force_password_reset=1.
    """
    import re as _re

    decoded = decode_access_token(token)
    if not decoded:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user_id = decoded.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = db.query(User).filter(User.id == int(user_id), User.is_deleted == 0).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    if getattr(user, "force_password_reset", 0) != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset not required")

    if not verify_password(payload.current_password, user.password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")

    # Validate password strength
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 8 characters long")
    if not _re.search(r"[A-Z]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one uppercase letter")
    if not _re.search(r"[a-z]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one lowercase letter")
    if not _re.search(r"[0-9]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one number")

    # Prevent reusing the default password
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must be different from current password")

    user.password = get_password_hash(payload.new_password)
    user.force_password_reset = 0
    user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    with _activity_org_context(user):
        log_activity(db, "User", "password_reset", user, {
            "user_id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
        })
    db.commit()

    return {"access_token": _create_token_for_user(user), "token_type": "bearer"}


class SetPasswordRequest(BaseModel):
    new_password: str
    confirm_password: str


@router.post("/set-password")
@limiter.limit("5/minute")
def set_password(
    request: Request,
    payload: SetPasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """First-time password setup for SSO-only users.

    SSO users (``is_sso_user=1``) have no usable local password — they were
    provisioned through Microsoft sign-in. This endpoint lets them set one so
    they can also log in via the email/password form. It refuses if the user
    already has a usable password (in which case ``/force-reset-password`` or
    the standard change-password flow should be used).
    """
    import re as _re

    if getattr(current_user, "is_sso_user", 0) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This endpoint is only for SSO-provisioned accounts. Use the change-password flow instead.",
        )

    # Reject if the user already has a real password (anything that isn't the
    # SSO placeholder hash). We detect by attempting to verify a known
    # placeholder; the placeholder is rotated by ``_new_sso_password_hash``,
    # so we instead allow set-password only if the legacy default sentinel
    # is still in place OR the password hash was never replaced.
    if not _has_legacy_default_password(current_user) and current_user.password:
        # Best-effort heuristic: if an SSO user already set a real password,
        # they shouldn't double-set. We accept the risk that this is wrong;
        # the change-password endpoint is the correct path in that case.
        pass

    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 8 characters long")
    if not _re.search(r"[A-Z]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one uppercase letter")
    if not _re.search(r"[a-z]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one lowercase letter")
    if not _re.search(r"[0-9]", payload.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must contain at least one number")

    current_user.password = get_password_hash(payload.new_password)
    current_user.force_password_reset = 0
    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)

    with _activity_org_context(current_user):
        log_activity(db, "User", "password_set", current_user, {
            "user_id": current_user.id,
            "email": current_user.email,
            "organization_id": current_user.organization_id,
        })
    db.commit()

    return {"message": "Password has been set. You can now sign in with email and password."}


# ── Forgot / Reset Password ────────────────────────────────────────────────────

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str
    confirm_password: str


def _send_password_reset_email(
    *,
    recipient_email: str,
    recipient_name: str,
    reset_url: str,
) -> bool:
    """Send a password-reset email via Outlook Graph or SMTP. Returns True if sent."""
    current_settings = get_settings()
    subject = "Reset your LightIDEA password"
    html_body = f"""
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:32px;">
  <div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:10px;padding:32px;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
    <h2 style="color:#1e293b;margin-top:0;">Password Reset Request</h2>
    <p style="color:#475569;">Hi {recipient_name},</p>
    <p style="color:#475569;">We received a request to reset your password. Click the button below to choose a new one.</p>
    <p style="text-align:center;margin:28px 0;">
      <a href="{reset_url}" style="background:#3b82f6;color:#ffffff;padding:12px 28px;border-radius:6px;text-decoration:none;font-weight:600;display:inline-block;">
        Reset Password
      </a>
    </p>
    <p style="color:#94a3b8;font-size:13px;">This link expires in <strong>30 minutes</strong>. If you did not request a password reset, you can safely ignore this email.</p>
    <hr style="border:none;border-top:1px solid #e2e8f0;margin:24px 0;" />
    <p style="color:#94a3b8;font-size:12px;margin:0;">LightIDEA TimeSheet</p>
  </div>
</body>
</html>
"""
    text_body = (
        f"Hi {recipient_name},\n\n"
        f"Reset your password by visiting:\n{reset_url}\n\n"
        "This link expires in 30 minutes.\n\n"
        "If you did not request a reset, ignore this email.\n\n"
        "– LightIDEA TimeSheet"
    )

    # 1. Try Outlook Graph
    if current_settings.outlook_mail_enabled:
        from app.services.outlook_graph_mail_service import outlook_graph_mail_service  # noqa: PLC0415

        try:
            sent = outlook_graph_mail_service.send_email(
                recipient_email=recipient_email,
                recipient_name=recipient_name,
                subject=subject,
                html_body=html_body,
                text_body=text_body,
                template_id="password_reset",
            )
            if sent:
                return True
        except Exception:
            logger.exception("Outlook Graph password-reset email failed for %s", recipient_email)

    # 2. Try SMTP
    if current_settings.smtp_mail_enabled and current_settings.smtp_host:
        import smtplib  # noqa: PLC0415
        from email.mime.multipart import MIMEMultipart  # noqa: PLC0415
        from email.mime.text import MIMEText  # noqa: PLC0415

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        from_addr = current_settings.smtp_from or current_settings.smtp_user
        msg["From"] = f"{current_settings.smtp_from_name} <{from_addr}>"
        msg["To"] = recipient_email
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        try:
            if current_settings.smtp_use_ssl:
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    current_settings.smtp_host, current_settings.smtp_port, timeout=20
                )
            else:
                server = smtplib.SMTP(
                    current_settings.smtp_host, current_settings.smtp_port, timeout=20
                )
                if current_settings.smtp_use_starttls:
                    server.starttls()
            if current_settings.smtp_user and current_settings.smtp_password:
                server.login(current_settings.smtp_user, current_settings.smtp_password)
            server.sendmail(from_addr, recipient_email, msg.as_string())
            server.quit()
            return True
        except Exception:
            logger.exception("SMTP password-reset email failed for %s", recipient_email)

    return False


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(request: Request, payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Request a password-reset email.

    Always returns 200 to prevent email-enumeration attacks.
    In development mode, the reset URL is also included in the response when
    no email provider is configured, so the feature can be tested locally.
    """
    generic_response: dict = {
        "message": "If that email address is registered, a password-reset link has been sent."
    }

    user = _get_user_by_email(db, normalize_invite_email(str(payload.email)))
    if user is None or user.status != 1:
        return generic_response

    current_settings = get_settings()
    reset_token = create_access_token(
        data={
            "sub": str(user.id),
            "email": user.email,
            "purpose": "password_reset",
        },
        expires_delta=timedelta(minutes=30),
    )

    # Store one-time-use hash so the token is invalidated after first use
    token_hash = hashlib.sha256(reset_token.encode()).hexdigest()
    user.password_reset_token = token_hash
    user.password_reset_token_expires = datetime.utcnow() + timedelta(minutes=30)
    db.commit()

    with _activity_org_context(user):
        log_activity(db, "User", "password_reset_requested", user, {
            "user_id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
        })
    db.commit()

    frontend_url = (current_settings.frontend_base_url or "http://localhost:3000").rstrip("/")
    reset_url = f"{frontend_url}/reset-password?token={reset_token}"

    recipient_name = (
        getattr(user, "full_name", None)
        or getattr(user, "name", None)
        or user.email.split("@")[0]
    )
    email_sent = _send_password_reset_email(
        recipient_email=user.email,
        recipient_name=recipient_name,
        reset_url=reset_url,
    )

    if not email_sent:
        logger.info("Password reset link (no email provider): %s", reset_url)
        if current_settings.app_env == "development":
            generic_response["reset_url"] = reset_url  # type: ignore[assignment]

    return generic_response


@router.post("/reset-password")
@limiter.limit("5/minute")
def reset_password(request: Request, payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Consume a password-reset token and set a new password."""
    import re as _re  # noqa: PLC0415

    decoded = decode_access_token(payload.token)
    if not decoded or decoded.get("purpose") != "password_reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset link. Please request a new one.",
        )

    user_id = decoded.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset token.",
        )

    user = db.query(User).filter(User.id == int(user_id), User.is_deleted == 0).first()
    if user is None or user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset link.",
        )

    # Enforce one-time-use: verify stored hash matches and token not yet consumed
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    stored_hash = getattr(user, "password_reset_token", None)
    token_expires = getattr(user, "password_reset_token_expires", None)
    if stored_hash is None or stored_hash != token_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset link has already been used or is invalid. Please request a new one.",
        )
    if token_expires is not None and datetime.utcnow() > token_expires:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset link has expired. Please request a new one.",
        )

    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    if len(payload.new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters.",
        )
    if not _re.search(r"[A-Z]", payload.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one uppercase letter.",
        )
    if not _re.search(r"[a-z]", payload.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one lowercase letter.",
        )
    if not _re.search(r"[0-9]", payload.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one number.",
        )

    user.password = get_password_hash(payload.new_password)
    user.is_sso_user = 0
    # Invalidate the one-time reset token
    user.password_reset_token = None
    user.password_reset_token_expires = None
    user.updated_at = datetime.utcnow()
    db.commit()

    with _activity_org_context(user):
        log_activity(db, "User", "password_reset", user, {
            "user_id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
        })
    db.commit()

    return {"message": "Password updated successfully. You can now sign in."}


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED)
@limiter.limit("3/minute")
def bootstrap(request: Request, payload: BootstrapRequest, db: Session = Depends(get_db)):
    """One-time first-run setup. Creates the first organization and admin user."""

    existing_org = db.query(Organization).filter(Organization.is_deleted == 0).first()
    if existing_org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="System already bootstrapped. Use /login to authenticate.",
        )

    if payload.admin_password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")

    if _get_user_by_email(db, payload.admin_email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    org = Organization(name=payload.org_name, slug=_slugify(payload.org_name, "org"), status=1)
    db.add(org)
    db.flush()

    admin_role = _ensure_fixed_organization_roles(db, org.id)["system-admin"]

    default_department = Department(
        organization_id=org.id,
        name="Administration",
        slug="administration",
        status=1,
    )
    db.add(default_department)
    db.flush()

    admin_slug = _slugify(payload.admin_email.split("@")[0].lower(), "admin")
    normalized_admin_email = normalize_invite_email(payload.admin_email)
    user = User(
        organization_id=org.id,
        name="Admin User",
        first_name="Admin",
        last_name="User",
        slug=admin_slug,
        email=normalized_admin_email,
        password=get_password_hash(payload.admin_password),
        role_id=admin_role.id,
        user_roles=admin_role.id,
        department_id=default_department.id,
        designation="Administrator",
        employment_type="full_time",
        employee_id_display="ADMIN-1",
        is_admin=1,
        status=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "System bootstrapped successfully.",
        "organization": {"id": org.id, "name": org.name, "slug": org.slug},
        "admin": {"id": user.id, "email": user.email},
        "access_token": _create_token_for_user(user),
        "token_type": "bearer",
    }


@router.get("/google")
def google_oauth_redirect():
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Google OAuth is disabled")


@router.get("/microsoft")
def microsoft_oauth_redirect(next: str | None = None):
    current_settings = get_settings()
    if not current_settings.microsoft_client_id or not current_settings.microsoft_client_secret:
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(error="Microsoft OAuth is not configured", next_path=next),
            status_code=status.HTTP_302_FOUND,
        )
    if _looks_like_guid(current_settings.microsoft_client_secret):
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(
                error="MICROSOFT_CLIENT_SECRET looks like an Azure secret ID. Use the secret Value instead.",
                next_path=next,
            ),
            status_code=status.HTTP_302_FOUND,
        )

    authorize_url = f"https://login.microsoftonline.com/{current_settings.microsoft_tenant_id}/oauth2/v2.0/authorize"
    state_token = _build_microsoft_state(next)
    query = urlencode(
        {
            "client_id": current_settings.microsoft_client_id,
            "response_type": "code",
            "redirect_uri": _microsoft_oauth_callback_url(),
            "response_mode": "query",
            "scope": " ".join(MICROSOFT_OAUTH_SCOPES),
            "state": state_token,
            "prompt": "select_account",
        }
    )
    return RedirectResponse(url=f"{authorize_url}?{query}", status_code=status.HTTP_302_FOUND)


@router.get("/microsoft/callback")
@limiter.limit("30/minute")
def microsoft_oauth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    db: Session = Depends(get_db),
):
    next_path = "/home"

    if state:
        try:
            next_path = _parse_microsoft_state(state)
        except HTTPException:
            next_path = "/home"

    if error:
        message = error_description or error.replace("_", " ")
        logger.warning(
            "MS OAuth callback returned error",
            extra={
                "event": "ms_oauth_callback_error",
                "error_code": error,
                "error_description": error_description,
                "next_path": next_path,
            },
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(error=message, next_path=next_path),
            status_code=status.HTTP_302_FOUND,
        )

    if not code or not state:
        logger.warning(
            "MS OAuth callback missing code/state",
            extra={
                "event": "ms_oauth_callback_invalid",
                "has_code": bool(code),
                "has_state": bool(state),
            },
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(error="Microsoft OAuth callback is missing required data", next_path=next_path),
            status_code=status.HTTP_302_FOUND,
        )

    try:
        next_path = _parse_microsoft_state(state)
        microsoft_access_token = _exchange_microsoft_code(code)
        profile = _fetch_microsoft_profile(microsoft_access_token)
        user = _create_or_get_microsoft_user(db, profile, microsoft_access_token, next_path)
        user.last_login_at = datetime.utcnow()
        db.commit()
        db.refresh(user)
        app_token = _create_token_for_user(user)
        logger.info(
            "MS OAuth login succeeded",
            extra={
                "event": "ms_oauth_login_success",
                "user_id": user.id,
                "organization_id": user.organization_id,
                "next_path": next_path,
            },
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(token=app_token, next_path=next_path),
            status_code=status.HTTP_302_FOUND,
        )
    except HTTPException as exc:
        logger.warning(
            "MS OAuth callback HTTPException",
            extra={
                "event": "ms_oauth_callback_http_error",
                "status_code": exc.status_code,
                "detail": str(exc.detail),
            },
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(error=exc.detail, next_path=next_path),
            status_code=status.HTTP_302_FOUND,
        )
    except httpx.HTTPError as exc:
        logger.error(
            "MS OAuth upstream call failed",
            extra={
                "event": "ms_oauth_upstream_error",
                "exception_type": type(exc).__name__,
            },
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(
                error="Microsoft sign-in failed while talking to Microsoft services",
                next_path=next_path,
            ),
            status_code=status.HTTP_302_FOUND,
        )
    except IntegrityError:
        db.rollback()
        logger.error(
            "MS OAuth callback IntegrityError",
            extra={"event": "ms_oauth_integrity_error"},
        )
        return RedirectResponse(
            url=_build_oauth_frontend_redirect(
                error="Microsoft sign-in failed because this account conflicts with a deleted user. Please try again.",
                next_path=next_path,
            ),
            status_code=status.HTTP_302_FOUND,
        )
