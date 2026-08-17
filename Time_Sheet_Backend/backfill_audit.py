from sqlalchemy import create_engine, inspect, text

engine = create_engine("sqlite:///./timesheet.db")
insp = inspect(engine)
with engine.begin() as conn:
    for table in ["clients", "users", "projects"]:
        cols = {c["name"] for c in insp.get_columns(table)}
        print(table + ": created_by in cols=" + str("created_by" in cols))
        if "created_by" in cols:
            r = conn.execute(text("UPDATE " + table + " SET created_by = 1 WHERE created_by IS NULL"))
            print("  backfilled " + str(r.rowcount) + " created_by")
        if "updated_by" in cols:
            r = conn.execute(text("UPDATE " + table + " SET updated_by = 1 WHERE updated_by IS NULL"))
            print("  backfilled " + str(r.rowcount) + " updated_by")
print("Done")
