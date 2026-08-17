-- Migrate tasks.status from SMALLINT to VARCHAR(50)
-- Existing integer values (e.g. 1 from server_default) become 'todo'
ALTER TABLE tasks ALTER COLUMN status TYPE VARCHAR(50) USING 'todo';
ALTER TABLE tasks ALTER COLUMN status SET DEFAULT 'todo';
