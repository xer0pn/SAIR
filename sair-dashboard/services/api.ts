/**
 * API Service - REST API client for SAIR Dashboard
 */

const API_BASE = '/api';

// ==================== Types ====================

export interface Camera {
    id: string;
    name: string;
    location: string;
    status: string;
    latitude: number;
    longitude: number;
    stream_url?: string;
    created_at?: string;
}

export interface Incident {
    id: number;
    camera_id: string;
    camera_name: string;
    camera_location: string;
    latitude: number;
    longitude: number;
    incident_type: string;
    severity: string;
    lane: number;
    confidence: number;
    duration_seconds: number;
    status: string;
    timestamp: string;
    resolved_at?: string;
    metadata?: Record<string, unknown>;
}

export interface EmergencyDispatch {
    id: string;
    incidentId: string;
    incidentType: string;
    cameraId: string;
    cameraName: string;
    location: string;
    dispatchType: string;
    status: string;
    estimatedArrivalMinutes: number;
    timestamp: string;
    notes?: string;
}

export interface Settings {
    notifications: boolean;
    soundAlerts: boolean;
    aiSensitivity: number;
    autoArchive: boolean;
    darkMode: boolean;
}

export interface TrafficData {
    time: string;
    vehicles: number;
    avgSpeed: number;
}

export interface Analytics {
    totalIncidents: number;
    activeIncidents: number;
    resolvedIncidents: number;
    totalCameras: number;
    onlineCameras: number;
    severityBreakdown: Record<string, number>;
    typeBreakdown: Record<string, number>;
    avgResponseTime: string;
    aiAccuracy: number;
}

// ==================== API Functions ====================

// Cameras
export async function getCameras(): Promise<Camera[]> {
    const res = await fetch(`${API_BASE}/cameras`);
    if (!res.ok) throw new Error('Failed to fetch cameras');
    return res.json();
}

export async function getCamera(id: string): Promise<Camera> {
    const res = await fetch(`${API_BASE}/cameras/${id}`);
    if (!res.ok) throw new Error('Camera not found');
    return res.json();
}

export async function createCamera(camera: Omit<Camera, 'created_at'>): Promise<{ status: string; id: string }> {
    const res = await fetch(`${API_BASE}/cameras`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(camera),
    });
    if (!res.ok) throw new Error('Failed to create camera');
    return res.json();
}

export async function updateCamera(id: string, updates: Partial<Camera>): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/cameras/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updates),
    });
    if (!res.ok) throw new Error('Failed to update camera');
    return res.json();
}

export async function deleteCamera(id: string): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/cameras/${id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete camera');
    return res.json();
}

export interface StreamValidationResult {
    valid: boolean;
    message: string;
    url: string;
}

export async function validateStreamUrl(url: string): Promise<StreamValidationResult> {
    const res = await fetch(`${API_BASE}/cameras/validate-stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
    });
    if (!res.ok) throw new Error('Failed to validate stream');
    return res.json();
}

export interface CameraHealthResult {
    id: string;
    status: string;
    message: string;
    checked_at: string;
}

export async function checkCameraHealth(id: string): Promise<CameraHealthResult> {
    const res = await fetch(`${API_BASE}/cameras/${id}/health`);
    if (!res.ok) throw new Error('Failed to check camera health');
    return res.json();
}

// Incidents
export interface IncidentFilters {
    limit?: number;
    status?: string;
    startDate?: string;
    endDate?: string;
}

export async function getIncidents(filters: IncidentFilters = {}): Promise<Incident[]> {
    const { limit = 50, status, startDate, endDate } = filters;
    const params = new URLSearchParams({ limit: String(limit) });
    if (status) params.append('status', status);
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    const res = await fetch(`${API_BASE}/incidents?${params}`);
    if (!res.ok) throw new Error('Failed to fetch incidents');
    return res.json();
}

export async function resolveIncident(id: number): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/incidents/${id}/resolve`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to resolve incident');
    return res.json();
}

export interface TestIncidentResponse {
    status: string;
    incident_id: number;
    data: Incident;
}

export async function createTestIncident(options?: { camera_id?: string; severity?: string; incident_type?: string }): Promise<TestIncidentResponse> {
    const res = await fetch(`${API_BASE}/incidents/test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(options || {}),
    });
    if (!res.ok) throw new Error('Failed to create test incident');
    return res.json();
}

// Settings
export async function getSettings(): Promise<Settings> {
    const res = await fetch(`${API_BASE}/settings`);
    if (!res.ok) throw new Error('Failed to fetch settings');
    return res.json();
}

export async function updateSettings(settings: Partial<Settings>): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/settings`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
    });
    if (!res.ok) throw new Error('Failed to update settings');
    return res.json();
}

// Traffic & Analytics
export async function getHourlyTraffic(cameraId?: string): Promise<TrafficData[]> {
    const params = cameraId ? `?camera_id=${cameraId}` : '';
    const res = await fetch(`${API_BASE}/traffic/hourly${params}`);
    if (!res.ok) throw new Error('Failed to fetch traffic data');
    return res.json();
}

export async function getAnalytics(): Promise<Analytics> {
    const res = await fetch(`${API_BASE}/analytics`);
    if (!res.ok) throw new Error('Failed to fetch analytics');
    return res.json();
}

// System Status
export async function getStatus(): Promise<Record<string, unknown>> {
    const res = await fetch(`${API_BASE}/status`);
    if (!res.ok) throw new Error('Failed to fetch status');
    return res.json();
}

// Health Check
export async function healthCheck(): Promise<{ status: string; timestamp: string }> {
    const res = await fetch('/health');
    if (!res.ok) throw new Error('Health check failed');
    return res.json();
}

// Emergency Response
export async function triggerTestEmergency(): Promise<{ status: string; dispatch: EmergencyDispatch }> {
    const res = await fetch(`${API_BASE}/emergency/test`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to trigger test emergency');
    return res.json();
}

// Signal Batch Control
export async function setAllSignalsStatus(status: 'RED' | 'YELLOW' | 'GREEN'): Promise<{ status: string; count: number; signal_status: string }> {
    const res = await fetch(`${API_BASE}/signals/all/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error('Failed to set all signals status');
    return res.json();
}

export async function setAllSignalsAuto(): Promise<{ status: string; count: number }> {
    const res = await fetch(`${API_BASE}/signals/all/auto`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to set all signals to auto');
    return res.json();
}

// System Alerts
export interface SystemAlertsResponse {
    alerts: SystemAlert[];
    summary: SystemAlertSummary;
}

export interface SystemAlert {
    id: number;
    alert_type: string;
    severity: string;
    source_id: string | null;
    source_name: string | null;
    message: string;
    status: string;
    timestamp: string;
    acknowledged_at: string | null;
    acknowledged_by: string | null;
}

export interface SystemAlertSummary {
    total: number;
    active: number;
    critical: number;
    warning: number;
    acknowledged: number;
}

export interface SystemAlertFilters {
    limit?: number;
    status?: string;
    severity?: string;
    alert_type?: string;
}

export async function getSystemAlerts(filters: SystemAlertFilters = {}): Promise<SystemAlertsResponse> {
    const { limit = 100, status, severity, alert_type } = filters;
    const params = new URLSearchParams();
    if (limit) params.append('limit', String(limit));
    if (status) params.append('status', status);
    if (severity) params.append('severity', severity);
    if (alert_type) params.append('alert_type', alert_type);
    
    const res = await fetch(`${API_BASE}/system-alerts?${params}`);
    if (!res.ok) throw new Error('Failed to fetch system alerts');
    return res.json();
}

export async function createTestMalfunctionAlert(): Promise<{ status: string; id: number; data: SystemAlert }> {
    const res = await fetch(`${API_BASE}/system-alerts/test`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to create test malfunction alert');
    return res.json();
}

export async function acknowledgeSystemAlert(id: number): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/system-alerts/${id}/acknowledge`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to acknowledge alert');
    return res.json();
}

export async function resolveSystemAlert(id: number): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/system-alerts/${id}/resolve`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to resolve alert');
    return res.json();
}

export async function deleteSystemAlert(id: number): Promise<{ status: string }> {
    const res = await fetch(`${API_BASE}/system-alerts/${id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete alert');
    return res.json();
}
