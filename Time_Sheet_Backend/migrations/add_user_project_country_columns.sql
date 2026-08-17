-- Migration: Add profile/country columns introduced by the June 2026 release.
-- Safe to run multiple times against PostgreSQL.

ALTER TABLE users
  ADD COLUMN IF NOT EXISTS middle_name VARCHAR(150),
  ADD COLUMN IF NOT EXISTS cost NUMERIC(10, 2),
  ADD COLUMN IF NOT EXISTS country_code VARCHAR(10);

ALTER TABLE projects
  ADD COLUMN IF NOT EXISTS country_code VARCHAR(10);

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name = 'clients'
      AND column_name = 'country'
  ) AND NOT EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name = 'clients'
      AND column_name = 'country_name'
  ) THEN
    ALTER TABLE clients RENAME COLUMN country TO country_name;
  ELSIF NOT EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name = 'clients'
      AND column_name = 'country_name'
  ) THEN
    ALTER TABLE clients ADD COLUMN country_name VARCHAR(100);
  END IF;
END $$;
