/**
 * test_camera_context.test.tsx — TC-FC01 to TC-FC08
 * Tests for CameraContext provider
 * Requirements: Sys-FR2 (Dashboard), Sys-FR4 (Malfunctions), NF-R3 (Availability)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { CameraProvider, useCameras } from '../context/CameraContext';
import { getCameras, createCamera as apiCreateCamera, deleteCamera as apiDeleteCamera, updateCamera as apiUpdateCamera } from '../services/api';
import { CameraStatus } from '../types';

// Helper component to consume CameraContext
const TestConsumer: React.FC = () => {
    const { cameras, isLoading, addCamera, deleteCamera, updateCamera } = useCameras();
    return (
        <div>
            <span data-testid="loading">{String(isLoading)}</span>
            <span data-testid="count">{cameras.length}</span>
            {cameras.map(c => (
                <span key={c.id} data-testid={`camera-${c.id}`}>{c.name} - {c.status}</span>
            ))}
            <button data-testid="add-btn" onClick={() => addCamera({
                id: 'CAM-NEW', name: 'New Camera', location: 'Test', status: CameraStatus.ONLINE,
                coordinates: { lat: 24, lng: 46 }, feedUrl: 'http://test.mp4'
            })}>Add</button>
            <button data-testid="delete-btn" onClick={() => deleteCamera('CAM-01')}>Delete</button>
            <button data-testid="update-btn" onClick={() => updateCamera('CAM-01', { name: 'Updated' })}>Update</button>
        </div>
    );
};

beforeEach(() => {
    vi.clearAllMocks();
});

describe('CameraContext Provider — Sys-FR2 / Sys-FR4', () => {

    // TC-FC01
    it('TC-FC01: provides empty cameras initially when API returns empty', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([]);

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('0');
        });
    });

    // TC-FC02
    it('TC-FC02: refreshCameras loads cameras from API', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 'CAM-01', name: 'Cam 1', location: 'Loc 1', status: 'online', latitude: 24, longitude: 46, stream_url: 'http://stream1' },
            { id: 'CAM-02', name: 'Cam 2', location: 'Loc 2', status: 'offline', latitude: 25, longitude: 47, stream_url: 'http://stream2' },
        ]);

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('2');
            expect(screen.getByTestId('camera-CAM-01').textContent).toContain('Cam 1');
        });
    });

    // TC-FC03
    it('TC-FC03: addCamera calls apiCreateCamera', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([]);
        (apiCreateCamera as ReturnType<typeof vi.fn>).mockResolvedValue({ status: 'ok', id: 'CAM-NEW' });

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('add-btn').click();
        });

        expect(apiCreateCamera).toHaveBeenCalled();
    });

    // TC-FC04
    it('TC-FC04: addCamera returns false on API failure', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([]);
        (apiCreateCamera as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Network error'));

        let result: boolean | undefined;
        const FailConsumer: React.FC = () => {
            const { addCamera, isLoading } = useCameras();
            return (
                <div>
                    <span data-testid="loading">{String(isLoading)}</span>
                    <button data-testid="add-fail" onClick={async () => {
                        result = await addCamera({
                            id: 'CAM-FAIL', name: 'Fail', location: 'Test', status: CameraStatus.ONLINE,
                            coordinates: { lat: 24, lng: 46 }, feedUrl: 'http://test.mp4'
                        });
                    }}>Add</button>
                </div>
            );
        };

        render(
            <CameraProvider>
                <FailConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('add-fail').click();
        });

        expect(result).toBe(false);
    });

    // TC-FC05
    it('TC-FC05: updateCamera calls apiUpdateCamera', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 'CAM-01', name: 'Cam 1', location: 'Loc', status: 'online', latitude: 24, longitude: 46 },
        ]);
        (apiUpdateCamera as ReturnType<typeof vi.fn>).mockResolvedValue({ status: 'ok' });

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('update-btn').click();
        });

        expect(apiUpdateCamera).toHaveBeenCalledWith('CAM-01', { name: 'Updated' });
    });

    // TC-FC06
    it('TC-FC06: deleteCamera calls apiDeleteCamera', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([]);
        (apiDeleteCamera as ReturnType<typeof vi.fn>).mockResolvedValue({ status: 'ok' });

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('delete-btn').click();
        });

        expect(apiDeleteCamera).toHaveBeenCalledWith('CAM-01');
    });

    // TC-FC07
    it('TC-FC07: useCameras throws outside provider (NF-R3)', () => {
        const ErrorComponent: React.FC = () => {
            useCameras();
            return null;
        };

        expect(() => {
            render(<ErrorComponent />);
        }).toThrow('useCameras must be used within a CameraProvider');
    });

    // TC-FC08
    it('TC-FC08: apiToCamera maps status correctly', async () => {
        (getCameras as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 'CAM-01', name: 'Cam', location: 'Loc', status: 'online', latitude: 24, longitude: 46 },
        ]);

        render(
            <CameraProvider>
                <TestConsumer />
            </CameraProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('camera-CAM-01').textContent).toContain('Online');
        });
    });
});
