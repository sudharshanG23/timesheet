from sqlalchemy import create_engine, text
from app.core.config import settings

engine = create_engine(settings.SQLALCHEMY_DATABASE_URI)

tables = [
    'department_categories',
    'clients',
    'project_types',
    'roles',
    'task_statuses',
    'users',
    'projects'
]

with engine.connect() as conn:
    for t in tables:
        try:
            conn.execute(text(f'ALTER TABLE {t} DROP COLUMN IF EXISTS deleted_by;'))
            print(f'Dropped deleted_by from {t}')
        except Exception as e:
            print(f'Failed for {t}: {e}')
    conn.commit()
