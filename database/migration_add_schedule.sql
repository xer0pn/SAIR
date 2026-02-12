-- Migration: Add schedule column to signals table
-- Run this if your 'signals' table already exists and needs the new schedule column.

-- For SQLite (Local):
ALTER TABLE signals ADD COLUMN schedule TEXT DEFAULT '[]';

-- For PostgreSQL (Supabase):
-- ALTER TABLE signals ADD COLUMN schedule JSONB DEFAULT '[]';
