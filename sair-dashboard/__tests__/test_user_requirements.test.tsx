/**
 * test_user_requirements.test.tsx — TC-FU01 to TC-FU10
 * Tests for User Functional Requirements via component rendering
 * Requirements: User-FR1, User-FR4, User-FR5, Sys-FR2
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor, fireEvent } from '@testing-library/react';
import React from 'react';
import { IncidentSeverity, IncidentType, EmergencyDispatchStatus, EmergencyDispatchType } from '../types';
import { supabase } from '../services/supabaseClient';
import { AuthProvider } from '../context/AuthContext';
import { Login } from '../pages/Login';
import { Signup } from '../pages/Signup';
import { IncidentModal } from '../components/IncidentModal';
import { StatCard } from '../components/StatCard';
import { EmergencyPanel } from '../components/EmergencyPanel';

beforeEach(() => {
    vi.clearAllMocks();
    (supabase.auth.getSession as ReturnType<typeof vi.fn>).mockResolvedValue({ data: { session: null } });
    (supabase.auth.onAuthStateChange as ReturnType<typeof vi.fn>).mockReturnValue({
        data: { subscription: { unsubscribe: vi.fn() } },
    });
});

describe('Login Page — User-FR1', () => {
    // TC-FU01
    it('TC-FU01: Login form renders email and password fields', async () => {
        render(<AuthProvider><Login /></AuthProvider>);
        await waitFor(() => {
            expect(screen.getByPlaceholderText('Enter email')).toBeDefined();
            expect(screen.getByPlaceholderText('Enter Passcode')).toBeDefined();
            expect(screen.getByRole('button', { name: /initialize session/i })).toBeDefined();
        });
    });

    // TC-FU02
    it('TC-FU02: Login shows error on failed login', async () => {
        (supabase.auth.signInWithPassword as ReturnType<typeof vi.fn>).mockResolvedValue({
            error: { message: 'Invalid login credentials' },
        });
        render(<AuthProvider><Login /></AuthProvider>);

        await waitFor(() => { expect(screen.getByPlaceholderText('Enter email')).toBeDefined(); });

        fireEvent.change(screen.getByPlaceholderText('Enter email'), { target: { value: 'bad@test.com' } });
        fireEvent.change(screen.getByPlaceholderText('Enter Passcode'), { target: { value: 'wrong' } });
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /initialize session/i })); });

        await waitFor(() => { expect(screen.getByText('Invalid login credentials')).toBeDefined(); });
    });

    // TC-FU03
    it('TC-FU03: Login disables button while loading (NF-R1)', async () => {
        (supabase.auth.signInWithPassword as ReturnType<typeof vi.fn>).mockReturnValue(new Promise(() => { }));
        render(<AuthProvider><Login /></AuthProvider>);

        await waitFor(() => { expect(screen.getByPlaceholderText('Enter email')).toBeDefined(); });

        fireEvent.change(screen.getByPlaceholderText('Enter email'), { target: { value: 'test@test.com' } });
        fireEvent.change(screen.getByPlaceholderText('Enter Passcode'), { target: { value: 'pass123' } });
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /initialize session/i })); });

        const button = screen.getByRole('button');
        expect(button).toHaveProperty('disabled', true);
    });
});

describe('Signup Page — User-FR1', () => {
    // TC-FU04
    it('TC-FU04: Signup form renders all required fields', () => {
        render(<Signup />);
        expect(screen.getByPlaceholderText('John Doe')).toBeDefined();
        expect(screen.getByPlaceholderText('email@example.com')).toBeDefined();
        expect(screen.getByPlaceholderText('Minimum 6 characters')).toBeDefined();
        expect(screen.getByRole('combobox')).toBeDefined();
    });

    // TC-FU05
    it('TC-FU05: Signup shows error on failure', async () => {
        (supabase.auth.signUp as ReturnType<typeof vi.fn>).mockResolvedValue({
            data: null,
            error: { message: 'Email already exists' },
        });
        render(<Signup />);

        fireEvent.change(screen.getByPlaceholderText('John Doe'), { target: { value: 'User' } });
        fireEvent.change(screen.getByPlaceholderText('email@example.com'), { target: { value: 'exists@test.com' } });
        fireEvent.change(screen.getByPlaceholderText('Minimum 6 characters'), { target: { value: 'pass123' } });
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /register account/i })); });

        await waitFor(() => { expect(screen.getByText('Email already exists')).toBeDefined(); });
    });

    // TC-FU06: Signup calls navigate on success — tested via toast.success check
    it('TC-FU06: Signup calls toast.success on successful registration', async () => {
        const { toast } = await import('react-toastify');
        (supabase.auth.signUp as ReturnType<typeof vi.fn>).mockResolvedValue({ data: { user: {} }, error: null });
        render(<Signup />);

        fireEvent.change(screen.getByPlaceholderText('John Doe'), { target: { value: 'User' } });
        fireEvent.change(screen.getByPlaceholderText('email@example.com'), { target: { value: 'new@test.com' } });
        fireEvent.change(screen.getByPlaceholderText('Minimum 6 characters'), { target: { value: 'pass123' } });
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /register account/i })); });

        await waitFor(() => { expect(toast.success).toHaveBeenCalled(); });
    });
});

describe('IncidentModal — User-FR1 / User-FR5', () => {
    const mockIncident = {
        id: '42', cameraId: 'CAM-01', type: IncidentType.ACCIDENT, severity: IncidentSeverity.HIGH,
        timestamp: '2025-01-15T10:30:00', description: 'Lane 2 - Confidence: 95%', resolved: false, thumbnailUrl: '/test.jpg',
    };

    // TC-FU07
    it('TC-FU07: IncidentModal renders incident details', () => {
        render(<IncidentModal incident={mockIncident} userRole="admin" onClose={vi.fn()} onResolve={vi.fn()} />);
        expect(screen.getByText('Accident')).toBeDefined();
        expect(screen.getByText('HIGH')).toBeDefined();
        expect(screen.getByText('CAM-01')).toBeDefined();
    });

    // TC-FU08
    it('TC-FU08: IncidentModal shows resolve button for admin', () => {
        render(<IncidentModal incident={mockIncident} userRole="admin" onClose={vi.fn()} onResolve={vi.fn()} />);
        expect(screen.getByRole('button', { name: /mark resolved/i })).toBeDefined();
    });
});

describe('StatCard — Sys-FR2', () => {
    // TC-FU09
    it('TC-FU09: StatCard renders label and value', () => {
        const MockIcon = () => <span>icon</span>;
        render(<StatCard label="Active Incidents" value={42} icon={MockIcon as any} />);
        expect(screen.getByText('42')).toBeDefined();
        expect(screen.getByText('Active Incidents')).toBeDefined();
    });
});

describe('EmergencyPanel — User-FR4', () => {
    // TC-FU10
    it('TC-FU10: EmergencyPanel shows All Clear when no dispatches', () => {
        render(<EmergencyPanel dispatches={[]} onNewDispatch={vi.fn()} />);
        expect(screen.getByText('All Clear')).toBeDefined();
        expect(screen.getByText('No active emergency responses')).toBeDefined();
    });
});
