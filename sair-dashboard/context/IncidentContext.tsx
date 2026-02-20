import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { Incident, IncidentSeverity, IncidentType, EmergencyDispatch, Camera } from '../types';
import { getIncidents, resolveIncident as apiResolveIncident, Incident as ApiIncident, IncidentFilters, getCameras } from '../services/api';
import { socketService, WebSocketMessage } from '../services/socket';

interface IncidentContextType {
  incidents: Incident[];
  activeIncidentsCount: number;
  isLoading: boolean;
  isConnected: boolean;
  addIncident: (incident: Incident) => void;
  resolveIncident: (id: string) => Promise<void>;
  getIncidentsByCamera: (cameraId: string) => Incident[];
  refreshIncidents: () => Promise<void>;
  fetchWithFilters: (filters: IncidentFilters) => Promise<void>;
  emergencyDispatches: EmergencyDispatch[];
  addEmergencyDispatch: (dispatch: EmergencyDispatch) => void;
}

const IncidentContext = createContext<IncidentContextType | undefined>(undefined);

function apiToIncident(apiInc: ApiIncident, camerasMap: Map<string, Camera>): Incident {
  const severityMap: Record<string, IncidentSeverity> = {
    low: IncidentSeverity.LOW,
    medium: IncidentSeverity.MEDIUM,
    high: IncidentSeverity.HIGH,
    critical: IncidentSeverity.CRITICAL,
  };

  const typeMap: Record<string, IncidentType> = {
    accident: IncidentType.ACCIDENT,
    stalled_vehicle: IncidentType.STALLED_VEHICLE,
    traffic_jam: IncidentType.TRAFFIC_JAM,
    wrong_way: IncidentType.WRONG_WAY,
    pedestrian: IncidentType.PEDESTRIAN,
  };

  const camera = camerasMap.get(apiInc.camera_id);

  return {
    id: String(apiInc.id),
    cameraId: apiInc.camera_id,
    cameraName: apiInc.camera_name || camera?.name || apiInc.camera_id,
    cameraLocation: apiInc.camera_location || camera?.location || 'Unknown Location',
    latitude: apiInc.latitude || camera?.coordinates?.lat || 0,
    longitude: apiInc.longitude || camera?.coordinates?.lng || 0,
    type: typeMap[apiInc.incident_type?.toLowerCase()] || IncidentType.ACCIDENT,
    severity: severityMap[apiInc.severity?.toLowerCase()] || IncidentSeverity.MEDIUM,
    timestamp: apiInc.timestamp,
    description: `Lane ${apiInc.lane} - Confidence: ${(apiInc.confidence * 100).toFixed(0)}%`,
    resolved: apiInc.status === 'resolved',
    thumbnailUrl: undefined,
  };
}

export const IncidentProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [emergencyDispatches, setEmergencyDispatches] = useState<EmergencyDispatch[]>([]);
  const camerasMapRef = useRef<Map<string, Camera>>(new Map());

  const activeIncidentsCount = incidents.filter(i => !i.resolved).length;

  const addEmergencyDispatch = useCallback((dispatch: EmergencyDispatch) => {
    setEmergencyDispatches((prev) => [dispatch, ...prev]);
  }, []);

  const refreshIncidents = useCallback(async () => {
    try {
      setIsLoading(true);
      const [apiIncidents, apiCameras] = await Promise.all([
        getIncidents(),
        getCameras()
      ]);
      
      const camMap = new Map<string, Camera>();
      apiCameras.forEach(cam => {
        camMap.set(cam.id, {
          id: cam.id,
          name: cam.name,
          location: cam.location,
          status: cam.status as any,
          coordinates: { lat: cam.latitude, lng: cam.longitude },
          feedUrl: cam.stream_url || ''
        });
      });
      camerasMapRef.current = camMap;
      
      setIncidents(apiIncidents.map(inc => apiToIncident(inc, camMap)));
    } catch (error) {
      console.error('Failed to fetch incidents:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const addIncident = useCallback((newIncident: Incident) => {
    setIncidents((prev) => [newIncident, ...prev]);
  }, []);

  const resolveIncident = useCallback(async (id: string) => {
    setIncidents((prev) =>
      prev.map((inc) => (inc.id === id ? { ...inc, resolved: true } : inc))
    );

    try {
      await apiResolveIncident(Number(id));
    } catch (error) {
      console.error('Failed to resolve incident:', error);
      setIncidents((prev) =>
        prev.map((inc) => (inc.id === id ? { ...inc, resolved: false } : inc))
      );
    }
  }, []);

  const getIncidentsByCamera = useCallback((cameraId: string) => {
    return incidents.filter((inc) => inc.cameraId === cameraId);
  }, [incidents]);

  const fetchWithFilters = useCallback(async (filters: IncidentFilters) => {
    try {
      setIsLoading(true);
      const apiIncidents = await getIncidents(filters);
      setIncidents(apiIncidents.map(inc => apiToIncident(inc, camerasMapRef.current)));
    } catch (error) {
      console.error('Failed to fetch incidents with filters:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleMessage = useCallback((message: WebSocketMessage) => {
    if (message.type === 'incident') {
      const apiInc = message.data as ApiIncident;
      setIncidents(prev => [apiToIncident(apiInc, camerasMapRef.current), ...prev]);
    } else if (message.type === 'incident_resolved') {
      const { id } = message.data as { id: number };
      setIncidents(prev => prev.map(inc => inc.id === String(id) ? { ...inc, resolved: true } : inc));
    } else if (message.type === 'incident_update') {
      const data = message.data as ApiIncident;
      setIncidents(prev => prev.map(inc => inc.id === String(data.id) ? apiToIncident(data, camerasMapRef.current) : inc));
    } else if (message.type === 'emergency_dispatched') {
      const dispatch = message.data as EmergencyDispatch;
      setEmergencyDispatches(prev => [dispatch, ...prev]);
    }
  }, []);

  useEffect(() => {
    refreshIncidents();

    const unsubMsg = socketService.onMessage(handleMessage);
    const unsubConnect = socketService.onConnect(() => setIsConnected(true));
    const unsubDisconnect = socketService.onDisconnect(() => setIsConnected(false));

    return () => {
      unsubMsg();
      unsubConnect();
      unsubDisconnect();
    };
  }, [refreshIncidents, handleMessage]);

  return (
    <IncidentContext.Provider value={{
      incidents,
      activeIncidentsCount,
      isLoading,
      isConnected,
      addIncident,
      resolveIncident,
      getIncidentsByCamera,
      refreshIncidents,
      fetchWithFilters,
      emergencyDispatches,
      addEmergencyDispatch,
    }}>
      {children}
    </IncidentContext.Provider>
  );
};

export const useIncidents = () => {
  const context = useContext(IncidentContext);
  if (!context) {
    throw new Error('useIncidents must be used within an IncidentProvider');
  }
  return context;
};
