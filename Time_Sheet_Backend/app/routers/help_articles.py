"""Help article CRUD router.

INTENTIONAL DESIGN — Help Center Global Scope
----------------------------------------------
Help articles and categories are intentionally NOT scoped per organization.
The Help Center is a **platform-wide knowledge base** managed by system admins
and shared equally across all organizations. This allows a single authoritative
set of documentation for the product.

Implications:
  - All authenticated users can READ articles (published ones via end-user endpoints,
    all articles via admin endpoints).
  - Only users with admin privileges can CREATE / UPDATE / DELETE articles.
  - `org_scoped=False` is used throughout; this is correct and expected.
  - If per-org Help content is required in the future, add an `organization_id`
    nullable column and filter conditionally (NULL = global, non-NULL = org-specific).
"""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File
from sqlalchemy import func, text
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
    HelpArticleCreate,
    HelpArticleResponse,
    HelpArticleUpdate,
)
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import active_query, soft_delete
from app.services.file_upload import save_help_article_file

router = APIRouter()
_MAX_SLUG = 255
_SLUG_FALLBACK = "article"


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
        q = db.query(HelpArticle).filter(HelpArticle.slug == candidate)
        if exclude_id is not None:
            q = q.filter(HelpArticle.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def make_snippet(content: str, search: str, max_len: int = 160) -> str:
    """Generate a clean, highlighted text snippet centered on search keywords."""
    content_clean = content or ""
    if not search:
        return content_clean[:max_len] + "..." if len(content_clean) > max_len else content_clean
    
    search_lower = search.lower().strip()
    content_lower = content_clean.lower()
    
    # Try finding whole search string first
    idx = content_lower.find(search_lower)
    if idx == -1:
        # Fallback to the first word in the query
        words = search_lower.split()
        if words:
            idx = content_lower.find(words[0])
            
    if idx == -1:
        return content_clean[:max_len] + "..." if len(content_clean) > max_len else content_clean
        
    start = max(0, idx - 40)
    end = min(len(content_clean), start + max_len)
    
    snippet = content_clean[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(content_clean):
        snippet = snippet + "..."
    return snippet


_ART_SORT_FIELDS = {
    "title": HelpArticle.title,
    "sort_order": HelpArticle.sort_order,
    "created_at": HelpArticle.created_at,
    "updated_at": HelpArticle.updated_at,
    "id": HelpArticle.id,
}


@router.get("/search")
def search_help_articles(
    q: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ranked full-text search against help article title and content for end users."""
    # Base query for published articles in active categories
    query = (
        db.query(HelpArticle)
        .join(HelpCategory, HelpCategory.id == HelpArticle.category_id)
        .filter(HelpArticle.is_deleted == 0)
        .filter(HelpArticle.is_published == 1)
        .filter(HelpCategory.is_deleted == 0)
        .filter(HelpCategory.is_active == 1)
    )

    search_term = q.strip()
    if db.bind.dialect.name == "postgresql":
        # Dynamic PostgreSQL FTS and relevance ranking
        tsquery = func.plainto_tsquery("english", search_term)
        fts_vector = func.to_tsvector(
            "english",
            func.coalesce(HelpArticle.title, "") + " " + func.coalesce(HelpArticle.content, ""),
        )
        # Apply full-text match filter
        query = query.filter(fts_vector.op("@@")(tsquery))
        
        # Calculate relevance score using ts_rank
        relevance_score = func.ts_rank(fts_vector, tsquery).label("relevance")
        query = query.add_columns(relevance_score)
        query = query.order_by(relevance_score.desc())
        
        results = query.all()
        # Handle SQLAlchemy tuple vs raw model extraction
        serialized = []
        for row in results:
            article = row[0] if isinstance(row, tuple) else row
            serialized.append({
                "id": article.id,
                "title": article.title,
                "slug": article.slug,
                "category_id": article.category_id,
                "category_name": article.category.title if article.category else None,
                "snippet": make_snippet(article.content, search_term),
                "sort_order": article.sort_order,
                "updated_at": article.updated_at,
            })
        return serialized
    else:
        # Graceful SQLite fallback for local developer machines/unit testing
        query = query.filter(
            HelpArticle.title.ilike(f"%{search_term}%") | HelpArticle.content.ilike(f"%{search_term}%")
        )
        results = query.all()
        serialized = [
            {
                "id": article.id,
                "title": article.title,
                "slug": article.slug,
                "category_id": article.category_id,
                "category_name": article.category.title if article.category else None,
                "snippet": make_snippet(article.content, search_term),
                "sort_order": article.sort_order,
                "updated_at": article.updated_at,
            }
            for article in results
        ]
        return serialized


@router.get("", response_model=PaginatedResponse[HelpArticleResponse])
def list_help_articles(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("sort_order"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    category_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.view"),
):
    """List help articles for administration CRUD screens."""
    q = active_query(db, HelpArticle)
    if search:
        q = q.filter(
            HelpArticle.title.ilike(f"%{search}%") | HelpArticle.content.ilike(f"%{search}%")
        )
    if category_id is not None:
        q = q.filter(HelpArticle.category_id == category_id)
    q = apply_sort(q, sort_by, sort_order, _ART_SORT_FIELDS)
    return paginate_query(q, page, page_size)


@router.get("/slug/{slug}", response_model=HelpArticleResponse)
def get_help_article_by_slug(
    slug: str,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.view"),
):
    """Retrieve a single help article by its URL-friendly slug."""
    article = active_query(db, HelpArticle).filter(HelpArticle.slug == slug).first()
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Help article not found"
    )
    return article


@router.get("/{article_id}", response_model=HelpArticleResponse)
def get_help_article(
    article_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.view"),
):
    """Retrieve details for a single article."""
    return get_record_or_404(db, HelpArticle, article_id, org_scoped=False)


@router.post("", response_model=HelpArticleResponse, status_code=status.HTTP_201_CREATED)
def create_help_article(
    payload: HelpArticleCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.create"),
):
    """Create a new help article."""
    # Verify parent category exists
    get_record_or_404(db, HelpCategory, payload.category_id, org_scoped=False)
    
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.title)
    
    article = HelpArticle(**values)
    set_create_timestamps(article)
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


@router.put("/{article_id}", response_model=HelpArticleResponse)
def update_help_article(
    article_id: int,
    payload: HelpArticleUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.edit"),
):
    """Update an existing help article."""
    article = get_record_or_404(db, HelpArticle, article_id, org_scoped=False)
    updates = payload.model_dump(exclude_unset=True)
    
    if payload.category_id is not None:
        get_record_or_404(db, HelpCategory, payload.category_id, org_scoped=False)
        
    if payload.title is not None and payload.title != article.title:
        updates["slug"] = _generate_unique_slug(db, payload.title, exclude_id=article_id)
        
    apply_model_updates(article, updates)
    db.commit()
    db.refresh(article)
    return article


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_help_article(
    article_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.delete"),
):
    """Soft delete a help article."""
    article = get_record_or_404(db, HelpArticle, article_id, org_scoped=False)
    soft_delete(db, article)


@router.post("/upload-attachment", status_code=status.HTTP_201_CREATED)
async def upload_help_article_attachment(
    file: UploadFile = File(...),
    article_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = require_permission("help_article.edit"),
):
    """Upload a file attachment for help articles and store metadata in DB."""
    import mimetypes
    from app.models.help import HelpArticleAttachment
    from app.routers._common import set_create_timestamps

    try:
        file_path, stored_filename, file_size = await save_help_article_file(file)

        # Detect MIME type
        mime_type, _ = mimetypes.guess_type(file.filename or "")

        # Save metadata to DB
        attachment = HelpArticleAttachment(
            article_id=article_id,
            original_filename=file.filename or stored_filename,
            stored_filename=stored_filename,
            file_path=file_path,
            file_size=file_size,
            mime_type=mime_type,
        )
        set_create_timestamps(attachment)
        db.add(attachment)
        db.commit()
        db.refresh(attachment)

        return {
            "success": True,
            "id": attachment.id,
            "file_path": file_path,
            "filename": file.filename,
            "file_size": file_size,
            "mime_type": mime_type,
            "message": "File uploaded successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")
