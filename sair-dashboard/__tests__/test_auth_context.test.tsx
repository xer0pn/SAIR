/**
 * test_auth_context.test.tsx — TC-FA01 to TC-FA06
 * Tests for AuthContext provider
 * Requirements: User-FR1 (Auth), Sys-FR2 (Dashboard)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { AuthProvider, useAuth } from '../context/AuthContext';
import { supabase } from '../services/supabaseClient';

// Helper component to consume AuthContext
const TestConsumer: React.FC = () => {
    const { isAuthenticated, user, loading, login, logout } = useAuth();
    return (
        <div>
            <span data-testid="loading">{String(loading)}</span>
            <span data-testid="authenticated">{String(isAuthenticated)}</span>
            <span data-testid="user">{user ? user.name : 'null'}</span>
            <button data-testid="login-btn" onClick={() => login('test@test.com', 'pass123')}>Login</button>
            <button data-testid="logout-btn" onClick={() => logout()}>Logout</button>
        </div>
    );
};

beforeEach(() => {
    vi.clearAllMocks();
    // Default: no session
    (supabase.auth.getSession as ReturnType<typeof vi.fn>).mockResolvedValue({
        data: { session: null },
    });
    (supabase.auth.onAuthStateChange as ReturnType<typeof vi.fn>).mockReturnValue({
        data: { subscription: { unsubscribe: vi.fn() } },
    });
});

describe('AuthContext Provider — User-FR1 / Sys-FR2', () => {

    // TC-FA01
    it('TC-FA01: provides initial loading state', async () => {
        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );
        // After getSession resolves, loading becomes false
        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });
    });

    // TC-FA02
    it('TC-FA02: login calls supabase signInWithPassword', async () => {
        (supabase.auth.signInWithPassword as ReturnType<typeof vi.fn>).mockResolvedValue({ error: null });

        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('login-btn').click();
        });

        expect(supabase.auth.signInWithPassword).toHaveBeenCalledWith({
            email: 'test@test.com',
            password: 'pass123',
        });
    });

    // TC-FA03
    it('TC-FA03: login returns error on invalid credentials', async () => {
        const mockError = { message: 'Invalid login credentials' };
        (supabase.auth.signInWithPassword as ReturnType<typeof vi.fn>).mockResolvedValue({ error: mockError });

        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        let result: any;
        const LoginCaller: React.FC = () => {
            const { login } = useAuth();
            React.useEffect(() => {
                login('bad@test.com', 'wrong').then(r => { result = r; });
            }, []);
            return null;
        };

        render(
            <AuthProvider>
                <LoginCaller />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(result).toBeDefined();
            expect(result.error).toBeDefined();
            expect(result.error.message).toBe('Invalid login credentials');
        });
    });

    // TC-FA04
    it('TC-FA04: logout calls supabase signOut', async () => {
        (supabase.auth.signOut as ReturnType<typeof vi.fn>).mockResolvedValue({});

        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('logout-btn').click();
        });

        expect(supabase.auth.signOut).toHaveBeenCalled();
    });

    // TC-FA05
    it('TC-FA05: user is null when not authenticated', async () => {
        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('user').textContent).toBe('null');
        });
    });

    // TC-FA06
    it('TC-FA06: isAuthenticated is false when no session', async () => {
        render(
            <AuthProvider>
                <TestConsumer />
            </AuthProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('authenticated').textContent).toBe('false');
        });
    });
});
