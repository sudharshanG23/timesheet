ALTER TABLE project_users
ADD COLUMN IF NOT EXISTS reporting_to BIGINT REFERENCES users(id);

CREATE INDEX IF NOT EXISTS ix_project_users_reporting_to
ON project_users (reporting_to);

ALTER TABLE project_invites
ADD COLUMN IF NOT EXISTS reporting_to BIGINT REFERENCES users(id);

CREATE INDEX IF NOT EXISTS ix_project_invites_reporting_to
ON project_invites (reporting_to);
