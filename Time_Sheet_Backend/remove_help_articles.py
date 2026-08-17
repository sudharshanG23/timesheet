import json
from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    # Soft delete help_articles from role_page_access
    db.execute(text("UPDATE role_page_access SET is_deleted = 1 WHERE role_id = 2 AND page_key = 'help_articles'"))

    # Update roles table accessible_pages
    pages = ['home', 'manager_dashboards', 'projects', 'project', 'tasks', 'activity_logs', 'timesheets', 'reports', 'help', 'support']
    db.execute(text('UPDATE roles SET accessible_pages = :pages WHERE id = 2'), {'pages': json.dumps(pages)})
    db.commit()
    print("Database updated!")
finally:
    db.close()
