
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { SystemAlert, SystemAlertSummary } from '../types';
import { getSystemAlerts as apiGetAlerts, acknowledgeSystemAlert as apiAcknowledge, resolveSystemAlert as apiResolve, deleteSystemAlert as apiDelete, SystemAlertFilters } from '../services/api';
import { socketService, WebSocketMessage } from '../services/socket';

interface AlertContextType {
  alerts: SystemAlert[];
  summary: SystemAlertSummary;
  isLoading: boolean;
  refreshAlerts: (filters?: SystemAlertFilters) => Promise<void>;
  acknowledgeAlert: (id: number) => Promise<void>;
  resolveAlert: (id: number) => Promise<void>;
  deleteAlert: (id: number) => Promise<void>;
  activeAlertsCount: number;
}

const AlertContext = createContext<AlertContextType | undefined>(undefined);

export const AlertProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [alerts, setAlerts] = useState<SystemAlert[]>([]);
  const [summary, setSummary] = useState<SystemAlertSummary>({
    total: 0,
    active: 0,
    critical: 0,
    warning: 0,
    acknowledged: 0
  });
  const [isLoading, setIsLoading] = useState(true);

  const activeAlertsCount = alerts.filter(a => a.status === 'active').length;

  const refreshAlerts = useCallback(async (filters?: SystemAlertFilters) => {
    try {
      setIsLoading(true);
      const response = await apiGetAlerts(filters);
      setAlerts(response.alerts);
      setSummary(response.summary);
    } catch (error) {
      console.error('Failed to fetch system alerts:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const acknowledgeAlert = useCallback(async (id: number) => {
    setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'acknowledged' } : a));
    try {
      await apiAcknowledge(id);
    } catch (error) {
      console.error('Failed to acknowledge alert:', error);
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'active' } : a));
    }
  }, []);

  const resolveAlert = useCallback(async (id: number) => {
    setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'resolved' } : a));
    try {
      await apiResolve(id);
    } catch (error) {
      console.error('Failed to resolve alert:', error);
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'active' } : a));
    }
  }, []);

  const deleteAlert = useCallback(async (id: number) => {
    setAlerts(prev => prev.filter(a => a.id !== id));
    try {
      await apiDelete(id);
    } catch (error) {
      console.error('Failed to delete alert:', error);
      refreshAlerts();
    }
  }, [refreshAlerts]);

  const handleMessage = useCallback((message: WebSocketMessage) => {
    if (message.type === 'system_alert') {
      const newAlert = message.data as SystemAlert;
      setAlerts(prev => [newAlert, ...prev]);
      setSummary(prev => ({
        ...prev,
        total: prev.total + 1,
        active: prev.active + 1,
        critical: newAlert.severity === 'critical' ? prev.critical + 1 : prev.critical,
        warning: newAlert.severity === 'warning' ? prev.warning + 1 : prev.warning
      }));
    } else if (message.type === 'system_alert_acknowledged') {
      const { id } = message.data as { id: number };
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'acknowledged' } : a));
    } else if (message.type === 'system_alert_resolved') {
      const { id } = message.data as { id: number };
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: 'resolved' } : a));
    } else if (message.type === 'system_alert_deleted') {
      const { id } = message.data as { id: number };
      setAlerts(prev => prev.filter(a => a.id !== id));
    }
  }, []);

  useEffect(() => {
    refreshAlerts();

    const unsubMsg = socketService.onMessage(handleMessage);

    return () => {
      unsubMsg();
    };
  }, [refreshAlerts, handleMessage]);

  return (
    <AlertContext.Provider value={{
      alerts,
      summary,
      isLoading,
      refreshAlerts,
      acknowledgeAlert,
      resolveAlert,
      deleteAlert,
      activeAlertsCount
    }}>
      {children}
    </AlertContext.Provider>
  );
};

export const useAlerts = () => {
  const context = useContext(AlertContext);
  if (!context) {
    throw new Error('useAlerts must be used within an AlertProvider');
  }
  return context;
};
