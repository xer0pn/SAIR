-- ============================================
-- SAIR Project - Complete Supabase Migration
-- ============================================
-- Run this SQL in Supabase SQL Editor (https://app.supabase.com)
-- Project: Smart Accident Identification and Response System
-- 
-- This is the COMPLETE migration - just copy and paste the entire file.
-- ============================================


-- ============================================
-- 0. AUTO-UPDATE TIMESTAMP FUNCTION
-- Used by all tables for updated_at
-- ============================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';


-- ============================================
-- 1. CAMERAS TABLE
-- Camera configurations for the system
-- ============================================

CREATE TABLE IF NOT EXISTS cameras (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT DEFAULT 'offline' CHECK (status IN ('online', 'offline', 'active', 'inactive', 'maintenance')),
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    stream_url TEXT,
    num_lanes INTEGER DEFAULT 3,
    lane_boundaries REAL[] DEFAULT ARRAY[0.33, 0.66],
    config JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE cameras IS 'Camera configurations for SAIR system';
COMMENT ON COLUMN cameras.lane_boundaries IS 'Array of lane boundary positions as frame width percentages';

-- Trigger for cameras updated_at
DROP TRIGGER IF EXISTS update_cameras_updated_at ON cameras;
CREATE TRIGGER update_cameras_updated_at
    BEFORE UPDATE ON cameras
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Index for faster queries
CREATE INDEX IF NOT EXISTS idx_cameras_status ON cameras(status);


-- ============================================
-- 2. INCIDENTS TABLE
-- Main table for storing detected accidents
-- ============================================

CREATE TABLE IF NOT EXISTS incidents (
    id BIGSERIAL PRIMARY KEY,
    camera_id TEXT NOT NULL DEFAULT 'CAM-001',
    incident_type TEXT NOT NULL CHECK (incident_type IN ('accident', 'congestion', 'breakdown')),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    lane INTEGER NOT NULL CHECK (lane >= 0),
    confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    duration_seconds INTEGER DEFAULT 0 CHECK (duration_seconds >= 0),
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'resolved', 'false_positive')),
    timestamp TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE incidents IS 'Stores all detected traffic incidents from SAIR cameras';
COMMENT ON COLUMN incidents.camera_id IS 'Unique identifier for the camera that detected the incident';
COMMENT ON COLUMN incidents.incident_type IS 'Type of incident: accident, congestion, or breakdown';
COMMENT ON COLUMN incidents.severity IS 'Severity level based on duration and impact';
COMMENT ON COLUMN incidents.lane IS 'Lane number where incident occurred (0-indexed)';
COMMENT ON COLUMN incidents.confidence IS 'AI detection confidence score (0.0-1.0)';
COMMENT ON COLUMN incidents.duration_seconds IS 'How long vehicle was stationary before detection';
COMMENT ON COLUMN incidents.metadata IS 'JSON object with vehicle_class, vehicle_id, bbox coordinates';

-- Trigger for incidents updated_at
DROP TRIGGER IF EXISTS update_incidents_updated_at ON incidents;
CREATE TRIGGER update_incidents_updated_at
    BEFORE UPDATE ON incidents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_timestamp ON incidents(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_camera ON incidents(camera_id);
CREATE INDEX IF NOT EXISTS idx_incidents_camera_status_time ON incidents(camera_id, status, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_metadata ON incidents USING GIN (metadata);


-- ============================================
-- 3. SETTINGS TABLE
-- Key-value store for application settings
-- ============================================

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value JSONB NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE settings IS 'Application settings stored as key-value pairs';

-- Trigger for settings updated_at
DROP TRIGGER IF EXISTS update_settings_updated_at ON settings;
CREATE TRIGGER update_settings_updated_at
    BEFORE UPDATE ON settings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert default settings
INSERT INTO settings (key, value) VALUES
    ('notifications', 'true'),
    ('soundAlerts', 'true'),
    ('aiSensitivity', '50'),
    ('autoArchive', 'false'),
    ('darkMode', 'true')
ON CONFLICT (key) DO NOTHING;


-- ============================================
-- 4. TRAFFIC STATS TABLE
-- Historical traffic statistics
-- ============================================

CREATE TABLE IF NOT EXISTS traffic_stats (
    id BIGSERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    camera_id TEXT,
    vehicle_count INTEGER DEFAULT 0,
    avg_speed REAL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE traffic_stats IS 'Historical traffic statistics per camera';

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_traffic_stats_timestamp ON traffic_stats(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_traffic_stats_camera ON traffic_stats(camera_id);
CREATE INDEX IF NOT EXISTS idx_traffic_stats_camera_time ON traffic_stats(camera_id, timestamp DESC);


-- ============================================
-- 5. LANE STATUS TABLE
-- Real-time lane status tracking
-- ============================================

CREATE TABLE IF NOT EXISTS lane_status (
    id BIGSERIAL PRIMARY KEY,
    camera_id TEXT NOT NULL,
    lane INTEGER NOT NULL,
    status TEXT DEFAULT 'normal' CHECK (status IN ('normal', 'blocked', 'slow')),
    blocked_since TIMESTAMPTZ,
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(camera_id, lane)
);

COMMENT ON TABLE lane_status IS 'Real-time status of each lane per camera';


-- ============================================
-- 6. STATISTICS VIEW
-- Aggregated statistics for dashboard
-- ============================================

CREATE OR REPLACE VIEW incident_statistics AS
SELECT
    camera_id,
    COUNT(*) as total_incidents,
    COUNT(*) FILTER (WHERE status = 'active') as active_incidents,
    COUNT(*) FILTER (WHERE status = 'resolved') as resolved_incidents,
    COUNT(*) FILTER (WHERE severity = 'high' OR severity = 'critical') as high_severity_count,
    AVG(duration_seconds) as avg_duration_seconds,
    AVG(confidence) as avg_confidence,
    MAX(timestamp) as last_incident_time,
    DATE_TRUNC('day', timestamp) as incident_date
FROM incidents
GROUP BY camera_id, DATE_TRUNC('day', timestamp)
ORDER BY incident_date DESC;


-- ============================================
-- 7. INSERT DEFAULT DATA
-- ============================================

-- Default camera (optional - you can remove this)
INSERT INTO cameras (id, name, location, latitude, longitude, num_lanes)
VALUES ('CAM-001', 'Main Highway Camera', 'Highway Entrance', 24.7136, 46.6753, 3)
ON CONFLICT (id) DO NOTHING;

-- Initialize lane status for default camera
INSERT INTO lane_status (camera_id, lane, status)
VALUES
    ('CAM-001', 0, 'normal'),
    ('CAM-001', 1, 'normal'),
    ('CAM-001', 2, 'normal')
ON CONFLICT (camera_id, lane) DO NOTHING;


-- ============================================
-- 8. REALTIME SUBSCRIPTIONS
-- Enable realtime for live dashboard updates
-- ============================================

-- Note: Run these one at a time if you get errors
-- Some tables may already be in the publication

DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE incidents;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;

DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE cameras;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;

DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE lane_status;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;

DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE settings;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;

DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE traffic_stats;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;


-- ============================================
-- 9. ROW LEVEL SECURITY (Optional)
-- Uncomment if you need to restrict access
-- ============================================

-- Enable RLS (uncomment if needed)
-- ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE cameras ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE settings ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE traffic_stats ENABLE ROW LEVEL SECURITY;

-- Policy: Allow all operations for authenticated users
-- CREATE POLICY "Allow all for authenticated users" ON incidents
--     FOR ALL USING (auth.role() = 'authenticated');

-- Policy: Allow read-only for anonymous users (public dashboard)
-- CREATE POLICY "Allow read for anon" ON incidents
--     FOR SELECT USING (true);


-- ============================================
-- VERIFICATION QUERIES
-- Run these to verify setup worked
-- ============================================

-- Check all tables exist
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_type = 'BASE TABLE'
ORDER BY table_name;

-- Check indexes
SELECT indexname, tablename FROM pg_indexes 
WHERE schemaname = 'public' 
ORDER BY tablename;

-- Verify cameras
SELECT * FROM cameras;

-- Verify settings
SELECT * FROM settings;
