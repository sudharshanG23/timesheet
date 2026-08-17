"""Help category CRUD router.

See help_articles.py for the intentional-design note explaining why the
Help Center is a global (non-org-scoped) platform knowledge base.
"""
from datetime import datetime
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import HelpCategory, HelpArticle, User
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    get_record_or_404,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import (
    PaginatedResponse,
    HelpCategoryCreate,
    HelpCategoryResponse,
    HelpCategoryUpdate,
)
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import active_query

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "category"


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    return value[:_MAX_SLUG].strip("-")


def _generate_unique_slug(db: Session, title: str, exclude_id: int | None = None) -> str:
    base = _slugify(title) or _SLUG_FALLBACK
    candidate = base
    suffix = 1
    while True:
        q = db.query(HelpCategory).filter(
            HelpCategory.slug == candidate,
            HelpCategory.is_deleted == 0,
        )
        if exclude_id is not None:
            q = q.filter(HelpCategory.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def recursive_soft_delete_category(db: Session, category: HelpCategory):
    """Soft delete all articles and subcategories recursively under this category."""
    # Soft delete all child articles
    for article in category.articles:
        if article.is_deleted == 0:
            article.is_deleted = 1
            article.deleted_at = datetime.utcnow()
    # Recursively soft delete child subcategories
    for subcat in category.subcategories:
        if subcat.is_deleted == 0:
            recursive_soft_delete_category(db, subcat)
    # Soft delete this category
    category.is_deleted = 1
    category.deleted_at = datetime.utcnow()


def build_category_tree(categories, parent_id=None):
    """Construct a nested category tree with published articles and subcategories."""
    nodes = []
    for cat in categories:
        if cat.parent_id == parent_id:
            # Gather and sort articles within this category
            articles = [
                {
                    "id": art.id,
                    "title": art.title,
                    "slug": art.slug,
                    "content": art.content,
                    "sort_order": art.sort_order,
                    "is_published": art.is_published,
                    "created_at": art.created_at,
                    "updated_at": art.updated_at,
                }
                for art in cat.articles
                if art.is_deleted == 0 and art.is_published == 1
            ]
            articles.sort(key=lambda a: (a["sort_order"], a["title"]))

            # Recursively gather subcategories
            children = build_category_tree(categories, cat.id)

            nodes.append({
                "id": cat.id,
                "title": cat.title,
                "slug": cat.slug,
                "parent_id": cat.parent_id,
                "sort_order": cat.sort_order,
                "is_active": cat.is_active,
                "status": cat.status,
                "created_at": cat.created_at,
                "updated_at": cat.updated_at,
                "articles": articles,
                "subcategories": children,
            })
    # Sort categories by sort_order, then by title
    nodes.sort(key=lambda c: (c["sort_order"], c["title"]))
    return nodes


_CAT_SORT_FIELDS = {
    "title": HelpCategory.title,
    "sort_order": HelpCategory.sort_order,
    "created_at": HelpCategory.created_at,
    "id": HelpCategory.id,
}


@router.get("/tree")
def get_help_tree(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Return the nested tree of active categories and published articles for end users."""
    # Fetch all active, non-deleted categories
    categories = active_query(db, HelpCategory).filter(HelpCategory.is_active == 1).all()
    return build_category_tree(categories, parent_id=None)


@router.get("", response_model=PaginatedResponse[HelpCategoryResponse])
def list_help_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("sort_order"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    parent_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_category.view"),
):
    """List help categories for administration CRUD screens."""
    q = active_query(db, HelpCategory)
    if search:
        q = q.filter(HelpCategory.title.ilike(f"%{search}%"))
    if parent_id is not None:
        q = q.filter(HelpCategory.parent_id == parent_id)
    q = apply_sort(q, sort_by, sort_order, _CAT_SORT_FIELDS)
    return paginate_query(q, page, page_size)


@router.get("/{category_id}", response_model=HelpCategoryResponse)
def get_help_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_category.view"),
):
    """Retrieve details for a single category."""
    return get_record_or_404(db, HelpCategory, category_id, org_scoped=False)


@router.post("", response_model=HelpCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_help_category(
    payload: HelpCategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_category.create"),
):
    """Create a new help category."""
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.title)
    
    # Validate parent if provided
    if payload.parent_id is not None:
        get_record_or_404(db, HelpCategory, payload.parent_id, org_scoped=False)
        
    category = HelpCategory(**values)
    set_create_timestamps(category)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/{category_id}", response_model=HelpCategoryResponse)
def update_help_category(
    category_id: int,
    payload: HelpCategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_category.edit"),
):
    """Update an existing help category."""
    category = get_record_or_404(db, HelpCategory, category_id, org_scoped=False)
    updates = payload.model_dump(exclude_unset=True)
    
    # Prevent cyclic parenting
    if payload.parent_id is not None:
        if payload.parent_id == category_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A category cannot be its own parent."
            )
        get_record_or_404(db, HelpCategory, payload.parent_id, org_scoped=False)
        
    if payload.title is not None and payload.title != category.title:
        updates["slug"] = _generate_unique_slug(db, payload.title, exclude_id=category_id)
        
    apply_model_updates(category, updates)
    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_help_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_category.delete"),
):
    """Soft delete a category, cascading to all subcategories and child articles."""
    category = get_record_or_404(db, HelpCategory, category_id, org_scoped=False)
    recursive_soft_delete_category(db, category)
    db.commit()
