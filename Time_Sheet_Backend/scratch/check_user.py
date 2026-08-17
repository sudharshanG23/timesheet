"""End-to-end verification of the fix."""
import sys
sys.path.insert(0, ".")

from sqlalchemy.orm import joinedload
from app.config import get_settings
from app.database import SessionLocal
from app.models.user import User
from app.routers._common import enrich_user
from app.routers.auth import _create_token_for_user
from app.utils.security import decode_access_token

db = SessionLocal()
try:
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.department), joinedload(User.organization))
        .filter(User.email == "agusain@lightidea.org")
        .first()
    )
    if user:
        print(f"=== User: {user.first_name} {user.last_name} ===")
        print(f"DB user.is_admin = {user.is_admin}")
        print(f"DB role = {user.role.name} (slug={user.role.slug}, is_admin_role={user.role.is_admin_role})")
        print()
        
        # What /me API returns
        enriched = enrich_user(user)
        print(f"API /me is_admin = {enriched['is_admin']}")
        print(f"API /me role_name = {enriched['role_name']}")
        print(f"API /me role_slug = {enriched['role_slug']}")
        print()
        
        # What JWT will contain after re-login
        token = _create_token_for_user(user)
        payload = decode_access_token(token)
        print(f"JWT is_admin = {payload.get('is_admin')}")
        print(f"JWT role = {payload.get('role')}")
        print(f"JWT role_slug = {payload.get('role_slug')}")
        print()
        
        # Expected sidebar behavior
        is_admin_val = enriched['is_admin']
        role_slug = enriched['role_slug']
        if is_admin_val == 1:
            print("Sidebar: Organization Admin (FULL ACCESS)")
        elif role_slug == "project-admin":
            print("Sidebar: Project Admin (Dashboard, Project, Tasks, Report, Extras[limited], Help Center, Settings)")
        else:
            print(f"Sidebar: role_slug={role_slug}")
finally:
    db.close()
