"""Seed script for Help Categories and Articles."""
import logging
from app.database import SessionLocal
from app.models.help import HelpCategory, HelpArticle

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def seed_help():
    db = SessionLocal()
    try:
        # 1. Create or get Category
        category_slug = "task-management"
        category = db.query(HelpCategory).filter_by(slug=category_slug).first()
        if not category:
            category = HelpCategory(
                title="Task Management",
                slug=category_slug,
                sort_order=1,
                is_active=1
            )
            db.add(category)
            db.flush()
            logger.info(f"Created HelpCategory: {category.title}")
        else:
            logger.info(f"HelpCategory already exists: {category.title}")

        # 2. Create or get Article
        article_slug = "create-task"
        article = db.query(HelpArticle).filter_by(slug=article_slug).first()
        
        content_text = """### 1. CREATE TASK
- Click on **Task Module** on the sidebar.
- Click the **+Add Task** button on the top right corner.

### 2. Fill In Task Details
- **Task Title**: Enter a descriptive name for your task.
- **Description**: Write detailed instructions or requirements using the integrated Rich Text Editor.
- **Attachments**: Drag and drop or click to upload files (PDFs, images, ZIPs up to 25MB)."""

        if not article:
            article = HelpArticle(
                title="CREATE TASK",
                slug=article_slug,
                category_id=category.id,
                content=content_text,
                sort_order=1,
                is_published=1
            )
            db.add(article)
            logger.info(f"Created HelpArticle: {article.title}")
        else:
            article.content = content_text
            article.is_published = 1
            logger.info(f"Updated existing HelpArticle: {article.title}")

        db.commit()
        logger.info("Help Center seeding completed successfully.")
    except Exception as e:
        db.rollback()
        logger.error(f"Seeding failed: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_help()
