import os
import re

models_dir = 'app/models'
routers_dir = 'app/routers'
schemas_file = 'app/schemas/__init__.py'

# 1. Cleanup models
for file in os.listdir(models_dir):
    if file.endswith('.py') and file != '__init__.py':
        path = os.path.join(models_dir, file)
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
        
        # Remove deleted_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        text = re.sub(r'^\s*deleted_by\s*=\s*Column.*?\n', '', text, flags=re.MULTILINE)
        
        # Remove deleter = relationship("User", foreign_keys=[deleted_by])
        text = re.sub(r'^\s*deleter\s*=\s*relationship\(.*?foreign_keys=\[deleted_by\].*?\n', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*deleter\s*=\s*relationship\(.*?foreign_keys=\"\[.*?\.deleted_by\]\".*?\n', '', text, flags=re.MULTILINE)

        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

# 2. Cleanup schemas
with open(schemas_file, 'r', encoding='utf-8') as f:
    text = f.read()
text = re.sub(r'^\s*deleted_by:\s*Optional\[int\]\s*=\s*None\n', '', text, flags=re.MULTILINE)
text = re.sub(r'^\s*deleted_by_name:\s*Optional\[str\]\s*=\s*None\n', '', text, flags=re.MULTILINE)
with open(schemas_file, 'w', encoding='utf-8') as f:
    f.write(text)

# 3. Cleanup routers
for file in os.listdir(routers_dir):
    if file.endswith('.py') and file != '__init__.py':
        path = os.path.join(routers_dir, file)
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
        
        # We need to remove the OuterJoin for deleted_by and the deleted_by_name assignment.
        # But this is complex. Let's do a few passes.
        text = re.sub(r'deleter_alias\s*=\s*aliased\(User\)\n?', '', text)
        text = re.sub(r'DeleterAlias\s*=\s*aliased\(User\)\n?', '', text)
        
        text = re.sub(r',\s*DeleterAlias\.name\.label\("deleted_by_name"\)', '', text)
        text = re.sub(r',\s*deleter_alias\.name\.label\("deleted_by_name"\)', '', text)
        
        # Remove the outerjoin lines. They might span multiple lines.
        text = re.sub(r'\.outerjoin\(\s*DeleterAlias,\s*.*?\.deleted_by\s*==\s*DeleterAlias\.id\s*\)', '', text, flags=re.DOTALL)
        text = re.sub(r'\.outerjoin\(\s*deleter_alias,\s*.*?\.deleted_by\s*==\s*deleter_alias\.id\s*\)', '', text, flags=re.DOTALL)

        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

print("Backend cleanup done")
