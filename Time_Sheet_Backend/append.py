import uuid
from sqlalchemy import text

def append_to_schema():
    with open(r'd:\Time_sheet\Time_Sheet_Backend\app\schema_repairs.py', 'a') as f:
        f.write('''

def ensure_default_leave_types(engine) -> bool:
    """Seed default leave types if they do not exist."""
    import uuid
    from sqlalchemy import text
    try:
        with engine.begin() as conn:
            result = conn.execute(text('SELECT COUNT(*) FROM leave_types')).scalar()
            if result == 0:
                conn.execute(text("""
                    INSERT INTO leave_types (id, organization_id, name, code, is_paid, is_active)
                    VALUES 
                    (:id1, 1, 'Casual Leave', 'CL', true, true),
                    (:id2, 1, 'Sick Leave', 'SL', true, true)
                """), {'id1': str(uuid.uuid4()), 'id2': str(uuid.uuid4())})
                return True
        return False
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("Failed to seed default leave types: %s", e)
        return False

def ensure_leave_tables(engine) -> bool:
    """Run table creation for leave models (already handled by create_all)."""
    return True
''')

if __name__ == '__main__':
    append_to_schema()
