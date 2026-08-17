-- Add attachments column to help_articles table
-- This column will store JSON array of file paths/URLs for article attachments

-- For PostgreSQL
ALTER TABLE help_articles ADD COLUMN IF NOT EXISTS attachments TEXT;

-- Add comment for documentation
COMMENT ON COLUMN help_articles.attachments IS 'JSON array of attachment file paths/URLs for the help article';

-- Create help_article_attachments table
CREATE TABLE IF NOT EXISTS help_article_attachments (
    id BIGSERIAL PRIMARY KEY,
    article_id BIGINT REFERENCES help_articles(id) ON DELETE CASCADE,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size INTEGER,
    mime_type VARCHAR(100),
    status SMALLINT DEFAULT 1,
    is_deleted SMALLINT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP
);

-- Add indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_help_article_attachments_article_id ON help_article_attachments(article_id);
CREATE INDEX IF NOT EXISTS idx_help_article_attachments_status ON help_article_attachments(status);
CREATE INDEX IF NOT EXISTS idx_help_article_attachments_is_deleted ON help_article_attachments(is_deleted);

-- Add comment for documentation
COMMENT ON TABLE help_article_attachments IS 'Stores file attachments for help articles with metadata';
