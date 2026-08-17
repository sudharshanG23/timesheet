import logging
import secrets as _secrets
from pathlib import Path
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)
BACKEND_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_ENV_FILE = BACKEND_ROOT / ".env"


def _generate_dev_secret() -> str:
    """Generate a random secret for development (NOT for production)."""
    return _secrets.token_hex(64)


def _normalize_database_url(database_url: str) -> str:
    """Resolve relative SQLite paths from the backend root instead of the cwd."""
    sqlite_prefix = "sqlite:///"
    if not database_url.startswith(sqlite_prefix):
        return database_url

    sqlite_path = database_url[len(sqlite_prefix):]
    if sqlite_path == ":memory:":
        return database_url

    db_path = Path(sqlite_path)
    if not db_path.is_absolute():
        db_path = (BACKEND_ROOT / db_path).resolve()

    return f"{sqlite_prefix}{db_path.as_posix()}"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Environment: "development", "staging", "production"
    app_env: str = "development"
    
    # Database
    database_url: str = "sqlite:///./timesheet.db"
    
    # JWT — no hardcoded default; MUST be set via .env
    secret_key: str = ""
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30  # 30 minutes — short-lived access token
    refresh_token_expire_minutes: int = 10080  # 7 days
    
    # Google Gemini — no hardcoded key
    gemini_api_key: str = ""
    
    # CORS
    cors_origins: str = "http://localhost:3000"

    # Frontend URL used in invite links and public redirects
    frontend_base_url: str = "http://localhost:3000"
    
    # OAuth Base URL (frontend URL for redirects)
    oauth_redirect_base_url: str = "http://localhost:3000"

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""

    # Microsoft (Outlook) OAuth
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_tenant_id: str = "common"
    # Comma-separated list of allowed email domains for Microsoft OAuth.
    # Leave empty to allow all domains. Example: "company.com,partner.org"
    microsoft_allowed_domains: str = ""

    # Microsoft Graph mail
    outlook_mail_enabled: bool = False
    outlook_tenant_id: str = "common"
    outlook_client_id: str = ""
    outlook_client_secret: str = ""
    outlook_sender_user: str = ""

    # SMTP mail
    smtp_mail_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_from_name: str = "LightIDEA TimeSheet"
    smtp_use_starttls: bool = True
    smtp_use_ssl: bool = False

    # Encryption
    encryption_key: str = ""

    class Config:
        env_file = str(SETTINGS_ENV_FILE)
        extra = "ignore"


# Single instance - created fresh on module load
_settings = None
_settings_env_mtime = None


def _get_env_mtime():
    try:
        return SETTINGS_ENV_FILE.stat().st_mtime_ns
    except FileNotFoundError:
        return None


_INSECURE_SECRET_VALUES = {
    "your-super-secret-key-change-in-production",
    "change-me",
    "changeme",
    "secret",
    "dev",
    "development",
}

_PRODUCTION_ENVS = {"production", "prod", "staging", "live"}


def _is_production_env(env: str) -> bool:
    return (env or "").strip().lower() in _PRODUCTION_ENVS


def _build_settings() -> Settings:
    settings = Settings()
    settings.database_url = _normalize_database_url(settings.database_url)
    if not settings.frontend_base_url:
        settings.frontend_base_url = settings.oauth_redirect_base_url

    is_prod = _is_production_env(settings.app_env)

    # ── SECRET_KEY ────────────────────────────────────────────────────────────
    secret_key = (settings.secret_key or "").strip()
    if not secret_key or secret_key in _INSECURE_SECRET_VALUES:
        if is_prod:
            raise RuntimeError(
                "SECRET_KEY must be set to a strong, random value in production "
                f"(app_env={settings.app_env!r}). "
                "Generate one with: python -c \"import secrets;print(secrets.token_hex(64))\""
            )
        generated = _generate_dev_secret()
        logger.warning(
            "[Config] SECRET_KEY is not set or insecure. "
            "Auto-generating a random key for this dev session. "
            "Set SECRET_KEY in .env to keep tokens valid across restarts."
        )
        settings.secret_key = generated
    elif len(secret_key) < 32:
        if is_prod:
            raise RuntimeError(
                "SECRET_KEY is too short for production (must be >= 32 chars)."
            )
        logger.warning("[Config] SECRET_KEY is shorter than 32 chars; weak for production use.")

    # ── ENCRYPTION_KEY ───────────────────────────────────────────────────────
    encryption_key = (settings.encryption_key or "").strip()
    if not encryption_key:
        if is_prod:
            raise RuntimeError(
                "ENCRYPTION_KEY must be set in production. "
                "Sensitive fields (Microsoft OAuth tokens, password-reset tokens) "
                "cannot be stored as plaintext. "
                "Generate one with: python -c \"import secrets;print(secrets.token_urlsafe(64))\""
            )
        logger.warning(
            "[Config] ENCRYPTION_KEY is not set. Sensitive fields will NOT be encrypted at rest. "
            "This is acceptable only for local development."
        )
    elif len(encryption_key) < 32 and is_prod:
        raise RuntimeError("ENCRYPTION_KEY is too short for production (must be >= 32 chars).")

    # ── GEMINI ──────────────────────────────────────────────────────────────
    if not settings.gemini_api_key:
        logger.warning("[Config] GEMINI_API_KEY is not set. AI features will be disabled.")
    else:
        logger.info(f"[Config] Gemini API key loaded (****{settings.gemini_api_key[-4:]})")

    # ── CORS sanity ─────────────────────────────────────────────────────────
    cors_origins = [o.strip() for o in (settings.cors_origins or "").split(",") if o.strip()]
    if is_prod:
        if any(o == "*" for o in cors_origins):
            raise RuntimeError("CORS_ORIGINS must not contain '*' in production.")
        insecure_origins = [o for o in cors_origins if o.startswith("http://") and "localhost" not in o and "127.0.0.1" not in o]
        if insecure_origins:
            logger.warning(
                "[Config] Non-HTTPS CORS origins detected in production: %s",
                insecure_origins,
            )
    return settings

def get_settings() -> Settings:
    global _settings, _settings_env_mtime
    current_env_mtime = _get_env_mtime()
    if _settings is None:
        _settings = _build_settings()
        _settings_env_mtime = current_env_mtime
    elif current_env_mtime != _settings_env_mtime:
        refreshed = _build_settings()
        for key, value in refreshed.model_dump().items():
            setattr(_settings, key, value)
        _settings_env_mtime = current_env_mtime
        logger.info("[Config] Reloaded settings from .env")
    return _settings
