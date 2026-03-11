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
  feedUrl: string;
  processing_enabled?: boolean;
}

export interface Incident {
  id: string;
  cameraId: string;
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