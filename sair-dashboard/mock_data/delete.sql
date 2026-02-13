-- Delete Mock Data
-- Removes entries created by insert.sql based on the metadata tag {"mock": true} for incidents
-- For traffic stats, it removes entries created within the last 24 hours for the specific cameras in the insert script to be safe.

-- 1. Delete Mock Incidents
-- Using text matching for cross-compatibility if type is unknown, but casting to TEXT to be safe depending on column type
DELETE FROM incidents WHERE metadata::text LIKE '%"mock": true%';

-- 2. Delete Mock Traffic Stats (Targeted Cleanup)
DELETE FROM traffic_stats 
WHERE camera_id IN ('CAM-001', 'CAM-5552', 'CAM-004') 
  AND timestamp > (NOW() - INTERVAL '5 hours');
