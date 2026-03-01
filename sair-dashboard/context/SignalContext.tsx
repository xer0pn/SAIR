import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { Signal, SignalStatus, SignalMode } from '../types';
import { socketService } from '../services/socket';
import { setAllSignalsStatus as apiSetAllSignalsStatus, setAllSignalsAuto as apiSetAllSignalsAuto } from '../services/api';
import { supabase } from '../services/supabaseClient';

const getAuthHeaders = async () => {
    const { data: { session } } = await supabase.auth.getSession();
    return {
        'Content-Type': 'application/json',
        'Authorization': session ? `Bearer ${session.access_token}` : ''
    };
};

interface SignalContextType {
    signals: Signal[];
    loading: boolean;
    addSignal: (signal: Omit<Signal, 'status' | 'mode'>) => Promise<boolean>;
    updateSignal: (id: string, updates: Partial<Signal>) => Promise<boolean>;
    deleteSignal: (id: string) => Promise<boolean>;
    setSignalStatus: (id: string, status: SignalStatus, mode?: SignalMode) => Promise<boolean>;
    refreshSignals: () => Promise<void>;
    setAllSignalsStatus: (status: SignalStatus) => Promise<{ count: number }>;
    setAllSignalsAuto: () => Promise<{ count: number }>;
}

const SignalContext = createContext<SignalContextType | undefined>(undefined);

export const SignalProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [signals, setSignals] = useState<Signal[]>([]);
    const [loading, setLoading] = useState(true);

    const fetchSignals = useCallback(async () => {
        try {
            const headers = await getAuthHeaders();
            const response = await fetch('/api/signals', { headers });
            if (response.ok) {
                const data = await response.json();
                // Map backend snake_case to frontend camelCase
                const mappedData = data.map((sig: any) => ({
                    id: sig.id,
                    name: sig.name,
                    location: sig.location,
                    coordinates: { lat: sig.latitude, lng: sig.longitude },
                    status: sig.status,
                    mode: sig.mode,
                    esp32Url: sig.esp32_url,
                    greenDuration: sig.green_duration,
                    yellowDuration: sig.yellow_duration,
                    redDuration: sig.red_duration,
                    lastCycleChange: sig.last_cycle_change,
                    schedule: sig.schedule || []
                }));
                setSignals(mappedData);
            }
        } catch (error) {
            console.error('Failed to fetch signals:', error);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchSignals();
        // Refresh periodically as a fallback (decreased frequency to avoid spam)
        const interval = setInterval(fetchSignals, 30000); // 30 seconds instead of 1s

        // Listen for real-time WebSocket updates
        const unsubscribe = socketService.onMessage((message) => {
            if (message.type === 'signal_updated') {
                const data = message.data as any;
                setSignals(prev => prev.map(sig =>
                    sig.id === data.id
                        ? { ...sig, status: data.status || sig.status, mode: data.mode || sig.mode, lastCycleChange: data.last_cycle_change }
                        : sig
                ));
            } else if (message.type === 'signals_refreshed') {
                fetchSignals();
            } else if (message.type === 'batch_signal_update') {
                fetchSignals();
            }
        });

        return () => {
            clearInterval(interval);
            unsubscribe();
        };
    }, [fetchSignals]);

    const addSignal = async (signal: Omit<Signal, 'status' | 'mode'>) => {
        try {
            const headers = await getAuthHeaders();
            const response = await fetch('/api/signals', {
                method: 'POST',
                headers,
                body: JSON.stringify({
                    id: signal.id,
                    name: signal.name,
                    location: signal.location,
                    latitude: signal.coordinates.lat,
                    longitude: signal.coordinates.lng,
                    esp32_url: signal.esp32Url || '',
                    green_duration: signal.greenDuration,
                    yellow_duration: signal.yellowDuration,
                    red_duration: signal.redDuration
                }),
            });
            if (response.ok) {
                await fetchSignals();
                return true;
            }
        } catch (error) {
            console.error('Failed to add signal:', error);
        }
        return false;
    };

    const updateSignal = async (id: string, updates: Partial<Signal>) => {
        try {
            // Map frontend camelCase back to backend snake_case for specific fields
            const mappedUpdates: any = { ...updates };
            if (updates.coordinates) {
                mappedUpdates.latitude = updates.coordinates.lat;
                mappedUpdates.longitude = updates.coordinates.lng;
                delete mappedUpdates.coordinates;
            }
            if (updates.esp32Url !== undefined) {
                mappedUpdates.esp32_url = updates.esp32Url;
                delete mappedUpdates.esp32Url;
            }
            if (updates.greenDuration !== undefined) {
                mappedUpdates.green_duration = updates.greenDuration;
                delete mappedUpdates.greenDuration;
            }
            if (updates.yellowDuration !== undefined) {
                mappedUpdates.yellow_duration = updates.yellowDuration;
                delete mappedUpdates.yellowDuration;
            }
            if (updates.redDuration !== undefined) {
                mappedUpdates.red_duration = updates.redDuration;
                delete mappedUpdates.redDuration;
            }

            const headers = await getAuthHeaders();
            const response = await fetch(`/api/signals/${id}`, {
                method: 'PUT',
                headers,
                body: JSON.stringify(mappedUpdates),
            });
            if (response.ok) {
                await fetchSignals();
                return true;
            }
        } catch (error) {
            console.error('Failed to update signal:', error);
        }
        return false;
    };

    const setSignalStatus = async (id: string, status: SignalStatus, mode?: SignalMode) => {
        try {
            const headers = await getAuthHeaders();
            const response = await fetch(`/api/signals/${id}/status`, {
                method: 'POST',
                headers,
                body: JSON.stringify({ status, mode }),
            });
            if (response.ok) {
                await fetchSignals();
                return true;
            }
        } catch (error) {
            console.error('Failed to set signal status:', error);
        }
        return false;
    };

    const deleteSignal = async (id: string) => {
        try {
            const headers = await getAuthHeaders();
            const response = await fetch(`/api/signals/${id}`, {
                method: 'DELETE',
                headers,
            });
            if (response.ok) {
                await fetchSignals();
                return true;
            }
        } catch (error) {
            console.error('Failed to delete signal:', error);
        }
        return false;
    };

    const setAllSignalsStatusHandler = async (status: SignalStatus): Promise<{ count: number }> => {
        try {
            const result = await apiSetAllSignalsStatus(status as 'RED' | 'YELLOW' | 'GREEN');
            await fetchSignals();
            return { count: result.count };
        } catch (error) {
            console.error('Failed to set all signals status:', error);
            return { count: 0 };
        }
    };

    const setAllSignalsAutoHandler = async (): Promise<{ count: number }> => {
        try {
            const result = await apiSetAllSignalsAuto();
            await fetchSignals();
            return { count: result.count };
        } catch (error) {
            console.error('Failed to set all signals to auto:', error);
            return { count: 0 };
        }
    };

    return (
        <SignalContext.Provider value={{
            signals,
            loading,
            addSignal,
            updateSignal,
            deleteSignal,
            setSignalStatus,
            refreshSignals: fetchSignals,
            setAllSignalsStatus: setAllSignalsStatusHandler,
            setAllSignalsAuto: setAllSignalsAutoHandler
        }}>
            {children}
        </SignalContext.Provider>
    );
};

export const useSignals = () => {
    const context = useContext(SignalContext);
    if (context === undefined) {
        throw new Error('useSignals must be used within a SignalProvider');
    }
    return context;
};
