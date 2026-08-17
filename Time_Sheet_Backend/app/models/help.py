"""Help models: HelpCategory and HelpArticle."""
from sqlalchemy import Column, ForeignKey, Index, Integer, String, Text, SmallInteger, text, DDL, event
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class HelpCategory(TimesheetBase, Base):
    __tablename__ = "help_categories"

    title = Column(String(150), nullable=False)
    # ``slug`` is uniqueness-checked only among non-soft-deleted rows so that
    # an admin can recreate a category with the same slug after deletion. The
    # legacy ``unique=True`` constraint on the column itself has been removed
    # in favour of a partial unique index (PG + SQLite); see ``__table_args__``.
    slug = Column(String(150), nullable=False, index=True)
    parent_id = Column(ID_COLUMN_TYPE, ForeignKey("help_categories.id"), nullable=True)
    sort_order = Column(Integer, nullable=False, server_default="0")
    is_active = Column(SmallInteger, nullable=False, server_default=text("1"))

    __table_args__ = (
        Index(
            "uq_help_categories_slug_active",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    # Relationships
    parent = relationship("HelpCategory", remote_side="HelpCategory.id", backref="subcategories")
    articles = relationship("HelpArticle", back_populates="category", cascade="all, delete-orphan")


class HelpArticle(TimesheetBase, Base):
    __tablename__ = "help_articles"

    title = Column(String(255), nullable=False)
    # See HelpCategory.slug — same partial-unique pattern.
    slug = Column(String(255), nullable=False, index=True)
    category_id = Column(ID_COLUMN_TYPE, ForeignKey("help_categories.id"), nullable=False)
    content = Column(Text, nullable=False)
    attachments = Column(Text, nullable=True)  # JSON array of file paths/URLs
    sort_order = Column(Integer, nullable=False, server_default="0")
    is_published = Column(SmallInteger, nullable=False, server_default=text("0"))

    __table_args__ = (
        Index(
            "uq_help_articles_slug_active",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    # Relationships
    category = relationship("HelpCategory", back_populates="articles")
    article_files = relationship("HelpArticleAttachment", back_populates="article", cascade="all, delete-orphan")


class HelpArticleAttachment(TimesheetBase, Base):
    """Stores uploaded file metadata for help articles."""
    __tablename__ = "help_article_attachments"

    article_id = Column(ID_COLUMN_TYPE, ForeignKey("help_articles.id"), nullable=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)   # URL path e.g. /uploads/help-articles/foo.pdf
    file_size = Column(Integer, nullable=True)         # bytes
    mime_type = Column(String(100), nullable=True)

    # Relationships
    article = relationship("HelpArticle", back_populates="article_files")


# Define the DDL for the PostgreSQL FTS index
idx_ddl = DDL(
    "CREATE INDEX idx_help_articles_fts ON help_articles USING gin (to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, '')))"
)

# Attach the DDL to the table's 'after_create' event, restricted to PostgreSQL
event.listen(
    HelpArticle.__table__,
    "after_create",
    idx_ddl.execute_if(dialect="postgresql"),
)
