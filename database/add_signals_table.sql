-- Migration: Add Signals Table for SAIR
-- This script creates the 'signals' table to treat traffic lights as independent entities.

CREATE TABLE IF NOT EXISTS signals (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    status TEXT DEFAULT 'GREEN', -- GREEN, YELLOW, RED
    mode TEXT DEFAULT 'AUTO',   -- AUTO, MANUAL
    esp32_url TEXT,              -- URL/IP for the ESP32 controller
    green_duration INTEGER DEFAULT 30, -- seconds
    yellow_duration INTEGER DEFAULT 5,  -- seconds
    red_duration INTEGER DEFAULT 30,   -- seconds
    schedule JSONB DEFAULT '[]',     -- JSON schedule rules
    last_cycle_change TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Add sample signal for testing
INSERT INTO signals (id, name, location, latitude, longitude, status, mode, green_duration, yellow_duration, red_duration)
VALUES ('SIG-001', 'King Fahad Road Intersection', 'Riyadh Central', 24.7136, 46.6753, 'GREEN', 'AUTO', 30, 5, 30)
ON CONFLICT (id) DO NOTHING;

-- Trigger to update 'updated_at' on changes
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_signals_updated_at
BEFORE UPDATE ON signals
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();
