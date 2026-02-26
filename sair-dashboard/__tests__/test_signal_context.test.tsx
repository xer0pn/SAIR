/**
 * test_signal_context.test.tsx — TC-FS01 to TC-FS08
 * Tests for SignalContext provider
 * Requirements: Sys-FR8 (Timed Signals), User-FR5 (Manual Control), NF-R3 (Availability)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { SignalProvider, useSignals } from '../context/SignalContext';
import { SignalStatus, SignalMode } from '../types';

// Mock fetch globally for SignalContext (it uses fetch directly, not the api module)
const mockFetch = vi.fn();
globalThis.fetch = mockFetch;

// Helper component
const TestConsumer: React.FC = () => {
    const { signals, loading, addSignal, deleteSignal, setSignalStatus, setAllSignalsStatus, useSignals: _unused, ...rest } = useSignals();
    return (
        <div>
            <span data-testid="loading">{String(loading)}</span>
            <span data-testid="count">{signals.length}</span>
            {signals.map(s => (
                <span key={s.id} data-testid={`signal-${s.id}`}>{s.name} - {s.status} - {s.mode}</span>
            ))}
            <button data-testid="add-btn" onClick={() => addSignal({
                id: 'SIG-NEW', name: 'New Signal', location: 'Test',
                coordinates: { lat: 24, lng: 46 }, esp32Url: '', greenDuration: 30, yellowDuration: 5, redDuration: 30,
            })}>Add</button>
            <button data-testid="delete-btn" onClick={() => deleteSignal('SIG-01')}>Delete</button>
            <button data-testid="status-btn" onClick={() => setSignalStatus('SIG-01', SignalStatus.RED)}>Set RED</button>
            <button data-testid="all-red-btn" onClick={() => setAllSignalsStatus(SignalStatus.RED)}>All RED</button>
        </div>
    );
};

beforeEach(() => {
    vi.clearAllMocks();
    mockFetch.mockReset();
    // Default: return empty signals on initial fetch
    mockFetch.mockResolvedValue({
        ok: true,
        json: () => Promise.resolve([]),
    });
});

describe('SignalContext Provider — Sys-FR8 / User-FR5', () => {

    // TC-FS01
    it('TC-FS01: provides loading state initially', async () => {
        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });
    });

    // TC-FS02
    it('TC-FS02: fetchSignals loads signals from API', async () => {
        mockFetch.mockResolvedValue({
            ok: true,
            json: () => Promise.resolve([
                { id: 'SIG-01', name: 'Signal 1', location: 'Main St', latitude: 24, longitude: 46, status: 'GREEN', mode: 'AUTO', green_duration: 30, yellow_duration: 5, red_duration: 30 },
                { id: 'SIG-02', name: 'Signal 2', location: 'Side St', latitude: 25, longitude: 47, status: 'RED', mode: 'MANUAL', green_duration: 25, yellow_duration: 3, red_duration: 25 },
            ]),
        });

        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('2');
        });
    });

    // TC-FS03
    it('TC-FS03: addSignal calls API POST and refreshes', async () => {
        let fetchCallCount = 0;
        mockFetch.mockImplementation((url: string, options?: any) => {
            fetchCallCount++;
            return Promise.resolve({
                ok: true,
                json: () => Promise.resolve(options?.method === 'POST' ? { status: 'ok' } : []),
            });
        });

        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('add-btn').click();
        });

        // Should have called fetch with POST method
        const postCall = mockFetch.mock.calls.find(
            (call: any[]) => call[1]?.method === 'POST' && String(call[0]).includes('/api/signals') && !String(call[0]).includes('/status')
        );
        expect(postCall).toBeDefined();
    });

    // TC-FS04
    it('TC-FS04: addSignal returns false on error', async () => {
        mockFetch.mockImplementation((url: string, options?: any) => {
            if (options?.method === 'POST') {
                return Promise.reject(new Error('Network error'));
            }
            return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
        });

        let result: boolean | undefined;
        const FailConsumer: React.FC = () => {
            const { addSignal, loading } = useSignals();
            return (
                <div>
                    <span data-testid="loading">{String(loading)}</span>
                    <button data-testid="add-fail" onClick={async () => {
                        result = await addSignal({
                            id: 'SIG-FAIL', name: 'Fail', location: 'Test',
                            coordinates: { lat: 24, lng: 46 }, greenDuration: 30, yellowDuration: 5, redDuration: 30,
                        });
                    }}>Add</button>
                </div>
            );
        };

        render(
            <SignalProvider>
                <FailConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('add-fail').click();
        });

        expect(result).toBe(false);
    });

    // TC-FS05
    it('TC-FS05: setSignalStatus calls correct endpoint', async () => {
        mockFetch.mockImplementation((url: string, options?: any) => {
            return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
        });

        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('status-btn').click();
        });

        const statusCall = mockFetch.mock.calls.find(
            (call: any[]) => String(call[0]).includes('/signals/SIG-01/status')
        );
        expect(statusCall).toBeDefined();
    });

    // TC-FS06
    it('TC-FS06: deleteSignal calls DELETE endpoint', async () => {
        mockFetch.mockImplementation((url: string, options?: any) => {
            return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
        });

        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('delete-btn').click();
        });

        const deleteCall = mockFetch.mock.calls.find(
            (call: any[]) => call[1]?.method === 'DELETE' && String(call[0]).includes('/signals/SIG-01')
        );
        expect(deleteCall).toBeDefined();
    });

    // TC-FS07
    it('TC-FS07: useSignals throws outside provider (NF-R3)', () => {
        const ErrorComponent: React.FC = () => {
            useSignals();
            return null;
        };

        expect(() => {
            render(<ErrorComponent />);
        }).toThrow('useSignals must be used within a SignalProvider');
    });

    // TC-FS08
    it('TC-FS08: setAllSignalsStatus calls batch API (User-FR5)', async () => {
        // The SignalContext uses apiSetAllSignalsStatus from the api module
        // which is mocked in setup.ts
        const { setAllSignalsStatus: apiSetAllSignalsStatus } = await import('../services/api');

        render(
            <SignalProvider>
                <TestConsumer />
            </SignalProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('all-red-btn').click();
        });

        expect(apiSetAllSignalsStatus).toHaveBeenCalledWith('RED');
    });
});
