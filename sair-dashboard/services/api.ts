
/**
 * API Service - REST API client for SAIR Dashboard
 */

import { supabase } from './supabaseClient';

const API_BASE = '/api';

// ==================== Helper ====================

// Cached token — updated whenever auth state changes
let _cachedToken: string | null = null;
supabase.auth.onAuthStateChange((_event, session) => {
    _cachedToken = session?.access_token ?? null;
});
// Also seed it immediately on load
supabase.auth.getSession().then(({ data: { session } }) => {
    _cachedToken = session?.access_token ?? null;
});

async function request(url: string, options: RequestInit = {}) {
    const token = _cachedToken;
    const headers = {
        ...options.headers,
        ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
        'Content-Type': 'application/json',
    };

    const response = await fetch(url, { ...options, headers });

    if (response.status === 401) {
        console.warn('Unauthorized request - session may have expired');
    }

    return response;
}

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

export interface SystemTelemetry {
    [cameraId: string]: {
        fps: number;
        frames_processed: number;
        uptime_sec: number;
        active_tracks: number;
        confirmed_tracks: number;
        stationary_vehicles: number;
        accidents_active: number;
    } | any;
    system?: {
        cpu_percent: number;
        memory_percent: number;
    };
}

// ==================== API Functions ====================

// Cameras
export async function getCameras(): Promise<Camera[]> {
    const res = await request(`${API_BASE}/cameras`);
    if (!res.ok) throw new Error('Failed to fetch cameras');
    return res.json();
}

export async function getCamera(id: string): Promise<Camera> {
    const res = await request(`${API_BASE}/cameras/${id}`);
    if (!res.ok) throw new Error('Camera not found');
    return res.json();
}

export async function createCamera(camera: Omit<Camera, 'created_at'>): Promise<{ status: string; id: string }> {
    const res = await request(`${API_BASE}/cameras`, {
        method: 'POST',
        body: JSON.stringify(camera),
    });
    if (!res.ok) throw new Error('Failed to create camera');
    return res.json();
}

export async function updateCamera(id: string, updates: Partial<Camera>): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/cameras/${id}`, {
        method: 'PUT',
        body: JSON.stringify(updates),
    });
    if (!res.ok) throw new Error('Failed to update camera');
    return res.json();
}

export async function deleteCamera(id: string): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/cameras/${id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete camera');
    return res.json();
}

export async function setCameraProcessing(id: string, enabled: boolean): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/cameras/${id}/processing`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled }),
    });
    if (!res.ok) throw new Error('Failed to update processing state');
    return res.json();
}

export interface StreamValidationResult {
    valid: boolean;
    message: string;
    url: string;
}

export async function validateStreamUrl(url: string): Promise<StreamValidationResult> {
    const res = await request(`${API_BASE}/cameras/validate-stream`, {
        method: 'POST',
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
    const res = await request(`${API_BASE}/cameras/${id}/health`);
    if (!res.ok) throw new Error('Failed to check camera health');
    return res.json();
}

// Lane configs
export interface LaneConfig {
    lane_index: number;
    name: string;
    color: string;
    points: [number, number][];
}

export async function getCameraLanes(cameraId: string): Promise<LaneConfig[]> {
    const res = await request(`${API_BASE}/cameras/${cameraId}/lanes`);
    if (!res.ok) throw new Error('Failed to fetch lane config');
    return res.json();
}

export async function saveCameraLanes(cameraId: string, lanes: LaneConfig[]): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/cameras/${cameraId}/lanes`, {
        method: 'POST',
        body: JSON.stringify({ lanes }),
    });
    if (!res.ok) throw new Error('Failed to save lane config');
    return res.json();
}

export function getCameraSnapshotUrl(cameraId: string): string {
    return `${API_BASE}/cameras/${cameraId}/snapshot`;
}

export interface LaneStatus {
    id: number;
    camera_id: string;
    lane: number;
    status: 'normal' | 'blocked' | 'slow';
    blocked_since: string | null;
    updated_at: string;
}

export async function getLaneStatuses(cameraId: string): Promise<LaneStatus[]> {
    const res = await request(`${API_BASE}/cameras/${cameraId}/lane-statuses`);
    if (!res.ok) throw new Error('Failed to fetch lane statuses');
    return res.json();
}

export async function updateLaneStatus(cameraId: string, lane: number, status: string): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/cameras/${cameraId}/lanes/${lane}/status`, {
        method: 'POST',
        body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error('Failed to update lane status');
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
    const res = await request(`${API_BASE}/incidents?${params}`);
    if (!res.ok) throw new Error('Failed to fetch incidents');
    return res.json();
}

export async function resolveIncident(id: number): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/incidents/${id}/resolve`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to resolve incident');
    return res.json();
}

// Users
export interface UserProfile {
    id: string;
    full_name?: string;
    role: 'admin' | 'operator';
    email?: string;
    created_at?: string;
}

export async function getUsers(): Promise<UserProfile[]> {
    const res = await request(`${API_BASE}/users`);
    if (!res.ok) throw new Error('Failed to fetch users');
    return res.json();
}

export async function updateUserRole(userId: string, role: string): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/users/${userId}/role`, {
        method: 'PUT',
        body: JSON.stringify({ role }),
    });
    if (!res.ok) throw new Error('Failed to update user role');
    return res.json();
}

// Settings
export async function getSettings(): Promise<Settings> {
    const res = await request(`${API_BASE}/settings`);
    if (!res.ok) throw new Error('Failed to fetch settings');
    return res.json();
}

export async function updateSettings(settings: Partial<Settings>): Promise<{ status: string }> {
    const res = await request(`${API_BASE}/settings`, {
        method: 'PUT',
        body: JSON.stringify(settings),
    });
    if (!res.ok) throw new Error('Failed to update settings');
    return res.json();
}

// Traffic & Analytics
export async function getHourlyTraffic(cameraId?: string): Promise<TrafficData[]> {
    const params = cameraId ? `?camera_id=${cameraId}` : '';
    const res = await request(`${API_BASE}/traffic/hourly${params}`);
    if (!res.ok) throw new Error('Failed to fetch traffic data');
    return res.json();
}

export async function getAnalytics(): Promise<Analytics> {
    const res = await request(`${API_BASE}/analytics`);
    if (!res.ok) throw new Error('Failed to fetch analytics');
    return res.json();
}

// System Status
export async function getStatus(): Promise<Record<string, unknown>> {
    const res = await request(`${API_BASE}/status`);
    if (!res.ok) throw new Error('Failed to fetch status');
    return res.json();
}

// Health Check
export async function healthCheck(): Promise<{ status: string; timestamp: string }> {
    const res = await request('/health');
    if (!res.ok) throw new Error('Health check failed');
    return res.json();
}

export async function getSystemTelemetry(): Promise<SystemTelemetry> {
    const res = await request(`${API_BASE}/system/telemetry`);
    if (!res.ok) throw new Error('Failed to fetch system telemetry');
    return res.json();
}

// Emergency Response
export async function triggerTestEmergency(): Promise<{ status: string; dispatch: EmergencyDispatch }> {
    const res = await request(`${API_BASE}/emergency/test`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to trigger test emergency');
    return res.json();
}

// Signal Batch Control
export async function setAllSignalsStatus(status: 'RED' | 'YELLOW' | 'GREEN'): Promise<{ status: string; count: number; signal_status: string }> {
    const res = await request(`${API_BASE}/signals/all/status`, {
        method: 'POST',
        body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error('Failed to set all signals status');
    return res.json();
}

export async function setAllSignalsAuto(): Promise<{ status: string; count: number }> {
    const res = await request(`${API_BASE}/signals/all/auto`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to set all signals to auto');
    return res.json();
}
