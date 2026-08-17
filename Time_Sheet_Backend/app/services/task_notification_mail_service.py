"""Graph-backed mailer for task workflow and comment notifications."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User
from app.models.email_settings import EmailLog, EmailPreference
from app.services.outlook_graph_mail_service import outlook_graph_mail_service

logger = logging.getLogger(__name__)


class TaskNotificationMailService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def is_enabled(self) -> bool:
        return outlook_graph_mail_service.is_enabled()

    def is_configured(self) -> bool:
        return outlook_graph_mail_service.is_configured()

    def _use_local_outbox_fallback(self) -> bool:
        return (self.settings.app_env or "").strip().lower() not in {"production", "prod", "staging", "live"}

    def _task_url(self, task_id: int) -> str:
        base_url = (self.settings.frontend_base_url or "http://localhost:3000").rstrip("/")
        return f"{base_url}/tasks?task={task_id}"

    def _log_email_attempt(
        self,
        db: Session,
        *,
        recipient: User,
        subject: str,
        template_id: str,
        status: str,
        metadata: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        try:
            entry = EmailLog(
                user_id=recipient.id,
                recipient_email=recipient.email,
                recipient_name=recipient.full_name or recipient.email,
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
            logger.exception("Failed to record task notification email log for %s", recipient.email)

    def _user_allows_email(self, db: Session, user_id: int, preference_field: str) -> bool:
        prefs = db.query(EmailPreference).filter(EmailPreference.user_id == user_id).first()
        if prefs is None:
            return True
        return bool(getattr(prefs, preference_field, True))

    def _send_email(
        self,
        db: Session,
        *,
        recipient: User,
        subject: str,
        template_id: str,
        html_body: str,
        text_body: str,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        if not recipient.email:
            return False

        if not self.is_enabled():
            if self._use_local_outbox_fallback():
                self._log_email_attempt(
                    db,
                    recipient=recipient,
                    subject=subject,
                    template_id=template_id,
                    status="sent",
                    metadata={**(metadata or {}), "provider": "local-dev-outbox", "delivery_mode": "stored_only"},
                )
                return True
            self._log_email_attempt(
                db,
                recipient=recipient,
                subject=subject,
                template_id=template_id,
                status="failed",
                metadata=metadata,
                error_message="Outlook mail is disabled",
            )
            return False

        if not self.is_configured():
            if self._use_local_outbox_fallback():
                self._log_email_attempt(
                    db,
                    recipient=recipient,
                    subject=subject,
                    template_id=template_id,
                    status="sent",
                    metadata={**(metadata or {}), "provider": "local-dev-outbox", "delivery_mode": "stored_only"},
                )
                return True
            self._log_email_attempt(
                db,
                recipient=recipient,
                subject=subject,
                template_id=template_id,
                status="failed",
                metadata=metadata,
                error_message="Outlook mail is not configured",
            )
            return False

        try:
            sent = outlook_graph_mail_service.send_email(
                recipient_email=recipient.email,
                recipient_name=recipient.full_name or recipient.email,
                subject=subject,
                html_body=html_body,
                text_body=text_body,
                template_id=template_id,
                metadata=metadata,
                user_id=recipient.id,
                log_attempt=False,
            )
            if not sent:
                raise RuntimeError("Microsoft Graph sendMail returned failure")

            self._log_email_attempt(
                db,
                recipient=recipient,
                subject=subject,
                template_id=template_id,
                status="sent",
                metadata=metadata,
            )
            return True
        except Exception as exc:
            logger.exception("Failed to send task notification email to %s", recipient.email)
            self._log_email_attempt(
                db,
                recipient=recipient,
                subject=subject,
                template_id=template_id,
                status="failed",
                metadata=metadata,
                error_message=str(exc),
            )
            return False

    def send_assignment_status_email(
        self,
        db: Session,
        *,
        recipient: User | None,
        task,
        actor_name: str,
        event_type: str,
        remarks: str | None = None,
        delegated_to_name: str | None = None,
    ) -> bool:
        if recipient is None or not self._user_allows_email(db, recipient.id, "task_assignments"):
            return False

        task_url = self._task_url(task.id)
        recipient_name = recipient.full_name or recipient.email
        task_name = task.name or f"Task {task.id}"

        if event_type == "assigned":
            subject = f"Task assigned: {task_name}"
            headline = "A task has been assigned to you."
            summary = f"{actor_name} assigned <strong>{task_name}</strong> to you."
        elif event_type == "accepted":
            subject = f"Task accepted: {task_name}"
            headline = "A task assignment was accepted."
            summary = f"{actor_name} accepted <strong>{task_name}</strong>."
        elif event_type == "rejected":
            subject = f"Task rejected: {task_name}"
            headline = "A task assignment was rejected."
            summary = f"{actor_name} rejected <strong>{task_name}</strong>."
        elif event_type == "delegated":
            subject = f"Task delegated: {task_name}"
            headline = "A task assignment was delegated."
            delegate_fragment = f" to <strong>{delegated_to_name}</strong>" if delegated_to_name else ""
            summary = f"{actor_name} delegated <strong>{task_name}</strong>{delegate_fragment}."
        else:
            subject = f"Task update: {task_name}"
            headline = "There is an update on your task."
            summary = f"{actor_name} updated <strong>{task_name}</strong>."

        remarks_block = (
            f"<p style='margin:16px 0 0;font-size:14px;line-height:1.6;color:#475569;'><strong>Remarks:</strong> {remarks}</p>"
            if remarks
            else ""
        )
        html_body = f"""
        <html>
            <body style="margin:0;padding:24px;background:#f4f7fb;font-family:Arial,sans-serif;color:#0f172a;">
                <div style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #dbe3ef;">
                    <div style="padding:28px 32px;background:linear-gradient(135deg,#2563eb 0%,#0ea5e9 100%);color:#ffffff;">
                        <h1 style="margin:0;font-size:24px;font-weight:700;">{headline}</h1>
                    </div>
                    <div style="padding:32px;">
                        <p style="margin:0 0 16px;font-size:15px;">Hi {recipient_name},</p>
                        <p style="margin:0 0 18px;font-size:15px;line-height:1.6;">{summary}</p>
                        {remarks_block}
                        <a href="{task_url}" style="display:inline-block;margin-top:24px;padding:13px 22px;background:#2563eb;color:#ffffff;text-decoration:none;border-radius:10px;font-weight:600;">
                            Open task
                        </a>
                    </div>
                </div>
            </body>
        </html>
        """
        remarks_text = f"Remarks: {remarks}\n" if remarks else ""
        text_body = (
            f"Hi {recipient_name},\n\n"
            f"{actor_name} updated task '{task_name}'.\n"
            f"{remarks_text}\n"
            f"Open task: {task_url}\n"
        )
        return self._send_email(
            db,
            recipient=recipient,
            subject=subject,
            template_id=f"task_{event_type}",
            html_body=html_body,
            text_body=text_body,
            metadata={
                "provider": "graph",
                "event_type": event_type,
                "task_id": task.id,
                "task_name": task_name,
                "actor_name": actor_name,
                "delegated_to_name": delegated_to_name,
                "remarks": remarks,
            },
        )

    def send_comment_email(
        self,
        db: Session,
        *,
        recipient: User | None,
        task,
        commenter_name: str,
        comment_text: str,
    ) -> bool:
        if recipient is None or not self._user_allows_email(db, recipient.id, "task_comments"):
            return False

        task_url = self._task_url(task.id)
        recipient_name = recipient.full_name or recipient.email
        task_name = task.name or f"Task {task.id}"
        preview = (comment_text or "").strip()
        if len(preview) > 280:
            preview = f"{preview[:277]}..."

        html_body = f"""
        <html>
            <body style="margin:0;padding:24px;background:#f4f7fb;font-family:Arial,sans-serif;color:#0f172a;">
                <div style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #dbe3ef;">
                    <div style="padding:28px 32px;background:linear-gradient(135deg,#2563eb 0%,#0ea5e9 100%);color:#ffffff;">
                        <h1 style="margin:0;font-size:24px;font-weight:700;">New task comment</h1>
                    </div>
                    <div style="padding:32px;">
                        <p style="margin:0 0 16px;font-size:15px;">Hi {recipient_name},</p>
                        <p style="margin:0 0 18px;font-size:15px;line-height:1.6;">
                            <strong>{commenter_name}</strong> commented on <strong>{task_name}</strong>.
                        </p>
                        <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:16px;font-size:14px;line-height:1.7;color:#334155;">
                            {preview}
                        </div>
                        <a href="{task_url}" style="display:inline-block;margin-top:24px;padding:13px 22px;background:#2563eb;color:#ffffff;text-decoration:none;border-radius:10px;font-weight:600;">
                            View discussion
                        </a>
                    </div>
                </div>
            </body>
        </html>
        """
        text_body = (
            f"Hi {recipient_name},\n\n"
            f"{commenter_name} commented on '{task_name}'.\n\n"
            f"{preview}\n\n"
            f"Open task: {task_url}\n"
        )
        return self._send_email(
            db,
            recipient=recipient,
            subject=f"New comment on {task_name}",
            template_id="task_comment",
            html_body=html_body,
            text_body=text_body,
            metadata={
                "provider": "graph",
                "task_id": task.id,
                "task_name": task_name,
                "commenter_name": commenter_name,
                "comment_preview": preview,
            },
        )


task_notification_mail_service = TaskNotificationMailService()
