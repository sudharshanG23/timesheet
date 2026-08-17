"""
Notification service for creating notifications throughout the application.
This service can be imported and used in other routers to automatically
create notifications when certain events occur.
"""

import logging
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import Notification, User
from app.utils.current_org import get_current_organization_id

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for managing notifications."""
    
    @staticmethod
    def create_notification(
        db: Session,
        user_id: str,
        notification_type: str,
        title: str,
        message: str = None,
        link: str = None,
        data: dict = None,
        organization_id: int | None = None,
        entity_type: str | None = None,
        entity_id: int | None = None,
    ) -> Notification:
        """Create a new notification for a user."""
        logger.debug("Creating notification for user %s, type %s", user_id, notification_type)
        notification = Notification(
            organization_id=organization_id if organization_id is not None else get_current_organization_id(),
            user_id=user_id,
            type=notification_type,
            title=title,
            message=message,
            link=link,
            data=data,
            entity_type=entity_type,
            entity_id=entity_id,
            is_read=False
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        logger.debug("Notification created with ID %s", notification.id)
        NotificationService._emit_realtime(user_id, notification)
        return notification

    @staticmethod
    def _emit_realtime(user_id: str, notification: Notification) -> None:
        """Best-effort websocket notification for online users."""
        logger.debug("Emitting real-time notification to user %s", user_id)
        payload = {
            "type": "notification",
            "notification_id": notification.id,
            "title": notification.title,
            "message": notification.message,
            "link": notification.link,
            "notification_type": notification.type,
            "data": notification.data or {},
            "created_at": notification.created_at.isoformat() if notification.created_at else None,
        }
        try:
            import anyio
            from app.services.websocket_manager import manager

            anyio.from_thread.run(manager.send_personal, str(user_id), payload)
        except Exception:
            try:
                import asyncio
                from app.services.websocket_manager import manager

                loop = asyncio.get_running_loop()
                loop.create_task(manager.send_personal(str(user_id), payload))
            except Exception:
                pass
    
    @staticmethod
    def notify_task_assigned(
        db: Session,
        assignee_id: str,
        task_name: str,
        task_id: str,
        assigner_name: str = None
    ) -> Notification:
        """Notify a user they have been assigned a task."""
        message = f"You have been assigned to '{task_name}'"
        if assigner_name:
            message += f" by {assigner_name}"
        
        return NotificationService.create_notification(
            db=db,
            user_id=assignee_id,
            notification_type="task_assigned",
            title="Task Assigned",
            message=message,
            link=f"/tasks?id={task_id}",
            entity_type="task",
            entity_id=int(task_id),
        )

    @staticmethod
    def notify_task_assignment_event(
        db: Session,
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        task,
        actor,
        assignee_id: int | None = None,
        assignment_status: int | None = None,
        remarks: str | None = None,
        delegated_to_id: int | None = None,
        delegated_to_name: str | None = None,
    ) -> Notification:
        """Notify a user about a task assignment workflow event."""
        data = {
            "task_id": task.id,
            "task_name": task.name,
            "actor_id": getattr(actor, "id", None),
            "actor_name": getattr(actor, "name", None),
            "assignee_id": assignee_id if assignee_id is not None else task.assigned_to,
            "reporting_to": task.reporting_to,
            "assignment_status": assignment_status,
            # Emit both keys during the deprecation window so older frontend
            # builds (still reading the misspelled key) keep working.
            "allow_delegate": getattr(task, "allow_delegate", 0),
            "allow_deligate": getattr(task, "allow_delegate", 0),
            "remarks": remarks,
            "delegated_to_id": delegated_to_id,
            "delegated_to_name": delegated_to_name,
        }
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            link=f"/tasks?id={task.id}",
            data=data,
            organization_id=getattr(task.project, "organization_id", None) or get_current_organization_id(),
            entity_type="task",
            entity_id=task.id,
        )
    
    @staticmethod
    def notify_task_completed(
        db: Session,
        user_id: str,
        task_name: str,
        task_id: str,
        completed_by: str = None
    ) -> Notification:
        """Notify a user that a task has been completed."""
        message = f"Task '{task_name}' has been completed"
        if completed_by:
            message += f" by {completed_by}"
        
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="task",
            title="Task Completed",
            message=message,
            link=f"/tasks?id={task_id}"
        )
    
    @staticmethod
    def notify_comment(
        db: Session,
        user_id: str,
        commenter_name: str,
        task_name: str,
        task_id: str,
        comment_preview: str = None
    ) -> Notification:
        """Notify a user about a new comment on their task."""
        message = f"{commenter_name} commented on '{task_name}'"
        if comment_preview:
            message += f": {comment_preview[:100]}"
        
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="comment",
            title="New Comment",
            message=message,
            link=f"/tasks?id={task_id}",
            entity_type="task",
            entity_id=int(task_id),
        )
    
    @staticmethod
    def notify_mention(
        db: Session,
        user_id: str,
        mentioner_name: str,
        context: str,
        link: str = None
    ) -> Notification:
        """Notify a user they have been mentioned."""
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="mention",
            title="You were mentioned",
            message=f"{mentioner_name} mentioned you: {context[:150]}",
            link=link or "/dashboard"
        )
    
    @staticmethod
    def notify_due_soon(
        db: Session,
        user_id: str,
        task_name: str,
        task_id: str,
        hours_remaining: int = 24
    ) -> Notification:
        """Notify a user that a task is due soon."""
        if hours_remaining < 1:
            time_str = "less than an hour"
        elif hours_remaining == 1:
            time_str = "1 hour"
        elif hours_remaining < 24:
            time_str = f"{hours_remaining} hours"
        else:
            days = hours_remaining // 24
            time_str = f"{days} day{'s' if days > 1 else ''}"
        
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="reminder",
            title="Task Due Soon",
            message=f"'{task_name}' is due in {time_str}",
            link=f"/tasks?id={task_id}"
        )
    
    @staticmethod
    def notify_approval_request(
        db: Session,
        approver_id: str,
        requester_name: str,
        request_type: str,
        link: str = None
    ) -> Notification:
        """Notify a user about an approval request."""
        return NotificationService.create_notification(
            db=db,
            user_id=approver_id,
            notification_type="approval",
            title="Approval Request",
            message=f"{requester_name} submitted a {request_type} for your approval",
            link=link or "/my-expense/approvals"
        )
    
    @staticmethod
    def notify_expense_status(
        db: Session,
        user_id: str,
        expense_title: str,
        status: str,
        expense_id: str = None
    ) -> Notification:
        """Notify a user about expense status change."""
        status_messages = {
            "approved": "has been approved",
            "rejected": "has been rejected",
            "pending": "is pending review",
            "paid": "has been paid"
        }
        message = f"Your expense '{expense_title}' {status_messages.get(status, 'status updated')}"
        
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="approval",
            title=f"Expense {status.title()}",
            message=message,
            link=f"/my-expense" if expense_id else "/my-expense"
        )
    
    @staticmethod
    def notify_system(
        db: Session,
        user_id: str,
        title: str,
        message: str,
        link: str = None
    ) -> Notification:
        """Send a system notification to a user."""
        return NotificationService.create_notification(
            db=db,
            user_id=user_id,
            notification_type="system",
            title=title,
            message=message,
            link=link or "/dashboard"
        )
    
    @staticmethod
    def notify_all_users(
        db: Session,
        title: str,
        message: str,
        notification_type: str = "system",
        link: str = None
    ) -> int:
        """Send a notification to all active users."""
        users = db.query(User).filter(User.is_deleted == 0).all()
        count = 0
        for user in users:
            NotificationService.create_notification(
                db=db,
                user_id=user.id,
                notification_type=notification_type,
                title=title,
                message=message,
                link=link
            )
            count += 1
        return count


# Convenience instance
notification_service = NotificationService()
