import json
from app.database import SessionLocal
from sqlalchemy import text
db = SessionLocal()
try:
    # Set user to not be org admin so they strictly test Project Admin role
    db.execute(text("UPDATE users SET is_admin = 0 WHERE email = 'sgunasekaran@lightidea.org'"))

    # Remove manager_dashboards and executive_dashboards from Project Admin (role 2)
    db.execute(text("UPDATE role_page_access SET is_deleted = 1 WHERE role_id = 2 AND page_key IN ('manager_dashboards', 'executive_dashboards')"))

    # Re-build accessible_pages for role 2 without those dashboards
    pages = ['home', 'project', 'projects', 'milestones', 'sprints', 'epics', 'tasks', 'reports', 'activity_logs', 'timesheets', 'help', 'support', 'extras']
    db.execute(text('UPDATE roles SET accessible_pages = :pages WHERE id = 2'), {'pages': json.dumps(pages)})

    db.commit()
    print("User and role updated!")
finally:
    db.close()
