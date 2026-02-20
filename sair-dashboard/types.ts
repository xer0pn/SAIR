export enum IncidentSeverity {
  LOW = 'LOW',
  MEDIUM = 'MEDIUM',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL'
}

export enum IncidentType {
  ACCIDENT = 'Accident',
  STALLED_VEHICLE = 'Stalled Vehicle',
  TRAFFIC_JAM = 'Traffic Jam',
  WRONG_WAY = 'Wrong Way Driving',
  PEDESTRIAN = 'Pedestrian on Road'
}

export enum CameraStatus {
  ONLINE = 'Online',
  OFFLINE = 'Offline',
  MAINTENANCE = 'Maintenance'
}

export interface Coordinates {
  lat: number;
  lng: number;
}

export interface Camera {
  id: string;
  name: string;
  location: string;
  status: CameraStatus;
  coordinates: Coordinates;
  feedUrl: string; // Placeholder URL
}

export interface Incident {
  id: string;
  cameraId: string;
  cameraName: string;
  cameraLocation: string;
  latitude: number;
  longitude: number;
  type: IncidentType;
  severity: IncidentSeverity;
  timestamp: string;
  description: string;
  resolved: boolean;
  thumbnailUrl: string;
}

export interface TrafficStat {
  time: string;
  vehicles: number;
  avgSpeed: number;
}

export enum SignalStatus {
  GREEN = 'GREEN',
  YELLOW = 'YELLOW',
  RED = 'RED'
}

export enum SignalMode {
  AUTO = 'AUTO',
  MANUAL = 'MANUAL'
}

export interface Signal {
  id: string;
  name: string;
  location: string;
  coordinates: Coordinates;
  status: SignalStatus;
  mode: SignalMode;
  esp32Url?: string;
  greenDuration: number;
  yellowDuration: number;
  redDuration: number;
  lastCycleChange?: string;
}

export enum EmergencyDispatchType {
  AMBULANCE = 'Ambulance',
  POLICE = 'Police',
  FIRE = 'Fire',
  TOW = 'Tow Truck'
}

export enum EmergencyDispatchStatus {
  DISPATCHED = 'Dispatched',
  EN_ROUTE = 'En Route',
  ON_SCENE = 'On Scene',
  COMPLETED = 'Completed'
}

export interface EmergencyDispatch {
  id: string;
  incidentId: string;
  incidentType: string;
  cameraId: string;
  cameraName: string;
  location: string;
  dispatchType: EmergencyDispatchType;
  status: EmergencyDispatchStatus;
  estimatedArrivalMinutes: number;
  timestamp: string;
  notes?: string;
}

export enum SystemAlertType {
  CAMERA_OFFLINE = 'camera_offline',
  CAMERA_STREAM_ERROR = 'camera_stream_error',
  SIGNAL_FAILURE = 'signal_failure',
  AI_DETECTION_ERROR = 'ai_detection_error',
  DATABASE_ERROR = 'database_error',
  SERVER_WARNING = 'server_warning'
}

export enum SystemAlertSeverity {
  INFO = 'info',
  WARNING = 'warning',
  CRITICAL = 'critical'
}

export enum SystemAlertStatus {
  ACTIVE = 'active',
  ACKNOWLEDGED = 'acknowledged',
  RESOLVED = 'resolved'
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