from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.routers.projects import list_projects
from app.models import User
from app.utils.current_org import set_current_organization_id

db = SessionLocal()
admin = db.query(User).filter(User.email == "admin@lightidea.com").first()
set_current_organization_id(1)

try:
    print("Testing list_projects without search:")
    res = list_projects(
        client_id=None,
        project_type_id=None,
        department_id=None,
        status=None,
        search=None,
        page=1,
        page_size=10,
        sort_by="name",
        sort_order="asc",
        db=db,
        current_user=admin
    )
    print("SUCCESS (no search):", len(res.get("items", [])))
    
    print("Testing list_projects with search='test':")
    res_search = list_projects(
        client_id=None,
        project_type_id=None,
        department_id=None,
        status=None,
        search="test",
        page=1,
        page_size=10,
        sort_by="name",
        sort_order="asc",
        db=db,
        current_user=admin
    )
    print("SUCCESS (with search):", len(res_search.get("items", [])))
except Exception as e:
    import traceback
    print("ERROR:")
    traceback.print_exc()
finally:
    db.close()
