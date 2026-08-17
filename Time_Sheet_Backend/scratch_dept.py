import re

with open('app/routers/departments.py', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. _dept_query joinedload
text = text.replace('        joinedload(Department.deleter),\n', '')

# 2. list_departments outerjoin setup
old_join_setup = '''        CategoryAlias = aliased(DepartmentCategory)
        ManagerAlias = aliased(User)
        CreatorAlias = aliased(User)
        UpdaterAlias = aliased(User)
        DeleterAlias = aliased(User)

        q = q.outerjoin(CategoryAlias, Department.category_id == CategoryAlias.id)\\
             .outerjoin(ManagerAlias, Department.manager_id == ManagerAlias.id)\\
             .outerjoin(CreatorAlias, Department.created_by == CreatorAlias.id)\\
             .outerjoin(UpdaterAlias, Department.updated_by == UpdaterAlias.id)\\
             .outerjoin(DeleterAlias, Department.deleted_by == DeleterAlias.id)

        q = q.filter(
            or_(
                Department.name.ilike(f"%{search}%"),
                CategoryAlias.name.ilike(f"%{search}%"),
                ManagerAlias.name.ilike(f"%{search}%"),
                CreatorAlias.name.ilike(f"%{search}%"),
                UpdaterAlias.name.ilike(f"%{search}%"),
                DeleterAlias.name.ilike(f"%{search}%"),
            )
        )'''

new_join_setup = '''        CategoryAlias = aliased(DepartmentCategory)
        ManagerAlias = aliased(User)
        CreatorAlias = aliased(User)
        UpdaterAlias = aliased(User)

        q = q.outerjoin(CategoryAlias, Department.category_id == CategoryAlias.id)\\
             .outerjoin(ManagerAlias, Department.manager_id == ManagerAlias.id)\\
             .outerjoin(CreatorAlias, Department.created_by == CreatorAlias.id)\\
             .outerjoin(UpdaterAlias, Department.updated_by == UpdaterAlias.id)

        q = q.filter(
            or_(
                Department.name.ilike(f"%{search}%"),
                CategoryAlias.name.ilike(f"%{search}%"),
                ManagerAlias.name.ilike(f"%{search}%"),
                CreatorAlias.name.ilike(f"%{search}%"),
                UpdaterAlias.name.ilike(f"%{search}%"),
            )
        )'''
text = text.replace(old_join_setup, new_join_setup)

# 3. delete_department assignment
text = text.replace('    department.deleted_by = current_user.id\n', '')

with open('app/routers/departments.py', 'w', encoding='utf-8') as f:
    f.write(text)

print('Updated departments.py')
