"""Expense category CRUD endpoints used by masters and expense forms."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ExpenseCategory, User
from app.routers._common import current_org_id
from app.schemas import ExpenseCategoryCreate, ExpenseCategoryResponse, ExpenseCategoryUpdate
from app.services.permission_service import require_permission
from app.utils.soft_delete import soft_delete

router = APIRouter()


def _normalize_name(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def _slug_code(value: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]+", "-", (value or "").strip().upper()).strip("-")
    return cleaned[:20] or "CATEGORY"


def _ensure_unique_name(db: Session, name: str, *, exclude_id: str | None = None) -> None:
    query = db.query(ExpenseCategory).filter(
        ExpenseCategory.organization_id == current_org_id(),
        ExpenseCategory.is_deleted == 0,
        func.lower(func.trim(ExpenseCategory.name)) == _normalize_name(name),
    )
    if exclude_id is not None:
        query = query.filter(ExpenseCategory.id != exclude_id)
    if query.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Expense category name already exists")


def _generate_unique_code(db: Session, source: str, *, exclude_id: str | None = None) -> str:
    base = _slug_code(source)
    candidate = base
    suffix = 2
    while True:
        query = db.query(ExpenseCategory).filter(
            ExpenseCategory.organization_id == current_org_id(),
            ExpenseCategory.is_deleted == 0,
            func.upper(func.trim(ExpenseCategory.code)) == candidate,
        )
        if exclude_id is not None:
            query = query.filter(ExpenseCategory.id != exclude_id)
        if not query.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base[: max(1, 20 - len(suffix_text))]}{suffix_text}"
        suffix += 1


def _get_or_404(db: Session, category_id: str) -> ExpenseCategory:
    category = db.query(ExpenseCategory).filter(
        ExpenseCategory.id == category_id,
        ExpenseCategory.organization_id == current_org_id(),
        ExpenseCategory.is_deleted == 0,
    ).first()
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense category not found")
    return category


@router.get("", response_model=list[ExpenseCategoryResponse])
def list_expense_categories(
    active_only: bool = Query(True),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.view"),
):
    query = db.query(ExpenseCategory).filter(
        ExpenseCategory.organization_id == current_org_id(),
        ExpenseCategory.is_deleted == 0,
    )
    if active_only:
        query = query.filter(ExpenseCategory.is_active == True)  # noqa: E712
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            ExpenseCategory.name.ilike(like) | ExpenseCategory.code.ilike(like)
        )
    return query.order_by(func.lower(ExpenseCategory.name).asc(), ExpenseCategory.created_at.asc()).all()


@router.post("", response_model=ExpenseCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_expense_category(
    payload: ExpenseCategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    _ensure_unique_name(db, payload.name)
    category = ExpenseCategory(
        organization_id=current_org_id(),
        name=payload.name.strip(),
        code=_generate_unique_code(db, payload.code or payload.name),
        description=(payload.description or "").strip() or None,
        icon=(payload.icon or "").strip() or None,
        color=(payload.color or "").strip() or None,
        requires_receipt=payload.requires_receipt,
        is_active=payload.is_active,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/{category_id}", response_model=ExpenseCategoryResponse)
def update_expense_category(
    category_id: str,
    payload: ExpenseCategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    category = _get_or_404(db, category_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
        _ensure_unique_name(db, updates["name"], exclude_id=category_id)
    if "code" in updates:
        source = updates["code"] or updates.get("name") or category.name
        updates["code"] = _generate_unique_code(db, source, exclude_id=category_id)
    elif "name" in updates:
        updates["code"] = _generate_unique_code(db, updates["name"], exclude_id=category_id)
    if "description" in updates and updates["description"] is not None:
        updates["description"] = updates["description"].strip() or None
    if "icon" in updates and updates["icon"] is not None:
        updates["icon"] = updates["icon"].strip() or None
    if "color" in updates and updates["color"] is not None:
        updates["color"] = updates["color"].strip() or None

    for key, value in updates.items():
        setattr(category, key, value)

    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense_category(
    category_id: str,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    category = _get_or_404(db, category_id)
    soft_delete(db, category)
