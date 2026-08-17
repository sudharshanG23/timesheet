ALTER TABLE permissions ADD COLUMN IF NOT EXISTS name VARCHAR(150);
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS display_name VARCHAR(200);
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS resource_type VARCHAR(100);
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS action VARCHAR(100);
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS category VARCHAR(100);

UPDATE permissions
SET name = COALESCE(NULLIF(name, ''), key),
    display_name = COALESCE(NULLIF(display_name, ''), COALESCE(NULLIF(name, ''), key));
