
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { Camera, CameraStatus } from '../types';
import { getCameras, createCamera as apiCreateCamera, updateCamera as apiUpdateCamera, deleteCamera as apiDeleteCamera, Camera as ApiCamera } from '../services/api';
import { socketService, WebSocketMessage } from '../services/socket';

interface CameraContextType {
  cameras: Camera[];
  setCameras: React.Dispatch<React.SetStateAction<Camera[]>>;
  isLoading: boolean;
  isConnected: boolean;
  addCamera: (camera: Camera) => Promise<boolean>;
  updateCamera: (id: string, updates: Partial<Camera>) => Promise<boolean>;
  deleteCamera: (id: string) => Promise<boolean>;
  refreshCameras: () => Promise<void>;
}

const CameraContext = createContext<CameraContextType | undefined>(undefined);

// Convert API camera to frontend Camera type
function apiToCamera(apiCam: ApiCamera): Camera {
  const statusMap: Record<string, CameraStatus> = {
    online: CameraStatus.ONLINE,
    offline: CameraStatus.OFFLINE,
    maintenance: CameraStatus.MAINTENANCE,
  };

  return {
    id: apiCam.id,
    name: apiCam.name,
    location: apiCam.location,
    status: statusMap[apiCam.status?.toLowerCase()] || CameraStatus.OFFLINE,
    coordinates: {
      lat: apiCam.latitude,
      lng: apiCam.longitude,
    },
    // For RTSP streams, use the proxy endpoint; otherwise use the stream_url directly
    feedUrl: apiCam.stream_url?.startsWith('rtsp://')
      ? `/api/cameras/${apiCam.id}/stream`
      : (apiCam.stream_url || `/api/cameras/${apiCam.id}/stream`),
    processing_enabled: (apiCam as any).processing_enabled ?? false,
  };
}

export const CameraProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);

  const refreshCameras = useCallback(async () => {
    try {
      setIsLoading(true);
      const apiCameras = await getCameras();
      setCameras(apiCameras.map(apiToCamera));
    } catch (error) {
      console.error('Failed to fetch cameras:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const addCamera = useCallback(async (newCamera: Camera): Promise<boolean> => {
    try {
      await apiCreateCamera({
        id: newCamera.id,
        name: newCamera.name,
        location: newCamera.location,
        status: newCamera.status.toLowerCase(),
        latitude: newCamera.coordinates.lat,
        longitude: newCamera.coordinates.lng,
        stream_url: newCamera.feedUrl,
      });
      // Camera will be added via WebSocket broadcast, but also update locally
      setCameras((prev) => [...prev, newCamera]);
      return true;
    } catch (error) {
      console.error('Failed to add camera:', error);
      return false;
    }
  }, []);

  const updateCamera = useCallback(async (id: string, updates: Partial<Camera>): Promise<boolean> => {
    try {
      const apiUpdates: any = {};
      if (updates.name) apiUpdates.name = updates.name;
      if (updates.location) apiUpdates.location = updates.location;
      if (updates.status) apiUpdates.status = updates.status.toLowerCase();
      if (updates.coordinates?.lat) apiUpdates.latitude = updates.coordinates.lat;
      if (updates.coordinates?.lng) apiUpdates.longitude = updates.coordinates.lng;
      if (updates.feedUrl) apiUpdates.stream_url = updates.feedUrl;

      await apiUpdateCamera(id, apiUpdates);
      // Wait for WS broadcast for state update
      return true;
    } catch (error) {
      console.error('Failed to update camera:', error);
      return false;
    }
  }, []);

  const deleteCamera = useCallback(async (id: string): Promise<boolean> => {
    try {
      await apiDeleteCamera(id);
      // Wait for WS broadcast for state update
      return true;
    } catch (error) {
      console.error('Failed to delete camera:', error);
      return false;
    }
  }, []);

  // Handle WebSocket messages
  const handleMessage = useCallback((message: WebSocketMessage) => {
    if (message.type === 'camera_added') {
      const apiCam = message.data as ApiCamera;
      setCameras(prev => [...prev, apiToCamera(apiCam)]);
    } else if (message.type === 'camera_updated') {
      const data = message.data as any;
      setCameras(prev => prev.map(c => {
        if (c.id !== data.id) return c;
        const updated = { ...c };
        if (data.processing_enabled !== undefined) updated.processing_enabled = data.processing_enabled;
        if (data.status) {
          const sMap: Record<string, CameraStatus> = { online: CameraStatus.ONLINE, offline: CameraStatus.OFFLINE, maintenance: CameraStatus.MAINTENANCE };
          updated.status = sMap[data.status?.toLowerCase()] || CameraStatus.OFFLINE;
        }
        if (data.name) updated.name = data.name;
        return updated;
      }));
    } else if (message.type === 'camera_deleted') {
      const { id } = message.data as { id: string };
      setCameras(prev => prev.filter(c => c.id !== id));
    }
  }, []);

  useEffect(() => {
    refreshCameras();

    // Connect WebSocket
    socketService.connect();

    const unsubMsg = socketService.onMessage(handleMessage);
    const unsubConnect = socketService.onConnect(() => setIsConnected(true));
    const unsubDisconnect = socketService.onDisconnect(() => setIsConnected(false));

    return () => {
      unsubMsg();
      unsubConnect();
      unsubDisconnect();
    };
  }, [refreshCameras, handleMessage]);

  return (
    <CameraContext.Provider value={{
      cameras,
      setCameras,
      isLoading,
      isConnected,
      addCamera,
      updateCamera,
      deleteCamera,
      refreshCameras
    }}>
      {children}
    </CameraContext.Provider>
  );
};

export const useCameras = () => {
  const context = useContext(CameraContext);
  if (!context) {
    throw new Error('useCameras must be used within a CameraProvider');
  }
  return context;
};
