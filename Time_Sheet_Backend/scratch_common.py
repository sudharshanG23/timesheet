import re

with open('app/routers/_common.py', 'r', encoding='utf-8') as f:
    text = f.read()

text = text.replace('        deleted_by_name=dept.deleter.name if dept.deleter else None,\n', '')

with open('app/routers/_common.py', 'w', encoding='utf-8') as f:
    f.write(text)

print('Updated _common.py')
