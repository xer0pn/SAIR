-- Insert Mock Incidents
-- Using existing camera IDs: CAM-001, CAM-5552, CAM-004

INSERT INTO incidents (camera_id, incident_type, severity, lane, confidence, status, timestamp, metadata)
VALUES 
('CAM-001', 'accident', 'high', 2, 0.95, 'active', NOW(), '{"mock": true, "description": "Collision detected between two vehicles in lane 2."}'),
('CAM-5552', 'breakdown', 'medium', 1, 0.88, 'resolved', NOW() - INTERVAL '30 minutes', '{"mock": true, "description": "Vehicle stalled on shoulder."}'),
('CAM-004', 'congestion', 'low', 3, 0.75, 'active', NOW() - INTERVAL '5 minutes', '{"mock": true, "description": "Heavy congestion building up."}'),
('CAM-001', 'accident', 'critical', 1, 0.99, 'active', NOW() - INTERVAL '2 minutes', '{"mock": true, "description": "Vehicle driving against traffic flow."}'),
('CAM-5552', 'accident', 'high', 4, 0.92, 'resolved', NOW() - INTERVAL '1 hour', '{"mock": true, "description": "Pedestrian crossing highway."}');

-- Insert Mock Traffic Stats (Last 24 Hours sample)
-- CAM-001
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '1 hour', 'CAM-001', 120, 65.5);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '2 hours', 'CAM-001', 95, 70.2);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '3 hours', 'CAM-001', 45, 80.0);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '4 hours', 'CAM-001', 30, 85.1);

-- CAM-5552
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '1 hour', 'CAM-5552', 200, 45.0);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '2 hours', 'CAM-5552', 180, 50.5);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '3 hours', 'CAM-5552', 150, 60.2);

-- CAM-004
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '1 hour', 'CAM-004', 80, 75.0);
INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed) VALUES (NOW() - INTERVAL '2 hours', 'CAM-004', 60, 78.5);
