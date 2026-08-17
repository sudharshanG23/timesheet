import re

with open('app/schema_repairs.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Replace column addition
old_repairs = '''                "created_by": "INTEGER REFERENCES users(id)",
                "updated_by": "INTEGER REFERENCES users(id)",
                "deleted_by": "INTEGER REFERENCES users(id)"
            }'''
new_repairs = '''                "created_by": "INTEGER REFERENCES users(id)",
                "updated_by": "INTEGER REFERENCES users(id)"
            }'''
text = text.replace(old_repairs, new_repairs)

with open('app/schema_repairs.py', 'w', encoding='utf-8') as f:
    f.write(text)

print('Updated schema_repairs.py')
