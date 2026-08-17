-- Migration: Add slug columns to organizations, users, clients, projects
-- Run this once against your PostgreSQL database before deploying the updated backend.

-- 1. Add slug columns (idempotent via IF NOT EXISTS)
ALTER TABLE organizations ADD COLUMN IF NOT EXISTS slug VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE users        ADD COLUMN IF NOT EXISTS slug VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE clients      ADD COLUMN IF NOT EXISTS slug VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE projects     ADD COLUMN IF NOT EXISTS slug VARCHAR(150) NOT NULL DEFAULT '';

-- 2. Back-fill slugs for existing rows (uses the same normalization logic as the router)
UPDATE organizations SET slug = lower(regexp_replace(trim(name), '\s+', '-', 'g'))
  WHERE slug = '';
UPDATE users        SET slug = lower(regexp_replace(trim(name), '\s+', '-', 'g'))
  WHERE slug = '';
UPDATE clients      SET slug = lower(regexp_replace(trim(name), '\s+', '-', 'g'))
  WHERE slug = '';
UPDATE projects     SET slug = lower(regexp_replace(trim(name), '\s+', '-', 'g'))
  WHERE slug = '';

-- 3. Create unique partial indexes (only on active/non-deleted rows)
CREATE UNIQUE INDEX IF NOT EXISTS uq_organizations_slug_active
  ON organizations (slug) WHERE is_deleted = 0;

CREATE UNIQUE INDEX IF NOT EXISTS uq_users_org_slug_active
  ON users (organization_id, slug) WHERE is_deleted = 0;

CREATE UNIQUE INDEX IF NOT EXISTS uq_clients_org_slug_active
  ON clients (organization_id, slug) WHERE is_deleted = 0;

CREATE UNIQUE INDEX IF NOT EXISTS uq_projects_org_slug_active
  ON projects (organization_id, slug) WHERE is_deleted = 0;
