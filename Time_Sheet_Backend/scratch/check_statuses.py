
from app.database import SessionLocal
from app.models import TaskStatusBoard

db = SessionLocal()
statuses = db.query(TaskStatusBoard).all()
for s in statuses:
    print(f"ID: {s.id}, Name: {s.name}, Slug: {s.slug}")
db.close()
