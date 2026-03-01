import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext';
import { SignalProvider } from '../context/SignalContext';
import { IncidentProvider } from '../context/IncidentContext';
import { CameraProvider } from '../context/CameraContext';

// We import a simplified version of App or Layout
import { Layout } from '../components/Layout';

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
        supabase: { auth: { getSession: mockSupabaseAuth, onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) } }
    };
});

describe('Frontend System Test - E2E User Journey', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        mockFetch.mockReset();

        // Setting up mock API responses to support the full app rendering
        mockFetch.mockImplementation((url: string) => {
            if (url.includes('/api/auth/me')) {
                return Promise.resolve({ ok: true, json: () => Promise.resolve({ user: { role: 'admin' } }) });
            }
            if (url.includes('/api/signals')) {
                return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
            }
            if (url.includes('/api/incidents')) {
                return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
            }
            if (url.includes('/api/cameras')) {
                return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
            }
            return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
        });
    });

    it('Sys-F01: Authenticated main dashboard layout rendering with all providers', async () => {
        render(
            <MemoryRouter initialEntries={['/']}>
                <AuthProvider>
                    <CameraProvider>
                        <IncidentProvider>
                            <SignalProvider>
                                <Layout>
                                    <div data-testid="dashboard-content">Dashboard Content</div>
                                </Layout>
                            </SignalProvider>
                        </IncidentProvider>
                    </CameraProvider>
                </AuthProvider>
            </MemoryRouter>
        );

        // Initial render verification
        await waitFor(() => {
            // Sidebar should render
            expect(screen.getByText('SAIR')).toBeDefined();
            expect(screen.getByText('Log Out')).toBeDefined();
        });
    });
});
