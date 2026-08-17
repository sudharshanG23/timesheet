from app.database import SessionLocal, engine
from app.schema_repairs import (
    CANONICAL_ROLE_DEFINITIONS,
    ensure_roles_accessible_pages_text
)
from sqlalchemy import text
import json

db = SessionLocal()
try:
    # Update Role Names
    db.execute(text("UPDATE roles SET name = 'Admin' WHERE slug IN ('system-admin', 'admin')"))
    db.execute(text("UPDATE roles SET name = 'Project Admin' WHERE slug IN ('project-manager', 'project-admin')"))

    # Update accessible_pages manually for these 3 roles just in case
    for slug, definition in CANONICAL_ROLE_DEFINITIONS.items():
        pages_json = json.dumps(definition["pages"])
        db.execute(
            text("UPDATE roles SET accessible_pages = :pages WHERE slug = :slug"),
            {"pages": pages_json, "slug": slug}
    )
    db.commit()
    print("Roles updated successfully!")

    # Run the schema repair to sync the role_page_access table too
    with engine.begin() as conn:
        for slug, definition in CANONICAL_ROLE_DEFINITIONS.items():
            role = conn.execute(text("SELECT id FROM roles WHERE slug = :slug"), {"slug": slug}).fetchone()
            if role:
                from app.schema_repairs import _seed_role_pages
                _seed_role_pages(conn, organization_id=1, role_id=role[0], pages=definition["pages"])
    print("Role page access synced successfully!")
finally:
    db.close()
