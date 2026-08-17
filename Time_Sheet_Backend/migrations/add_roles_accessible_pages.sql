ALTER TABLE roles
ADD COLUMN IF NOT EXISTS accessible_pages VARCHAR(1000) DEFAULT '[]';

UPDATE roles
SET accessible_pages = '[]'
WHERE accessible_pages IS NULL;
