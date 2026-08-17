from app.database import SessionLocal
from app.models import Project, Milestone, Sprint, Epic, Task

db = SessionLocal()
try:
    print("PROJECTS:")
    projects = db.query(Project).filter(Project.is_deleted == 0).all()
    for p in projects:
        print(f"ID={p.id}, Name={p.name}")
        
        print("  MILESTONES:")
        milestones = db.query(Milestone).filter(Milestone.project_id == p.id, Milestone.is_deleted == 0).all()
        for m in milestones:
            print(f"    Milestone ID={m.id}, Name={m.name}")
            
        print("  SPRINTS:")
        sprints = db.query(Sprint).filter(Sprint.project_id == p.id, Sprint.is_deleted == 0).all()
        for s in sprints:
            print(f"    Sprint ID={s.id}, Name={s.name}, Milestone ID={s.milestone_id}")
            
        print("  EPICS:")
        epics = db.query(Epic).filter(Epic.project_id == p.id, Epic.is_deleted == 0).all()
        for e in epics:
            print(f"    Epic ID={e.id}, Name={e.name}")
            
        print("  TASKS:")
        tasks = db.query(Task).filter(Task.project_id == p.id, Task.is_deleted == 0).all()
        for t in tasks:
            print(f"    Task ID={t.id}, Name={t.name[:40]}, Milestone={t.milestone_id}, Sprint={t.sprint_id}, Epic={t.epic_id}")
            
except Exception as e:
    print("Error:", e)
finally:
    db.close()
