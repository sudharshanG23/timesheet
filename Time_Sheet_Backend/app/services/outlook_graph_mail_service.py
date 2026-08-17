"""Microsoft Graph mail service."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import httpx

from app.config import get_settings
from app.database import SessionLocal
from app.models.email_settings import EmailLog

logger = logging.getLogger(__name__)


class OutlookGraphMailService:
    """Send emails via Microsoft Graph application permissions."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def is_enabled(self) -> bool:
        return bool(self.settings.outlook_mail_enabled)

    def is_configured(self) -> bool:
        return all(
            [
                self.settings.outlook_tenant_id,
                self.settings.outlook_client_id,
                self.settings.outlook_client_secret,
                self.settings.outlook_sender_user,
            ]
        )

    def _token_url(self) -> str:
        return f"https://login.microsoftonline.com/{self.settings.outlook_tenant_id}/oauth2/v2.0/token"

    def _send_mail_url(self) -> str:
        sender = self.settings.outlook_sender_user
        return f"https://graph.microsoft.com/v1.0/users/{sender}/sendMail"

    def _get_access_token(self) -> str:
        response = httpx.post(
            self._token_url(),
            data={
                "client_id": self.settings.outlook_client_id,
                "client_secret": self.settings.outlook_client_secret,
                "grant_type": "client_credentials",
                "scope": "https://graph.microsoft.com/.default",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=20.0,
        )
        response.raise_for_status()
        access_token = response.json().get("access_token")
        if not access_token:
            raise RuntimeError("Microsoft Graph token response did not include access_token")
        return access_token

    def _log_email_attempt(
        self,
        *,
        recipient_email: str,
        subject: str,
        status: str,
        recipient_name: str | None = None,
        template_id: str | None = None,
        user_id: int | None = None,
        metadata: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        db = SessionLocal()
        try:
            entry = EmailLog(
                user_id=user_id,
                recipient_email=recipient_email,
                recipient_name=recipient_name,
                subject=subject,
                template_id=template_id,
                status=status,
                sent_at=datetime.utcnow() if status == "sent" else None,
                error_message=error_message,
                metadata_json=json.dumps(metadata or {}),
                created_at=datetime.utcnow(),
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Failed to write email log for recipient %s", recipient_email)
        finally:
            db.close()

    def send_email(
        self,
        *,
        recipient_email: str,
        subject: str,
        html_body: str,
        recipient_name: str | None = None,
        text_body: str | None = None,
        template_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        user_id: int | None = None,
        log_attempt: bool = True,
    ) -> bool:
        metadata = {"provider": "graph", **(metadata or {})}

        if not self.is_enabled():
            if log_attempt:
                self._log_email_attempt(
                    recipient_email=recipient_email,
                    recipient_name=recipient_name,
                    subject=subject,
                    template_id=template_id,
                    user_id=user_id,
                    status="failed",
                    metadata=metadata,
                    error_message="Outlook mail is disabled",
                )
            return False

        if not self.is_configured():
            if log_attempt:
                self._log_email_attempt(
                    recipient_email=recipient_email,
                    recipient_name=recipient_name,
                    subject=subject,
                    template_id=template_id,
                    user_id=user_id,
                    status="failed",
                    metadata=metadata,
                    error_message="Outlook mail is not configured",
                )
            return False

        message: dict[str, Any] = {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": [
                {
                    "emailAddress": {
                        "address": recipient_email,
                        "name": recipient_name or recipient_email,
                    }
                }
            ],
        }

        try:
            access_token = self._get_access_token()
            response = httpx.post(
                self._send_mail_url(),
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={"message": message, "saveToSentItems": True},
                timeout=20.0,
            )
            response.raise_for_status()
            if log_attempt:
                self._log_email_attempt(
                    recipient_email=recipient_email,
                    recipient_name=recipient_name,
                    subject=subject,
                    template_id=template_id,
                    user_id=user_id,
                    status="sent",
                    metadata=metadata,
                )
            return True
        except Exception as exc:
            logger.exception("Failed to send Graph email to %s", recipient_email)
            if log_attempt:
                self._log_email_attempt(
                    recipient_email=recipient_email,
                    recipient_name=recipient_name,
                    subject=subject,
                    template_id=template_id,
                    user_id=user_id,
                    status="failed",
                    metadata=metadata,
                    error_message=str(exc),
                )
            return False

    def send_project_invite_email(
        self,
        *,
        recipient_email: str,
        recipient_name: str | None,
        inviter_name: str,
        project_name: str,
        role_name: str,
        invite_url: str,
        expire_date: datetime,
    ) -> bool:
        subject = f"Project invitation: {project_name}"
        metadata = {
            "provider": "graph",
            "project_name": project_name,
            "role_name": role_name,
            "invite_url": invite_url,
            "expire_date": expire_date.isoformat(),
        }

        greeting_name = recipient_name or recipient_email
        html_body = f"""
        <html>
            <body style="margin:0;padding:24px;background:#f4f7fb;font-family:Segoe UI,Arial,sans-serif;color:#0f172a;">
                <div style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #dbe3ef;">
                    <div style="padding:28px 32px;background:linear-gradient(135deg,#2563eb 0%,#0ea5e9 100%);color:#ffffff;">
                        <h1 style="margin:0;font-size:24px;font-weight:700;">You are invited to a project</h1>
                        <p style="margin:10px 0 0;font-size:14px;opacity:0.92;">Join {project_name} in LightIDEA TimeSheet.</p>
                    </div>
                    <div style="padding:32px;">
                        <p style="margin:0 0 16px;font-size:15px;">Hi {greeting_name},</p>
                        <p style="margin:0 0 18px;font-size:15px;line-height:1.6;">
                            {inviter_name} invited you to join <strong>{project_name}</strong> as <strong>{role_name}</strong>.
                        </p>
                        <p style="margin:0 0 24px;font-size:14px;line-height:1.6;color:#475569;">
                            This invitation expires on {expire_date.strftime('%Y-%m-%d %H:%M UTC')}.
                        </p>
                        <a href="{invite_url}" style="display:inline-block;padding:13px 22px;background:#2563eb;color:#ffffff;text-decoration:none;border-radius:10px;font-weight:600;">
                            Review invitation
                        </a>
                        <p style="margin:24px 0 0;font-size:13px;color:#64748b;line-height:1.6;">
                            If the button does not work, open this link:<br />
                            <a href="{invite_url}" style="color:#2563eb;">{invite_url}</a>
                        </p>
                    </div>
                </div>
            </body>
        </html>
        """
        return self.send_email(
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            subject=subject,
            html_body=html_body,
            template_id="project_invite",
            metadata=metadata,
        )


outlook_graph_mail_service = OutlookGraphMailService()
