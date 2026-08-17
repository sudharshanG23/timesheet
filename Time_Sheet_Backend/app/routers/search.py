"""Global Search API router - Full-text search across entities."""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from pydantic import BaseModel
from app.database import get_db
from app.models import User, Task, Project, Team
from app.utils import get_current_active_user
from app.utils.role_guards import apply_assigned_project_scope, is_organization_admin

router = APIRouter()


# Schemas
class SearchResult(BaseModel):
    id: str
    type: str  # task, project, user, team
    entity_type: Optional[str] = None
    title: str
    subtitle: Optional[str] = None
    description: Optional[str] = None
    url: str
    score: float = 1.0
    metadata: Optional[dict] = None
    highlight: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    total: int
    results: List[SearchResult]
    by_type: dict
    facets: dict = {}
    took_ms: int = 0


@router.get("", response_model=SearchResponse)
def global_search(
    q: str = Query(..., min_length=2, description="Search query"),
    types: Optional[str] = Query(None, description="Comma-separated types: task,project,user,team"),
    entity_types: Optional[str] = Query(None, alias="entity_types", description="Compat alias for types"),
    limit: int = Query(20, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Global search across all entities."""
    started_at = datetime.utcnow()
    search_term = f"%{q.lower()}%"
    results = []
    by_type = {"task": 0, "project": 0, "user": 0, "team": 0}
    
    requested_types = entity_types or types
    allowed_types = [item.strip() for item in requested_types.split(",")] if requested_types else ["task", "project", "user", "team"]
    
    # Search Tasks
    if "task" in allowed_types:
        from app.models.project import Project as ProjectModel
        from app.models.project_user import ProjectUser
        from sqlalchemy import exists, and_
        
        task_q = db.query(Task).join(ProjectModel, Task.project_id == ProjectModel.id).filter(
            ProjectModel.organization_id == current_user.organization_id,
            ProjectModel.is_deleted == 0,
            Task.is_deleted == 0,
        )
        
        task_q = apply_assigned_project_scope(task_q, ProjectModel, current_user)

        tasks = task_q.filter(
            or_(
                func.lower(Task.name).like(search_term),
                func.lower(Task.description).like(search_term)
            )
        ).limit(limit).all()
        
        for task in tasks:
            results.append(SearchResult(
                id=str(task.id),
                type="task",
                entity_type="task",
                title=task.name,
                subtitle=f"Priority: {task.priority}",
                description=task.description[:100] if task.description else None,
                highlight=task.description[:160] if task.description else task.name,
                url=f"/tasks?id={task.id}",
                metadata={"status_id": task.status_id, "priority": task.priority}
            ))
        by_type["task"] = len(tasks)
    
    # Search Projects
    if "project" in allowed_types:
        from app.models.project_user import ProjectUser
        from sqlalchemy import exists, and_
        
        proj_q = db.query(Project).filter(Project.organization_id == current_user.organization_id, Project.is_deleted == 0)
        proj_q = apply_assigned_project_scope(proj_q, Project, current_user)

        projects = proj_q.filter(
            or_(
                func.lower(Project.name).like(search_term),
                func.lower(Project.description).like(search_term),
                func.lower(Project.code).like(search_term)
            )
        ).limit(limit).all()
        
        for project in projects:
            results.append(SearchResult(
                id=str(project.id),
                type="project",
                entity_type="project",
                title=project.name,
                subtitle=f"Code: {project.code}" if project.code else None,
                description=project.description[:100] if project.description else None,
                highlight=project.description[:160] if project.description else project.name,
                url=f"/projects?id={project.id}",
                metadata={"status": project.status}
            ))
        by_type["project"] = len(projects)
    
    # Search Users
    if "user" in allowed_types:
        from app.models.project_user import ProjectUser
        from sqlalchemy import exists, and_
        
        user_q = db.query(User).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0)
        
        # Security check: Filter by shared project membership if not admin
        if not is_organization_admin(current_user):
            user_q = user_q.filter(
                exists().where(
                    and_(
                        ProjectUser.user_id == User.id,
                        ProjectUser.is_deleted == 0,
                        ProjectUser.project_id.in_(
                            db.query(ProjectUser.project_id).filter(
                                ProjectUser.user_id == current_user.id,
                                ProjectUser.is_deleted == 0
                            )
                        )
                    )
                )
            )

        users = user_q.filter(
            or_(
                func.lower(User.name).like(search_term),
                func.lower(User.email).like(search_term),
                func.lower(User.designation).like(search_term)
            ),
        ).limit(limit).all()
        
        for user in users:
            role_name = user.role.name if user.role else None
            results.append(SearchResult(
                id=str(user.id),
                type="user",
                entity_type="user",
                title=user.name,
                subtitle=user.designation or role_name,
                description=user.email,
                highlight=user.email,
                url=f"/employees?id={user.id}",
                metadata={"role": role_name}
            ))
        by_type["user"] = len(users)
    
    # Search Teams
    if "team" in allowed_types:
        teams = db.query(Team).filter(
            Team.organization_id == current_user.organization_id,
            Team.is_active == True,
            or_(
                func.lower(Team.name).like(search_term),
                func.lower(Team.description).like(search_term)
            )
        ).limit(limit).all()
        
        for team in teams:
            results.append(SearchResult(
                id=str(team.id),
                type="team",
                entity_type="team",
                title=team.name,
                description=team.description[:100] if team.description else None,
                highlight=team.description[:160] if team.description else team.name,
                url=f"/teams?id={team.id}",
                metadata={}
            ))
        by_type["team"] = len(teams)
    
    # Sort by relevance (exact matches first)
    def relevance_score(result: SearchResult) -> float:
        title_lower = result.title.lower()
        if title_lower == q.lower():
            return 3.0
        elif title_lower.startswith(q.lower()):
            return 2.0
        else:
            return 1.0
    
    for result in results:
        result.score = relevance_score(result)
    
    results.sort(key=lambda x: x.score, reverse=True)
    
    took_ms = int((datetime.utcnow() - started_at).total_seconds() * 1000)
    return SearchResponse(
        query=q,
        total=len(results),
        results=results[:limit],
        by_type=by_type,
        facets={"by_type": by_type},
        took_ms=took_ms,
    )


@router.get("/suggestions")
def get_search_suggestions(
    q: str = Query(..., min_length=1),
    limit: int = Query(5, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get search suggestions for autocomplete."""
    search_term = f"{q.lower()}%"
    suggestions = []
    
    # Security setup
    from app.models.project import Project as ProjectModel
    from app.models.project_user import ProjectUser
    from sqlalchemy import exists, and_
    is_admin = is_organization_admin(current_user)

    # Task names
    task_q = db.query(Task.name).join(ProjectModel, Task.project_id == ProjectModel.id).filter(
        ProjectModel.organization_id == current_user.organization_id,
        ProjectModel.is_deleted == 0,
        Task.is_deleted == 0,
    )
    if not is_admin:
        task_q = task_q.filter(
            or_(
                Task.assigned_to == current_user.id,
                exists().where(
                    and_(
                        ProjectUser.project_id == ProjectModel.id,
                        ProjectUser.user_id == current_user.id,
                        ProjectUser.is_deleted == 0
                    )
                )
            )
        )
    tasks = task_q.filter(func.lower(Task.name).like(search_term)).limit(limit).all()
    suggestions.extend([{"text": t.name, "type": "task"} for t in tasks])
    
    # Project names
    proj_q = db.query(Project.name).filter(Project.organization_id == current_user.organization_id, Project.is_deleted == 0)
    if not is_admin:
        proj_q = proj_q.filter(
            exists().where(
                    and_(
                        ProjectUser.project_id == Project.id,
                        ProjectUser.user_id == current_user.id,
                        ProjectUser.is_deleted == 0
                    )
                )
            )
    projects = proj_q.filter(func.lower(Project.name).like(search_term)).limit(limit).all()
    suggestions.extend([{"text": p.name, "type": "project"} for p in projects])
    
    # User names
    user_q = db.query(User.name).filter(User.organization_id == current_user.organization_id, User.is_deleted == 0)
    if not is_admin:
        user_q = user_q.filter(
            exists().where(
                and_(
                    ProjectUser.user_id == User.id,
                    ProjectUser.is_deleted == 0,
                    ProjectUser.project_id.in_(
                        db.query(ProjectUser.project_id).filter(
                            ProjectUser.user_id == current_user.id,
                            ProjectUser.is_deleted == 0
                        )
                    )
                )
            )
        )
    users = user_q.filter(
        func.lower(User.name).like(search_term),
    ).limit(limit).all()
    suggestions.extend([{"text": u.name, "type": "user"} for u in users])
    
    return {"suggestions": suggestions[:limit]}
