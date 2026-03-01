import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor, fireEvent } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext';
import { SignalProvider } from '../context/SignalContext';
import { IncidentProvider } from '../context/IncidentContext';
import { CameraProvider } from '../context/CameraContext';

// We import the full layout
import { Layout } from '../components/Layout';
import { SignalControlPanel } from '../components/SignalControlPanel';

const mockFetch = vi.fn();
globalThis.fetch = mockFetch;

// Override auth specifically to simulate being logged in via Supabase local mock
const { mockSupabaseAuth } = vi.hoisted(() => {
    return { mockSupabaseAuth: vi.fn().mockResolvedValue({ data: { session: { user: { role: 'admin' } } }, error: null }) };
});

vi.mock('../services/api', async (importOriginal) => {
    const actual = await importOriginal();
    return {
        ...actual as any,
        setAllSignalsStatus: vi.fn().mockResolvedValue({ status: 'ok', count: 3 }),
        supabase: { auth: { getSession: mockSupabaseAuth, onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) } }
    };
});

describe('Frontend System Test - Emergency Flow interactions', () => {

    beforeEach(() => {
        vi.clearAllMocks();
        mockFetch.mockReset();

        // Standard dashboard mocked fetches
        mockFetch.mockImplementation(async (url: string) => {
            if (url.includes('/api/auth/me')) {
                return { ok: true, json: async () => ({ user: { role: 'admin' } }) };
            }
            if (url.includes('/api/signals')) {
                return {
                    ok: true, json: async () => ([
                        { id: 'SIG-INT-01', name: 'Main Int Signal', location: 'Main St', latitude: 24, longitude: 46, status: 'GREEN', mode: 'AUTO', green_duration: 30, yellow_duration: 5, red_duration: 30 },
                    ])
                };
            }
            if (url.includes('/api/incidents')) {
                return { ok: true, json: async () => ([]) };
            }
            if (url.includes('/api/cameras')) {
                return { ok: true, json: async () => ([]) };
            }

            // Default fallback
            return { ok: true, json: async () => ([]) };
        });
    });

    it('Sys-F02: Complete Emergency "ALL RED" System Flow', async () => {
        render(
            <MemoryRouter initialEntries={['/controls']}>
                <AuthProvider>
                    <CameraProvider>
                        <IncidentProvider>
                            <SignalProvider>
                                <SignalControlPanel />
                            </SignalProvider>
                        </IncidentProvider>
                    </CameraProvider>
                </AuthProvider>
            </MemoryRouter>
        );

        // 1. Wait for signals to load via the providers down to the panel
        await waitFor(() => {
            expect(screen.getByText('Main Int Signal')).toBeDefined();
        });

        // 2. Identify and trigger the Emergency Control 
        const allRedButton = screen.getByText('ALL RED');

        await act(async () => {
            fireEvent.click(allRedButton);
        });

        // 3. Verify Context processes the command correctly via mocked global dependencies in system.
        const { setAllSignalsStatus } = await import('../services/api');

        await waitFor(() => {
            expect(setAllSignalsStatus).toHaveBeenCalledTimes(1);
        });
    });
});
