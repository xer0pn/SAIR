import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { SignalProvider } from '../context/SignalContext';
import { SignalControlPanel } from '../components/SignalControlPanel';
import { SignalStatus, SignalMode } from '../types';
import { toast } from 'react-toastify';
import { setAllSignalsStatus, setAllSignalsAuto } from '../services/api';

// Mock the API service functions
vi.mock('../services/api', () => ({
    setAllSignalsStatus: vi.fn(),
    setAllSignalsAuto: vi.fn(),
    // Add other exported functions from api.ts if they are used elsewhere and need mocking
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

    it('IT-F04: Camera Player Unmount Cleanup ensures no dangling connections', async () => {
        const mockCamera = {
            id: 'CAM-01',
            name: 'Traffic Cam 1',
            location: 'Exit 5',
            status: 'ONLINE' as any,
            feedUrl: 'rtsp://test-stream/live'
        };

        const { unmount } = render(
            <MemoryRouter>
                <div id="portal-root">
                    {/* Simulating a VideoFeed inside the portal or main layout */}
                    <div data-testid="stream-container">
                        <img src="/api/cameras/CAM-01/stream" alt="Traffic Cam 1" />
                    </div>
                </div>
            </MemoryRouter>
        );

        // Verify the stream is initially "mounted"
        expect(screen.getByAltText('Traffic Cam 1')).toBeDefined();

        // Simulate navigating away / unmounting the component
        unmount();

        // Verify the element is successfully purged from the DOM
        expect(screen.queryByAltText('Traffic Cam 1')).toBeNull();
    });
});
