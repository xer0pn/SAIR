-- SAIR Project - Supabase Database Migration
-- Run this SQL in Supabase SQL Editor (https://app.supabase.com)
-- Project: Smart Accident Identification and Response System

-- ============================================
-- 1. INCIDENTS TABLE
-- Main table for storing detected accidents
-- ============================================

CREATE TABLE IF NOT EXISTS incidents (
    id BIGSERIAL PRIMARY KEY,

    -- Camera identification
    camera_id TEXT NOT NULL DEFAULT 'CAM-001',

    -- Incident details
    incident_type TEXT NOT NULL CHECK (incident_type IN ('accident', 'congestion', 'breakdown')),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    lane INTEGER NOT NULL CHECK (lane >= 0),
    confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    duration_seconds INTEGER DEFAULT 0 CHECK (duration_seconds >= 0),

    -- Status tracking
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'resolved', 'false_positive')),

    -- Timestamps
    timestamp TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Additional data (vehicle info, bbox coordinates, etc.)
    metadata JSONB DEFAULT '{}'::jsonb
);

-- Add comments for documentation
COMMENT ON TABLE incidents IS 'Stores all detected traffic incidents from SAIR cameras';
COMMENT ON COLUMN incidents.camera_id IS 'Unique identifier for the camera that detected the incident';
COMMENT ON COLUMN incidents.incident_type IS 'Type of incident: accident, congestion, or breakdown';
COMMENT ON COLUMN incidents.severity IS 'Severity level based on duration and impact';
COMMENT ON COLUMN incidents.lane IS 'Lane number where incident occurred (1-indexed)';
COMMENT ON COLUMN incidents.confidence IS 'AI detection confidence score (0.0-1.0)';
COMMENT ON COLUMN incidents.duration_seconds IS 'How long vehicle was stationary before detection';
COMMENT ON COLUMN incidents.metadata IS 'JSON object with vehicle_class, vehicle_id, bbox coordinates';


-- ============================================
-- 2. INDEXES FOR PERFORMANCE
-- ============================================

-- Fast lookup by status (active incidents dashboard)
CREATE INDEX IF NOT EXISTS idx_incidents_status
ON incidents(status);

-- Fast ordering by time (incident history)
CREATE INDEX IF NOT EXISTS idx_incidents_timestamp
ON incidents(timestamp DESC);

-- Filter by camera
CREATE INDEX IF NOT EXISTS idx_incidents_camera
ON incidents(camera_id);

-- Combined index for common query pattern
CREATE INDEX IF NOT EXISTS idx_incidents_camera_status_time
ON incidents(camera_id, status, timestamp DESC);

-- GIN index for JSONB metadata queries
CREATE INDEX IF NOT EXISTS idx_incidents_metadata
ON incidents USING GIN (metadata);


-- ============================================
-- 3. AUTO-UPDATE TIMESTAMP TRIGGER
-- ============================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger to auto-update updated_at
DROP TRIGGER IF EXISTS update_incidents_updated_at ON incidents;
CREATE TRIGGER update_incidents_updated_at
    BEFORE UPDATE ON incidents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();


-- ============================================
-- 4. ROW LEVEL SECURITY (RLS)
-- Enable if you want to restrict access
-- ============================================

-- Enable RLS (uncomment if needed)
-- ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;

-- Policy: Allow all operations for authenticated users
-- CREATE POLICY "Allow all for authenticated users" ON incidents
--     FOR ALL
--     USING (auth.role() = 'authenticated');

-- Policy: Allow read-only for anonymous users (public dashboard)
-- CREATE POLICY "Allow read for anon" ON incidents
--     FOR SELECT
--     USING (true);


-- ============================================
-- 5. CAMERAS TABLE (Optional)
-- For multi-camera deployments
-- ============================================

CREATE TABLE IF NOT EXISTS cameras (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT,
    latitude REAL,
    longitude REAL,
    num_lanes INTEGER DEFAULT 3,
    lane_boundaries REAL[] DEFAULT ARRAY[0.33, 0.66],
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'maintenance')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    config JSONB DEFAULT '{}'::jsonb
);

COMMENT ON TABLE cameras IS 'Camera configurations for multi-camera deployments';
COMMENT ON COLUMN cameras.lane_boundaries IS 'Array of lane boundary positions as frame width percentages';

-- Trigger for cameras updated_at
DROP TRIGGER IF EXISTS update_cameras_updated_at ON cameras;
CREATE TRIGGER update_cameras_updated_at
    BEFORE UPDATE ON cameras
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert default camera
INSERT INTO cameras (id, name, location, num_lanes)
VALUES ('CAM-001', 'Main Highway Camera', 'Highway Entrance', 3)
ON CONFLICT (id) DO NOTHING;


-- ============================================
-- 6. LANE STATUS TABLE (Optional)
-- For real-time lane status tracking
-- ============================================

CREATE TABLE IF NOT EXISTS lane_status (
    id BIGSERIAL PRIMARY KEY,
    camera_id TEXT NOT NULL REFERENCES cameras(id),
    lane INTEGER NOT NULL,
    status TEXT DEFAULT 'normal' CHECK (status IN ('normal', 'blocked', 'slow')),
    blocked_since TIMESTAMPTZ,
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(camera_id, lane)
);

COMMENT ON TABLE lane_status IS 'Real-time status of each lane per camera';

-- Initialize lane status for default camera
INSERT INTO lane_status (camera_id, lane, status)
VALUES
    ('CAM-001', 1, 'normal'),
    ('CAM-001', 2, 'normal'),
    ('CAM-001', 3, 'normal')
ON CONFLICT (camera_id, lane) DO NOTHING;


-- ============================================
-- 7. STATISTICS VIEW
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
-- 8. REALTIME SUBSCRIPTIONS
-- Enable realtime for live dashboard updates
-- ============================================

-- Enable realtime for incidents table
ALTER PUBLICATION supabase_realtime ADD TABLE incidents;
ALTER PUBLICATION supabase_realtime ADD TABLE lane_status;


-- ============================================
-- VERIFICATION QUERIES
-- Run these to verify setup
-- ============================================

-- Check tables exist
-- SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';

-- Check indexes
-- SELECT indexname, tablename FROM pg_indexes WHERE schemaname = 'public';

-- Test insert
-- INSERT INTO incidents (camera_id, incident_type, severity, lane, confidence, timestamp)
-- VALUES ('CAM-001', 'accident', 'medium', 2, 0.85, NOW());

-- Verify
-- SELECT * FROM incidents ORDER BY created_at DESC LIMIT 5;
