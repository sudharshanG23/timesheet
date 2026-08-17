"""Epic model — alias to project_structure.Epic.

The production DB 'epics' table is owned by project_structure.Epic (UUID PK).
ManagedEpic is kept as an alias so existing router imports don't need changes.
"""
from app.models.project_structure import Epic as ManagedEpic

__all__ = ["ManagedEpic"]
