"""Task detail sub-resource router — subtasks, comments, attachments, activity, status logs, time logs.

All column names match the user-provided DDL exactly.
"""
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CommentReaction, Project, Task, TaskAttachment, TaskAuditLog, TaskComment, TaskStatusLog, User
from app.models.task_dependency import DependencyType, TaskDependency
from app.models.task_time_log import TaskTimeLog
from app.models.task_status import TaskStatusBoard
from app.routers._common import current_org_id, enrich_task, log_activity, set_create_timestamps
from app.schemas import (
    TaskAttachmentResponse,
    TaskActivityResponse,
    TaskCommentCreate,
    TaskCommentResponse,
    TaskResponse,
    TaskStatusLogResponse,
    TaskTimeLogCreate,
    TaskTimeLogUpdate,
    TaskTimeLogResponse,
)
from app.services.notification_service import NotificationService
from app.services.task_notification_mail_service import task_notification_mail_service
from app.utils import get_current_active_user
from app.utils.role_guards import (
    assigned_project_condition,
    can_manage_project_setup,
    is_organization_admin,
    is_project_user_role,
)
from app.utils.soft_delete import active_query

router = APIRouter()

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads", "tasks")
os.makedirs(UPLOAD_DIR, exist_ok=True)
MAX_TASK_ATTACHMENT_SIZE = 25 * 1024 * 1024
TASK_ATTACHMENT_ALLOWED_EXTENSIONS = {
    ".csv",
    ".doc",
    ".docx",
    ".gif",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".txt",
    ".xls",
    ".xlsx",
    ".zip",
}


class CommentReactionRequest(BaseModel):
    reaction: str | None = None
    emoji: str | None = None


class TaskDependencyResponse(BaseModel):
    id: str
    predecessor_id: int
    dependent_id: int
    dependency_type: str
    task_name: str | None = None
    is_blocking: bool = True
    lag_days: int = 0


class TaskDependenciesEnvelope(BaseModel):
    blockers: list[TaskDependencyResponse]
    dependents: list[TaskDependencyResponse]


def _get_task_or_404(db: Session, task_id: int, current_user: User | None = None) -> Task:
    from sqlalchemy.orm import joinedload

    query = (
        active_query(db, Task)
        .join(Project, Task.project_id == Project.id)
        .filter(Project.organization_id == current_org_id(), Project.is_deleted == 0, Task.id == task_id)
        .options(
            joinedload(Task.project),
            joinedload(Task.milestone),
            joinedload(Task.assignee),
            joinedload(Task.creator),
            joinedload(Task.reporter),
            joinedload(Task.parent_task),
            joinedload(Task.sprint),
            # Task.epic removed — epic_id is BIGINT but epics.id is UUID
            joinedload(Task.task_status_ref),
            joinedload(Task.timesheet_entries),
            joinedload(Task.time_entries),
            joinedload(Task.task_time_logs),
        )
    )
    if current_user is not None and not is_organization_admin(current_user):
        # Personal predicates are AND-scoped to projects the user has access to
        # — never OR'd — to prevent cross-project task leakage. See the matching
        # comment in ``app/routers/tasks.py::_task_query``.
        from sqlalchemy import or_

        project_scope = assigned_project_condition(Project, current_user)
        if is_project_user_role(current_user):
            query = query.filter(
                project_scope,
                or_(
                    Task.assigned_to == current_user.id,
                    Task.created_by == current_user.id,
                    Task.reporting_to == current_user.id,
                ),
            )
        else:
            query = query.filter(project_scope)
    task = query.first()
    if task is None:
        global_task = active_query(db, Task).filter(Task.id == task_id).first()
        if global_task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this task")
    return task


def _can_manage_task_resource(db: Session, task: Task, current_user: User) -> bool:
    return (
        is_organization_admin(current_user)
        or task.created_by == current_user.id
        or task.assigned_to == current_user.id
        or (task.project is not None and can_manage_project_setup(db, task.project, current_user))
    )


def _require_manage_task_resource(db: Session, task: Task, current_user: User) -> None:
    if not _can_manage_task_resource(db, task, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this task resource",
        )


def _safe_upload_name(filename: str | None) -> tuple[str, str]:
    original = Path(filename or "file").name.strip() or "file"
    suffix = Path(original).suffix.lower()
    if suffix not in TASK_ATTACHMENT_ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File type is not allowed",
        )
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    return original[:255], stored_name


def _get_comment_or_404(db: Session, task_id: int, comment_id: int) -> TaskComment:
    comment = (
        db.query(TaskComment)
        .filter(TaskComment.id == comment_id, TaskComment.task_id == task_id, TaskComment.is_deleted == 0)
        .first()
    )
    if comment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    return comment


def _reaction_summary(db: Session, comment_id: int, user_id: int) -> dict:
    reactions = db.query(CommentReaction).filter(CommentReaction.comment_id == comment_id).all()
    counts: dict[str, int] = {}
    user_reactions: list[str] = []
    for reaction in reactions:
        counts[reaction.reaction] = counts.get(reaction.reaction, 0) + 1
        if reaction.user_id == user_id:
            user_reactions.append(reaction.reaction)
    return {
        "reactions": [
            {
                "emoji": reaction,
                "reaction": reaction,
                "count": count,
                "reacted": reaction in user_reactions,
            }
            for reaction, count in counts.items()
        ],
        "reaction_counts": counts,
        "user_reactions": user_reactions,
    }


def _comment_to_response(db: Session, comment: TaskComment, current_user: User) -> dict:
    user = db.query(User).filter(User.id == comment.user_id).first()
    created_at = comment.created_at
    updated_at = comment.updated_at
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if updated_at is not None and updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    replies_count = (
        db.query(TaskComment)
        .filter(TaskComment.parent_id == comment.id, TaskComment.is_deleted == 0)
        .count()
    )
    return {
        "id": comment.id,
        "task_id": comment.task_id,
        "user_id": comment.user_id,
        "comment": comment.comment,
        "content": comment.comment,
        "parent_id": comment.parent_id,
        "parent_comment_id": comment.parent_id,
        "status": comment.status,
        "is_deleted": comment.is_deleted,
        "created_at": created_at,
        "updated_at": updated_at,
        "user_name": user.name if user else None,
        "author_name": user.name if user else None,
        "replies_count": replies_count,
        **_reaction_summary(db, comment.id, current_user.id),
    }


# ─── Subtasks ─────────────────────────────────────────────────────────────────


def _notify_comment_participants(db: Session, task: Task, current_user: User, comment_text: str) -> None:
    recipient_ids = {task.assigned_to, task.created_by, task.reporting_to}
    recipient_ids.discard(None)
    recipient_ids.discard(current_user.id)
    if not recipient_ids:
        return

    recipients = (
        db.query(User)
        .filter(
            User.id.in_(recipient_ids),
            User.organization_id == current_org_id(),
            User.is_deleted == 0,
        )
        .all()
    )
    commenter_name = current_user.name or current_user.full_name or current_user.email or "Someone"
    task_name = task.name or f"Task {task.id}"
    for recipient in recipients:
        NotificationService.notify_comment(
            db=db,
            user_id=recipient.id,
            commenter_name=commenter_name,
            task_name=task_name,
            task_id=str(task.id),
            comment_preview=comment_text,
        )
        task_notification_mail_service.send_comment_email(
            db,
            recipient=recipient,
            task=task,
            commenter_name=commenter_name,
            comment_text=comment_text,
        )


@router.get("/{task_id}/subtasks", response_model=List[TaskResponse])
def list_subtasks(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all subtasks of a given task."""
    _get_task_or_404(db, task_id, current_user)
    from app.models import Project
    from sqlalchemy.orm import joinedload

    subtasks = (
        active_query(db, Task)
        .join(Project, Task.project_id == Project.id)
        .filter(Project.organization_id == current_org_id(), Task.parent_task_id == task_id)
        .options(
            joinedload(Task.project),
            joinedload(Task.milestone),
            joinedload(Task.assignee),
            joinedload(Task.creator),
            joinedload(Task.reporter),
            joinedload(Task.parent_task),
            joinedload(Task.sprint),
            # Task.epic removed — epic_id is BIGINT but epics.id is UUID

            joinedload(Task.task_status_ref),
            joinedload(Task.timesheet_entries),
            joinedload(Task.time_entries),
            joinedload(Task.task_time_logs),
        )
        .all()
    )
    return [enrich_task(st) for st in subtasks]


# ─── Comments ─────────────────────────────────────────────────────────────────


@router.get("/{task_id}/comments", response_model=List[TaskCommentResponse])
def list_comments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all comments on a task, ordered newest first."""
    _get_task_or_404(db, task_id, current_user)
    comments = (
        db.query(TaskComment)
        .filter(TaskComment.task_id == task_id, TaskComment.is_deleted == 0)
        .order_by(TaskComment.created_at.desc())
        .all()
    )
    return [_comment_to_response(db, comment, current_user) for comment in comments]


@router.post("/{task_id}/comments", response_model=TaskCommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment(
    task_id: int,
    payload: TaskCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Add a comment to a task."""
    task = _get_task_or_404(db, task_id, current_user)
    comment_text = (payload.comment or payload.content or "").strip()
    if not comment_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Comment cannot be empty")

    now = datetime.utcnow()
    comment = TaskComment(
        task_id=task_id,
        user_id=current_user.id,
        comment=comment_text,
        parent_id=payload.parent_id if payload.parent_id is not None else payload.parent_comment_id,
        created_at=now,
        updated_at=now,
    )
    db.add(comment)
    log_activity(db, "task_detail", "create_comment", current_user, {"task_id": task_id, "parent_id": comment.parent_id})
    db.commit()
    db.refresh(comment)
    _notify_comment_participants(db, task, current_user, comment_text)

    return _comment_to_response(db, comment, current_user)


@router.delete("/{task_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    task_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete a comment."""
    task = _get_task_or_404(db, task_id, current_user)
    comment = (
        db.query(TaskComment)
        .filter(TaskComment.id == comment_id, TaskComment.task_id == task_id)
        .first()
    )
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    if comment.user_id != current_user.id:
        _require_manage_task_resource(db, task, current_user)
    comment.is_deleted = 1
    comment.deleted_at = datetime.utcnow()
    comment.updated_at = datetime.utcnow()
    log_activity(db, "task_detail", "delete_comment", current_user, {"task_id": task_id, "comment_id": comment_id})
    db.commit()


# ─── Attachments ──────────────────────────────────────────────────────────────


@router.post("/{task_id}/comments/{comment_id}/reactions")
def toggle_comment_reaction(
    task_id: int,
    comment_id: int,
    payload: CommentReactionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Toggle the current user's reaction on a comment."""
    _get_task_or_404(db, task_id, current_user)
    _get_comment_or_404(db, task_id, comment_id)

    reaction = (payload.reaction or payload.emoji or "").strip()
    if not reaction:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reaction cannot be empty")
    if len(reaction) > 50:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reaction is too long")

    existing = (
        db.query(CommentReaction)
        .filter(
            CommentReaction.comment_id == comment_id,
            CommentReaction.user_id == current_user.id,
            CommentReaction.reaction == reaction,
        )
        .first()
    )
    if existing:
        db.delete(existing)
    else:
        db.add(CommentReaction(comment_id=comment_id, user_id=current_user.id, reaction=reaction))

    log_activity(
        db,
        "task_detail",
        "toggle_comment_reaction",
        current_user,
        {
            "task_id": task_id,
            "comment_id": comment_id,
            "reaction": reaction,
            "action": "remove" if existing else "add",
        },
    )
    db.commit()
    return _reaction_summary(db, comment_id, current_user.id)


def _dependency_to_response(dependency: TaskDependency, *, task_name: str | None) -> TaskDependencyResponse:
    return TaskDependencyResponse(
        id=str(dependency.id),
        predecessor_id=int(dependency.predecessor_id),
        dependent_id=int(dependency.successor_id),
        dependency_type=dependency.dependency_type or DependencyType.FINISH_TO_START.value,
        task_name=task_name,
        is_blocking=bool(dependency.is_blocking),
        lag_days=int(dependency.lag_days or 0),
    )


@router.get("/{task_id}/dependencies", response_model=TaskDependenciesEnvelope)
def list_task_dependencies(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _get_task_or_404(db, task_id, current_user)
    blockers = db.query(TaskDependency).filter(TaskDependency.successor_id == task.id).all()
    dependents = db.query(TaskDependency).filter(TaskDependency.predecessor_id == task.id).all()
    return {
        "blockers": [
            _dependency_to_response(
                dependency,
                task_name=dependency.predecessor.name if dependency.predecessor else None,
            )
            for dependency in blockers
        ],
        "dependents": [
            _dependency_to_response(
                dependency,
                task_name=dependency.successor.name if dependency.successor else None,
            )
            for dependency in dependents
        ],
    }


@router.post("/{task_id}/dependencies", response_model=TaskDependencyResponse, status_code=status.HTTP_201_CREATED)
def create_task_dependency(
    task_id: int,
    predecessor_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _get_task_or_404(db, task_id, current_user)
    predecessor = _get_task_or_404(db, predecessor_id, current_user)
    if predecessor.id == task.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A task cannot depend on itself")

    existing = (
        db.query(TaskDependency)
        .filter(
            TaskDependency.predecessor_id == predecessor.id,
            TaskDependency.successor_id == task.id,
        )
        .first()
    )
    if existing is not None:
        return _dependency_to_response(existing, task_name=predecessor.name)

    dependency = TaskDependency(
        predecessor_id=predecessor.id,
        successor_id=task.id,
        dependency_type=DependencyType.FINISH_TO_START.value,
        is_blocking=True,
        lag_days=0,
    )
    db.add(dependency)
    db.commit()
    db.refresh(dependency)
    log_activity(
        db,
        "task_detail",
        "create_dependency",
        current_user,
        {"task_id": task.id, "predecessor_id": predecessor.id, "dependency_id": dependency.id},
    )
    db.commit()
    return _dependency_to_response(dependency, task_name=predecessor.name)


@router.delete("/{task_id}/dependencies", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_dependency(
    task_id: int,
    predecessor_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    task = _get_task_or_404(db, task_id, current_user)
    _get_task_or_404(db, predecessor_id, current_user)
    dependency = (
        db.query(TaskDependency)
        .filter(
            TaskDependency.predecessor_id == predecessor_id,
            TaskDependency.successor_id == task.id,
        )
        .first()
    )
    if dependency is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found")
    db.delete(dependency)
    db.commit()
    log_activity(
        db,
        "task_detail",
        "delete_dependency",
        current_user,
        {"task_id": task.id, "predecessor_id": predecessor_id},
    )
    db.commit()

@router.get("/{task_id}/attachments", response_model=List[TaskAttachmentResponse])
def list_attachments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all attachments for a task."""
    _get_task_or_404(db, task_id, current_user)
    attachments = (
        db.query(TaskAttachment)
        .filter(TaskAttachment.task_id == task_id, TaskAttachment.is_deleted == 0)
        .order_by(TaskAttachment.created_at.desc())
        .all()
    )
    result = []
    for a in attachments:
        user = db.query(User).filter(User.id == a.uploaded_by).first()
        result.append({
            "id": a.id,
            "task_id": a.task_id,
            "uploaded_by": a.uploaded_by,
            "file_name": a.file_name,
            "filename": a.file_name,
            "file_path": a.file_path,
            "file_type": a.file_type,
            "content_type": a.file_type,
            "file_size": a.file_size,
            "size": a.file_size,
            "created_at": a.created_at,
            "uploaded_at": a.created_at,
            "url": a.file_path,
            "user_name": user.name if user else None,
        })
    return result


@router.post("/{task_id}/attachments", response_model=TaskAttachmentResponse, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Upload a file attachment to a task."""
    _get_task_or_404(db, task_id, current_user)

    task_dir = os.path.join(UPLOAD_DIR, str(task_id))
    os.makedirs(task_dir, exist_ok=True)
    original_name, stored_name = _safe_upload_name(file.filename)
    file_path = os.path.join(task_dir, stored_name)

    content = await file.read()
    if len(content) > MAX_TASK_ATTACHMENT_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File is too large",
        )
    with open(file_path, "wb") as f:
        f.write(content)

    now = datetime.utcnow()
    attachment = TaskAttachment(
        task_id=task_id,
        uploaded_by=current_user.id,
        file_name=original_name,
        file_path=file_path,
        file_type=file.content_type,
        file_size=len(content),
        created_at=now,
        updated_at=now,
    )
    db.add(attachment)
    log_activity(db, "task_detail", "create_attachment", current_user, {"task_id": task_id, "file_name": attachment.file_name})
    db.commit()
    db.refresh(attachment)

    return {
        "id": attachment.id,
        "task_id": attachment.task_id,
        "uploaded_by": attachment.uploaded_by,
        "file_name": attachment.file_name,
        "filename": attachment.file_name,
        "file_path": attachment.file_path,
        "file_type": attachment.file_type,
        "content_type": attachment.file_type,
        "file_size": attachment.file_size,
        "size": attachment.file_size,
        "created_at": attachment.created_at,
        "uploaded_at": attachment.created_at,
        "url": attachment.file_path,
        "user_name": current_user.name,
    }


@router.delete("/{task_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    task_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete an attachment."""
    task = _get_task_or_404(db, task_id, current_user)
    att = (
        db.query(TaskAttachment)
        .filter(TaskAttachment.id == attachment_id, TaskAttachment.task_id == task_id)
        .first()
    )
    if not att:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    if att.uploaded_by != current_user.id:
        _require_manage_task_resource(db, task, current_user)
    att.is_deleted = 1
    att.deleted_at = datetime.utcnow()
    log_activity(db, "task_detail", "delete_attachment", current_user, {"task_id": task_id, "attachment_id": attachment_id})
    db.commit()


@router.get("/{task_id}/attachments/{attachment_id}/download")
def download_attachment(
    task_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Download an attachment."""
    from fastapi.responses import FileResponse
    _get_task_or_404(db, task_id, current_user)
    att = (
        db.query(TaskAttachment)
        .filter(TaskAttachment.id == attachment_id, TaskAttachment.task_id == task_id, TaskAttachment.is_deleted == 0)
        .first()
    )
    if not att:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    
    if not os.path.exists(att.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on server")

    return FileResponse(
        path=att.file_path,
        filename=att.file_name,
        media_type=att.file_type or "application/octet-stream"
    )


# ─── Activity / Audit Log ────────────────────────────────────────────────────


@router.get("/{task_id}/activity", response_model=List[TaskActivityResponse])
def list_activity(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get the activity feed (audit log) for a task."""
    _get_task_or_404(db, task_id, current_user)
    logs = (
        db.query(TaskAuditLog)
        .filter(TaskAuditLog.task_id == task_id)
        .order_by(TaskAuditLog.created_at.desc())
        .all()
    )
    result = []
    for log in logs:
        user = db.query(User).filter(User.id == log.user_id).first()
        result.append({
            "id": log.id,
            "task_id": log.task_id,
            "user_id": log.user_id,
            "action": log.action,
            "field_name": log.field_name,
            "old_value": log.old_value,
            "new_value": log.new_value,
            "created_at": log.created_at,
            "user_name": user.name if user else None,
        })
    return result


# ─── Status Logs ──────────────────────────────────────────────────────────────


@router.get("/{task_id}/status-logs", response_model=List[TaskStatusLogResponse])
def list_status_logs(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get the status change history for a task."""
    _get_task_or_404(db, task_id, current_user)
    logs = (
        db.query(TaskStatusLog)
        .filter(TaskStatusLog.task_id == task_id, TaskStatusLog.is_deleted == 0)
        .order_by(TaskStatusLog.changed_at.desc())
        .all()
    )
    result = []
    for log in logs:
        from_status = db.query(TaskStatusBoard).filter(TaskStatusBoard.id == log.from_status_id).first() if log.from_status_id else None
        to_status = db.query(TaskStatusBoard).filter(TaskStatusBoard.id == log.to_status_id).first() if log.to_status_id else None
        changed_by_user = db.query(User).filter(User.id == log.changed_by).first() if log.changed_by else None
        result.append({
            "id": log.id,
            "task_id": log.task_id,
            "from_status_id": log.from_status_id,
            "to_status_id": log.to_status_id,
            "changed_by": log.changed_by,
            "changed_at": log.changed_at,
            "created_at": log.created_at,
            "from_status_name": from_status.name if from_status else None,
            "to_status_name": to_status.name if to_status else None,
            "changed_by_name": changed_by_user.name if changed_by_user else None,
        })
    return result


# ─── Time Logs ────────────────────────────────────────────────────────────────


@router.get("/{task_id}/time-logs", response_model=List[TaskTimeLogResponse])
def list_time_logs(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List time log entries for a task."""
    _get_task_or_404(db, task_id, current_user)

    logs = (
        db.query(TaskTimeLog)
        .filter(TaskTimeLog.task_id == task_id, TaskTimeLog.is_deleted == 0)
        .order_by(TaskTimeLog.created_at.desc())
        .all()
    )

    result = []
    for log in logs:
        user = db.query(User).filter(User.id == log.user_id).first()
        result.append({
            "id": log.id,
            "task_id": log.task_id,
            "user_id": log.user_id,
            "start_time": log.start_time,
            "end_time": log.end_time,
            "duration": log.duration,
            "description": log.description,
            "created_at": log.created_at,
            "user_name": user.name if user else None,
        })

    return result


@router.post("/{task_id}/time-logs", response_model=TaskTimeLogResponse, status_code=status.HTTP_201_CREATED)
def add_time_log(
    task_id: int,
    payload: TaskTimeLogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Add a time log entry to a task."""
    task = _get_task_or_404(db, task_id, current_user)
    now = datetime.utcnow()

    duration = payload.duration or 0
    if duration <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duration must be greater than zero")

    log = TaskTimeLog(
        task_id=task.id,
        user_id=current_user.id,
        start_time=payload.start_time or now,
        end_time=payload.end_time,
        duration=duration,
        description=payload.description,
        created_at=now,
        updated_at=now,
    )
    db.add(log)
    log_activity(db, "task_detail", "create_time_log", current_user, {"task_id": task_id, "duration": float(duration)})
    db.commit()
    db.refresh(log)

    return {
        "id": log.id,
        "task_id": log.task_id,
        "user_id": current_user.id,
        "start_time": log.start_time,
        "end_time": log.end_time,
        "duration": log.duration,
        "description": log.description,
        "created_at": log.created_at,
        "user_name": current_user.name,
    }


@router.put("/{task_id}/time-logs/{log_id}", response_model=TaskTimeLogResponse)
def update_time_log(
    task_id: int,
    log_id: str,
    payload: TaskTimeLogUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a time log entry."""
    task = _get_task_or_404(db, task_id, current_user)
    
    if payload.duration is not None and payload.duration <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duration must be greater than zero")

    if "-" in str(log_id):  # TimeEntry UUID
        from app.models.timesheet import TimeEntry, Timesheet
        entry = db.query(TimeEntry).filter(TimeEntry.id == log_id, TimeEntry.task_id == task_id).first()
        if not entry:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time log not found")
        
        ts = db.query(Timesheet).filter(Timesheet.id == entry.timesheet_id).first()
        if ts and ts.user_id != current_user.id:
            _require_manage_task_resource(db, task, current_user)
            
        if payload.duration is not None:
            entry.hours = float(payload.duration)
        if payload.description is not None:
            entry.notes = payload.description
        if payload.start_time is not None:
            entry.day = payload.start_time.date()
            
        log_activity(db, "task_detail", "update_time_log", current_user, {"task_id": task_id, "time_log_id": log_id, "duration": entry.hours})
        db.commit()
        db.refresh(entry)
        
        user = db.query(User).filter(User.id == ts.user_id).first() if ts else None
        return {
            "id": entry.id,
            "task_id": entry.task_id,
            "user_id": ts.user_id if ts else current_user.id,
            "start_time": payload.start_time or datetime.combine(entry.day, datetime.min.time()),
            "end_time": payload.end_time or datetime.combine(entry.day, datetime.min.time()),
            "duration": entry.hours,
            "description": entry.notes,
            "created_at": datetime.combine(entry.day, datetime.min.time()),
            "user_name": user.name if user else "Unknown",
        }
    else:
        log = db.query(TaskTimeLog).filter(TaskTimeLog.id == int(log_id), TaskTimeLog.task_id == task_id, TaskTimeLog.is_deleted == 0).first()
        if not log:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time log not found")
        if log.user_id != current_user.id:
            _require_manage_task_resource(db, task, current_user)

        if payload.duration is not None:
            log.duration = payload.duration
        if payload.start_time is not None:
            log.start_time = payload.start_time
        if payload.end_time is not None:
            log.end_time = payload.end_time
        if payload.description is not None:
            log.description = payload.description

        log.updated_at = datetime.utcnow()
        log_activity(db, "task_detail", "update_time_log", current_user, {"task_id": task_id, "time_log_id": log_id, "duration": log.duration})
        db.commit()
        db.refresh(log)

        user = db.query(User).filter(User.id == log.user_id).first()
        return {
            "id": log.id,
            "task_id": log.task_id,
            "user_id": log.user_id,
            "start_time": log.start_time,
            "end_time": log.end_time,
            "duration": log.duration,
            "description": log.description,
            "created_at": log.created_at,
            "user_name": user.name if user else "Unknown",
        }


@router.delete("/{task_id}/time-logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_time_log(
    task_id: int,
    log_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete a time log entry."""
    task = _get_task_or_404(db, task_id, current_user)

    if "-" in str(log_id):
        from app.models.timesheet import TimeEntry, Timesheet
        entry = db.query(TimeEntry).filter(TimeEntry.id == log_id, TimeEntry.task_id == task_id).first()
        if not entry:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time log not found")
            
        ts = db.query(Timesheet).filter(Timesheet.id == entry.timesheet_id).first()
        if ts and ts.user_id != current_user.id:
            _require_manage_task_resource(db, task, current_user)
            
        db.delete(entry)
        log_activity(db, "task_detail", "delete_time_log", current_user, {"task_id": task_id, "time_log_id": log_id})
        db.commit()
    else:
        log = db.query(TaskTimeLog).filter(TaskTimeLog.id == int(log_id), TaskTimeLog.task_id == task_id).first()
        if not log:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time log not found")
        if log.user_id != current_user.id:
            _require_manage_task_resource(db, task, current_user)

        log.is_deleted = 1
        log.deleted_at = datetime.utcnow()
        log_activity(db, "task_detail", "delete_time_log", current_user, {"task_id": task_id, "time_log_id": log_id})
        db.commit()
