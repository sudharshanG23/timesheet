import re

with open('app/routers/departments.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Replace the specific or_ filter
old_filter = '''        q = q.filter(
            or_(
                Department.name.ilike(f"%{search}%"),
                CategoryAlias.name.ilike(f"%{search}%"),
                ManagerAlias.name.ilike(f"%{search}%"),
                CreatorAlias.name.ilike(f"%{search}%"),
                UpdaterAlias.name.ilike(f"%{search}%"),
            )
        )'''

new_filter = '''        q = q.filter(
            or_(
                Department.name.ilike(f"%{search}%"),
                CategoryAlias.name.ilike(f"%{search}%"),
                ManagerAlias.name.ilike(f"%{search}%"),
            )
        )'''

if old_filter in text:
    text = text.replace(old_filter, new_filter)
    with open('app/routers/departments.py', 'w', encoding='utf-8') as f:
        f.write(text)
    print('Updated backend search')
else:
    print('Could not find search block in backend')
