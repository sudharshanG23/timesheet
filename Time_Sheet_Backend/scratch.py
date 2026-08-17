with open('app/routers/departments.py', 'r', encoding='utf-8') as f:
    text = f.read()

bad_joins = '''        q = q.outerjoin(DepartmentCategory, Department.category_id == DepartmentCategory.id)\\
             .outerjoin(User, Department.manager_id == User.id)\\
             .outerjoin(User.creator.property.mapper.class_, Department.created_by == User.creator.property.mapper.class_.id, aliased=True)
'''
text = text.replace(bad_joins, '')

bad_delete = '''    department.deleted_by = current_user.id
    soft_delete(db, department)'''

good_delete = '''    department.deleted_by = current_user.id
    soft_delete(db, department)
    log_activity(db, "Department", "deleted", current_user, {
        "department_id": department.id,
        "department_name": department.name,
        "slug": department.slug,
    })
    db.commit()'''

text = text.replace(bad_delete, good_delete)

with open('app/routers/departments.py', 'w', encoding='utf-8') as f:
    f.write(text)
