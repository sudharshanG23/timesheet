import re, os

models_dir = r'G:\LightIDEA\backend\app\models'

# Tables with BIGINT PKs (old-style models using TimesheetBase)
old_bigint_tables = {'users', 'organizations', 'projects', 'tasks', 'departments', 
                     'milestones', 'clients', 'roles', 'project_types', 'department_categories'}

results = {}
for fname in sorted(os.listdir(models_dir)):
    if not fname.endswith('.py') or fname == '__init__.py':
        continue
    fpath = os.path.join(models_dir, fname)
    with open(fpath, encoding='utf-8') as f:
        content = f.read()
    # Find String(36) FKs pointing at old BIGINT tables
    matches = re.findall(r"Column\(String\(36\), ForeignKey\(\"([a-z_]+)\.id\"\)", content)
    bad = [t for t in matches if t in old_bigint_tables]
    if bad:
        results[fname] = list(set(bad))

for fname, tables in sorted(results.items()):
    print(f'{fname}: {tables}')
print(f'\nTotal affected files: {len(results)}')
