import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { SignalProvider } from '../context/SignalContext';
import { SignalControlPanel } from '../components/SignalControlPanel';
import { SignalStatus, SignalMode } from '../types';
import { toast } from 'react-toastify';
import { setAllSignalsStatus, setAllSignalsAuto, getIncidents, getCameras, resolveIncident } from '../services/api';
import { IncidentProvider, useIncidents } from '../context/IncidentContext';
import { CameraProvider, useCameras } from '../context/CameraContext';

// Mock the API service functions
vi.mock('../services/api', () => ({
    setAllSignalsStatus: vi.fn(),
    setAllSignalsAuto: vi.fn(),
    getIncidents: vi.fn(),
    resolveIncident: vi.fn(),
    getCameras: vi.fn(),
    createCamera: vi.fn(),
    updateCamera: vi.fn(),
    deleteCamera: vi.fn(),
}));

const mockFetch = vi.fn();
globalThis.fetch = mockFetch;

describe('Frontend Integration - SignalControlPanel with SignalProvider', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        mockFetch.mockReset();

        // Default mock response: 2 signals
        mockFetch.mockResolvedValue({
            ok: true,
            json: () => Promise.resolve([
                { id: 'SIG-INT-01', name: 'Main Int Signal', location: 'Main St', latitude: 24, longitude: 46, status: 'GREEN', mode: 'AUTO', green_duration: 30, yellow_duration: 5, red_duration: 30 },
                { id: 'SIG-INT-02', name: 'Side Int Signal', location: 'Side St', latitude: 25, longitude: 47, status: 'RED', mode: 'MANUAL', green_duration: 25, yellow_duration: 3, red_duration: 25 },
            ]),
        });

        // Default mock for the API service functions
        setAllSignalsStatus.mockResolvedValue({ status: 'ok', count: 2 });
        setAllSignalsAuto.mockResolvedValue({ status: 'ok', count: 1 });
    });

    it('IT-F01: Renders connected signals and their manual modes accurately', async () => {
        render(
            <MemoryRouter>
                <SignalProvider>
                    <SignalControlPanel />
                </SignalProvider>
            </MemoryRouter>
        );

        // Initial load: Wait for context to fetch signals
        await waitFor(() => {
            expect(screen.getByText('Main Int Signal')).toBeDefined();
        });

        // Check if the manual mode counter is displayed correctly (1 manual signal mocked)
        expect(screen.getByText('1 MANUAL')).toBeDefined();

        // Check if total count is shown
        expect(screen.getByText(/2 signals/i)).toBeDefined();
    });

    it('IT-F02: "ALL RED" batch controls correctly interact with SignalContext', async () => {
        render(
            <MemoryRouter>
                <SignalProvider>
                    <SignalControlPanel />
                </SignalProvider>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByText('Main Int Signal')).toBeDefined();
        });

        // Fire batch ALL RED
        const redButton = screen.getByText('ALL RED');

        await act(async () => {
            redButton.click();
        });

        await waitFor(() => {
            expect(toast.success).toHaveBeenCalled();
            expect(setAllSignalsStatus).toHaveBeenCalledWith(SignalStatus.RED);
        });
    });

    it('IT-F03: "EXIT ALL MANUAL" returns signals to AUTO via context', async () => {
        // Requires a mock implementation that returns some manual signals
        mockFetch.mockResolvedValueOnce({
            ok: true,
            json: () => Promise.resolve([
                { id: 'SIG-INT-01', name: 'Main Int Signal', status: 'RED', mode: 'MANUAL' }
            ]),
        });

        render(
            <MemoryRouter>
                <SignalProvider>
                    <SignalControlPanel />
                </SignalProvider>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByText('1 MANUAL')).toBeDefined();
        });

        const exitManualButton = screen.getByRole('button', { name: /EXIT ALL MANUAL/i });

        await act(async () => {
            exitManualButton.click();
        });

        await waitFor(() => {
            expect(toast.success).toHaveBeenCalled();
            expect(setAllSignalsAuto).toHaveBeenCalled();
        });
    });
});

// ── IT-F04 & IT-F05: Context integration tests ──────────────────────────────

describe('Frontend Integration - IncidentProvider with context consumer', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('IT-F04: IncidentProvider loads incidents and computes active count correctly', async () => {
        getIncidents.mockResolvedValueOnce([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', status: 'active', timestamp: '2024-01-01T00:00:00', lane: 1, confidence: 0.95 },
            { id: 2, camera_id: 'CAM-01', incident_type: 'stalled_vehicle', severity: 'medium', status: 'resolved', timestamp: '2024-01-01T01:00:00', lane: 2, confidence: 0.80 },
        ]);

        const TestConsumer: React.FC = () => {
            const { incidents, activeIncidentsCount, isLoading } = useIncidents();
            if (isLoading) return <div>Loading...</div>;
            return (
                <div>
                    <span data-testid="active-count">{activeIncidentsCount}</span>
                    <span data-testid="total-count">{incidents.length}</span>
                </div>
            );
        };

        render(
            <MemoryRouter>
                <IncidentProvider>
                    <TestConsumer />
                </IncidentProvider>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId('active-count').textContent).toBe('1');
        });

        expect(screen.getByTestId('total-count').textContent).toBe('2');
        expect(getIncidents).toHaveBeenCalledTimes(1);
    });
});

describe('Frontend Integration - CameraProvider with context consumer', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('IT-F05: CameraProvider loads cameras and exposes them via context', async () => {
        getCameras.mockResolvedValueOnce([
            { id: 'CAM-01', name: 'North Gate Camera', location: 'North Gate', latitude: 24.7, longitude: 46.7, status: 'online', stream_url: 'rtsp://cam01' },
            { id: 'CAM-02', name: 'South Gate Camera', location: 'South Gate', latitude: 24.6, longitude: 46.6, status: 'offline', stream_url: 'rtsp://cam02' },
        ]);

        const TestConsumer: React.FC = () => {
            const { cameras, isLoading } = useCameras();
            if (isLoading) return <div>Loading...</div>;
            return (
                <ul>
                    {cameras.map(c => (
                        <li key={c.id} data-testid={`camera-${c.id}`}>{c.name}</li>
                    ))}
                </ul>
            );
        };

        render(
            <MemoryRouter>
                <CameraProvider>
                    <TestConsumer />
                </CameraProvider>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId('camera-CAM-01')).toBeDefined();
        });

        expect(screen.getByText('North Gate Camera')).toBeDefined();
        expect(screen.getByText('South Gate Camera')).toBeDefined();
        expect(getCameras).toHaveBeenCalledTimes(1);
    });
});
